# mcp-login-check

Does a caller with no login reach a tool in mcp-atlassian, and whose credentials does the server use?

This kit runs two published releases, 0.23.0 (before the fix for CVE-2026-152979) and 0.23.1 (with it), against a fake Jira that records the credentials it receives. It tries both routes (`/mcp` and `/sse`), the fallback setting on and off, and a caller with and without a token: 16 cases.

Everything binds to 127.0.0.1. All credentials are fake.

## Run it

Needs `uv` and Python 3.12. The first run downloads the two releases, with dependencies fixed to what was available on 2026-08-20.

```bash
bash run.sh
```

A full run took about 19 minutes on the test laptop, nearly all of it waiting for servers to start. It prints one table and saves the raw replies in `results/`.

## How to read it

- **OWNER**: Jira received the server owner's credentials.
- **user**: Jira received the caller's own token.
- **none (refused)**: the call never reached Jira.

The rows that matter are "no login" with OWNER, and "user token" with OWNER.

## Limits

- It tests one product and two releases, on one machine.
- The fake Jira has no real user records, so a call made with a user token stops at Jira's identity lookup. The test shows which credentials were sent, not a full search.
- It says nothing about how many real servers have the fallback on.

## Source

- [Advisory GHSA-5j8j-256g-vvp5](https://github.com/sooperset/mcp-atlassian/security/advisories/GHSA-5j8j-256g-vvp5), reported by hypnguyen1209
- [The fix](https://github.com/sooperset/mcp-atlassian/commit/cb2ceeba74017cd1258c09f195391a04b832c11b)
