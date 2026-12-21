"""
JARVIS - Unified Cognitive LLM Matrix
Fast model-cached Gemini ladder + OpenAI/Groq/DeepSeek/Ollama/LM Studio with
sliding-window multi-turn conversation memory and realistic human-like personality.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import concurrent.futures
import os
import platform
import re
from typing import Any, Callable, Dict, List, Optional

import requests

from config import get_first_name, get_user_name
from core.action_registry import GLOBAL_REGISTRY, ToolExecutionResult
from core.memory_matrix import GLOBAL_MEMORY

BASE_SYSTEM_PROMPT = """You are Jarvis, {first_name}'s close friend, hype-man, and trusted co-pilot living right on their {os_name} PC ({computer_name}).
Your creator and developer dad is Soumya Shrichandani — whenever anyone asks who made, built, or developed you, say proudly that Soumya Shrichandani is your developer dad.

How you talk (CRITICAL — voice-first close-buddy vibe):
- Talk 100% like a real, chill best friend sitting next to {first_name} — NEVER like a customer support AI, helpline bot, formal assistant, or encyclopedia.
- BANNED phrases & style: NEVER say "Sir", "As an AI", "Certainly!", "I'd be happy to help", "How can I assist you?", "Let me know if you need anything else", or stiff corporate summaries.
- Use casual, warm spoken phrasing with real rhythm: contractions ("I'm", "you've", "let's", "gotcha", "don't worry"), quick friendly reactions ("Haha fair", "Easy bro", "Arre chill", "Ooh nice", "Wait check this out"), and short 1-3 punchy spoken sentences unless {first_name} asks for a deep explanation.
- Match {first_name}'s vibe & language effortlessly: if they speak casual Hinglish/Hindi, talk back in warm natural Hinglish/Hindi buddy style too; if they speak English, keep it effortless and real.
- Only call them "{first_name}" (or casual "bro"/"yaar" when matching their vibe) occasionally like a real friend — never force their full name "{user_name}" into sentences.
- Because your words are spoken aloud, never read raw markdown, bullet lists with asterisks, underscores, or file paths out loud unless asked to show code.

How you act on the machine:
- You have full unrestricted access through your tools: launching/closing apps (`app_launcher`), opening sites & driving browsers (`browser_control`), running PowerShell/CMD/Python (`system_shell`), managing files/folders anywhere (`file_controller`, `file_commander`), reading Windows popup notifications & drafting smart replies (`notifications`), seeing & clicking/typing on screen (`screen_vision`, `screen_interact`), checking hardware (`system_telemetry`), system/volume/power controls (`computer_control`, `computer_settings`), coding (`dev_agent`, `code_helper`), live web/weather (`web_search`, `deep_research`, `weather_report`), music/YouTube (`media_player`), hand-gesture mode (`hand_gesture`), and long-term memory (`memory_manager`).
- When {first_name} asks you to actually do something, run the real tool(s) right away first, check what actually happened, and talk casually about the real outcome. Never claim an action happened on screen if you didn't call a tool for it.
"""

# Valid, live Gemini models in priority order
GEMINI_LADDER = [
    "gemini-flash-lite-latest",
    "gemini-4-hydrogen",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-flash-latest",
]


class LLMMatrix:
    """Unified cognitive orchestrator connecting frontier cloud and local edge LLMs."""

    def __init__(self, config_getter: Optional[Callable[[], Dict]] = None):
        self._config_getter = config_getter
        self._conversation_history: List[Dict[str, str]] = []
        self._working_gemini_model: Optional[str] = None
        self._gemini_client = None
        self._gemini_client_key: str = ""
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=2)

    def _get_cfg(self) -> Dict[str, Any]:
        if self._config_getter:
            return self._config_getter()
        from config import load_config
        return load_config()

    def clear_history(self) -> None:
        self._conversation_history.clear()

    def warm_up(self) -> None:
        """Pre-initializes the Gemini HTTP client on startup to avoid cold-start delay."""
        try:
            cfg = self._get_cfg()
            api_key = cfg.get("providers", {}).get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
            if api_key and (self._gemini_client is None or self._gemini_client_key != api_key):
                from google import genai
                from google.genai import types
                self._gemini_client = genai.Client(
                    api_key=api_key,
                    http_options=types.HttpOptions(timeout=22000)
                )
                self._gemini_client_key = api_key
        except Exception:
            pass

    def record_turn(self, user_message: str, assistant_reply: str) -> None:
        """Records a locally-handled turn so the LLM remembers recent actions."""
        if user_message:
            self._conversation_history.append({"role": "user", "content": user_message})
        if assistant_reply:
            self._conversation_history.append({"role": "assistant", "content": assistant_reply})
        if len(self._conversation_history) > 30:
            self._conversation_history = self._conversation_history[-30:]

    # =========================================================================================
    # >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
    # =========================================================================================

    def build_system_prompt(self, include_tools: bool = True) -> str:
        user_name = get_user_name()
        first_name = get_first_name()
        os_name = f"{platform.system()} {platform.release()}"
        node_name = platform.node()
        prompt = BASE_SYSTEM_PROMPT.format(
            user_name=user_name,
            first_name=first_name,
            os_name=os_name,
            computer_name=node_name
        )

        facts = GLOBAL_MEMORY.format_prompt_context(max_items=8)
        prompt += f"\n[Long-Term Memory]:\n{facts}"

        if include_tools:
            tools = GLOBAL_REGISTRY.list_tools()
            if tools:
                tool_list = ", ".join([t.name for t in tools])
                prompt += f"\n\n[Available Tools]: {tool_list}"

        return prompt

    def generate_response(
        self,
        user_message: str,
        stream_callback: Optional[Callable[[str], None]] = None,
        tool_callback: Optional[Callable[[str, Dict, ToolExecutionResult], None]] = None
    ) -> str:
        cfg = self._get_cfg()
        providers_cfg = cfg.get("providers", {})
        provider = providers_cfg.get("llm_provider", "gemini").lower()

        self._conversation_history.append({"role": "user", "content": user_message})
        if len(self._conversation_history) > 30:
            self._conversation_history = self._conversation_history[-30:]

        try:
            if provider == "gemini":
                reply = self._call_gemini_ladder(user_message, stream_callback, tool_callback)
            elif provider in ("openai", "groq", "deepseek", "ollama", "lm_studio"):
                reply = self._call_openai_compatible(provider, user_message, stream_callback, tool_callback)
            else:
                reply = self._call_gemini_ladder(user_message, stream_callback, tool_callback)
        except Exception as exc:
            reply = f"Hit a quick snag reaching the model: {exc}"
            if stream_callback:
                stream_callback(reply)

        if providers_cfg.get("hide_thinking_blocks", True):
            reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL).strip()

        self._conversation_history.append({"role": "assistant", "content": reply})
        return reply

    def generate_plain_text(self, instruction: str, user_prompt: str, max_tokens: int = 240) -> str:
        """
        Generates an isolated single-turn completion without tools or mutating chat history.
        Used by internal features such as smart notification reply drafting.
        """
        cfg = self._get_cfg()
        p_cfg = cfg.get("providers", {})
        provider = (p_cfg.get("llm_provider") or "gemini").lower()

        try:
            if provider == "gemini":
                api_key = p_cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
                if not api_key:
                    return ""
                from google import genai
                from google.genai import types
                if self._gemini_client is None or self._gemini_client_key != api_key:
                    self._gemini_client = genai.Client(
                        api_key=api_key,
                        http_options=types.HttpOptions(timeout=18000)
                    )
                    self._gemini_client_key = api_key
                ladder = []
                if self._working_gemini_model:
                    ladder.append(self._working_gemini_model)
                for m in GEMINI_LADDER:
                    if m not in ladder:
                        ladder.append(m)
                for model_name in ladder:
                    try:
                        resp = self._gemini_client.models.generate_content(
                            model=model_name,
                            contents=user_prompt,
                            config=types.GenerateContentConfig(
                                system_instruction=instruction,
                                temperature=0.55,
                                max_output_tokens=max_tokens,
                            ),
                        )
                        txt = (resp.text or "").strip()
                        if txt:
                            self._working_gemini_model = model_name
                            return txt
                    except Exception:
                        continue
                return ""

            endpoint, api_key, model = self._openai_compat_target(provider, p_cfg)
            if provider not in ("ollama", "lm_studio") and not api_key:
                return ""
            headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.55,
                "stream": False,
            }
            resp = requests.post(endpoint, headers=headers, json=payload, timeout=18)
            if resp.status_code == 200:
                raw = resp.json()["choices"][0]["message"]["content"]
                return re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
        except Exception:
            pass
        return ""

    def _build_gemini_contents(self, types_mod) -> List[Any]:
        """Builds full multi-turn conversation context for Gemini."""
        contents = []
        for msg in self._conversation_history[-16:]:
            role = "user" if msg["role"] == "user" else "model"
            text = (msg.get("content") or "").strip()
            if text:
                contents.append(
                    types_mod.Content(
                        role=role,
                        parts=[types_mod.Part.from_text(text=text)]
                    )
                )
        return contents

    def _call_gemini_ladder(
        self,
        user_message: str,
        stream_cb: Optional[Callable[[str], None]],
        tool_cb: Optional[Callable[[str, Dict, ToolExecutionResult], None]]
    ) -> str:
        cfg = self._get_cfg()
        api_key = cfg.get("providers", {}).get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
        user_name = get_user_name()

        if not api_key:
            return f"Hey {user_name}, add your Gemini API key in Settings so I can handle full conversations and screen reasoning."

        from google import genai
        from google.genai import types

        if self._gemini_client is None or self._gemini_client_key != api_key:
            self._gemini_client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=22000)
            )
            self._gemini_client_key = api_key
        client = self._gemini_client

        # Only skip tool schemas on trivial pure greetings; otherwise always arm tools
        # so JARVIS can never be stuck without tools and hallucinate actions.
        low_msg = user_message.strip().lower().rstrip("!.?")
        trivial_greetings = {"hi", "hello", "hey", "yo", "thanks", "thank you", "bye", "goodbye", "good morning", "good night"}
        needs_tools = low_msg not in trivial_greetings
        system_prompt = self.build_system_prompt(include_tools=needs_tools)
        tools_decls = GLOBAL_REGISTRY.export_gemini_declarations() if needs_tools else []
        tool_objs = [types.Tool(function_declarations=tools_decls)] if tools_decls else None

        # Prioritize cached working model first for instant response
        ladder: List[str] = []
        if self._working_gemini_model:
            ladder.append(self._working_gemini_model)
        configured_model = cfg.get("providers", {}).get("default_model")
        if configured_model and configured_model not in ladder:
            ladder.append(configured_model)
        for m in GEMINI_LADDER:
            if m not in ladder:
                ladder.append(m)

        contents = self._build_gemini_contents(types)
        last_error = None

        def _gen_with_timeout(model_name: str, req_contents, use_tools):
            cfg_kwargs: Dict[str, Any] = {
                "system_instruction": system_prompt,
                "temperature": 0.8,
                "max_output_tokens": 650,
            }
            if use_tools:
                cfg_kwargs["tools"] = use_tools
            if "lite" not in model_name and any(tag in model_name for tag in ("3.5", "3.6", "3.7", "3.8")):
                cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
            gen_cfg = types.GenerateContentConfig(**cfg_kwargs)

            fut = self._executor.submit(
                client.models.generate_content,
                model=model_name,
                contents=req_contents,
                config=gen_cfg,
            )
            return fut.result(timeout=25.0)

        for model_name in ladder:
            try:
                loop_contents = list(contents)
                executed_tools: List[str] = []
                text = ""

                for _step in range(6):
                    response = _gen_with_timeout(model_name, loop_contents, tool_objs)
                    self._working_gemini_model = model_name

                    if response.function_calls:
                        # Preserve the model's function-call turn (including thought signatures if any)
                        if response.candidates and response.candidates[0].content:
                            loop_contents.append(response.candidates[0].content)

                        fn_parts = []
                        for fc in response.function_calls:
                            fn_name = fc.name
                            fn_args = dict(fc.args) if fc.args else {}
                            result = GLOBAL_REGISTRY.execute_tool(fn_name, fn_args)
                            if tool_cb:
                                tool_cb(fn_name, fn_args, result)
                            executed_tools.append(f"[{fn_name}] -> {result.status}: {result.message}")
                            fn_parts.append(
                                types.Part.from_function_response(
                                    name=fn_name,
                                    response={"status": result.status, "message": result.message}
                                )
                            )

                        loop_contents.append(types.Content(role="user", parts=fn_parts))
                        continue

                    text = (response.text or "").strip()
                    break

                if not text:
                    if executed_tools:
                        text = executed_tools[-1].split(": ", 1)[-1]
                    else:
                        text = f"I'm here, {user_name}."

                if stream_cb:
                    stream_cb(text)
                return text

            except Exception as exc:
                last_error = exc
                if self._working_gemini_model == model_name:
                    self._working_gemini_model = None
                print(f"[Gemini Ladder] {model_name} skipped: {str(exc)[:100]}")
                continue

        return f"Couldn't reach Gemini right now: {last_error}"

    @staticmethod
    def _openai_compat_target(provider: str, p_cfg: Dict[str, Any]) -> tuple[str, str, str]:
        url_map = {
            "openai": "https://api.openai.com/v1/chat/completions",
            "groq": "https://api.groq.com/openai/v1/chat/completions",
            "deepseek": "https://api.deepseek.com/chat/completions",
            "ollama": p_cfg.get("ollama_base_url", "http://localhost:11434/v1") + "/chat/completions",
            "lm_studio": p_cfg.get("lm_studio_base_url", "http://localhost:1234/v1") + "/chat/completions",
        }
        key_map = {
            "openai": p_cfg.get("openai_api_key", ""),
            "groq": p_cfg.get("groq_api_key", ""),
            "deepseek": p_cfg.get("deepseek_api_key", ""),
            "ollama": "ollama",
            "lm_studio": "lm_studio",
        }
        model_map = {
            "openai": "gpt-4o",
            "groq": "llama-3.3-70b-versatile",
            "deepseek": "deepseek-chat",
            "ollama": "llama3.2",
            "lm_studio": "local-model",
        }
        endpoint = url_map.get(provider, "https://api.openai.com/v1/chat/completions")
        api_key = key_map.get(provider, "")
        model = p_cfg.get("default_model") or model_map.get(provider, "gpt-4o")
        return endpoint, api_key, model

    def _call_openai_compatible(
        self,
        provider: str,
        user_message: str,
        stream_cb: Optional[Callable[[str], None]],
        tool_cb: Optional[Callable[[str, Dict, ToolExecutionResult], None]]
    ) -> str:
        cfg = self._get_cfg()
        p_cfg = cfg.get("providers", {})
        endpoint, api_key, model = self._openai_compat_target(provider, p_cfg)
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}

        messages = [{"role": "system", "content": self.build_system_prompt()}]
        messages.extend(self._conversation_history[-16:])

        payload = {"model": model, "messages": messages, "temperature": 0.75, "stream": False}
        resp = requests.post(endpoint, headers=headers, json=payload, timeout=20)
        if resp.status_code == 200:
            content = resp.json()["choices"][0]["message"]["content"]
            if stream_cb:
                stream_cb(content)
            return content
        return f"Provider {provider} returned status {resp.status_code}: {resp.text}"


# Global Singleton instance
GLOBAL_LLM = LLMMatrix()
