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
   git clone https://github.com/1fc0nfig/claude-wrapped ~/claude-wrapped
   cd ~/claude-wrapped
   ```

2. **Find the user's other machines.** Run:

   ```sh
   python3 wrapped.py --hosts
   ```

   It prints one line per machine from `~/.ssh/config`. Ask the user one question, with that list: "Which of these do you also use Claude Code or Codex on?" If the list is empty, ask for SSH hosts instead. "None" is a fine answer. Two names for one machine (for example `box` and `box-lan`) need only one of them.

3. **Build and open.** Pass the hosts the user picked, separated by commas, or leave out `--remote`:

   ```sh
   python3 wrapped.py --remote=HOST1,HOST2 --open
   ```

   This collects this machine, then each host over SSH. The collector runs from stdin, so nothing is installed on the hosts. A host that fails is skipped and listed at the end. Then it merges everything and opens `out/wrapped.html` in the browser. If no browser can open (for example on a remote shell), give the user the path.

   It takes one to three minutes, plus up to a minute per host. Give the command a timeout of at least 10 minutes.

4. **Report in three lines,** from what the script prints:
   - the path of `out/wrapped.html` (the full story, for the user only)
   - the path of `out/wrapped-share.html` (no project names, safe to share)
   - each machine that was collected, and each that failed, with the reason

## Options

- `WRAPPED_EXCLUDE=~/private:~/clients` drops prompts from those folders. Use it if the user names private folders.
- `WRAPPED_YEAR=2025` builds an earlier year. The default is the current year.
