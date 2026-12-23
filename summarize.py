"""Turns results/*.json into one table: whose credentials reached the fake Jira?"""
import base64, glob, json
def who(auth):
    if auth.startswith("Basic "):
        auth = base64.b64decode(auth[6:]).decode()
    return "OWNER" if "FAKE-OPERATOR-TOKEN" in auth else "user" if "FAKE-USER-TOKEN" in auth else "unknown"
rows = ["| Release | Caller | Route | Fallback | Credentials that reached Jira |", "|---|---|---|---|---|"]
for f in sorted(glob.glob("results/*.json")):
    d = json.load(open(f))
    for k, r in d["results"].items():
        if "startup_failed" in r or "error" in r: raise SystemExit(f"{f} {k}: {r}")
        route, fb = k.split(" | fallback=")
        seen = sorted({who(s["auth"]) for s in r["fake_jira_received"]})
        rows.append(f"| {d['release']} | {'no login' if d['caller_credentials']=='none' else 'user token'} | {'/sse' if route=='sse' else '/mcp'} | {'on' if fb=='true' else 'off'} | {', '.join(seen) or 'none (refused)'} |")
open("results/summary.md", "w").write("\n".join(rows) + "\n"); print("\n".join(rows))
