"""
One place where the assistant's one-shot Gemini calls are made.

WHY THIS EXISTS
    The live conversation runs on the Live API and is not what this file is
    about. Everything else — reading a screenshot, parsing a flight page,
    turning a request into a shell command, working out which WhatsApp button
    answers a call — was a separate `genai.Client(...)` built at the point of
    use, with the model name written inline. Sixteen files did it, twenty-six
    times, and not one of them set a timeout.

    That is not tidiness, it is three real faults:

    NO TIMEOUT.  The SDK waits forever by default. `gemini-flash-latest` spent
    an afternoon returning 504 DEADLINE_EXCEEDED, and every one of those calls
    became an unbounded hang — measured at ten seconds of silence while a phone
    rang, and worse elsewhere, because nothing was there to give up.

    NO FALLBACK.  One hardcoded alias meant that when that alias was unwell,
    the feature was simply gone. A ladder costs nothing when the first rung
    works and saves the feature when it does not.

    NO SINGLE PLACE TO CHANGE.  A new model release meant editing sixteen files
    and hoping none were missed.

THE LIVE MODEL DOES THIS WORK, AND IT LEADS THE LADDER
    Not the user's conversation — a separate, throwaway session per call, so
    nothing a plugin asks is ever heard by the person at the microphone.

    It leads because of quota. This is a voice assistant; the Live API is the
    dependency it already has, and it draws on a different pool from the text
    models. On the free tier it is the TEXT pool that runs out, and when it does
    every side call fails and the feature behind it dies with it. Putting Live
    first means ordinary use stops spending the pool that runs dry.

    The reply arrives through output_transcription, because these models refuse
    response_modalities=["TEXT"] with a 1007 — they only speak. That sounds
    fatal for structured output and is not: the transcription is the model's own
    text of what it said, and it returned "Mum ❤ click here for contact info",
    indented Python inside markdown fences, and src/utils/helpers_v2.py
    character for character.

    It cannot carry grounding metadata, so grounded web search stays on REST.

THE LADDER, MEASURED
    Live, one throwaway session:
        connect                     0.24s
        short structured JSON       1.7 - 2.8s
        2300 characters of code     3.39s, not truncated
        three concurrent sessions   all fine, 4.77s wall clock
    REST text models, same prompt, same afternoon:
        gemini-2.5-flash-lite       0.76s   ...then 429, quota exhausted
        gemini-2.5-flash            0.80s   ...then 429
        gemini-flash-lite-latest    2.58s
        gemini-flash-latest         504, every time
    So REST is two to four times quicker while it lasts, and the whole point of
    the ladder is that it does not last. Pinned REST names sit behind Live;
    rolling `-latest` aliases sit behind those, because they were the ones
    having a bad day.

    Where the answer depends only on stable input, cache it and neither pool is
    touched twice: `plugins/_whatsapp_core.py` is the worked example — one
    request per WhatsApp language for the lifetime of the install.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
import threading
from typing import Any, Optional

# Ladders, tried left to right. Change a model HERE and the whole app follows.
FAST = "fast"      # short classification, extraction, one-line decisions
SMART = "smart"    # reasoning, generation, long documents, images
SEARCH = "search"  # grounded search — REST only, see below

# Throwaway Live API rung (uses a separate quota pool from REST text models).
LIVE = "live"

# Every model this key can reach, in the order to try them. A rung that runs
# out of quota is skipped for a while and the next one answers — which is the
# whole point: one model a day means one daily limit, a ladder means the sum of
# them. Names verified against the live model list rather than guessed.
# Order is measured, not assumed. Timed against this key, same prompt:
#     gemini-3.5-flash-lite      0.56s      gemini-2.5-flash        0.67s
#     gemini-3.1-flash-lite      0.60s      gemini-2.5-flash-lite   0.74s
#     gemini-flash-lite-latest   0.60s      gemini-3.5-flash        1.13s
#     gemini-3-flash-preview     504, after 14.7s of waiting
#     gemini-3.6-flash           504, after 12.0s
#     gemini-flash-latest        503 UNAVAILABLE
# The three that fail sit at the BOTTOM rather than being deleted: they are
# real quota when they are healthy, and a rung that is down is set aside by the
# cooldown after one attempt instead of being paid for on every call.
#
# Re-measured for JARVIS (2026-09-15), same key:
#     gemini-2.5-flash / -lite   404 "no longer available to new users"
#     gemini-3.5-flash-lite      0.56s      gemini-flash-lite-latest  0.59s
#     gemini-3.6-flash           2.52s, then a 504 after 19s
#     gemini-3.8-flash           6.48s      gemini-flash-latest       5.45s
#     gemini-3.1-flash-lite      7.51s      gemini-3.7-flash          503
#     gemini-3.5-flash           504, then 429
# The 2.5 models moved from the top to the bottom: every launch paid a 404 for
# each before reaching one that answers. They stay on the ladder because keys
# created before their retirement can still use them.
_LADDERS = {
    FAST: ("gemini-3.5-flash-lite", "gemini-flash-lite-latest",
           "gemini-3.6-flash", "gemini-flash-latest",
           "gemini-3.5-flash", LIVE, "gemini-3.1-flash-lite",
           "gemini-3.8-flash", "gemini-3-flash-preview"),
    SMART: ("gemini-flash-lite-latest", "gemini-3.5-flash",
            "gemini-flash-latest", "gemini-3.8-flash", "gemini-3.6-flash",
            LIVE, "gemini-3.7-flash", "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite", "gemini-3-flash-preview"),
    # Grounded search needs response.candidates[...].grounding_metadata, which a
    # Live turn does not produce. REST only.
    SEARCH: ("gemini-flash-lite-latest", "gemini-flash-latest",
             "gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.6-flash"),
}

# The conversation's own model, and ONE careful fallback behind it.
#
# Deliberately not a long ladder. The Live quota is not the one that runs out —
# the text models are — and Live models are not interchangeable the way text
# models are: they differ in which config fields they accept and in what they
# can do, so falling through a list of them risks connecting to something that
# behaves like a different assistant. The key also offers transcribe-live,
# live-translate and a robotics streaming model, none of which are assistants
# at all.
#
# So there are two: the current one, and the native-audio model this assistant
# used before it, which is known to work here. A mismatch in config is already
# survivable — the connect loop drops the tuning and proactive-audio fields and
# reconnects when the server rejects them.
LIVE_MODELS = (
    "models/gemini-3.1-flash-live-preview",
    "models/gemini-2.5-flash-native-audio-preview-12-2025",
)

# The Live model to use for one-shot calls. main.py owns the real one; this is
# only the fallback for when this module is imported without it (tests).
_LIVE_FALLBACK = "models/gemini-3.1-flash-live-preview"

# How many one-shot Live sessions may exist at once.
#
# THE USER'S CONVERSATION OUTRANKS EVERY SIDE CALL.
# Nothing here can reach the microphone or the speaker — main.py has exactly one
# `.receive()` and it is bound to its own session, and audio only reaches the
# speaker through that one loop — so a side call cannot answer the user or talk
# over the reply. Verified alongside a live main session: four side calls fired
# while it was connected, each got its own answer, and the main session replied
# correctly both before and after with no errors.
#
# What a side call CAN do is take up a concurrent-session slot. That is the one
# way it could hurt the conversation, so it is capped, and a call that cannot
# get a slot quickly does not queue behind the others — it falls to the REST
# rung, which is what the ladder is for.
# Three, from the measurement: four side calls plus the conversation ran
# together without complaint, so three leaves the conversation a slot in hand
# while still covering any burst this app actually produces — tool calls run one
# after another, and the screen agent's loop is sequential.
_LIVE_SLOTS = threading.BoundedSemaphore(3)
_LIVE_SLOT_WAIT = 3.0

_ONE_SHOT_SYSTEM = (
    "You are a data-processing function, not an assistant and not in a "
    "conversation. There is no person listening to you. Produce exactly the "
    "output the request asks for and nothing else: no greeting, no "
    "acknowledgement, no 'Understood', no explanation, no closing remark, no "
    "restating of the question. If the request asks for JSON, emit only the "
    "JSON. If it asks for code, emit only the code. If it asks for one word, "
    "emit that one word. Preserve the exact spelling, punctuation, capitals "
    "and whitespace of anything you are asked to copy or return."
)

# Milliseconds. Not a preference: the API rejects anything under ten seconds
# with "Minimum allowed deadline is 10s", so this is the tightest bound it will
# accept. Callers with a long job (a whole document, a big image) pass more.
DEFAULT_TIMEOUT_MS = 10_000
MIN_TIMEOUT_MS = 10_000

_key_lock = threading.Lock()
_cached_key: str | None = None
_cached_cfg_mtime_ns: int = -1
_cached_env_key: str = ""
_client_lock = threading.Lock()
_client_cache: dict[tuple[str, int], Any] = {}

_RE_HTTP_429 = re.compile(r"\b429\b")
_RE_HTTP_UNAVAILABLE = re.compile(r"\b(?:503|504)\b")
_RE_HTTP_GONE = re.compile(r"\b(?:403|404)\b")

# A rung that answered 429 is out of quota, and on the free tier it will stay
# that way for a while. Retrying it on every single call is a wasted round trip
# in front of every request the assistant makes — measured on this key, the
# lite rung was 429ing continuously, so every call was paying for it before
# reaching the model that could actually answer. Remembering that for a few
# minutes turns the ladder from a cost into a saving.
_COOLDOWN_SECONDS = 300
# A model that does not exist, or that this key may not use, is not coming back
# in five minutes. Retrying it on every call is a wasted round trip in front of
# everything the assistant does, so it is set aside for the session instead.
_GONE_SECONDS = 6 * 60 * 60
# Overloaded or timing out. Usually passes, so a shorter rest than "gone" —
# but long enough that the fourteen-second wait is paid once, not repeatedly.
_UNAVAILABLE_SECONDS = 30 * 60
_cooldown: dict[str, float] = {}
# The rungs resting because they are not there for this key at all (404, 403) —
# as opposed to busy. Kept apart so that "every rung is resting" does not put a
# retired model back in front of a call.
_gone: set[str] = set()
_cool_lock = threading.Lock()


def _cool(model: str, seconds: float = _COOLDOWN_SECONDS) -> None:
    with _cool_lock:
        _cooldown[model] = time.monotonic() + seconds
        if seconds >= _GONE_SECONDS:
            _gone.add(model)
        else:
            _gone.discard(model)


def usable_rungs(ladder) -> list:
    """The rungs worth trying now, in ladder order.

    Normally that is every rung not resting. When EVERY rung is resting, this
    used to answer "try them all again" — so a 404 from a model retired for this
    key and a fourteen-second 504 were paid again in front of the one call that
    might have worked. Now the rungs resting for a passing reason (quota,
    overload) are tried, the soonest back first, and a model that is gone for
    this key is only retried when nothing else is left: the key may have changed.
    """
    ladder = list(ladder)
    ready = [m for m in ladder if not _cooling(m)]
    if ready:
        return ready
    with _cool_lock:
        passing = sorted((m for m in ladder if m not in _gone),
                         key=lambda m: _cooldown.get(m, 0.0))
    return passing or ladder


def is_key_error(err: str) -> bool:
    """The API key itself was refused.

    Every Gemini rung shares the key, so no rung is to blame and none may be
    rested. Before this, a refused key read as "permission" → gone, and every
    model was set aside for six hours — so a key corrected in the settings kept
    failing until the app was restarted.
    """
    low = err.lower()
    return ("api key not valid" in low or "api_key_invalid" in low
            or "api key expired" in low or "invalid api key" in low)


def is_quota_error(err: str) -> bool:
    return bool(_RE_HTTP_429.search(err)) or "RESOURCE_EXHAUSTED" in err


def is_unavailable_error(err: str) -> bool:
    """The model is up but not answering — overloaded, or a deadline expired."""
    low = err.lower()
    return (bool(_RE_HTTP_UNAVAILABLE.search(err))
            or "unavailable" in low or "deadline_exceeded" in low)


def is_gone_error(err: str) -> bool:
    """The model is not there, or not ours to use — a different thing from busy."""
    low = err.lower()
    return (bool(_RE_HTTP_GONE.search(err)) or "not found" in low or "is not supported" in low
            or "permission" in low)


def live_model() -> str:
    """The Live model to open the conversation with: the first rung that is not
    resting. If every one is resting the ladder is used from the top anyway —
    refusing to connect at all is never the better answer."""
    for m in LIVE_MODELS:
        if not _cooling(m):
            return m
    return LIVE_MODELS[0]


def note_live_failure(model: str, err: str) -> bool:
    """Record why a Live model failed. True when it is worth trying the next.

    Only quota and availability move the ladder along. A bad API key or a
    dropped network is not the model's fault, and stepping down the ladder for
    those would work through every model and reach the same wall four times.
    """
    if is_quota_error(err):
        _cool(model, _COOLDOWN_SECONDS)
        print(f"[Gemini] Live model {model} is out of quota — "
              f"switching for {_COOLDOWN_SECONDS // 60} minutes.")
        return True
    if is_gone_error(err):
        _cool(model, _GONE_SECONDS)
        print(f"[Gemini] Live model {model} is unavailable to this key — "
              f"setting it aside.")
        return True
    return False


def _cooling(model: str) -> bool:
    with _cool_lock:
        until = _cooldown.get(model, 0.0)
        if until and time.monotonic() < until:
            return True
        _cooldown.pop(model, None)
        _gone.discard(model)
        return False


def api_key(refresh: bool = False) -> str:
    """The Gemini key from config/config.json or GEMINI_API_KEY env var. Refreshes on config mtime change."""
    global _cached_key, _cached_cfg_mtime_ns, _cached_env_key
    cfg_mtime_ns = -1
    try:
        from config import CONFIG_FILE
        if CONFIG_FILE.exists():
            cfg_mtime_ns = CONFIG_FILE.stat().st_mtime_ns
    except Exception:
        cfg_mtime_ns = -1
    env_key = str(os.environ.get("GEMINI_API_KEY") or "").strip()

    with _key_lock:
        unchanged = (
            _cached_key is not None
            and not refresh
            and cfg_mtime_ns == _cached_cfg_mtime_ns
            and env_key == _cached_env_key
        )
        if unchanged:
            return _cached_key
        new_key = ""
        try:
            from config import load_config
            new_key = str(load_config().get("providers", {}).get("gemini_api_key") or "").strip()
        except Exception:
            pass
        if not new_key:
            new_key = env_key
        if _cached_key is not None and new_key != _cached_key:
            with _cool_lock:
                _cooldown.clear()
                _gone.clear()
            with _client_lock:
                _client_cache.clear()
        _cached_key = new_key
        _cached_cfg_mtime_ns = cfg_mtime_ns
        _cached_env_key = env_key
        return _cached_key


def client(timeout_ms: int = DEFAULT_TIMEOUT_MS, key: str = ""):
    """A cached genai.Client keyed by (api_key, timeout_ms). Raises if no key is configured."""
    from google import genai
    from google.genai import types as gtypes

    resolved_key = key or api_key()
    if not resolved_key:
        raise RuntimeError("no Gemini API key is configured")
    eff_timeout = max(MIN_TIMEOUT_MS, int(timeout_ms))
    cache_key = (resolved_key, eff_timeout)
    with _client_lock:
        cached = _client_cache.get(cache_key)
        if cached is not None:
            return cached
        cl = genai.Client(
            api_key=resolved_key,
            http_options=gtypes.HttpOptions(timeout=eff_timeout),
        )
        _client_cache[cache_key] = cl
        return cl


class _Reply:
    """What a Live turn hands back, shaped like the REST response's `.text` so
    every existing call site keeps working unchanged."""

    __slots__ = ("text",)

    def __init__(self, text: str):
        self.text = text


def _to_live_parts(contents) -> list:
    """REST `contents` -> Live `parts`. Accepts a bare string, a list of
    strings, and the SDK's Part objects (which is how every image is passed
    here), because those are the three shapes the call sites actually use."""
    import base64

    items = contents if isinstance(contents, (list, tuple)) else [contents]
    parts = []
    for item in items:
        if isinstance(item, str):
            parts.append({"text": item})
            continue
        blob = getattr(item, "inline_data", None)
        if blob is not None:
            data = getattr(blob, "data", None)
            mime = getattr(blob, "mime_type", None) or "application/octet-stream"
            if isinstance(data, bytes):
                data = base64.b64encode(data).decode("ascii")
            parts.append({"inline_data": {"mime_type": mime, "data": data}})
            continue
        txt = getattr(item, "text", None)
        if txt:
            parts.append({"text": txt})
            continue
        if isinstance(item, dict):
            parts.append(item)
    return parts


def _carries_recording(contents) -> bool:
    """True when the request holds a sound or video file rather than text or a
    still image.

    Two rungs of the ladder cannot take one, for reasons that are permanent
    rather than temporary, so neither should be asked:

      LIVE     answers a recording with 1008 "not implemented, or supported, or
               enabled" — it wants audio streamed through realtimeInput, not a
               finished file in a turn.

    Still images are deliberately NOT included: they are what the vision path
    sends and the Live rung handles them."""
    if isinstance(contents, str):
        return False
    items = contents if isinstance(contents, (list, tuple)) else [contents]
    for item in items:
        if isinstance(item, str):
            continue
        mime = None
        blob = getattr(item, "inline_data", None)
        if blob is not None:
            mime = getattr(blob, "mime_type", None)
        elif isinstance(item, dict):
            inline = item.get("inline_data") or item.get("inlineData")
            if isinstance(inline, dict):
                mime = inline.get("mime_type") or inline.get("mimeType")
        if isinstance(mime, str) and mime.startswith(("audio/", "video/")):
            return True
    return False


async def _live_turn(parts: list, system: str, key: str, timeout_s: float) -> str:
    from google import genai
    from google.genai import types as gtypes

    cl = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
    # Silence the persona, or it answers instead of complying.
    #
    # These are conversational models and they behave like it: asked "Reply with
    # one word: ok" a Live turn came back with "Understood." — it treated the
    # instruction as something to acknowledge rather than something to do. The
    # REST models do not, because nobody ever taught them to be in a
    # conversation. Every call through this module wants a value, not a reply,
    # so the session is told what it is before it is told what to do.
    kwargs = {
        "response_modalities": ["AUDIO"],
        "output_audio_transcription": {},
        "system_instruction": _ONE_SHOT_SYSTEM + (f"\n\n{system}" if system else ""),
    }

    cm = cl.aio.live.connect(model=live_model(),
                             config=gtypes.LiveConnectConfig(**kwargs))
    session = await asyncio.wait_for(cm.__aenter__(), 30)
    try:
        await session.send_client_content(
            turns={"role": "user", "parts": parts}, turn_complete=True)
        chunks: list[str] = []

        async def drain():
            async for resp in session.receive():
                sc = getattr(resp, "server_content", None)
                if sc and sc.output_transcription and sc.output_transcription.text:
                    chunks.append(sc.output_transcription.text)

        await asyncio.wait_for(drain(), timeout=timeout_s)
        # The transcription can trail the audio turn by a beat; a short second
        # drain stops a reply being cut mid-token.
        try:
            await asyncio.wait_for(drain(), timeout=1.5)
        except asyncio.TimeoutError:
            pass
        return "".join(chunks).strip()
    finally:
        try:
            await cm.__aexit__(None, None, None)
        except Exception:
            pass


def _live_call(contents, config, timeout_ms: int, key: str):
    """One throwaway Live session, run on its own loop in its own thread."""
    system = ""
    if config is not None:
        system = getattr(config, "system_instruction", None) or \
            (config.get("system_instruction") if isinstance(config, dict) else "") or ""

    parts = _to_live_parts(contents)
    if not parts:
        return None

    if not _LIVE_SLOTS.acquire(timeout=_LIVE_SLOT_WAIT):
        raise RuntimeError("no free Live slot — leaving them for the conversation")

    box: dict = {}

    def runner():
        try:
            box["text"] = asyncio.run(
                _live_turn(parts, str(system), key, max(10.0, timeout_ms / 1000.0)))
        except Exception as e:
            box["error"] = e
        finally:
            _LIVE_SLOTS.release()

    th = threading.Thread(target=runner, daemon=True, name="gemini-live-oneshot")
    try:
        th.start()
    except Exception:
        _LIVE_SLOTS.release()
        raise
    th.join(timeout=max(15.0, timeout_ms / 1000.0 + 20.0))
    if th.is_alive():
        raise TimeoutError("one-shot Live call timed out; slot will release when thread exits")
    if "error" in box:
        raise box["error"]
    text = box.get("text")
    return _Reply(text) if text else None


def call(contents, tier: str = FAST, config=None,
         timeout_ms: int = DEFAULT_TIMEOUT_MS, key: str = "",
         provider: str = ""):
    """Run one generation, walking the Gemini ladder until one answers.

    `provider` is accepted only for backward compatibility with callers and is
    ignored in Dynamic Island Edition.
    """
    _ = provider
    ladder = _LADDERS.get(tier)
    if ladder is None:
        ladder = (tier,) + tuple(m for m in _LADDERS[SMART] if m != tier)

    resolved_key = key or api_key()
    if not resolved_key:
        print("[Gemini] no Gemini API key is configured")
        return None

    if _carries_recording(contents):
        ladder = tuple(m for m in ladder if m != LIVE)
        if not ladder:
            print("[Gemini] nothing on this ladder can read a recording")
            return None

    cl = None
    tried = usable_rungs(ladder)
    for model in tried:
        try:
            if model == LIVE:
                reply = _live_call(contents, config, timeout_ms, resolved_key)
                if reply is not None:
                    return reply
                raise RuntimeError("the Live turn came back empty")
            if cl is None:
                cl = client(timeout_ms=timeout_ms, key=resolved_key)
            kwargs = {"model": model, "contents": contents}
            if config is not None:
                kwargs["config"] = config
            return cl.models.generate_content(**kwargs)
        except Exception as e:
            msg = str(e)
            if is_key_error(msg):
                print(f"[Gemini] the API key was refused — {msg[:120]}")
                return None
            elif is_quota_error(msg):
                _cool(model)
                print(f"[Gemini] {model}: out of quota — skipping it for "
                      f"{_COOLDOWN_SECONDS // 60} minutes")
            elif is_gone_error(msg):
                _cool(model, _GONE_SECONDS)
                print(f"[Gemini] {model}: unavailable to this key — set aside")
            elif is_unavailable_error(msg):
                _cool(model, _UNAVAILABLE_SECONDS)
                print(f"[Gemini] {model}: not answering — resting it for "
                      f"{_UNAVAILABLE_SECONDS // 60} minutes")
            else:
                print(f"[Gemini] {model}: {type(e).__name__}: {msg[:140]}")
    return None


def text(contents, tier: str = FAST, config=None,
         timeout_ms: int = DEFAULT_TIMEOUT_MS, key: str = "", default: str = "") -> str:
    """`call`, reduced to the reply text. `default` when nothing answered."""
    resp = call(contents, tier=tier, config=config,
                timeout_ms=timeout_ms, key=key)
    if resp is None:
        return default
    return (getattr(resp, "text", None) or "").strip() or default


def as_json(contents, tier: str = FAST, config=None,
            timeout_ms: int = DEFAULT_TIMEOUT_MS, key: str = "", default=None,
            expect_type=None):
    """`text`, parsed as JSON, tolerating the fences, reasoning and prose a
    model wraps it in. `default` when nothing answered or the answer would not
    parse. See parse_json."""
    raw = text(contents, tier=tier, config=config, timeout_ms=timeout_ms, key=key)
    if not raw:
        return default
    value = parse_json(raw, default=_MISSING, expect_type=expect_type)
    if value is _MISSING:
        print(f"[Gemini] reply was not valid JSON: {raw[:160]!r}")
        return default
    return value


_MISSING = object()
_THINK_RE = re.compile(r"(?is)<think(?:ing)?>.*?</think(?:ing)?>")
_FENCE_RE = re.compile(r"```(?:json|JSON)?\s*(.*?)```", re.S)


def parse_json(raw: str, default=None, expect_type=None):
    """The JSON value in a model's reply, wherever it sits in the text.

    Reasoning blocks and code fences are removed, and the text is read with a
    real JSON decoder from each "[" or "{" in turn; the first complete value
    (matching `expect_type` if provided) wins."""
    if not raw:
        return default
    body = _THINK_RE.sub("", raw)
    candidates = [m.group(1) for m in _FENCE_RE.finditer(body)] + [body]
    decoder = json.JSONDecoder()
    for cand in candidates:
        tried = 0
        for i, ch in enumerate(cand):
            if ch not in "[{":
                continue
            try:
                value, _end = decoder.raw_decode(cand, i)
            except ValueError:
                tried += 1
                if tried > 200:          # a reply that is mostly braces
                    break
                continue
            if expect_type is not None and not isinstance(value, expect_type):
                continue
            return value
    return default
