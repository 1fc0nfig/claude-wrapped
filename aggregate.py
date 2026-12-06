#!/usr/bin/env python3
"""Claude Wrapped 2026, step 2: merge raw files from every machine into stats.json.
Usage: python3 -I aggregate.py OUT.json raw/laptop.json raw/devbox.json ...
"""
import json, os, re, sys
from collections import Counter
from datetime import datetime, date, timedelta

OUT, RAWS = sys.argv[1], sys.argv[2:]
WORD_RE = re.compile(r"[a-zA-Záčďéěíňóřšťúůýž][a-zA-Záčďéěíňóřšťúůýž0-9_\-]{3,}")
STOP = set("""the and for with from into this that these those there here what which when where why how all any
both each more most other some such only same than too very can will just should now are was were been being have
has had having does did doing its you your they them their about above below over under again also make use using
want need like please thanks file files code line lines add new one two way sure okay yes yeah then dont don't it's
i'm can't let's would could still also into because there's what's that's not but our out get got see look check run
make sure find tak jak ale jen ještě taky když nebo které který která jsou bude není tady tam proto protože aby jsem
jsi máme mám také něco nějak udělej image attached pasted attachments saved userdata text user users""".split())

raws = [json.load(open(p)) for p in RAWS]
if not raws:
    sys.exit("no raw files given")
YEAR = raws[0].get("year") or int(os.environ.get("WRAPPED_YEAR") or date.today().year)
STOP |= {R.get("user", "") for R in raws} | {os.path.basename(os.path.expanduser("~")).lower()}
prompts, seenp = [], set()
usage = {}
tools = Counter()
day_events = Counter()
env = Counter()
machines = []
sessions = subagents = thinking_ms = lines_added = lines_removed = cache_tool_calls = cache_sessions = 0
tok = Counter(); model_out = Counter()
codex = {"sessions": 0, "tokens": Counter(), "models": Counter(), "tools": 0}

for R in raws:
    m = R["machine"]
    n0 = len(prompts)
    for iso, p, text, src in R["prompts"]:
        k = (iso[:16], text[:80])
        if k in seenp:
            continue
        seenp.add(k)
        prompts.append((datetime.fromisoformat(iso), p, text, src))
        env[f"{m} · {src}"] += 1
    machines.append([m, len(prompts) - n0])
    for mid, u in R["usage"].items():
        usage.setdefault(mid, u)
    tools.update(R["tools"]); day_events.update(R["day_events"])
    sessions += R["sessions"]; subagents += R["subagents"]; thinking_ms += R["thinking_ms"]
    lines_added += R["lines_added"]; lines_removed += R["lines_removed"]
    c = R.get("cache")
    if c:
        cache_sessions += c["sessions"]
        for model, u in c["modelUsage"].items():
            model_out[model] += u["outputTokens"]
            tok["input"] += u["inputTokens"]; tok["output"] += u["outputTokens"]
            tok["cache_read"] += u["cacheReadInputTokens"]; tok["cache_write"] += u["cacheCreationInputTokens"]
        for d, msgs, tc in c["daily"]:
            if msgs:
                day_events[d] += msgs
            cache_tool_calls += tc
    cx = R["codex"]
    codex["sessions"] += cx["sessions"]; codex["tools"] += cx["tools"]
    codex["tokens"].update(cx["tokens"]); codex["models"].update(cx["models"])

if not prompts:
    sys.exit(f"No Claude Code or Codex prompts from {YEAR} found. Is this the machine you code on?")
for d, model, i, o, cr, cw in usage.values():
    model_out[model] += o
    tok["input"] += i; tok["output"] += o; tok["cache_read"] += cr; tok["cache_write"] += cw
for model, o in codex["models"].items():
    model_out[model] += o
for k, v in codex["tokens"].items():
    tok[k] += v

days = sorted({date.fromisoformat(d) for d, n in day_events.items() if n and d.startswith(str(YEAR))} |
              {t.date() for t, *_ in prompts})
best = cur = 0; best_end = prev = None
for d in days:
    cur = cur + 1 if prev and (d - prev).days == 1 else 1
    if cur > best:
        best, best_end = cur, d
    prev = d

hours = Counter(t.hour for t, *_ in prompts)
projects = Counter(p for _, p, *_ in prompts if p)
prompt_days = Counter(t.date() for t, *_ in prompts)
slash = Counter(); words = Counter(); polite = 0
for _, _, text, _ in prompts:
    if text.startswith("/"):
        slash[text.split()[0]] += 1
        continue
    if re.search(r"\b(please|thanks|thank you|díky|děkuju|prosím|pls)\b", text, re.I):
        polite += 1
    if len(text) > 600 or re.search(r"[{};=<>]|=>|\bconst\b", text):
        continue
    for w in WORD_RE.findall(text.lower()):
        if w not in STOP and not w.startswith("http"):
            words[w] += 1
first = min(prompts)[0]
night = sum(n for h, n in hours.items() if h < 5 or h >= 22)

# ---- API list-price estimate (Claude only; Codex not priced)
# $/MTok: input, output, cache read, cache write at 1h TTL (2x input).
# Source: Claude API docs bundled with Claude Code 2.1.335 (model table cached 2026-11-03).
# Opus 4.5 and Sonnet 4.5 are not in that table: priced like their tier (assumption).
PRICE = {
    "claude-fable-5-2": (8, 40, .20), "claude-mythos-5-2": (8, 40, .20),
    "claude-fable-5-1": (10, 50, .25), "claude-mythos-5-1": (10, 50, .25),
    "claude-fable-5": (10, 50, 1.0), "claude-mythos-5": (10, 50, 1.0),
    "claude-opus-5-5": (4, 20, .20), "claude-opus-5": (5, 25, .5), "claude-opus-4-8": (5, 25, .5),
    "claude-opus-4-7": (5, 25, .5), "claude-opus-4-6": (5, 25, .5), "claude-opus-4-5": (5, 25, .5),
    "claude-sonnet-5-5": (2, 10, .10), "claude-sonnet-5": (2, 10, .2), "claude-sonnet-4-6": (3, 15, .3),
    "claude-sonnet-4-5": (3, 15, .3), "claude-haiku-5-5": (.1, .5, .01), "claude-haiku-4-5": (1, 5, .1),
}
WRITE_X = 0.866 * 2 + 0.134 * 1.25  # measured share of 1h vs 5m cache writes in a log sample


def price(model):
    m = re.sub(r"-\d{8}$", "", model)
    return PRICE.get(m)


def cost_of(model, i, o, cr, cw):
    p = price(model)
    if not p:
        return None
    return (i * p[0] + o * p[1] + cr * p[2] + cw * p[0] * WRITE_X) / 1e6


cost_parts = Counter(); cost_model = Counter(); unpriced = Counter()
day_cost = Counter(); day_out = Counter()
for d, model, i, o, cr, cw in usage.values():
    c = cost_of(model, i, o, cr, cw)
    if c is None:
        unpriced[model] += o
        continue
    p = price(model)
    cost_parts["input"] += i * p[0] / 1e6; cost_parts["output"] += o * p[1] / 1e6
    cost_parts["cache_read"] += cr * p[2] / 1e6; cost_parts["cache_write"] += cw * p[0] * WRITE_X / 1e6
    cost_model[model] += c; day_cost[d] += c; day_out[d] += o
# stats-cache period: model totals, spread over days by that day's message count (estimate)
cache_cost = 0.0; cache_out = 0
cache_days = Counter()
for R in raws:
    c = R.get("cache")
    if not c:
        continue
    for d, n in prompt_days.items():
        if str(d) <= c["end"]:
            cache_days[str(d)] += n
    for model, u in c["modelUsage"].items():
        cc = cost_of(model, u["inputTokens"], u["outputTokens"], u["cacheReadInputTokens"], u["cacheCreationInputTokens"])
        if cc is None:
            unpriced[model] += u["outputTokens"]
            continue
        p = price(model)
        cost_parts["input"] += u["inputTokens"] * p[0] / 1e6; cost_parts["output"] += u["outputTokens"] * p[1] / 1e6
        cost_parts["cache_read"] += u["cacheReadInputTokens"] * p[2] / 1e6
        cost_parts["cache_write"] += u["cacheCreationInputTokens"] * p[0] * WRITE_X / 1e6
        cost_model[model] += cc; cache_cost += cc; cache_out += u["outputTokens"]
tot_msgs = sum(cache_days.values()) or 1
for d, n in cache_days.items():
    day_cost[d] += cache_cost * n / tot_msgs
    day_out[d] += cache_out * n / tot_msgs
api_cost = sum(cost_parts.values())
# what cache reads would have cost at the full input price
cache_saved = 0.0
for d, model, i, o, cr, cw in usage.values():
    p = price(model)
    if p:
        cache_saved += cr * (p[0] - p[2]) / 1e6
for R in raws:
    if R.get("cache"):
        for model, u in R["cache"]["modelUsage"].items():
            p = price(model)
            if p:
                cache_saved += u["cacheReadInputTokens"] * (p[0] - p[2]) / 1e6

import math
per_active_day = api_cost / max(1, len(days))

# ---- calendar (prompts per day) and punch card (weekday x hour)
cal = {str(d): n for d, n in prompt_days.items()}
punch = [[0] * 24 for _ in range(7)]
for t, *_ in prompts:
    punch[t.weekday()][t.hour] += 1
odd_hours = sum(1 for t, *_ in prompts if 2 <= t.hour < 5)
months_series = []
for mth in sorted({d[:7] for d in list(cal) + list(day_cost)}):
    if not mth.startswith(str(YEAR)):
        continue
    months_series.append([mth, sum(v for d, v in cal.items() if d.startswith(mth)),
                          round(sum(v for d, v in day_out.items() if d.startswith(mth))),
                          round(sum(v for d, v in day_cost.items() if d.startswith(mth)), 2)])
exact_from = max((R["cache"]["end"] for R in raws if R.get("cache")), default="")
priciest = max(((d, v) for d, v in day_cost.items() if d > exact_from), key=lambda kv: kv[1], default=("", 0))

# ---- percentile vs the Viberank public leaderboard (viberank.app/blog/how-much-does-claude-code-cost,
# "Updated December 2026", read 2026-12-06): 1,369 devs, ccusage API-equivalent spend at list prices,
# each dev's highest-cost submission normalised to a 30-day month. median $1,612, p90 $10,561, p99 $49,012.
# A lognormal through the median and p90 also lands on p99 (~$49K), so one curve fits all three.
VR = {"n": 1369, "median": 1612, "p90": 10561, "p99": 49012, "as_of": "Dec 2026"}
VR["mu"] = math.log(VR["median"]); VR["sigma"] = (math.log(VR["p90"]) - VR["mu"]) / 1.2815516
# Like for like: your highest-spend 30-day window, exact per-day data only (after the stats cache ends).
d0 = date.fromisoformat(exact_from) + timedelta(days=1) if exact_from else date(YEAR, 1, 1)
d1 = max((date.fromisoformat(d) for d in day_cost), default=d0)
span = [str(d0 + timedelta(days=i)) for i in range((d1 - d0).days + 1)]
best30 = max(((span[i], sum(day_cost.get(d, 0) for d in span[i:i + 30])) for i in range(max(1, len(span) - 29))),
             key=lambda kv: kv[1])
top_share = 0.5 * math.erfc((math.log(best30[1]) - VR["mu"]) / VR["sigma"] / math.sqrt(2)) if best30[1] > 0 else 1.0

out = {
    "year": YEAR, "generated": datetime.now().isoformat(timespec="minutes"),
    "prompts": len(prompts), "slash_commands": sum(slash.values()), "top_slash": slash.most_common(8),
    "active_days": len(days), "first_prompt": first.isoformat(timespec="minutes"),
    "streak": {"days": best, "from": str(best_end - timedelta(days=best - 1)), "to": str(best_end)},
    "busiest_day": [str(d) for d in max(prompt_days.items(), key=lambda kv: kv[1])],
    "months": sorted(Counter(t.strftime("%Y-%m") for t, *_ in prompts).items()),
    "hours": [hours.get(h, 0) for h in range(24)],
    "weekdays": Counter(t.strftime("%A") for t, *_ in prompts).most_common(),
    "night_share": round(night / len(prompts), 3),
    "top_projects": projects.most_common(12), "project_count": sum(1 for v in projects.values() if v >= 10),
    "environments": env.most_common(), "machines": machines,
    "sessions_total_estimate": cache_sessions + sessions + codex["sessions"],
    "subagents_after_cache": subagents,
    "tokens": dict(tok), "tokens_total": sum(tok.values()),
    "models_by_output": [[m, o] for m, o in model_out.most_common() if o > 0],
    "tools_after_cache": tools.most_common(15),
    "tool_calls_total": cache_tool_calls + sum(tools.values()) + codex["tools"],
    "thinking_hours_after_cache": round(thinking_ms / 3.6e6, 1),
    "lines_added_after_cache": lines_added, "lines_removed_after_cache": lines_removed,
    "codex": {"sessions": codex["sessions"], "tokens": sum(codex["tokens"].values()),
              "prompts": sum(1 for *_, s in prompts if s == "Codex"), "tools": codex["tools"],
              "models": codex["models"].most_common(5)},
    "polite_prompts": polite, "top_words": words.most_common(40),
    "api_cost": round(api_cost, 2), "cost_parts": {k: round(v, 2) for k, v in cost_parts.items()},
    "cost_by_model": [[m, round(c, 2)] for m, c in cost_model.most_common()],
    "unpriced_output_tokens": dict(unpriced), "cache_saved": round(cache_saved, 2),
    "cost_per_active_day": round(per_active_day, 2), "top_share": top_share,
    "best30": [best30[0], round(best30[1], 2)], "viberank": VR,
    "priciest_day": [priciest[0], round(priciest[1], 2)],
    "calendar": cal, "punch": punch, "odd_hours_prompts": odd_hours,
    "months_series": months_series, "cache_end": max((R["cache"]["end"] for R in raws if R.get("cache")), default=None),
}
json.dump(out, open(OUT, "w"), indent=1, default=str)
print("ok", len(prompts), "prompts,", len(days), "days,", len(machines), "machines")
