#!/usr/bin/env python3
"""Loopback lab: does a caller with no credentials reach a tool in mcp-atlassian?

Runs a published release against a fake Jira that records the credentials it receives.
Fake credentials only; every listener binds 127.0.0.1.
Usage: python3 lab.py <path-to-mcp-atlassian-binary> <label> ["Token FAKE-USER-TOKEN"]
"""
import http.client, http.server, json, os, queue, socket, subprocess, sys, tempfile, threading, time, urllib.parse

SEEN = []

class FakeJira(http.server.BaseHTTPRequestHandler):
    def _reply(self):
        n = int(self.headers.get("content-length") or 0)
        self.rfile.read(n)
        SEEN.append({"path": self.path.split("?")[0], "auth": (self.headers.get("authorization") or "none")})
        body = json.dumps({"issues": [], "total": 0, "startAt": 0, "maxResults": 1}).encode()
        self.send_response(200); self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    do_GET = do_POST = _reply
    def log_message(self, *a): pass

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); return s.getsockname()[1]

def rpc(i, method, params): return json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
INIT = rpc(1, "initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "lab", "version": "1"}})
READY = json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"})
CALL = rpc(2, "tools/call", {"name": "jira_search", "arguments": {"jql": "project=LAB", "limit": 1}})

CALLER = {}  # headers the caller sends; empty means no credentials

def request(port, method, path, body=None, extra=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=8)
    h = {"accept": "application/json, text/event-stream"}
    if body: h["content-type"] = "application/json"
    h.update(CALLER); h.update(extra or {})
    c.request(method, path, body, h)
    return c, c.getresponse()

def head_status(port, path):
    try:
        c, r = request(port, "HEAD", path); s = r.status; c.close(); return s
    except Exception as e: return type(e).__name__

def via_http(port):
    c, r = request(port, "POST", "/mcp", INIT)
    out = {"initialize": r.status}
    sid = r.getheader("mcp-session-id")
    if r.status == 200:
        extra = {"mcp-session-id": sid} if sid else {}
        request(port, "POST", "/mcp", READY, extra)
        c2, r2 = request(port, "POST", "/mcp", CALL, extra)
        out["tools/call"] = r2.status; out["reply"] = r2.read(500).decode(errors="replace")
    return out

def via_sse(port):
    c, r = request(port, "GET", "/sse")
    out = {"GET /sse": r.status}
    if r.status != 200: return out
    q = queue.Queue()
    def pump():
        try:
            while True:
                line = r.readline()
                if not line: break
                if line.startswith(b"data:"): q.put(line[5:].strip().decode())
        except Exception: pass
    threading.Thread(target=pump, daemon=True).start()
    ep = urllib.parse.urlsplit(q.get(timeout=8)); target = ep.path + "?" + ep.query
    for name, body in (("initialize", INIT), ("initialized", READY), ("tools/call", CALL)):
        cc, rr = request(port, "POST", target, body); out["POST " + name] = rr.status; rr.read()
        if rr.status in (401, 403): return out
        if name == "initialize": out["init_reply"] = q.get(timeout=8)[:80]
    try: out["reply"] = q.get(timeout=15)[:500]
    except queue.Empty: out["reply"] = "timeout"
    return out

def run(binary, transport, fallback, jira_port):
    port = free_port(); SEEN.clear()
    env = {"PATH": os.environ["PATH"], "HOME": tempfile.mkdtemp(), "JIRA_URL": f"http://127.0.0.1:{jira_port}",
           "JIRA_USERNAME": "operator@example.test", "JIRA_API_TOKEN": "FAKE-OPERATOR-TOKEN",
           "ALLOW_GLOBAL_CRED_FALLBACK": fallback, "NO_PROXY": "*"}
    p = subprocess.Popen([binary, "--transport", transport, "--host", "127.0.0.1", "--port", str(port)],
                         env=env, cwd=env["HOME"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    err = []; threading.Thread(target=lambda: err.extend(p.stderr), daemon=True).start()
    try:
        for _ in range(600):  # first start can be slow
            try: socket.create_connection(("127.0.0.1", port), 0.5).close(); break
            except OSError:
                if p.poll() is not None: return {"startup_failed": "".join(err)[-1500:]}
                time.sleep(0.5)
        else: return {"startup_failed": "no listener"}
        path = "/sse" if transport == "sse" else "/mcp"
        out = {"HEAD " + path: head_status(port, path)}
        try: out.update((via_sse if transport == "sse" else via_http)(port))
        except Exception as e: out["error"] = repr(e)
        out["fake_jira_received"] = [s for s in SEEN]
        return out
    finally:
        p.terminate()
        try: p.wait(8)
        except subprocess.TimeoutExpired: p.kill()

if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeJira)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    if len(sys.argv) > 3: CALLER["authorization"] = sys.argv[3]
    res = {}
    for transport in ("streamable-http", "sse"):
        for fallback in ("false", "true"):
            res[f"{transport} | fallback={fallback}"] = run(sys.argv[1], transport, fallback, srv.server_port)
    print(json.dumps({"release": sys.argv[2], "caller_credentials": CALLER.get("authorization", "none"), "results": res}, indent=1))
