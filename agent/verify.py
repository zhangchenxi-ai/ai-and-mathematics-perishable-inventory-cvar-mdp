# -*- coding: utf-8 -*-
"""智能体的可靠性层：数字对账、claim 登记、轨迹落盘。

三件事：
1. reconcile()   把回答里的数值与工具真实输出对账，防止模型“改写”数字；
2. register()    把每次 claim 的工具名、参数、结果写进 results/claims.jsonl，
                 供 verify_claim.py 重跑比对；
3. save_trace()  把一轮问答的完整轨迹写成 jsonl，便于复盘与答辩回放。

本模块只做 I/O 与字符串处理，不 import 求解器，避免循环依赖。
"""
import hashlib
import json
import os
import re
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results")
TRACES = os.path.join(RES, "traces")
CLAIMS = os.path.join(RES, "claims.jsonl")

_NUM = re.compile(r"-?\d+\.\d{2,}")


def _walk(obj, out):
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _walk(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _walk(v, out)
    elif isinstance(obj, str):
        for m in _NUM.findall(obj):
            try:
                out.append(float(m))
            except ValueError:
                pass


def number_set(observations):
    """工具观察里出现过的所有数值，按 0~4 位小数展开成字符串集合。"""
    vals = []
    for obs in observations:
        _walk(obs.get("result"), vals)
    out = set()
    for v in vals:
        for d in range(0, 5):
            out.add(f"{round(v, d)}")
    return out


def reconcile(answer, observations, min_decimals=2):
    """检查回答里的数值是否都能在工具输出中找到。

    只检查带 min_decimals 位以上小数的数字（整数多半是参数或期数，不查）。
    返回 {"ok": bool, "checked": int, "unknown": [str, ...]}。
    """
    allowed = number_set(observations)
    checked, unknown = 0, []
    for raw in _NUM.findall(answer or ""):
        dec = len(raw.split(".")[1]) if "." in raw else 0
        if dec < min_decimals:
            continue
        checked += 1
        if raw not in allowed and raw.lstrip("-") not in allowed:
            # 再给一次机会：按原值四舍五入匹配
            try:
                key = f"{round(float(raw), min(dec, 4))}"
            except ValueError:
                key = raw
            if key not in allowed:
                unknown.append(raw)
    return {"ok": not unknown, "checked": checked, "unknown": unknown[:8]}


def register(tool, args, result):
    """登记一条 claim，供 verify_claim.py 重跑。"""
    cid = result.get("claim_id") if isinstance(result, dict) else None
    if not cid:
        return
    os.makedirs(RES, exist_ok=True)
    rec = {"claim_id": cid, "tool": tool, "args": args or {},
           "ts": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(CLAIMS, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def save_trace(question, out):
    """把一轮问答写成 jsonl，返回相对路径。"""
    os.makedirs(TRACES, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    digest = hashlib.sha256(
        (question + ts).encode("utf-8")).hexdigest()[:8]
    path = os.path.join(TRACES, f"{ts}-{digest}.jsonl")
    rec = {
        "question": question,
        "mode": out.get("mode"),
        "answer": out.get("answer"),
        "claim_ids": out.get("claim_ids", []),
        "failed_path": out.get("failed_path", []),
        "reconcile": out.get("reconcile"),
        "trace": out.get("trace", []),
    }
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return os.path.relpath(path, ROOT)


def find_claim(cid):
    """在 claims.jsonl 中查一条记录。"""
    if not os.path.exists(CLAIMS):
        return None
    hit = None
    with open(CLAIMS, encoding="utf-8") as f:
        for line in f:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("claim_id") == cid:
                hit = rec
    return hit
