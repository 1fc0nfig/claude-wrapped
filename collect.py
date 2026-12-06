#!/usr/bin/env python3
"""Claude Wrapped 2026, step 1: collect raw records from ONE machine. Stdlib only, read-only.

Reads every local agent log it can find under $HOME:
  ~/.claude*/projects/**.jsonl     Claude Code sessions, every config dir (CLI, T3, other accounts)
  ~/.claude/history.jsonl          typed Claude Code CLI prompts
  ~/.claude/stats-cache.json       Claude Code daily totals (covers what the session logs lost)
  ~/.codex/sessions/**.jsonl       Codex sessions, ~/.codex/history.jsonl Codex prompts
Writes one JSON file, or stdout with "-". Nothing is sent anywhere.
Usage: python3 -I collect.py [MACHINE] [OUT.json | -]
Env:   WRAPPED_YEAR (default: this year)
       WRAPPED_EXCLUDE  paths to skip, separated by ":" (prompts from there are dropped)
"""
import glob, json, os, re, sys
from collections import Counter
from datetime import datetime, date

import socket
YEAR = int(os.environ.get("WRAPPED_YEAR") or date.today().year)
MACHINE = sys.argv[1] if len(sys.argv) > 1 else socket.gethostname().split(".")[0]
OUT = sys.argv[2] if len(sys.argv) > 2 else "-"
HOME = os.path.expanduser("~")
EXCLUDE = [os.path.expanduser(p).rstrip("/") for p in os.environ.get("WRAPPED_EXCLUDE", "").split(":") if p.strip()]


def proj(path):
    if not path:
        return "unknown"
    if any(path == e or path.startswith(e + "/") for e in EXCLUDE):
        return None
    if "/.t3/scratch/" in path:
        return "T3 scratch"
    if "/.t3/worktrees/" in path:
        return path.split("/.t3/worktrees/")[1].split("/")[0]
    m = re.search(r"/([^/]+?)(?:-wt|-worktrees?)?/(?:\.claude/)?worktrees?/", path)
    if m:
        return m.group(1)
    p = path.rstrip("/")
    return "home" if p == HOME else os.path.basename(p)


def ts(v):
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v / 1000 if v > 1e11 else v)
        return datetime.fromisoformat(v.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except Exception:
        return None


R = {"machine": MACHINE, "year": YEAR, "user": os.path.basename(HOME).lower(), "prompts": [], "usage": {}, "tools": Counter(), "day_events": Counter(),
     "sessions": 0, "subagents": 0, "thinking_ms": 0, "lines_added": 0, "lines_removed": 0,
     "cache": None, "codex": {"sessions": 0, "tokens": Counter(), "models": Counter(), "tools": 0}}
cache_end = date(YEAR - 1, 12, 31)

# Claude Code CLI prompt history
hist_sessions = set()
hp = os.path.join(HOME, ".claude", "history.jsonl")
if os.path.exists(hp):
    for line in open(hp, errors="replace"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        t = ts(r.get("timestamp"))
        text = (r.get("display") or "").strip()
        if not t or t.year != YEAR or not text or text == "/rate-limit-options":
            continue
        hist_sessions.add(r.get("sessionId"))
        R["prompts"].append([t.isoformat(timespec="seconds"), proj(r.get("project")), text[:2000], "Claude Code CLI"])

# Claude Code stats cache (daily totals from before the session logs)
sp = os.path.join(HOME, ".claude", "stats-cache.json")
if os.path.exists(sp):
    sc = json.load(open(sp))
    cache_end = date.fromisoformat(sc["lastComputedDate"])
    R["cache"] = {"end": str(cache_end), "modelUsage": sc.get("modelUsage", {}), "sessions": sc.get("totalSessions", 0),
                  "daily": [[d["date"], d["messageCount"], d.get("toolCallCount", 0)] for d in sc.get("dailyActivity", [])
                            if d["date"].startswith(str(YEAR))]}

# Claude Code session logs, every config dir
ENTRY = {"t3-code": "T3 Code", "cli": "Claude Code CLI", "sdk-ts": "T3 Code", "sdk-py": "Agent SDK", "sdk-cli": "Scripts (claude -p)",
         "claude-vscode": "VS Code", "claude-desktop": "Claude Desktop", "remote": "Cloud"}
seen = set()
sessions = set()
costs = {}
for root in sorted(glob.glob(os.path.join(HOME, ".claude*", "projects"))):
    for f in glob.iglob(os.path.join(root, "**", "*.jsonl"), recursive=True):
        try:
            if datetime.fromtimestamp(os.path.getmtime(f)).year < YEAR:
                continue
            fh = open(f, errors="replace")
        except OSError:
            continue
        is_sub = "/subagents/" in f
        if is_sub:
            R["subagents"] += 1
        for line in fh:
            if '"type":"assistant"' in line:
                pass
            elif '"type":"user"' in line or '"type":"cost-state"' in line:
                pass
            else:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            typ = r.get("type")
            if typ == "cost-state":
                sid_ = r.get("sessionId")
                a, b = costs.get(sid_, (0, 0))
                costs[sid_] = (max(a, r.get("totalLinesAdded") or 0), max(b, r.get("totalLinesRemoved") or 0))
                continue
            t = ts(r.get("timestamp"))
            if not t or t.year != YEAR or t.date() <= cache_end:
                continue
            sid = r.get("sessionId")
            if typ == "assistant":
                msg = r.get("message") or {}
                mid = msg.get("id") or r.get("uuid")
                R["thinking_ms"] += r.get("thinkingDurationMs") or 0
                for b in msg.get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use" and (mid, b.get("id")) not in seen:
                        seen.add((mid, b.get("id")))
                        n = b.get("name", "?")
                        R["tools"][n.split("__")[1] + " (MCP)" if n.startswith("mcp__") else n] += 1
                u = msg.get("usage")
                model = msg.get("model") or "?"
                if u and mid and mid not in R["usage"] and model != "<synthetic>":
                    R["usage"][mid] = [str(t.date()), model, u.get("input_tokens") or 0, u.get("output_tokens") or 0,
                                       u.get("cache_read_input_tokens") or 0, u.get("cache_creation_input_tokens") or 0]
                R["day_events"][str(t.date())] += 1
                continue
            if is_sub or r.get("isSidechain"):
                continue
            sessions.add(sid)
            R["day_events"][str(t.date())] += 1
            c = (r.get("message") or {}).get("content")
            if isinstance(c, list):
                if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                    continue
                c = "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
            if not isinstance(c, str) or not c.strip() or r.get("isMeta"):
                continue
            if r.get("promptSource") == "system" or c.lstrip().startswith("<"):
                continue
            if sid in hist_sessions:
                continue  # already counted from history.jsonl
            R["prompts"].append([t.isoformat(timespec="seconds"), proj(r.get("cwd")), c.strip()[:2000],
                                 ENTRY.get(r.get("entrypoint"), r.get("entrypoint") or "Claude Code")])
        fh.close()
R["sessions"] = len(sessions)
R["lines_added"] = sum(a for a, _ in costs.values())
R["lines_removed"] = sum(b for _, b in costs.values())

# Codex
cx = R["codex"]
cxp = os.path.join(HOME, ".codex", "history.jsonl")
codex_hist = set()
if os.path.exists(cxp):
    for line in open(cxp, errors="replace"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        t = ts(r.get("ts"))
        if t and t.year == YEAR and (r.get("text") or "").strip():
            codex_hist.add(r.get("session_id"))
            R["prompts"].append([t.isoformat(timespec="seconds"), "codex", r["text"].strip()[:2000], "Codex"])
for f in glob.iglob(os.path.join(HOME, ".codex", "sessions", "**", "*.jsonl"), recursive=True):
    last = None; model = None; cwd = None; sid = None; first = None; user_msgs = []
    try:
        for line in open(f, errors="replace"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            p = r.get("payload") if isinstance(r.get("payload"), dict) else {}
            t = ts(r.get("timestamp")) if r.get("timestamp") else None
            first = first or t
            if r.get("type") == "session_meta":
                cwd = p.get("cwd"); sid = p.get("id") or p.get("session_id")
            elif r.get("type") == "turn_context":
                model = p.get("model") or model
            elif r.get("type") == "event_msg" and p.get("type") == "token_count" and p.get("info"):
                last = p["info"].get("total_token_usage")
            elif r.get("type") == "event_msg" and p.get("type") == "user_message" and t:
                user_msgs.append([t.isoformat(timespec="seconds"), (p.get("message") or "").strip()[:2000]])
            elif r.get("type") == "response_item" and p.get("type") in ("function_call", "custom_tool_call"):
                cx["tools"] += 1
    except OSError:
        continue
    if not first or first.year != YEAR:
        continue
    cx["sessions"] += 1
    R["day_events"][str(first.date())] += 1
    if last:
        cx["tokens"]["input"] += last.get("input_tokens", 0) - last.get("cached_input_tokens", 0)
        cx["tokens"]["cache_read"] += last.get("cached_input_tokens", 0)
        cx["tokens"]["output"] += last.get("output_tokens", 0)
        cx["models"][model or "?"] += last.get("output_tokens", 0)
    if sid not in codex_hist:
        for tt, text in user_msgs:
            if text and not text.startswith("<"):
                R["prompts"].append([tt, proj(cwd), text, "Codex"])
# prompts from excluded paths are dropped, not just unnamed
R["prompts"] = [p for p in R["prompts"] if p[1] is not None or not EXCLUDE]

if OUT == "-":
    json.dump(R, sys.stdout, default=str)
else:
    json.dump(R, open(OUT, "w"), default=str)
print(MACHINE, "prompts", len(R["prompts"]), "usage msgs", len(R["usage"]), "codex sessions", cx["sessions"], file=sys.stderr)
