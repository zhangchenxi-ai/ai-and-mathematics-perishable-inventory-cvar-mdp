# -*- coding: utf-8 -*-
"""本地网页部署：stdlib http.server 提供单页对话界面，无需额外依赖。"""
import html as htmllib
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent.loop import Agent  # noqa: F401,E402  （保留旧接口引用，实际用 GraphAgent）

PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>易腐库存 MDP 结构研究智能体</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Microsoft YaHei",system-ui,sans-serif;
 background:linear-gradient(160deg,#f5f7fb 0%,#e8eef7 100%);color:#1f2d3a;
 min-height:100vh;display:flex;justify-content:center;padding:32px 16px}
.wrap{width:100%;max-width:900px}
.head{display:flex;align-items:center;gap:14px;margin-bottom:18px}
.logo{width:52px;height:52px;background:#2c3a52;display:flex;align-items:center;
 justify-content:center;color:#fff;font-size:20px;font-weight:700}
h1{font-size:20px;color:#2c3a52;letter-spacing:1px}
.sub{font-size:12px;color:#6b7a8d;margin-top:4px;letter-spacing:1px}
.card{background:#fff;box-shadow:0 8px 30px rgba(44,58,82,.10);
 border-radius:6px;padding:20px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px}
.chip{font-size:12px;color:#2c3a52;background:#e8eef7;border:none;
 padding:7px 12px;border-radius:20px;cursor:pointer}
.chip:hover{background:#d6e2f2}
.row{display:flex;gap:10px}
textarea{flex:1;height:64px;resize:none;border:1px solid #d6dde7;
 border-radius:4px;padding:10px 12px;font-family:inherit;font-size:14px;outline:none}
textarea:focus{border-color:#2c3a52}
button.send{width:96px;background:#2c3a52;color:#fff;border:none;border-radius:4px;
 font-size:14px;cursor:pointer}
button.send:hover{background:#3b4d6b}
.answer{margin-top:16px;padding:14px 16px;background:#f5f7fb;
 border-left:4px solid #2c3a52;font-size:14px;line-height:1.75;white-space:pre-wrap}
.trace{margin-top:10px;font-size:12px;color:#6b7a8d}
.trace summary{cursor:pointer;color:#2c3a52}
.trace div{padding:6px 10px;margin-top:6px;background:#fafbfd;
 border:1px solid #e6ebf2;border-radius:4px;word-break:break-all}
.meta{margin-top:12px;font-size:12px;color:#9aa7b8}
</style></head><body><div class="wrap">
<div class="head"><div class="logo">MDP</div><div>
<h1>易腐库存 · CVaR 结构研究智能体</h1>
<div class="sub">AGE-DEPENDENT SPOILAGE · NESTED CVaR</div></div></div>
<div class="card">
<div class="chips">
<button class="chip">求解 L=2、alpha=0，看是否 base-stock</button>
<button class="chip">把 alpha 从 0 调到 0.9，结构有没有被破坏</button>
<button class="chip">给我 t=0 的策略表</button>
<button class="chip">跑一遍参数扫描</button>
<button class="chip">解释一下 CVaR</button>
</div>
<div class="row"><textarea id="q" placeholder="输入问题，例如：求解 L=3、alpha=0.7 的模型，检验阈值结构"></textarea>
<button class="send" onclick="ask()">发送</button></div>
<div class="answer" id="a">你好，我是本课题的智能体。可以让我求解 MDP、检验 base-stock 结构、对比不同 CVaR 水平、扫描参数或解释概念。</div>
<details class="trace" id="t" style="display:none"><summary>执行轨迹（工具调用与观察）</summary><div id="td"></div></details>
<div class="meta" id="m"></div>
</div></div>
<script>
const chips=[...document.querySelectorAll('.chip')];
chips.forEach(c=>c.onclick=()=>{document.getElementById('q').value=c.textContent;ask();});
document.getElementById('q').addEventListener('keydown',e=>{
 if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();ask();}});
async function ask(){
 const q=document.getElementById('q').value.trim(); if(!q)return;
 const a=document.getElementById('a');a.textContent='求解中…';
 const r=await fetch('/ask',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({q})});
 const d=await r.json();
 a.textContent=d.answer;
 document.getElementById('m').textContent='模式：'+d.mode;
 const box=document.getElementById('t');box.style.display='block';box.open=true;
 document.getElementById('td').innerHTML=d.trace.map(t=>{
  const tag={plan:'规划',tool:'工具',observation:'观察',thought:'思考',
   memory:'记忆',notice:'提示',answer:'回答'}[t.type]||t.type;
  return '<div>['+tag+'] '+escapeHtml(t.content)+'</div>';}).join('');
}
function escapeHtml(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;',
 '<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
const _p=new URLSearchParams(location.search);
if(_p.get('shot')==='1'){document.querySelector('.chips').style.display='none';}
const _q=_p.get('q');
if(_q){document.getElementById('q').value=_q;ask();}
</script></body></html>"""


_SNAP_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Microsoft YaHei",system-ui,sans-serif;
 background:linear-gradient(160deg,#f5f7fb 0%,#e8eef7 100%);color:#1f2d3a;
 min-height:100vh;display:flex;justify-content:center;padding:32px 16px}
.wrap{width:100%;max-width:900px}
.head{display:flex;align-items:center;gap:14px;margin-bottom:18px}
.logo{width:52px;height:52px;background:#2c3a52;display:flex;align-items:center;
 justify-content:center;color:#fff;font-size:18px;font-weight:700}
h1{font-size:20px;color:#2c3a52;letter-spacing:1px}
.sub{font-size:12px;color:#6b7a8d;margin-top:4px;letter-spacing:1px}
.card{background:#fff;box-shadow:0 8px 30px rgba(44,58,82,.10);
 border-radius:6px;padding:20px}
.qbox{border:1px solid #d6dde7;border-radius:4px;padding:12px 14px;
 font-size:14px;line-height:1.6;background:#fff}
.answer{margin-top:14px;padding:14px 16px;background:#f5f7fb;
 border-left:4px solid #2c3a52;font-size:14px;line-height:1.75;white-space:pre-wrap}
.trace{margin-top:10px;font-size:12px;color:#6b7a8d}
.trace summary{cursor:pointer;color:#2c3a52;margin-bottom:6px}
.trace div{padding:6px 10px;margin-top:6px;background:#fafbfd;
 border:1px solid #e6ebf2;border-radius:4px;word-break:break-all}
.meta{margin-top:12px;font-size:12px;color:#9aa7b8}
"""

_TAGS = {"plan": "规划", "tool": "工具", "observation": "观察",
         "thought": "思考", "memory": "记忆", "notice": "提示",
         "answer": "回答"}


def snapshot_page(q, res):
    esc = htmllib.escape
    rows = "".join(
        f'<div>[{_TAGS.get(t["type"], t["type"])}] {esc(str(t["content"]))}</div>'
        for t in res.get("trace", []))
    return (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>智能体运行结果</title><style>' + _SNAP_CSS + '</style></head>'
        '<body><div class="wrap">'
        '<div class="head"><div class="logo">MDP</div><div>'
        '<h1>易腐库存 · CVaR 结构研究智能体</h1>'
        '<div class="sub">AGE-DEPENDENT SPOILAGE · NESTED CVaR</div></div></div>'
        '<div class="card">'
        f'<div class="qbox">{esc(q)}</div>'
        f'<div class="answer">{esc(str(res.get("answer", "")))}</div>'
        '<details class="trace" open><summary>执行轨迹（工具调用与观察）</summary>'
        + rows + '</details>'
        f'<div class="meta">模式：{esc(str(res.get("mode", "")))}</div>'
        '</div></div></body></html>'
    )


def make_handler(agent_factory):
    """agent_factory: 无参函数，返回一个新的 GraphAgent。

    每个浏览器会话（cookie sid）分配一个独立 Agent，避免多标签页串上下文。
    """
    sessions = {}

    class Handler(BaseHTTPRequestHandler):
        def _sid(self):
            raw = self.headers.get("Cookie", "")
            for part in raw.split(";"):
                k, _, v = part.strip().partition("=")
                if k == "sid" and v:
                    return v
            return ""

        def _agent(self):
            sid = self._sid()
            if not sid:
                import uuid
                sid = uuid.uuid4().hex[:12]
            if sid not in sessions:
                sessions[sid] = agent_factory()
            return sessions[sid], sid

        def _send(self, code, body, ctype="application/json; charset=utf-8",
                  sid=""):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            if sid:
                self.send_header("Set-Cookie", f"sid={sid}; Path=/; Max-Age=86400")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/snapshot":
                q = (parse_qs(urlparse(self.path).query).get("q") or [""])[0].strip()
                if not q:
                    self._send(400, json.dumps({"error": "empty q"}))
                    return
                try:
                    ag, sid = self._agent()
                    res = ag.ask(q)
                    self._send(200, snapshot_page(q, res),
                               "text/html; charset=utf-8", sid=sid)
                except Exception as exc:
                    self._send(500, "<pre>" + htmllib.escape(str(exc)) + "</pre>",
                               "text/html; charset=utf-8")
                return
            if path in ("/", "/index.html"):
                self._send(200, PAGE, "text/html; charset=utf-8")
            else:
                self._send(404, json.dumps({"error": "not found"}))

        def do_POST(self):
            if self.path != "/ask":
                self._send(404, json.dumps({"error": "not found"}))
                return
            try:
                n = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
                q = str(payload.get("q", "")).strip()
                if not q:
                    self._send(400, json.dumps({"error": "空问题"}))
                    return
                ag, sid = self._agent()
                res = ag.ask(q)
                self._send(200, json.dumps(res, ensure_ascii=False), sid=sid)
            except Exception as exc:
                self._send(500, json.dumps({"error": str(exc)},
                                           ensure_ascii=False))

        def log_message(self, fmt, *args):
            print("[web]", fmt % args)

    return Handler


def serve(port=8100, use_llm=True, host="127.0.0.1"):
    from agent.graph_agent import GraphAgent

    mode = GraphAgent(use_llm=use_llm).mode
    srv = ThreadingHTTPServer(
        (host, port), make_handler(lambda: GraphAgent(use_llm=use_llm)))
    print(f"智能体网页已启动：http://{host}:{port}  （模式：{mode}，每会话独立上下文）")
    if host == "0.0.0.0":
        print("局域网访问：把地址换成 http://<本机IP>:%d" % port)
    print("按 Ctrl+C 停止。")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        srv.server_close()
