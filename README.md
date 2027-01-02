# claude-session-console

Self-hosted web console for the **Claude Code** sessions on your machine. One stdlib Python file plus one HTML file, no dependencies.

- View and chat with every session (running or finished) from a browser, your phone, or another machine over Tailscale/LAN.
- Sessions run inside **tmux**, so they are real sessions: permission prompts, AskUserQuestion, `/commands`, artifacts and images all show up in the web UI.
- **Full-text search** across every transcript (sqlite FTS5) and **Atlas**: a Claude session that answers "which session has the work on X" with links that jump straight to the right message.

## Install

Requires Linux or macOS, Python ≥ 3.10, `tmux`, and Claude Code already logged in (`claude login`) on the machine running the server.

```bash
pipx install git+https://github.com/ngotruongminhdat/claude-session-console   # or: pip install --user .
session-console                                  # http://127.0.0.1:8765/?token=…
session-console run --host 0.0.0.0               # reach it from other devices (Tailscale / LAN)
session-console install-service --host 0.0.0.0   # run in the background, start on boot (systemd user / launchd)
```

On first run the server generates a token and prints the URL with it. `session-console token` prints it again. The token lives in `~/.config/session_console/token`; the browser remembers it in localStorage. `--no-token` is only accepted when binding to loopback.

`session-console where` prints every path it uses and checks that `claude` and `tmux` are on PATH.

## Usage

| Task | Where |
|---|---|
| Chat with a session | pick it in the sidebar, type as in the terminal: Enter sends, `/` commands, `@` files, Tab accepts the ghost suggestion |
| Finished session | send a message and the console reopens it with `claude --resume` inside tmux |
| New session | *+ New* button: name, directory (type to search repos), model, permission mode |
| Permission prompts, menus, plans | cards appear inline in the chat, click to answer; or the *terminal* button shows the real tmux screen |
| Full-text search | type in the filter box and press **Enter**; diacritics optional, `"phrase"` matches whole; click a snippet to jump to that message |
| Atlas | top block of the sidebar; ask in plain words, it runs `session-console wiki` and replies with `session://…` links |
| Desktop pets (Linux) | `session-console pets` shows each working or waiting session as a small robot in a corner of the desktop, no browser needed; click a robot to open its session. `--install` starts them at login, `--corner` picks the corner. Closed them? The *Orbs* chip in the sidebar brings them back. Needs the system packages `python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1` |
| Composer extras | quick-prompt chips above the box (shared across devices, `+` saves the current text, `✎` removes), an effort picker that sends `/effort`, a context meter, and a *queued* mark on messages sent while the session is busy |
| Theme | moon button in the top bar; *Nexus* (an isometric circuit plane with a hologram robot) is the default; *Zodiac*, *Strata*, *Lac*, *Tet*, *Loom* (a constellation wheel that highlights the current sign), *Horizon*, *Aurora* and *Flux* share the same HUD look, seven others are included |
| View files / images / PDFs | click a file link in the chat, or the *files* button opens the repo tree |

Atlas reads per-session summary cards written by `claude -p --model haiku`; the server generates them in the background (a few seconds each, once per session, then cached). Set `SESSION_CONSOLE_CARDS=0` to disable.

`session-console wiki search|list|card|show|now` works from the terminal too and only reads the index.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `SESSION_CONSOLE_HOST` / `PORT` | `127.0.0.1` / `8765` | defaults for `run` |
| `SESSION_CONSOLE_TOKEN` | token file | access token |
| `SESSION_CONSOLE_REPOS` | `~/Desktop/repos:~/repos:~/code:…` (whichever exist) | where to scan repos for the New picker and scratchpad labels |
| `SESSION_CONSOLE_ROOTS` | `~:/data:/tmp` | directories the files panel may browse |
| `SESSION_CONSOLE_CONFIG` | `~/.config/session_console` | prefs, token, assistant directory |
| `SESSION_CONSOLE_ASSISTANT_DIR` | `<config>/assistant` | cwd of Atlas (CLAUDE.md + settings are created on first run and never overwritten once you edit them) |
| `SESSION_CONSOLE_USAGE_CACHE` | `$TMPDIR/ck-usage-limits-cache.json` | usage-limits cache file read for the sidebar Claude meter (hidden when missing or stale) |
| `SESSION_CONSOLE_CONTEXT_WINDOW` | 1M for Claude 5 models, else 200k | context window in tokens used by the context meter (the transcript does not record it) |
| `SESSION_CONSOLE_CARDS` | `1` | `0` disables automatic wiki cards |
| `SESSION_CONSOLE_CARD_MODEL` | `haiku` | model that writes the cards |
| `SESSION_CONSOLE_RESUME` | `tmux` | `headless` uses `claude -p` instead of tmux |
| `CLAUDE_BIN` | `claude` | Claude Code binary |
| `SESSION_CONSOLE_DEBUG` | | print HTTP logs |

## How it works

| What | How |
|---|---|
| Running sessions | `claude agents --json --all` + `~/.claude/sessions/<pid>.json` |
| Past sessions | `~/.claude/projects/*/<sid>.jsonl`, newest 100 files plus pinned sessions |
| Live conversation | tails the transcript and pushes it over SSE every second; last 3MB by default, *load all* reads everything |
| Sending a message | `tmux send-keys` into the pane of the claude process (found through the ppid chain) |
| Prompts / menus | `tmux capture-pane` then parse: permission box, AskUserQuestion (tabs, descriptions, Submit), plan approval, ghost suggestion |
| Model picker | read from the installed `claude` binary: newest id per family as the alias, the previous one as pinned; re-read when the CLI auto-updates |
| Index | `~/.cache/session_console/index.db`, FTS5 `unicode61 remove_diacritics 2`, updated by byte offset every 30 seconds |

## Security

Anyone with the token can **type into every one of your Claude sessions** and read files under `SESSION_CONSOLE_ROOTS`. Expose it only over Tailscale, a VPN, or a trusted LAN; never on the public Internet. The server refuses to bind outside loopback without a token.

The console reads Claude Code's tmux screen with regexes, so a CLI UI change (for example 2.1.326 changed the empty input line to `❯ Try "…"`) may need an update. Tested with Claude Code 2.1.318 → 2.1.326.

## Limits (by design)

- No user accounts; one token per machine.
- Does not run in Docker: it must see the host's `tmux`, `claude` and `~/.claude`.

MIT.
