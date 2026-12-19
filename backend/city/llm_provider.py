"""OpenAI-compatible provider used only by off-tick cognition services."""
from __future__ import annotations

import json
import os
from urllib import request


class OpenAICompatibleProvider:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 240.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.enabled = bool(base_url and api_key and model)
        self.calls = 0

    @classmethod
    def from_env(cls):
        try:
            timeout = float(os.getenv("CITY_LLM_TIMEOUT", "240"))
        except ValueError:
            timeout = 2.0
        return cls(os.getenv("CITY_LLM_BASE_URL", ""), os.getenv("CITY_LLM_API_KEY", ""),
                   os.getenv("CITY_LLM_MODEL", ""), min(timeout, 300.0))

    def status(self):
        return {"enabled": self.enabled, "model": self.model if self.enabled else None}

    def _complete(self, system: str, user: str, *, temperature: float = 0.2) -> str:
        if not self.enabled:
            raise RuntimeError("llm-disabled")
        payload = json.dumps({"model": self.model, "temperature": temperature,
                              "messages": [{"role": "system", "content": system},
                                            {"role": "user", "content": user}]}, ensure_ascii=False).encode()
        req = request.Request(self.base_url + "/chat/completions", data=payload,
                              headers={"Authorization": "Bearer " + self.api_key,
                                       "Content-Type": "application/json",
                                       "User-Agent": "agent-city/1.0"}, method="POST")
        if self.timeout <= 0:
            raise RuntimeError("invalid-llm-timeout")
        with request.urlopen(req, timeout=self.timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("invalid-chat-completion-response") from exc
        self.calls += 1
        if not isinstance(content, str) or not content.strip():
            raise ValueError("empty-chat-completion-content")
        return content

    async def generate(self, group, *, day):
        import asyncio
        return await asyncio.to_thread(self._generate_sync, group, day)

    def _generate_sync(self, group, day):
        context = json.dumps(group, ensure_ascii=False, separators=(",", ":"))
        raw = self._complete(
            "你是 Agent City 的日程规划器。只输出 JSON 对象，键为居民数字 id，值为从 0 到 1440 连续覆盖的 slot 数组。每个 slot 只有 start,end,place,activity。",
            f"第{day}天。居民上下文如下，请保留个性、需求和关系的合理性并微调日程：{context}",
        )
        parsed = json.loads(self._strip_json_fence(raw))
        if not isinstance(parsed, dict):
            raise ValueError("invalid-plan-json")
        return {int(k): v for k, v in parsed.items()}

    @staticmethod
    def _strip_json_fence(text: str) -> str:
        value = text.strip()
        if value.startswith("```"):
            lines = value.splitlines()
            if lines and lines[0].lstrip().startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            value = "\n".join(lines).strip()
        return value

    def respond(self, prompt, context):
        people = context.get("people", context.get("agent_ids", []))
        raw = self._complete(
            "你是 Agent City 的居民对话模型。用中文回答，输出 JSON 数组，每项是一句自然、个性化且不超过限制的台词。",
            json.dumps({"prompt": prompt, "people": people, "turns": context["turns"],
                        "max_chars": context["max_chars"]}, ensure_ascii=False),
            temperature=0.7,
        )
        parsed = json.loads(self._strip_json_fence(raw))
        return parsed if isinstance(parsed, list) else parsed.get("lines", [])
