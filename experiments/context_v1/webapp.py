"""Local UI for the memory agent. Run with run.ps1 -Web."""
import argparse
import json
import sqlite3
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.request import urlopen

from experiments.context_v1 import config
from experiments.context_v1.planner import process
from experiments.context_v1.agent import Memory, complete
from experiments.context_v1.conversation import MAX_TURNS, respond, versions

WEB = config.ROOT / "web"
USER = "demo"
LOCK = Lock()


def online():
    try:
        with urlopen(config.LLM_URL + "/health", timeout=1) as r:
            return json.load(r).get("status") == "ok"
    except (OSError, ValueError):
        return False


def same_origin(headers, port):
    """只接受本机回环地址发起的同源 POST，127.0.0.1 与 localhost 均可。"""
    host = (headers.get("Host") or "").strip().lower()
    origin = (headers.get("Origin") or "").strip().lower()
    allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
    return host in allowed and origin == "http://" + host


def chat(mem, encoder, line, auto, history=(), *, reflection=True):
    report = dict(keys=[], lexical=[], semantic=[], scores=[], tokens=0)
    try:
        reply = process(mem, USER, line, auto, history, complete, report)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        reply = ""
        report["parse_failed"] = True
    if reply:
        return reply, report
    timed = mem.mood_query(USER, line)
    if timed:
        report.update(action="按日期查询", keys=[x[0] for x in timed])
        return timed[0][1], report
    from shiyi.vectors import VectorIndex, cascade
    trace = cascade(VectorIndex(mem, encoder), USER, line, complete, search=report.get("search",""))
    report.update(action="检索记忆", keys=[k for k,v in trace.facts], lexical=trace.lexical,
                  semantic=trace.semantic, scores=trace.vector_scores or [], tokens=trace.tokens,
                  fallback=trace.fallback,
                  memories=[{k: m[k] for k in ("subject", "attribute", "polarity", "value", "type", "score")}
                            for m in (trace.memories or [])])
    reply, details, facts = respond(mem, USER, line, history, trace, complete, reflection=reflection, save_reflection=auto, advice=report.get("advice"))
    report.update(details)
    if report.get("advice"):
        report["action"]="活动建议"
        report["memories"]=[{k:m[k] for k in ("subject","attribute","polarity","value","type","score")} for m in trace.memories]
    if report.get("parse_failed") and auto:
        reply = "这次没能可靠提取记忆，未自动保存。" + reply
    if auto:
        mem.touch(USER, facts)
        if trace.memories:
            mem.touch_memories(USER, trace.memories)
    return reply, report


def dispatch(mem, encoder, req):
    db = mem.db
    op, cid = req.get("op"), int(req.get("id", 0))
    key, value = req.get("key","").strip(), req.get("value","").strip()
    if op == "save":
        if not (1 <= len(key) <= 32 and 1 <= len(value) <= 200):
            raise ValueError
        expiry = next((x[4] for x in mem.status(USER) if x[0]==key), None)
        mem.save(USER, key, value, expires=expiry)
    elif op == "forget":
        mem.forget(USER, key)
    elif op == "restore":
        mem.restore(USER, key)
    elif op == "memforget":
        mem.forget_memory(USER, int(req.get("mid", 0)))
    elif op == "memrestore":
        mem.restore_memory(USER, int(req.get("mid", 0)))
    elif op == "delete":
        with db:
            db.execute("DELETE FROM web_turns WHERE chat=?", (cid,))
        cid = 0
    elif op == "send":
        if not 1 <= len(value) <= 800:
            raise ValueError
        if cid and not db.execute("SELECT 1 FROM web_turns WHERE chat=?", (cid,)).fetchone():
            raise ValueError
        start = time.perf_counter()
        rows = db.execute("""SELECT question,reply,trace FROM web_turns
                           WHERE chat=? ORDER BY rowid DESC LIMIT ?""", (cid, MAX_TURNS)).fetchall()
        history = [(q,a,json.loads(t)) for q,a,t in reversed(rows)]
        reply, trace = chat(mem, encoder, value, req.get("auto") is True, history)
        if "versions" not in trace:
            trace["versions"] = versions(mem, USER, trace["keys"])
        trace["ms"] = round(1000*(time.perf_counter()-start))
        cid = cid or time.time_ns()//1000
        with db:
            db.execute("INSERT INTO web_turns VALUES (?,?,?,?,?)",
                       (cid, value, reply, json.dumps(trace, ensure_ascii=False), int(time.time())))
    elif op != "state":
        raise ValueError
    chats = db.execute("""SELECT t.chat,t.question,m.ts FROM web_turns t JOIN
        (SELECT chat, MIN(rowid) first, MAX(ts) ts FROM web_turns GROUP BY chat) m
        ON t.rowid=m.first ORDER BY m.ts DESC,t.chat DESC""").fetchall()
    turns = db.execute("SELECT question,reply,trace,ts FROM web_turns WHERE chat=? ORDER BY rowid", (cid,))
    return dict(id=cid, chats=chats, turns=[[q,a,json.loads(t),ts] for q,a,t,ts in turns],
                memory=mem.status(USER), memories=mem.memories_status(USER),
                online=online(), threshold=config.SLEEP_THRESHOLD)


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, kind, data):
        self.send_response(code)
        self.send_header("Content-Type", kind+"; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        routes = {"/":("index.html","text/html"),"/app.js":("app.js","text/javascript"),
                  "/app.css":("app.css","text/css"),"/boat.svg":("boat.svg","image/svg+xml")}
        if self.path not in routes:
            return self.send_error(404)
        path, kind = routes[self.path]
        self.respond(200,kind,(WEB/path).read_bytes())

    def do_POST(self):
        if (self.path != "/api" or not same_origin(self.headers, self.server.server_port) or
                self.headers.get_content_type() != "application/json"):
            return self.send_error(403)
        code = 200
        try:
            n = int(self.headers.get("Content-Length","0"))
            if not 0 < n <= 16000:
                raise ValueError
            req = json.loads(self.rfile.read(n))
            with LOCK:
                mem = Memory(self.server.path)
                with closing(mem.db):
                    data = dispatch(mem, self.server.encoder, req)
        except sqlite3.Error:
            code, data = 503, dict(error="本地数据库暂时不可用，请稍后重试。")
        except (ValueError, TypeError, AttributeError, OverflowError):
            code, data = 400, dict(error="请检查输入内容，或刷新页面后重试。")
        except (OSError, KeyError, IndexError):
            code, data = 503, dict(error="无法获得模型回复，请检查本地千问服务后重试。")
        self.respond(code,"application/json",json.dumps(data,ensure_ascii=False).encode())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--open", action="store_true")
    p.add_argument("--db",default=config.DB_PATH)
    p.add_argument("--port",type=int,default=config.WEB_PORT)
    opts = p.parse_args()
    from shiyi.vectors import Encoder
    with closing(Memory(opts.db).db) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS web_turns(
            chat INTEGER,question TEXT,reply TEXT,trace TEXT,ts INTEGER)""")
    with ThreadingHTTPServer((config.WEB_HOST,opts.port), Handler) as server:
        server.path = opts.db
        server.encoder = Encoder()
        print(f"拾忆 http://{config.WEB_HOST}:{opts.port}   Ctrl+C 退出", flush=True)
        if opts.open:
            import webbrowser
            webbrowser.open(f"http://{config.WEB_HOST}:{opts.port}/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
