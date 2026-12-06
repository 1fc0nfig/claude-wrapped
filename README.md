# Claude Wrapped

Your year with Claude Code and Codex as a story of animated slides, built from the logs already on your machine.

![Six slides from the demo](docs/preview.png)

**[Open the live demo](https://1fc0nfig.github.io/claude-wrapped/)** (sample data)

## Paste this to your agent

Give this to Claude Code, Codex or any coding agent:

```text
Clone https://github.com/1fc0nfig/claude-wrapped and follow its AGENTS.md: collect my Claude Code and Codex logs from this machine and every other machine I code on, build my Claude Wrapped and open it in my browser.
```

The agent asks you one question: which other machines you use. Then it collects them over SSH and opens your Wrapped.

## Run it yourself

```sh
git clone https://github.com/1fc0nfig/claude-wrapped
cd claude-wrapped
python3 wrapped.py --open
```

`--open` shows your Wrapped in the browser. You need Python 3.9 or later. There is nothing to install.

You get two pages:

| File | For | Contains |
|---|---|---|
| `out/wrapped.html` | you | every slide, including your top projects and all models |
| `out/wrapped-share.html` | others | no project names, only your top model, short tool and word lists |

## What it shows

- Prompts, active days, your longest streak and a calendar of the year
- Month by month: your prompts against the tokens Claude wrote
- Your peak hour, a weekday by hour punch card and your 3 AM prompts
- Where you worked: each machine and each tool (CLI, T3 Code, VS Code, Agent SDK, `claude -p`, Codex)
- Top projects, tokens, model of the year, top tools and your word of the year
- **If you paid per token:** what your usage costs at API list prices, split by input, output and cache
- **Your rank:** your busiest 30 days against the [Viberank](https://www.viberank.app/) public leaderboard

## Privacy

- The scripts only read files. They use the Python standard library and make no network calls.
- The page has a Content Security Policy of `default-src 'none'`, so it cannot load or send anything.
- Your prompts stay in `raw/`, which git ignores. The pages hold only counts, plus the top words and project names.
- To skip prompts from folders you keep private, set `WRAPPED_EXCLUDE`:

  ```sh
  WRAPPED_EXCLUDE=~/private:~/clients python3 wrapped.py
  ```

## More than one machine

Run the collector on each machine and put its file in `raw/`. Over SSH:

```sh
ssh devbox python3 -I - devbox - < collect.py > raw/devbox.json
python3 wrapped.py --open
```

`wrapped.py` collects this machine again and merges every file in `raw/`. Prompts that appear on two machines count once.

## What it reads

| Source | Path |
|---|---|
| Claude Code sessions, every config dir | `~/.claude*/projects/**/*.jsonl` |
| Claude Code typed prompts | `~/.claude/history.jsonl` |
| Claude Code daily totals | `~/.claude/stats-cache.json` |
| Codex sessions and prompts | `~/.codex/sessions/**/*.jsonl`, `~/.codex/history.jsonl` |

Claude Code deletes session logs after 30 days by default (`cleanupPeriodDays`). For older months, the scripts use the daily totals in `stats-cache.json`. Those totals have no per-day cost, so the cost of that period is spread over its days by your prompt count. The slides say so.

Cloud sessions from claude.ai/code are not on your machine, so they are not counted.

## How the numbers work

- **API cost:** tokens times the list price per model, in `PRICE` in `aggregate.py`. Cache writes are priced as 87% 1-hour and 13% 5-minute writes. Codex is not priced.
- **Rank:** Viberank publishes the spread of 1,369 developers' busiest month at API list prices (median $1,612, top 10% above $10,561, top 1% above $49,012). A log-normal curve fits all three numbers. Your busiest 30 days go on that curve. This is an estimate, not your place on their list.
- The prices and the Viberank numbers are constants in `aggregate.py`. Update them there when they change.

## Files

| File | Does |
|---|---|
| `wrapped.py` | runs the three steps below |
| `collect.py` | reads one machine's logs into one JSON file |
| `aggregate.py` | merges the raw files into `stats.json` |
| `build.py` | puts `stats.json` into `template.html` and writes the two pages |
| `template.html` | the slides: one HTML file with a WebGL shader and no dependencies |
| `examples/make_demo.py` | makes the random year behind the live demo |

Some stat ideas come from [aam9063/claude-wrapped](https://github.com/aam9063/claude-wrapped).

Not affiliated with Anthropic or OpenAI.

## License

MIT
