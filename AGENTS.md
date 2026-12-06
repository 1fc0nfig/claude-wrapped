# Build the user's Claude Wrapped

You are a coding agent. The user wants their Claude Wrapped, built from all their machines, and shown in their browser. Follow these steps. Ask the user at most one question (step 2).

## Rules

- Only read logs. Do not change or delete anything in `~/.claude*` or `~/.codex`.
- Do not show or quote the contents of `raw/`. Those files hold the user's prompts.
- Do not upload, commit or send `raw/`, `stats.json` or `out/` anywhere.
- Do not install anything. The scripts use only the Python standard library (3.9 or later).

## Steps

1. **Get the code.** If you are not already in this repo, clone it and go into it:

   ```sh
   git clone https://github.com/1fc0nfig/claude-wrapped ~/claude-wrapped && cd ~/claude-wrapped
   ```

2. **Find the user's other machines.** List the `Host` names in `~/.ssh/config`, without wildcards. Then ask the user one question: "Which of these do you also code on with Claude Code or Codex?", and show the list. If the list is empty, ask for SSH hosts. If the user says none, skip step 3.

3. **Collect each other machine.** For each host the user picked, run:

   ```sh
   ssh -o ConnectTimeout=10 HOST python3 -I - HOST - < collect.py > raw/HOST.json
   ```

   The collector runs from stdin, so nothing is installed on the host. If a host fails (no SSH, no python3), delete its empty `raw/HOST.json`, note the host and continue.

4. **Build and open.** Run:

   ```sh
   python3 wrapped.py --open
   ```

   This collects this machine, merges every file in `raw/` and opens `out/wrapped.html` in the browser. If the browser does not open (for example on a remote shell), give the user the full path.

5. **Report in three lines:**
   - the path of `out/wrapped.html` (the full story, for the user only)
   - the path of `out/wrapped-share.html` (no project names, safe to share)
   - each machine that was collected, and each that failed, with the reason

## Options

- `WRAPPED_EXCLUDE=~/private:~/clients` drops prompts from those folders. Use it if the user names private folders.
- `WRAPPED_YEAR=2025` builds an earlier year. The default is the current year.
