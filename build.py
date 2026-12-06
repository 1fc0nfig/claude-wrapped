#!/usr/bin/env python3
"""Inject stats.json into template.html.
Usage: python3 -I build.py [stats.json] [OUT_DIR]
wrapped.html        full story, for you
wrapped-share.html  for sharing: no project names, no model list, no tool or word lists beyond what the slides show
"""
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "stats.json")))
out_dir = sys.argv[2] if len(sys.argv) > 2 else here
os.makedirs(out_dir, exist_ok=True)
tpl = open(os.path.join(here, "template.html")).read()


def write(name, d, share):
    blob = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    html = tpl.replace("/*DATA*/null", blob).replace("/*SHARE*/false", "true" if share else "false")
    path = os.path.join(out_dir, name)
    open(path, "w").write(html)
    print("wrote", path)


write("wrapped.html", data, False)
share = dict(data)
share["top_projects"] = []
share["models_used"] = len(data["models_by_output"])
share["out_total"] = sum(o for _, o in data["models_by_output"])
share["models_by_output"] = data["models_by_output"][:1]
share["cost_by_model"] = []
share["tools_after_cache"] = data["tools_after_cache"][:5]
share["top_words"] = data["top_words"][:14]
share["top_slash"] = data["top_slash"][:1]
share["unpriced_output_tokens"] = {}
share["codex"] = dict(data["codex"], models=[])
write("wrapped-share.html", share, True)
