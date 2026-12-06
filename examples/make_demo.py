#!/usr/bin/env python3
"""Make examples/demo-stats.json: a made-up year for the live demo. Every number and date is random.
Usage: python3 -I examples/make_demo.py && python3 -I build.py examples/demo-stats.json docs
"""
import json, math, os, random
from datetime import date, timedelta

rnd = random.Random(2026)
YEAR, TODAY = 2026, date(2026, 12, 6)
VR = {"n": 1369, "median": 1612, "p90": 10561, "p99": 49012, "as_of": "Dec 2026"}
VR["mu"] = math.log(VR["median"]); VR["sigma"] = (math.log(VR["p90"]) - VR["mu"]) / 1.2815516

# ---- days: a slow start, a busy spring, a quiet summer, a big autumn
season = {1: .35, 2: .6, 3: .8, 4: .85, 5: .7, 6: .5, 7: .45, 8: .55, 9: .8, 10: 1.0, 11: .95, 12: .8}
cal, day_cost = {}, {}
d = date(YEAR, 1, 9)
while d <= TODAY:
    p_active = season[d.month] * (.55 if d.weekday() >= 5 else .92)
    if rnd.random() < p_active:
        n = max(1, int(rnd.lognormvariate(math.log(28 * season[d.month] + 4), .55)))
        cal[str(d)] = n
        day_cost[str(d)] = round(n * rnd.uniform(5.5, 9.5), 2)
    d += timedelta(days=1)
days = sorted(date.fromisoformat(k) for k in cal)
prompts = sum(cal.values())

best = cur = 0; best_end = prev = None
for d in days:
    cur = cur + 1 if prev and (d - prev).days == 1 else 1
    if cur > best:
        best, best_end = cur, d
    prev = d

# ---- hours: peak late morning, a second wave after dinner
hw = [.2, .1, .05, .03, .02, .02, .05, .2, .6, 1, 1.25, 1.35, .8, .95, 1.1, 1.15, 1.05, .8, .55, .6, .75, .7, .55, .35]
hours = [0] * 24; punch = [[0] * 24 for _ in range(7)]
for k, n in cal.items():
    wd = date.fromisoformat(k).weekday()
    for h in rnd.choices(range(24), weights=hw, k=n):
        hours[h] += 1; punch[wd][h] += 1
names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
weekdays = sorted(((names[i], sum(punch[i])) for i in range(7)), key=lambda kv: -kv[1])

# ---- months, output tokens, cost
months, months_series = [], []
for m in range(1, 13):
    key = f"{YEAR}-{m:02d}"
    pr = sum(v for k, v in cal.items() if k.startswith(key))
    c = round(sum(v for k, v in day_cost.items() if k.startswith(key)), 2)
    if pr:
        months.append([key, pr])
        months_series.append([key, pr, int(c * rnd.uniform(2600, 3400)), c])
api_cost = round(sum(day_cost.values()), 2)
out_total = sum(m[2] for m in months_series)
span = [str(date(YEAR, 1, 1) + timedelta(days=i)) for i in range((TODAY - date(YEAR, 1, 1)).days + 1)]
best30 = max(((span[i], round(sum(day_cost.get(x, 0) for x in span[i:i + 30]), 2)) for i in range(len(span) - 29)),
             key=lambda kv: kv[1])
priciest = max(day_cost.items(), key=lambda kv: kv[1])
top_share = 0.5 * math.erfc((math.log(best30[1]) - VR["mu"]) / VR["sigma"] / math.sqrt(2))
first = days[0]


def split(total, weights):
    s = sum(weights)
    return [int(total * w / s) for w in weights]


models = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-opus-5", "claude-fable-5-2", "claude-haiku-5-5", "gpt-5.4"]
mo = split(out_total, [48, 21, 14, 9, 5, 3])
cost_parts = dict(zip(["cache_read", "cache_write", "output", "input"], split(api_cost * 100, [46, 37, 16, 1])))
cost_parts = {k: v / 100 for k, v in cost_parts.items()}
envs = [["laptop · Claude Code CLI", .52], ["laptop · T3 Code", .24], ["devbox · Claude Code CLI", .11],
        ["laptop · VS Code", .06], ["laptop · Codex", .04], ["devbox · Scripts (claude -p)", .03]]
codex_prompts = int(prompts * .04)
tok = {"input": int(out_total * .12), "output": out_total, "cache_read": int(out_total * 220), "cache_write": int(out_total * 7)}

stats = {
    "year": YEAR, "generated": f"{TODAY}T12:00", "prompts": prompts,
    "slash_commands": int(prompts * .07),
    "top_slash": [["/clear", int(prompts * .025)], ["/compact", int(prompts * .01)], ["/model", int(prompts * .006)]],
    "active_days": len(days), "first_prompt": f"{first}T09:{rnd.randint(10, 59)}",
    "streak": {"days": best, "from": str(best_end - timedelta(days=best - 1)), "to": str(best_end)},
    "busiest_day": list(map(str, max(cal.items(), key=lambda kv: kv[1]))),
    "months": months, "hours": hours, "weekdays": weekdays,
    "night_share": round(sum(hours[h] for h in range(24) if h < 5 or h >= 22) / prompts, 3),
    "top_projects": [[n, int(prompts * w)] for n, w in zip(
        ["api-server", "web-app", "mobile", "infra", "design-system", "docs", "cli-tool", "data-pipeline"],
        [.27, .22, .12, .09, .07, .05, .04, .03])],
    "project_count": 23,
    "environments": [[n, int(prompts * w)] for n, w in envs],
    "machines": [["laptop", int(prompts * .86)], ["devbox", int(prompts * .14)]],
    "sessions_total_estimate": int(prompts * .3), "subagents_after_cache": int(prompts * .4),
    "tokens": tok, "tokens_total": sum(tok.values()),
    "models_by_output": [[m, o] for m, o in zip(models, mo)],
    "tools_after_cache": [[t, int(prompts * w)] for t, w in zip(
        ["Bash", "Read", "Edit", "Write", "Grep", "WebFetch", "Agent", "Glob"], [9, 3.1, 1.9, .8, .6, .4, .2, .15])],
    "tool_calls_total": int(prompts * 17), "thinking_hours_after_cache": round(prompts * .006, 1),
    "lines_added_after_cache": prompts * 31, "lines_removed_after_cache": prompts * 12,
    "codex": {"sessions": int(codex_prompts / 4), "tokens": int(out_total * .9), "prompts": codex_prompts,
              "tools": codex_prompts * 9, "models": [["gpt-5.4", mo[-1]]]},
    "polite_prompts": int(prompts * .07),
    "top_words": [[w, int(prompts * (.05 - i * .002))] for i, w in enumerate(
        "tests think component nice create refactor plan right everything work maybe page deploy schema "
        "error build".split())],
    "api_cost": api_cost, "cost_parts": cost_parts,
    "cost_by_model": [[m, round(api_cost * w, 2)] for m, w in zip(models[:5], [.55, .18, .14, .1, .03])],
    "unpriced_output_tokens": {"gpt-5.4": mo[-1]}, "cache_saved": round(api_cost * 5.8, 2),
    "cost_per_active_day": round(api_cost / len(days), 2), "top_share": top_share,
    "best30": list(best30), "viberank": VR, "priciest_day": [priciest[0], priciest[1]],
    "calendar": cal, "punch": punch, "odd_hours_prompts": sum(hours[2:5]),
    "months_series": months_series, "cache_end": None,
}
here = os.path.dirname(os.path.abspath(__file__))
json.dump(stats, open(os.path.join(here, "demo-stats.json"), "w"), indent=1)
print("demo:", prompts, "prompts,", len(days), "days, $%.0f," % api_cost, "top %.1f%%" % (top_share * 100))
