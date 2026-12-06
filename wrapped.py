#!/usr/bin/env python3
"""Claude Wrapped: one command for all your machines.

    python3 wrapped.py --hosts                       list the SSH hosts you could add
    python3 wrapped.py --remote devbox,laptop2 --open

1. collect.py reads the Claude Code and Codex logs on this machine into raw/<machine>.json,
   and on each --remote host over SSH (nothing is installed there)
2. aggregate.py merges every file in raw/ into stats.json
3. build.py writes out/wrapped.html (for you) and out/wrapped-share.html (safe to share)
--open shows out/wrapped.html in your default browser.
Nothing is sent anywhere except the collector script to your own SSH hosts. Stdlib only.
"""
import glob, json, os, socket, subprocess, sys, webbrowser
from pathlib import Path

here = Path(__file__).resolve().parent
argv = sys.argv[1:]
if "--remote" in argv and argv.index("--remote") + 1 < len(argv):  # also accept "--remote a,b"
    i = argv.index("--remote"); argv[i:i + 2] = ["--remote=" + argv[i + 1]]
flags = {a.split("=")[0]: (a.split("=", 1)[1] if "=" in a else True) for a in argv if a.startswith("--")}
args = [a for a in argv if not a.startswith("--")]
py = [sys.executable, "-I"]


def ssh_hosts():
    """Host aliases from ~/.ssh/config (and its Includes), one entry per real machine."""
    files, names, seen = [Path.home() / ".ssh" / "config"], [], set()
    while files:
        f = files.pop(0)
        if f in seen or not f.is_file():
            continue
        seen.add(f)
        for line in f.read_text(errors="replace").splitlines():
            parts = line.split("#")[0].split()
            if len(parts) < 2:
                continue
            key = parts[0].lower()
            if key == "include":
                for pat in parts[1:]:
                    pat = os.path.expanduser(pat)
                    files += [Path(p) for p in sorted(glob.glob(pat if os.path.isabs(pat) else str(Path.home() / ".ssh" / pat)))]
            elif key == "host":
                names += [n for n in parts[1:] if not any(c in n for c in "*?!")]
    machines = {}
    for n in dict.fromkeys(names):
        try:
            out = subprocess.run(["ssh", "-G", n], capture_output=True, text=True, timeout=5).stdout
        except Exception:
            continue
        conf = dict(l.split(" ", 1) for l in out.splitlines() if " " in l)
        target = (conf.get("user", ""), conf.get("hostname", n), conf.get("port", "22"))
        if target[1] in ("localhost", "127.0.0.1", "::1"):
            continue
        machines.setdefault(target, []).append(n)
    return list(machines.values())


if "--hosts" in flags:
    hosts = ssh_hosts()
    if not hosts:
        print("No SSH hosts in ~/.ssh/config.")
    for aliases in hosts:
        print(aliases[0] + (f"   (same machine: {', '.join(aliases[1:])})" if aliases[1:] else ""))
    sys.exit(0)

raw = here / "raw"
raw.mkdir(exist_ok=True)
machine = args[0] if args else socket.gethostname().split(".")[0]
run = lambda *a: subprocess.run(py + [str(here / a[0]), *a[1:]], check=True)
print("collecting", machine, "(this machine)")
run("collect.py", machine, str(raw / f"{machine}.json"))

failed = []
remote = flags.get("--remote")
for host in [h.strip() for h in (remote.split(",") if isinstance(remote, str) else []) if h.strip()]:
    print("collecting", host, "over SSH")
    p = None
    name = "".join(c if c.isalnum() or c in "-_." else "_" for c in host)
    try:
        p = subprocess.run(["ssh", "-o", "ConnectTimeout=10", "-o", "BatchMode=yes", host, "python3", "-I", "-", name, "-"],
                           input=(here / "collect.py").read_bytes(), capture_output=True, timeout=900)
        if p.returncode:
            raise RuntimeError(f"ssh exited with code {p.returncode}")
        json.loads(p.stdout)["machine"]
        (raw / f"{name}.json").write_bytes(p.stdout)
        print(" ", p.stderr.decode(errors="replace").strip().splitlines()[-1])
    except Exception as e:
        err = ((p and p.stderr.decode(errors="replace").strip().splitlines()) or [str(e) or "no data came back"])[-1]
        failed.append((host, err))
        print("  failed:", err)

run("aggregate.py", str(here / "stats.json"), *sorted(glob.glob(str(raw / "*.json"))))
run("build.py", str(here / "stats.json"), str(here / "out"))
page = here / "out" / "wrapped.html"
print("\nYour Wrapped:", page)
print("To share:    ", page.with_name("wrapped-share.html"))
print("Machines:    ", ", ".join(Path(f).stem for f in sorted(glob.glob(str(raw / "*.json")))))
for host, err in failed:
    print("Not collected:", host, "-", err)
if "--open" in flags:
    webbrowser.open(page.as_uri())
