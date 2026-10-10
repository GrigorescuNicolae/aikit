# media

Media skills for Claude Code. Gives Claude the ability to work with audio/video that it otherwise can't perceive.

## Skills

| Skill | What it does |
|-------|--------------|
| `/watch` | Watch a video (URL or local path). With a Gemini key, Google's video model watches the whole clip; otherwise yt-dlp + ffmpeg frames and a transcript (native captions, local WhisperX, or Groq/OpenAI Whisper), then answers questions about it. |

> `/watch` is user-invocable only (`disable-model-invocation: true`) — a scan can cost ~50-80k image tokens, so Claude won't trigger it automatically. Type `/watch` to run it.

## Requirements

`/watch` shells out to Python 3.10+ and a few binaries. Its first run walks through setup (`setup.py --json` reports what is missing) and keeps settings and keys in `~/.config/watch/.env`.

- **ffmpeg / ffprobe**: `pacman -S ffmpeg` · `apt install ffmpeg` · `winget install Gyan.FFmpeg` · `brew install ffmpeg`
- **yt-dlp**: latest release (`pipx install yt-dlp`); updated automatically on HTTP 403
- **One engine for videos without captions** (all optional):
  - `GEMINI_API_KEY`: Gemini watches the full video
  - local **WhisperX**: no key, audio stays on the machine (~1.5 GB one-time download)
  - `GROQ_API_KEY` (preferred) or `OPENAI_API_KEY`: cloud Whisper

Without any of them, videos with native captions still work; the rest come back frames-only.

## Install

```
/plugin marketplace add GrigorescuNicolae/aikit
/plugin install media@aikit
```

## Layout

```
media/
├─ .claude-plugin/plugin.json
└─ skills/
   └─ watch/
      ├─ SKILL.md
      └─ scripts/     # watch.py + download/frames/transcribe/whisper/gemini/setup
```

`skills/watch/` is a verbatim copy of [bradautomates/claude-video](https://github.com/bradautomates/claude-video) (MIT), tracked in `vendor.json`; only `disable-model-invocation` and `argument-hint` are added. Pull upstream changes with `python3 scripts/vendor-sync.py merge watch`.
