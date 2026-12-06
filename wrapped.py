#!/usr/bin/env python3
"""Claude Wrapped: one command, this machine.

    python3 wrapped.py [MACHINE_NAME] [--open]

1. collect.py reads your local Claude Code and Codex logs into raw/<machine>.json
2. aggregate.py merges every file in raw/ into stats.json
3. build.py writes out/wrapped.html (for you) and out/wrapped-share.html (safe to share)
--open shows out/wrapped.html in your default browser.

To add another machine, run the collector there over SSH and put its file in raw/:
    ssh devbox python3 -I - devbox - < collect.py > raw/devbox.json
Nothing is sent anywhere. Stdlib only.
"""
import glob, os, socket, subprocess, sys, webbrowser
from pathlib import Path

here = os.path.dirname(os.path.abspath(__file__))
args = [a for a in sys.argv[1:] if not a.startswith("--")]
py = [sys.executable, "-I"]
machine = args[0] if args else socket.gethostname().split(".")[0]
os.makedirs(os.path.join(here, "raw"), exist_ok=True)
run = lambda *a: subprocess.run(py + [os.path.join(here, a[0]), *a[1:]], check=True)
run("collect.py", machine, os.path.join(here, "raw", machine + ".json"))
run("aggregate.py", os.path.join(here, "stats.json"), *sorted(glob.glob(os.path.join(here, "raw", "*.json"))))
run("build.py", os.path.join(here, "stats.json"), os.path.join(here, "out"))
page = Path(here, "out", "wrapped.html")
print("\nYour Wrapped:", page, "\nTo share:    ", page.with_name("wrapped-share.html"))
if "--open" in sys.argv:
    webbrowser.open(page.as_uri())
