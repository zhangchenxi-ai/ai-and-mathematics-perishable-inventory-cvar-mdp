# -*- coding: utf-8 -*-
"""LLM 接入：兼容 OpenAI Chat Completions 协议，标准库实现。

环境变量：
  AGENT_API_KEY   没有则退回规则模式
  AGENT_BASE_URL  默认 https://api.openai.com/v1
  AGENT_MODEL     默认 gpt-4o-mini
"""
import json
import urllib.request

from .config import load


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self):
        cfg = load()
        self.base = cfg["base_url"].rstrip("/")
        self.key = cfg["api_key"].strip()
        self.model = cfg["model"]
        self.timeout = 60

    @property
    def available(self):
        return bool(self.key)

    def chat(self, messages, tools=None, temperature=0.2):
        if not self.available:
            raise LLMError("未配置 AGENT_API_KEY")
        if not self.key.isascii():
            raise LLMError("API Key 含非 ASCII 字符，请执行 --set-key 重新粘贴真实 Key"
                           "（形如 sk-xxxxxxxxxxxxxxxx）")
        payload = {"model": self.model, "messages": messages,
                   "temperature": temperature}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        req = urllib.request.Request(
            self.base + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + self.key},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            raise LLMError(f"调用失败：{exc}") from exc
        try:
            return body["choices"][0]["message"]
        except Exception as exc:
            raise LLMError(f"返回格式异常：{body}") from exc
