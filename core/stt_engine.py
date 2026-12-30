"""
JARVIS - Real-Time Speech Recognition Engine
Single-owner low-latency 16kHz voice capture with DSP noise/gain cleanup,
Bluetooth headset resilience, HTTP keep-alive Google STT (confidence-aware),
optional Gemini Flash-Lite rescue for Hinglish/muffled speech, and self-healing mic recovery.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import os
import re
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

try:
    from scipy.signal import butter, sosfiltfilt
    _HAVE_SCIPY = True
except Exception:
    _HAVE_SCIPY = False

try:
    import requests
    _HAVE_REQUESTS = True
except Exception:
    _HAVE_REQUESTS = False

try:
    import sounddevice as sd
    _HAVE_SD = True
except Exception:
    sd = None
    _HAVE_SD = False

try:
    import speech_recognition as sr
    HAVE_SR = True
except ImportError:
    HAVE_SR = False


class _SDStreamAdapter:
    """Adapts a blocking sounddevice.RawInputStream to SpeechRecognition's stream.read() API."""

    def __init__(self, raw_stream):
        self._raw_stream = raw_stream

    def read(self, size: int) -> bytes:
        data, _overflow = self._raw_stream.read(int(size))
        return bytes(data)

    def close(self) -> None:
        try:
            self._raw_stream.stop()
        except Exception:
            pass
        try:
            self._raw_stream.close()
        except Exception:
            pass


if HAVE_SR:
    class _SoundDeviceMicSource(sr.AudioSource):
        """
        Single-PortAudio microphone source backed by sounddevice 0.5+.
        Avoids loading legacy PyAudio alongside sounddevice in the same process,
        preventing Windows 0xc0000374 dual-PortAudio heap corruption crashes.
        """

        def __init__(
            self,
            device_index: Optional[int] = None,
            sample_rate: Optional[int] = 16000,
            chunk_size: int = 1024,
        ):
            self.device_index = device_index
            if sample_rate is not None:
                self.SAMPLE_RATE = int(sample_rate)
            else:
                try:
                    info = sd.query_devices(device_index, kind="input")
                    self.SAMPLE_RATE = max(8000, int(round(float(info.get("default_samplerate") or 44100))))
                except Exception:
                    self.SAMPLE_RATE = 44100
            self.SAMPLE_WIDTH = 2
            self.CHUNK = int(chunk_size)
            self.stream: Optional[_SDStreamAdapter] = None

        def __enter__(self):
            raw = sd.RawInputStream(
                samplerate=self.SAMPLE_RATE,
                blocksize=self.CHUNK,
                channels=1,
                dtype="int16",
                device=self.device_index,
            )
            raw.start()
            self.stream = _SDStreamAdapter(raw)
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            try:
                if self.stream is not None:
                    self.stream.close()
            finally:
                self.stream = None
else:
    _SoundDeviceMicSource = None

_TARGET_SAMPLE_RATE = 16000
_CHUNK_SIZE = 1024
_MIN_CLIP_SECONDS = 0.22
_MIN_ACTIVE_RMS = 0.0028
_MIN_PEAK = 0.008
_MAX_AGC_GAIN = 8.0
_TARGET_PEAK = 0.75
_TARGET_ACTIVE_RMS = 0.11
_LOW_CONF_THRESHOLD = 0.50
_NOISE_CONF_REJECT = 0.35
_RESCUE_MIN_SECONDS = 0.45
_RESCUE_MIN_RMS = 0.012
_GEMINI_STT_MODELS = ("gemini-3.5-flash-lite", "gemini-flash-lite-latest")

_BAD_MIC_WORDS = ("output", "speaker", "stereo mix", "virtual cable", "line 1", "s/pdif")
_SHORT_VALID_WORDS = frozenset({
    "yes", "no", "ok", "okay", "stop", "mute", "unmute", "pause", "play",
    "next", "back", "up", "down", "hi", "hey", "yo", "bye", "jarvis", "sleep",
    "open", "close", "quit", "undo", "help", "haan", "nahi", "ruk", "chup",
})
_WAKE_HINT_RE = re.compile(r"\b(?:jarvis|jarvice|javis|jervis)\b", re.IGNORECASE)

if _HAVE_SCIPY:
    _HPF_SOS = butter(2, 85.0, btype="highpass", fs=_TARGET_SAMPLE_RATE, output="sos")
else:
    _HPF_SOS = None


def _clean_pcm_audio(raw_bytes: bytes, sample_rate: int = _TARGET_SAMPLE_RATE) -> Tuple[Optional[bytes], Dict[str, float]]:
    """
    Fast (<2ms) DSP cleanup on 16-bit mono PCM:
    DC removal -> 85Hz high-pass (kills fan/AC/BT mud) -> silence/hum gate -> capped AGC.
    """
    if not raw_bytes or len(raw_bytes) < 4:
        return None, {"duration_s": 0.0, "active_rms": 0.0, "peak": 0.0, "gain": 1.0}

    samples = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    duration_s = len(samples) / float(sample_rate)
    if duration_s < _MIN_CLIP_SECONDS:
        return None, {"duration_s": duration_s, "active_rms": 0.0, "peak": 0.0, "gain": 1.0}

    # Strip DC bias and low-frequency rumble (fan, desk vibration, Bluetooth hum).
    samples = samples - float(np.mean(samples))
    if _HPF_SOS is not None and len(samples) >= 32 and sample_rate == _TARGET_SAMPLE_RATE:
        try:
            samples = sosfiltfilt(_HPF_SOS, samples).astype(np.float32, copy=False)
        except Exception:
            pass

    peak = float(np.max(np.abs(samples)))
    frame_len = max(1, int(sample_rate * 0.03))
    n_frames = len(samples) // frame_len
    if n_frames >= 2:
        framed = samples[: n_frames * frame_len].reshape(n_frames, frame_len)
        frame_rms = np.sqrt(np.mean(framed * framed, axis=1))
        active_rms = float(np.percentile(frame_rms, 90))
    else:
        active_rms = float(np.sqrt(np.mean(samples * samples)))

    if peak < _MIN_PEAK or active_rms < _MIN_ACTIVE_RMS:
        return None, {"duration_s": duration_s, "active_rms": active_rms, "peak": peak, "gain": 1.0}

    # Capped auto-gain so quiet Bluetooth headset speech reaches crisp STT levels without boosting hiss.
    gain_for_rms = _TARGET_ACTIVE_RMS / max(active_rms, 1e-5)
    gain_for_peak = _TARGET_PEAK / max(peak, 1e-5)
    gain = float(min(_MAX_AGC_GAIN, max(1.0, min(gain_for_rms, gain_for_peak))))
    if gain > 1.05:
        samples = samples * gain

    if float(np.max(np.abs(samples))) > 0.98:
        samples = np.tanh(samples * 1.15) * 0.95

    pcm_out = np.clip(samples * 32767.0, -32768.0, 32767.0).astype(np.int16).tobytes()
    return pcm_out, {"duration_s": duration_s, "active_rms": active_rms, "peak": peak, "gain": gain}


def _select_best_alternative(result: object) -> Tuple[str, float]:
    """Picks the best transcript + confidence from Google STT show_all=True response."""
    if not isinstance(result, dict):
        return "", 0.0
    alts = result.get("alternative")
    if not isinstance(alts, list) or not alts:
        return "", 0.0

    parsed: List[Tuple[str, float]] = []
    for item in alts[:5]:
        if not isinstance(item, dict):
            continue
        transcript = str(item.get("transcript") or "").strip()
        if not transcript:
            continue
        # Google omits confidence on lower-ranked alternatives; default conservatively.
        conf = item.get("confidence")
        if conf is None:
            conf_f = 0.55 if not parsed else max(0.0, parsed[0][1] - 0.12)
        else:
            try:
                conf_f = float(conf)
            except (TypeError, ValueError):
                conf_f = 0.50
        parsed.append((transcript, conf_f))

    if not parsed:
        return "", 0.0

    best_text, best_conf = parsed[0]
    # If a strong alternative actually heard "jarvis" while #1 misheard it, prefer it.
    if not _WAKE_HINT_RE.search(best_text):
        for alt_text, alt_conf in parsed[1:4]:
            if _WAKE_HINT_RE.search(alt_text) and (alt_conf >= 0.50 or alt_conf >= best_conf - 0.18):
                return alt_text, alt_conf

    words = best_text.lower().split()
    if best_conf < _NOISE_CONF_REJECT and len(words) == 1 and words[0] not in _SHORT_VALID_WORDS:
        return "", best_conf
    return best_text, best_conf


class STTEngine:
    """Manages microphone listening, adaptive thresholds, DSP cleanup, and fast hybrid STT."""

    def __init__(self):
        self._recognizer = sr.Recognizer() if HAVE_SR else None
        if self._recognizer:
            self._recognizer.energy_threshold = 180
            self._recognizer.dynamic_energy_threshold = True
            self._recognizer.dynamic_energy_adjustment_damping = 0.18
            self._recognizer.dynamic_energy_ratio = 1.5
            self._recognizer.pause_threshold = 0.75
            self._recognizer.phrase_threshold = 0.18
            self._recognizer.non_speaking_duration = 0.42
            self._recognizer.operation_timeout = 4.5

        self._language = "en-IN"
        self._stt_mode = "auto"  # "auto" (Google + Gemini rescue) | "google" | "gemini"
        self._gemini_fallback_enabled = True
        self._preferred_mic_name = ""
        self._reload_voice_config()

        self._is_listening = False
        self._is_paused = False
        self._is_muted = False
        self._dictation_mode = False
        self._pause_until = 0.0
        self._transcribe_inflight = threading.Semaphore(3)
        self._gemini_inflight = threading.Semaphore(1)
        self._gemini_cooldown_until = 0.0
        self._gemini_client = None
        self._gemini_client_key = ""
        self._gemini_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._tls = threading.local()
        self._sessions: List[object] = []

        self._transcript_callbacks: List[Callable[[str], None]] = []
        self._listening_state_callbacks: List[Callable[[bool], None]] = []
        self._level_callbacks: List[Callable[[float], None]] = []
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    def _get_http_session(self):
        if not _HAVE_REQUESTS:
            return None
        sess = getattr(self._tls, "session", None)
        if sess is None:
            sess = requests.Session()
            self._tls.session = sess
            with self._state_lock:
                self._sessions.append(sess)
        return sess

    def _close_http_sessions(self) -> None:
        with self._state_lock:
            sessions = list(self._sessions)
            self._sessions.clear()
        self._tls = threading.local()
        for sess in sessions:
            try:
                sess.close()
            except Exception:
                pass

    def _reload_voice_config(self) -> None:
        try:
            from config import load_config
            v_cfg = load_config().get("voice", {}) or {}
            if v_cfg.get("stt_language"):
                self._language = str(v_cfg["stt_language"]).strip() or "en-IN"
            if v_cfg.get("stt_mode"):
                mode = str(v_cfg["stt_mode"]).strip().lower()
                if mode in ("auto", "google", "gemini"):
                    self._stt_mode = mode
            if "stt_gemini_fallback" in v_cfg:
                self._gemini_fallback_enabled = bool(v_cfg.get("stt_gemini_fallback", True))
            self._preferred_mic_name = str(v_cfg.get("audio_input_device") or "").strip()
        except Exception as exc:
            print(f"[STTEngine] Voice config reload notice: {exc}")

    def add_transcript_callback(self, cb: Callable[[str], None]) -> None:
        with self._state_lock:
            self._transcript_callbacks.append(cb)

    def add_state_callback(self, cb: Callable[[bool], None]) -> None:
        with self._state_lock:
            self._listening_state_callbacks.append(cb)

    def add_level_callback(self, cb: Callable[[float], None]) -> None:
        with self._state_lock:
            self._level_callbacks.append(cb)

    def set_paused(self, paused: bool, settle_seconds: float = 0.0) -> None:
        """Pauses STT listening (e.g. while JARVIS speaks to avoid self-echo)."""
        with self._state_lock:
            self._is_paused = bool(paused)
            if not paused and settle_seconds > 0:
                self._pause_until = time.monotonic() + settle_seconds
            elif paused:
                self._pause_until = 0.0

    def set_muted(self, muted: bool) -> None:
        with self._state_lock:
            self._is_muted = bool(muted)

    def set_dictation_mode(self, enabled: bool) -> None:
        """Tunes silence/chunk cutoffs for real-time live voice typing vs normal commands."""
        on = bool(enabled)
        with self._state_lock:
            self._dictation_mode = on
        if on:
            self._recognizer.pause_threshold = 0.35
            self._recognizer.non_speaking_duration = 0.25
            self._recognizer.phrase_threshold = 0.14
        else:
            self._recognizer.pause_threshold = 0.75
            self._recognizer.non_speaking_duration = 0.42
            self._recognizer.phrase_threshold = 0.18

    def start(self) -> bool:
        if not HAVE_SR:
            return False
        with self._state_lock:
            if self._is_listening:
                return False
            self._reload_voice_config()
            stop_ev = threading.Event()
            self._stop_event = stop_ev
            self._is_listening = True
            th = threading.Thread(
                target=self._listen_loop,
                args=(stop_ev,),
                name="JarvisSTT",
                daemon=True,
            )
            self._thread = th
        th.start()
        self._notify_state(True)
        return True

    def stop(self) -> None:
        with self._state_lock:
            stop_ev = self._stop_event
            th = self._thread
            self._thread = None
            was_listening = self._is_listening
            self._is_listening = False
        stop_ev.set()
        if th is not None and th is not threading.current_thread():
            th.join(timeout=3.0)
        self._close_http_sessions()
        if was_listening:
            self._notify_state(False)

    def _notify_state(self, active: bool) -> None:
        with self._state_lock:
            cbs = list(self._listening_state_callbacks)
        for cb in cbs:
            try:
                cb(active)
            except Exception as exc:
                print(f"[STTEngine] State callback error: {exc}")

    def _notify_level(self, level: float) -> None:
        with self._state_lock:
            cbs = list(self._level_callbacks)
        for cb in cbs:
            try:
                cb(level)
            except Exception:
                pass

    def _notify_transcript(self, text: str, meta: str = "") -> None:
        clean = (text or "").strip()
        if not clean:
            return
        with self._state_lock:
            if self._is_muted:
                return
            cbs = list(self._transcript_callbacks)
        suffix = f" [{meta}]" if meta else ""
        print(f"[STTEngine] Heard{suffix}: '{clean}'")
        for cb in cbs:
            try:
                cb(clean)
            except Exception as exc:
                print(f"[STTEngine] Callback error: {exc}")

    # =========================================================================================
    # >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
    # =========================================================================================

    @staticmethod
    def _list_input_devices() -> List[Tuple[int, str]]:
        """Lists microphone input devices via sounddevice first (never imports legacy PyAudio unnecessarily)."""
        if _HAVE_SD:
            try:
                out: List[Tuple[int, str]] = []
                for idx, dev in enumerate(sd.query_devices()):
                    if int(dev.get("max_input_channels") or 0) > 0:
                        out.append((idx, str(dev.get("name") or f"Input #{idx}")))
                return out
            except Exception:
                pass
        try:
            return list(enumerate(sr.Microphone.list_microphone_names()))
        except Exception:
            return []

    def _resolve_configured_mic_index(self) -> Optional[int]:
        """Matches voice.audio_input_device from config.json against available microphones."""
        target = (self._preferred_mic_name or "").strip().lower()
        if not target:
            return None
        for idx, name in self._list_input_devices():
            low = name.lower()
            if target in low and "speaker" not in low and "output" not in low:
                return idx
        return None

    def _pick_fallback_mic_index(self) -> Optional[int]:
        """Finds a working built-in mic array if the default Bluetooth headset mic fails."""
        for idx, name in self._list_input_devices():
            low = name.lower()
            if any(bad in low for bad in _BAD_MIC_WORDS):
                continue
            if "microphone array" in low or "realtek" in low or "internal mic" in low:
                return idx
        return None

    def _is_gated(self) -> bool:
        with self._state_lock:
            return self._is_paused or self._is_muted or time.monotonic() < self._pause_until

    def _preprocess_audio(self, audio) -> Tuple[Optional[object], Dict[str, float]]:
        """Converts captured AudioData to clean, noise-filtered, gain-normalized 16kHz PCM."""
        try:
            raw = audio.get_raw_data(convert_rate=_TARGET_SAMPLE_RATE, convert_width=2)
        except Exception:
            return audio, {"duration_s": 0.0, "active_rms": 0.05, "peak": 0.2, "gain": 1.0}
        cleaned_pcm, stats = _clean_pcm_audio(raw, sample_rate=_TARGET_SAMPLE_RATE)
        if cleaned_pcm is None:
            return None, stats
        return sr.AudioData(cleaned_pcm, _TARGET_SAMPLE_RATE, 2), stats

    def _transcribe_google_fast(self, audio) -> Tuple[str, float]:
        """Keep-alive Google Web Speech call with show_all confidence scoring (thread-local session)."""
        sess = self._get_http_session()
        if sess is not None:
            try:
                from speech_recognition.recognizers import google as sr_google

                builder = sr_google.create_request_builder(
                    endpoint=sr_google.ENDPOINT,
                    key=None,
                    language=self._language,
                    filter_level=0,
                )
                req = builder.build(audio)
                headers = dict(req.header_items())
                timeout = self._recognizer.operation_timeout or 4.5
                resp = sess.post(req.full_url, data=req.data, headers=headers, timeout=timeout)
                if resp.status_code == 200:
                    parser = sr_google.OutputParser(show_all=True, with_confidence=False)
                    result = parser.parse(resp.text)
                    return _select_best_alternative(result)
                # Let UnknownValueError happen normally when Google returns empty JSON.
                if resp.status_code == 400:
                    return "", 0.0
                print(f"[STTEngine] Google STT HTTP {resp.status_code}")
            except sr.UnknownValueError:
                return "", 0.0
            except Exception as exc:
                print(f"[STTEngine] Google keep-alive notice: {exc}")

        try:
            result = self._recognizer.recognize_google(audio, language=self._language, show_all=True)
            return _select_best_alternative(result)
        except sr.UnknownValueError:
            return "", 0.0
        except sr.RequestError as exc:
            print(f"[STTEngine] Google STT request error: {exc}")
            return "", 0.0

    @staticmethod
    def _is_gemini_auth_or_quota_error(err: str) -> bool:
        low = err.lower()
        return bool(
            re.search(r"\b(?:401|403|429)\b", err)
            or "resource_exhausted" in low
            or "api key not valid" in low
            or "api_key_invalid" in low
            or "invalid api key" in low
            or "quota" in low
        )

    def _transcribe_gemini(self, audio) -> str:
        """Fast Gemini Flash-Lite audio transcription (great for Hinglish & muffled Bluetooth mics)."""
        if time.monotonic() < self._gemini_cooldown_until:
            return ""
        if not self._gemini_inflight.acquire(blocking=False):
            return ""
        try:
            from config import load_config
            api_key = (
                load_config().get("providers", {}).get("gemini_api_key")
                or os.environ.get("GEMINI_API_KEY", "")
            )
            if not api_key:
                return ""

            from google import genai
            from google.genai import types

            with self._gemini_lock:
                if self._gemini_client is None or self._gemini_client_key != api_key:
                    self._gemini_client = genai.Client(
                        api_key=api_key,
                        http_options=types.HttpOptions(timeout=12000),
                    )
                    self._gemini_client_key = api_key
                client = self._gemini_client

            wav_bytes = audio.get_wav_data(convert_rate=_TARGET_SAMPLE_RATE, convert_width=2)
            prompt = (
                "Transcribe this short voice command verbatim in Latin script "
                "(English or Hinglish as spoken). Return ONLY the transcript words, "
                "no quotes, no explanation. If it is only noise or silence, return empty."
            )
            saw_auth_or_quota = False
            for model_name in _GEMINI_STT_MODELS:
                try:
                    res = client.models.generate_content(
                        model=model_name,
                        contents=[
                            types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav"),
                            prompt,
                        ],
                        config=types.GenerateContentConfig(temperature=0.0, max_output_tokens=80),
                    )
                    txt = (res.text or "").strip().strip('"').strip("'")
                    return "" if txt.lower() in ("empty", "silence", "noise", "none", "[silence]") else txt
                except Exception as exc:
                    err_s = str(exc)
                    if self._is_gemini_auth_or_quota_error(err_s):
                        saw_auth_or_quota = True
                    print(f"[STTEngine] Gemini STT ({model_name}) failed: {err_s}")
                    if saw_auth_or_quota and ("api key" in err_s.lower() or "401" in err_s or "403" in err_s):
                        break
                    continue
            self._gemini_cooldown_until = time.monotonic() + (60.0 if saw_auth_or_quota else 10.0)
            return ""
        except Exception as exc:
            err_s = str(exc)
            print(f"[STTEngine] Gemini STT error: {err_s}")
            self._gemini_cooldown_until = time.monotonic() + (60.0 if self._is_gemini_auth_or_quota_error(err_s) else 10.0)
            return ""
        finally:
            self._gemini_inflight.release()

    def _transcribe_async(self, audio, stop_ev: threading.Event) -> None:
        if not self._transcribe_inflight.acquire(blocking=False):
            return

        def _work():
            try:
                t0 = time.perf_counter()
                cleaned, stats = self._preprocess_audio(audio)
                if cleaned is None:
                    print(
                        f"[STTEngine] Dropped noise/silence "
                        f"(dur={stats['duration_s']:.2f}s, rms={stats['active_rms']:.4f})"
                    )
                    return

                self._notify_level(min(1.0, max(0.35, stats["active_rms"] * 4.5)))
                if self._stt_mode == "gemini":
                    text = self._transcribe_gemini(cleaned)
                    ms = int((time.perf_counter() - t0) * 1000)
                    if text and not stop_ev.is_set() and not self._is_muted:
                        self._notify_transcript(text, f"gemini, {ms}ms, gain={stats['gain']:.1f}x")
                    return

                text, conf = self._transcribe_google_fast(cleaned)
                ms = int((time.perf_counter() - t0) * 1000)

                # Rescue clear speech that Google missed or heard with low confidence (great for Hinglish).
                should_rescue = (
                    self._stt_mode == "auto"
                    and self._gemini_fallback_enabled
                    and (not text or conf < _LOW_CONF_THRESHOLD)
                    and stats["duration_s"] >= _RESCUE_MIN_SECONDS
                    and stats["active_rms"] >= _RESCUE_MIN_RMS
                )
                if should_rescue and not stop_ev.is_set() and not self._is_muted:
                    rescued = self._transcribe_gemini(cleaned)
                    ms_total = int((time.perf_counter() - t0) * 1000)
                    if rescued and not stop_ev.is_set() and not self._is_muted:
                        self._notify_transcript(rescued, f"gemini-rescue, {ms_total}ms, gain={stats['gain']:.1f}x")
                        return

                if text and not stop_ev.is_set() and not self._is_muted:
                    self._notify_transcript(text, f"google, conf={conf:.2f}, {ms}ms, gain={stats['gain']:.1f}x")
            except Exception as exc:
                print(f"[STTEngine] Transcribe error: {exc}")
            finally:
                self._transcribe_inflight.release()

        threading.Thread(target=_work, daemon=True).start()

    def _calibrate_mic(self, source, stop_ev: threading.Event) -> None:
        """Calibrates ambient noise cleanly without ever calibrating on JARVIS's own voice."""
        while self._is_gated() and not stop_ev.is_set():
            stop_ev.wait(0.05)
        if stop_ev.is_set():
            return
        self._recognizer.adjust_for_ambient_noise(source, duration=0.7)
        # Keep dynamic floor low enough for quiet headsets and ceiling high enough for fan noise.
        self._recognizer.energy_threshold = min(max(self._recognizer.energy_threshold, 60), 1200)

    def _listen_loop(self, stop_ev: threading.Event) -> None:
        """Continuous self-healing microphone loop with capped exponential backoff & Bluetooth fallback."""
        mic_index: Optional[int] = self._resolve_configured_mic_index()
        sample_rate_candidates: List[Optional[int]] = [_TARGET_SAMPLE_RATE, None]
        rate_idx = 0
        consecutive_failures = 0
        backoff_step = 0
        fallback_tried = False

        while not stop_ev.is_set():
            target_rate = sample_rate_candidates[rate_idx]
            try:
                mic_kwargs: Dict[str, object] = {"device_index": mic_index, "chunk_size": _CHUNK_SIZE}
                if target_rate is not None:
                    mic_kwargs["sample_rate"] = target_rate
                mic_ctx = _SoundDeviceMicSource(**mic_kwargs) if _HAVE_SD else sr.Microphone(**mic_kwargs)
                with mic_ctx as source:
                    self._calibrate_mic(source, stop_ev)
                    consecutive_failures = 0
                    inner_errors = 0
                    backend_lbl = "sd" if _HAVE_SD else "pyaudio"
                    label = f"idx={mic_index}" if mic_index is not None else "default"
                    sr_label = f"{source.SAMPLE_RATE}Hz"
                    print(
                        f"[STTEngine] Mic active ({backend_lbl}, {label}, {sr_label}, "
                        f"energy={self._recognizer.energy_threshold:.0f}, lang={self._language}, mode={self._stt_mode})"
                    )

                    while not stop_ev.is_set():
                        if self._is_gated():
                            self._notify_level(0.0)
                            stop_ev.wait(0.05)
                            continue

                        # Guard against dynamic threshold spiking too high after a loud slam/cough.
                        if self._recognizer.energy_threshold > 1800:
                            self._calibrate_mic(source, stop_ev)

                        try:
                            with self._state_lock:
                                p_limit = 3.2 if self._dictation_mode else 10.0
                            audio = self._recognizer.listen(source, timeout=2.0, phrase_time_limit=p_limit)
                            inner_errors = 0
                            backoff_step = 0
                            if self._is_gated() or stop_ev.is_set():
                                continue
                            self._transcribe_async(audio, stop_ev)
                        except sr.WaitTimeoutError:
                            inner_errors = 0
                            backoff_step = 0
                            self._notify_level(0.06)
                            continue
                        except OSError as exc:
                            print(f"[STTEngine] Mic OSError, reopening stream: {exc}")
                            break
                        except Exception as exc:
                            inner_errors += 1
                            print(f"[STTEngine] Listen iteration error ({inner_errors}/3): {exc}")
                            if inner_errors >= 3:
                                print("[STTEngine] Too many consecutive listen errors; reopening mic stream.")
                                break
                            stop_ev.wait(0.12)
            except Exception as exc:
                consecutive_failures += 1
                backoff_step += 1
                print(f"[STTEngine] Mic stream error (rate={target_rate}, {exc}) — attempt {consecutive_failures}")
                if rate_idx == 0:
                    # Driver may reject 16kHz directly (e.g. some MME Bluetooth endpoints); retry native rate.
                    rate_idx = 1
                    stop_ev.wait(0.25)
                    continue
                rate_idx = 0
                if not fallback_tried and consecutive_failures >= 2 and mic_index is None:
                    fb = self._pick_fallback_mic_index()
                    fallback_tried = True
                    if fb is not None:
                        print(f"[STTEngine] Falling back to built-in mic index {fb}")
                        mic_index = fb
                elif consecutive_failures >= 4 and mic_index is not None:
                    mic_index = None
                backoff = min(30.0, 0.6 * (2 ** min(backoff_step - 1, 6)))
                stop_ev.wait(backoff)

        with self._state_lock:
            is_current = (self._stop_event is stop_ev)
            if is_current:
                self._is_listening = False
        if is_current:
            self._notify_state(False)


GLOBAL_STT = STTEngine()
