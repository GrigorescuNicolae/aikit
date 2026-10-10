# media

Media skills for Claude Code. Gives Claude the ability to work with audio/video that it otherwise can't perceive.

## Skills

| Skill | What it does |
|-------|--------------|
| `/watch` | Watch a video (URL or local path). Downloads with yt-dlp, extracts frames with ffmpeg, transcribes via native captions or Whisper, then answers questions about it. |

> `/watch` is user-invocable only (`disable-model-invocation: true`) — a scan can cost ~50-80k image tokens, so Claude won't trigger it automatically. Type `/watch` to run it.

## Requirements

`/watch` shells out to Python and a few binaries. On first run its preflight checks for them and, if missing, prints exact install commands.

- **Python 3** on PATH (use `python`, not the `python3` Store stub on Windows)
- **ffmpeg / ffprobe** — `winget install Gyan.FFmpeg` (Windows) · `brew install ffmpeg` (macOS)
- **yt-dlp** — `pip install yt-dlp`
- **A Whisper API key** (optional, for videos without native captions) — [Groq](https://console.groq.com/keys) (preferred) or [OpenAI](https://platform.openai.com/api-keys). Stored in `~/.config/watch/.env`.

Without a Whisper key, `/watch` still works — videos with no native captions just come back frames-only.

## Install

```
/plugin marketplace add GrigorescuNicolae/aikit
/plugin install media@aikit
```

## Layout

```
media/
├─ .claude-plugin/plugin.json
├─ scripts/           # shared across all media skills
│  └─ watch.py + download/frames/transcribe/whisper/setup
└─ skills/
   └─ watch/SKILL.md  # references ${CLAUDE_PLUGIN_ROOT}/scripts
```

Scripts live at the plugin level so future media skills (e.g. a transcribe skill) can reuse the download/whisper/setup helpers instead of duplicating them.
