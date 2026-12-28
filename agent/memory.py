# -*- coding: utf-8 -*-
"""会话记忆：保存最近多轮问答与最近一次工具结果。"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "agent_state.json")


class Memory:
    def __init__(self, path=PATH, max_turns=20):
        self.path = path
        self.max_turns = max_turns
        self.turns = []
        self.last_result = None
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.turns = data.get("turns", [])[-self.max_turns:]
            self.last_result = data.get("last_result")
        except Exception:
            self.turns, self.last_result = [], None

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump({"turns": self.turns[-self.max_turns:],
                           "last_result": self.last_result},
                          f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def add(self, question, answer, result=None):
        self.turns.append({"q": question, "a": answer})
        self.turns = self.turns[-self.max_turns:]
        if result is not None:
            self.last_result = result

    def recent_text(self, n=4):
        return "\n".join(f"用户：{t['q']}\n助手：{t['a']}"
                         for t in self.turns[-n:])

    def reset(self):
        self.turns, self.last_result = [], None
        self.save()
