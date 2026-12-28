# -*- coding: utf-8 -*-
"""大模型接入配置：本项目默认直连 DeepSeek（OpenAI 兼容协议）。

读取顺序（后者覆盖前者）：
  1) 内置默认值（DeepSeek）
  2) 工程根目录 config.json
  3) 环境变量 AGENT_API_KEY / AGENT_BASE_URL / AGENT_MODEL

用 `python -m agent.app --set-key sk-xxx` 可把密钥写入 config.json。
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "config.json")

DEFAULTS = {
    "api_key": "",
    "base_url": "https://api.deepseek.com/v1",
    "model": "deepseek-chat",
}


def load():
    cfg = dict(DEFAULTS)
    try:
        with open(PATH, "r", encoding="utf-8") as f:
            cfg.update({k: v for k, v in json.load(f).items() if v})
    except Exception:
        pass
    cfg["api_key"] = os.environ.get("AGENT_API_KEY") or cfg.get("api_key", "")
    cfg["base_url"] = os.environ.get("AGENT_BASE_URL") or cfg.get("base_url")
    cfg["model"] = os.environ.get("AGENT_MODEL") or cfg.get("model")
    return cfg


def save(api_key=None, base_url=None, model=None):
    cfg = load()
    if api_key is not None:
        key = str(api_key).strip().strip('"').strip("'")
        if key and not key.isascii():
            raise ValueError(
                "API Key 含非 ASCII 字符（可能是中文占位符或复制错误），"
                "请粘贴真实的 Key，形如 sk-xxxxxxxxxxxxxxxx")
        cfg["api_key"] = key
    if base_url:
        cfg["base_url"] = base_url
    if model:
        cfg["model"] = model
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return PATH


def describe():
    cfg = load()
    key = cfg.get("api_key", "")
    masked = (key[:4] + "***" + key[-4:]) if len(key) > 8 else ("已设置" if key else "未设置")
    return {"base_url": cfg["base_url"], "model": cfg["model"],
            "api_key": masked, "configured": bool(key)}
