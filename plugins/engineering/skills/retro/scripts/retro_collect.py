#!/usr/bin/env python3
"""Collect deterministic evidence for the retro skill.

This script only gathers and normalises evidence. It does not classify findings,
decide enforcement, or edit files; those remain the skill's judgment.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

MAX_TEXT = 500
MAX_EVENTS = 40


def fail(message: str) -> int:
    print(f"retro_collect: {message}", file=sys.stderr)
    return 2


def run_command(command: list[str], cwd: str | None = None) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            command,
            cwd=cwd,
            text=True,
            capture_output=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"retro_collect: could not run {command!r}: {exc}", file=sys.stderr)
        return None


def truncate(text: str, limit: int = MAX_TEXT) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "… [truncated]"


def project_dir(cwd: str) -> Path:
    resolved = str(Path(cwd).expanduser().resolve())
    return Path.home() / ".claude" / "projects" / resolved.replace("/", "-")


def list_sessions(cwd: str, limit: int) -> int:
    directory = project_dir(cwd)
    print(f"# Candidate sessions for `{cwd}`")
    print(f"directory: `{directory}`")
    if not directory.exists():
        print("No session directory found.")
        return 0

    files = sorted(directory.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        print("No `.jsonl` session logs found.")
        return 0

    print(f"\n## Sessions (newest first, limit {limit})")
    for path in files[:limit]:
        stamp = datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")
        size = path.stat().st_size
        print(f"- `{path.stem}`  ({size} bytes, modified {stamp})")

    subagent_dirs = sorted(p for p in directory.iterdir() if p.is_dir())
    if subagent_dirs:
        print("\n## Subagent log directories")
        for path in subagent_dirs[:limit]:
            count = len(list(path.glob("subagents/*.jsonl"))) if (path / "subagents").exists() else 0
            print(f"- `{path.name}` ({count} subagent log(s))")
    return 0


def content_text(content) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict):
                if block.get("type") == "text" and isinstance(block.get("text"), str):
                    parts.append(block["text"])
                elif isinstance(block.get("text"), str):
                    parts.append(block["text"])
                elif isinstance(block.get("content"), str):
                    parts.append(block["content"])
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts)
    return str(content)


def user_text_blocks(content) -> str:
    """Return only human-authored text, excluding tool_result payloads."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(content_text(block.get("text", "")))
        return "\n".join(parts)
    return ""


def message_role(event: dict) -> str | None:
    message = event.get("message")
    if isinstance(message, dict):
        role = message.get("role")
        if isinstance(role, str):
            return role
    for key in ("role", "type"):
        value = event.get(key)
        if value in ("user", "assistant"):
            return value
    return None


def tool_uses(event: dict):
    message = event.get("message", event)
    content = message.get("content") if isinstance(message, dict) else event.get("content")
    if not isinstance(content, list):
        return
    for block in content:
        if isinstance(block, dict) and block.get("type") == "tool_use":
            yield block.get("name"), block.get("id"), block.get("input", {})


def tool_results(event: dict):
    message = event.get("message", event)
    content = message.get("content") if isinstance(message, dict) else event.get("content")
    if not isinstance(content, list):
        return
    for block in content:
        if isinstance(block, dict) and block.get("type") == "tool_result":
            yield block.get("tool_use_id"), bool(block.get("is_error")), content_text(block.get("content"))


def parse_jsonl(path: Path) -> list[dict]:
    events = []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return [{"_parse_error": str(exc), "_path": str(path)}]
    for line_number, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            events.append({"_parse_error": line, "_line": line_number})
    return events


def collect_session(path: Path, max_events: int, max_text: int) -> dict:
    events = parse_jsonl(path)
    tool_name_by_id: dict[str, str] = {}
    for event in events:
        for name, tool_id, _ in tool_uses(event):
            if isinstance(tool_id, str):
                tool_name_by_id[tool_id] = str(name or "?")

    errors = []
    for event in events:
        for tool_id, is_error, text in tool_results(event):
            if is_error:
                errors.append((tool_name_by_id.get(str(tool_id), "?"), str(tool_id), text))

    commands: Counter[str] = Counter()
    searches: list[tuple[str, str]] = []
    for event in events:
        for name, _, input_data in tool_uses(event):
            if not isinstance(input_data, dict):
                continue
            if name == "Bash" and isinstance(input_data.get("command"), str):
                commands[input_data["command"]] += 1
            if name in ("Grep", "Glob"):
                pattern = input_data.get("pattern") or input_data.get("query") or input_data.get("glob")
                searches.append((str(name), str(pattern or json.dumps(input_data, sort_keys=True)[:120])))

    user_messages = []
    for event in events:
        if message_role(event) != "user":
            continue
        message = event.get("message", event)
        content = message.get("content") if isinstance(message, dict) else event.get("content")
        text = user_text_blocks(content).strip()
        if text:
            user_messages.append(text)

    parse_errors = [e for e in events if "_parse_error" in e]
    repeated_commands = {command: count for command, count in commands.items() if count > 1}
    repeated_searches_counter = Counter(pattern for _, pattern in searches)
    repeated_searches = {pattern: count for pattern, count in repeated_searches_counter.items() if count > 1}

    return {
        "path": path,
        "events": len(events),
        "parse_errors": parse_errors,
        "errors": errors,
        "commands": commands,
        "repeated_commands": repeated_commands,
        "searches": searches,
        "repeated_searches": repeated_searches,
        "user_messages": user_messages,
    }


def render_session(result: dict, max_events: int, max_text: int, heading: str) -> list[str]:
    lines = [f"## {heading}", ""]
    lines.append(f"- log: `{result['path']}`")
    lines.append(f"- events: {result['events']}")
    lines.append(f"- user messages: {len(result['user_messages'])}")
    lines.append(f"- tool errors: {len(result['errors'])}")
    lines.append(f"- bash commands: {sum(result['commands'].values())} ({len(result['commands'])} unique)")
    lines.append(f"- searches: {len(result['searches'])}")
    lines.append("")

    if result["parse_errors"]:
        lines.append(f"### Parse errors ({len(result['parse_errors'])})")
        for error in result["parse_errors"][:max_events]:
            lines.append(f"- line {error.get('_line', '?')}: {truncate(str(error.get('_parse_error', error)), max_text)}")
        lines.append("")

    if result["errors"]:
        lines.append(f"### Tool errors ({len(result['errors'])})")
        for tool_name, tool_id, text in result["errors"][:max_events]:
            lines.append(f"- `{tool_name}` (`{tool_id}`)")
            for text_line in truncate(text, max_text).splitlines():
                lines.append(f"  > {text_line}")
        if len(result["errors"]) > max_events:
            lines.append(f"- … {len(result['errors']) - max_events} more")
        lines.append("")

    if result["repeated_commands"]:
        lines.append(f"### Repeated bash commands ({len(result['repeated_commands'])})")
        for command, count in sorted(result["repeated_commands"].items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"- {count}x `{truncate(command, 160)}`")
        lines.append("")

    if result["repeated_searches"]:
        lines.append(f"### Repeated searches ({len(result['repeated_searches'])})")
        for pattern, count in sorted(result["repeated_searches"].items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"- {count}x `{truncate(pattern, 160)}`")
        lines.append("")

    if result["user_messages"]:
        lines.append(f"### User messages ({len(result['user_messages'])})")
        for index, message in enumerate(result["user_messages"][:max_events], 1):
            lines.append(f"{index}. {truncate(message, max_text)}")
        if len(result["user_messages"]) > max_events:
            lines.append(f"- … {len(result['user_messages']) - max_events} more")
        lines.append("")

    return lines


def collect_session_tree(session_id: str, cwd: str, include_subagents: bool, max_events: int, max_text: int) -> tuple[dict, list[dict]]:
    base = project_dir(cwd) / f"{session_id}.jsonl"
    if not base.exists():
        raise FileNotFoundError(f"session log not found: {base}")
    main = collect_session(base, max_events, max_text)
    main["id"] = session_id

    sub_results = []
    if include_subagents:
        subagent_dir = project_dir(cwd) / session_id / "subagents"
        if subagent_dir.exists():
            for path in sorted(subagent_dir.glob("*.jsonl")):
                sub = collect_session(path, max_events, max_text)
                sub["id"] = f"{session_id}/subagents/{path.stem}"
                sub_results.append(sub)
    return main, sub_results


def collect_pr(number: str) -> int:
    repo_result = run_command(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"])
    repo = repo_result.stdout.strip() if repo_result and repo_result.returncode == 0 else None
    repo_error = None if repo else (repo_result.stderr.strip() if repo_result else "gh is not available")

    print(f"# Retro evidence: PR {number}")
    if repo:
        print(f"repository: `{repo}`")
    else:
        print(f"repository: unresolved ({repo_error})")
    print("")

    commands = []
    if repo:
        commands.append((["gh", "pr", "view", number, "--comments"], "PR comments"))
        commands.append((["gh", "api", f"repos/{repo}/pulls/{number}/comments"], "Review comments"))
        commands.append((["gh", "api", f"repos/{repo}/pulls/{number}/reviews"], "Reviews"))
    else:
        commands.append((["gh", "pr", "view", number, "--comments"], "PR comments"))

    for command, title in commands:
        print(f"## {title}")
        print(f"command: `{' '.join(command)}`")
        result = run_command(command)
        if result is None:
            print("result: command could not be executed")
        else:
            print(f"exit code: {result.returncode}")
            if result.stdout.strip():
                print("\n```text")
                print(truncate(result.stdout, 12000))
                print("```")
            if result.stderr.strip():
                print("\nstderr:")
                print("```text")
                print(truncate(result.stderr, 2000))
                print("```")
        print("")

    if repo is None:
        print("## Fallback commands")
        print("```sh")
        print(f"gh pr view {number} --comments")
        print(f"gh api repos/OWNER/REPO/pulls/{number}/comments")
        print(f"gh api repos/OWNER/REPO/pulls/{number}/reviews")
        print("```")
    return 0


def since_to_date(since: str):
    """Best-effort conversion of simple relative `--since` values to a date."""
    match = re.fullmatch(r"\s*(\d+)\s+(day|week|month|year)s?\s+ago\s*", since, re.IGNORECASE)
    if not match:
        return None
    amount = int(match.group(1))
    unit = match.group(2).lower()
    now = datetime.now()
    if unit == "day":
        delta = timedelta(days=amount)
    elif unit == "week":
        delta = timedelta(weeks=amount)
    elif unit == "month":
        delta = timedelta(days=30 * amount)
    else:
        delta = timedelta(days=365 * amount)
    return (now - delta).date()


def collect_week(since: str, limit: int) -> int:
    print("# Retro evidence: recent work")
    print(f"since: `{since}`")
    print("")

    log_result = run_command([
        "git", "log", f"--since={since}", f"--max-count={limit}",
        "--date=iso", "--pretty=format:%H%x1f%an%x1f%ad%x1f%s", "--name-status",
    ])
    print("## Git log")
    if log_result is None:
        print("git is not available")
        return 0
    if log_result.returncode != 0:
        print(f"git log failed (exit {log_result.returncode}):")
        print(truncate(log_result.stderr, 2000))
        return 0
    if not log_result.stdout.strip():
        print("No commits in this window.")
        return 0
    print("```text")
    print(truncate(log_result.stdout, 16000))
    print("```")
    print("")

    highlight_result = run_command([
        "git", "log", f"--since={since}", f"--max-count={limit}", "-i", "-E",
        "--grep=revert|fixup!|fix review|fix-up|amend",
        "--format=%H%x1f%an%x1f%ad%x1f%s",
    ])
    highlights = []
    if highlight_result and highlight_result.returncode == 0:
        for line in highlight_result.stdout.splitlines():
            if "\x1f" not in line:
                continue
            parts = line.split("\x1f", 3)
            if len(parts) < 4:
                continue
            highlights.append(tuple(parts))
    if highlights:
        print("## Highlighted commits (subject or body matched)")
        for sha, author, date, subject in highlights[:max(1, limit)]:
            print(f"- `{sha[:12]}` {author} {date}: {subject}")
        print("")

    cutoff = since_to_date(since)
    pr_command = ["gh", "pr", "list", "--state", "merged", "--limit", "20", "--json", "number,title,mergedAt"]
    if cutoff is not None:
        pr_command += ["--search", f"merged:>={cutoff.isoformat()}"]
    pr_result = run_command(pr_command)
    if pr_result and pr_result.returncode == 0 and pr_result.stdout.strip():
        try:
            pulls = json.loads(pr_result.stdout)
        except json.JSONDecodeError:
            pulls = []
        if pulls:
            print("## Recently merged pull requests (best effort)")
            if cutoff is None:
                print("_Not filtered by `--since`; check `mergedAt` before using as evidence._")
            for pull in pulls[:20]:
                print(f"- #{pull.get('number')} {pull.get('title')} (merged {pull.get('mergedAt')})")
            print("")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="mode", required=True)

    session_parser = subparsers.add_parser("session", help="Collect evidence from a session JSONL log")
    session_parser.add_argument("--id", help="Session id. Omit to use CLAUDE_CODE_SESSION_ID when available.")
    session_parser.add_argument("--list", action="store_true", help="List candidate session logs and exit.")
    session_parser.add_argument("--cwd", default=os.getcwd(), help="Project working directory used to locate the log.")
    session_parser.add_argument("--include-subagents", dest="include_subagents", action="store_true", default=True)
    session_parser.add_argument("--no-subagents", dest="include_subagents", action="store_false")
    session_parser.add_argument("--max-events", type=int, default=MAX_EVENTS)
    session_parser.add_argument("--max-text", type=int, default=MAX_TEXT)

    pr_parser = subparsers.add_parser("pr", help="Collect evidence from a pull request")
    pr_parser.add_argument("number", help="Pull request number")

    week_parser = subparsers.add_parser("week", help="Collect evidence from recent commits")
    week_parser.add_argument("--since", default="7 days ago", help="Git --since value")
    week_parser.add_argument("--limit", type=int, default=100, help="Maximum commits to include")

    args = parser.parse_args(argv)

    if args.mode == "session":
        if args.list:
            return list_sessions(args.cwd, args.max_events)
        session_id = args.id or os.environ.get("CLAUDE_CODE_SESSION_ID")
        if not session_id:
            print("retro_collect: session id required (pass --id or set CLAUDE_CODE_SESSION_ID)", file=sys.stderr)
            list_sessions(args.cwd, args.max_events)
            return 2
        try:
            main_result, sub_results = collect_session_tree(
                session_id, args.cwd, args.include_subagents, args.max_events, args.max_text
            )
        except FileNotFoundError as exc:
            print(f"retro_collect: {exc}", file=sys.stderr)
            list_sessions(args.cwd, args.max_events)
            return 1
        lines = [f"# Retro evidence: session `{session_id}`", ""]
        lines.append(f"project directory: `{args.cwd}`")
        lines.append(f"include subagents: {args.include_subagents}")
        lines.append("")
        lines.extend(render_session(main_result, args.max_events, args.max_text, "Main session"))
        if sub_results:
            lines.append(f"# Subagent sessions ({len(sub_results)})")
            lines.append("")
            for result in sub_results:
                lines.extend(render_session(result, args.max_events, args.max_text, result["id"]))
        print("\n".join(lines))
        return 0

    if args.mode == "pr":
        return collect_pr(args.number)

    if args.mode == "week":
        return collect_week(args.since, args.limit)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())