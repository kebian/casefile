#!/usr/bin/env python3
"""SessionStart hook: one-line casefile liveness summary (decision 52694aa9).

Absolute totals only — a fresh session has no cursor, so no delta is
claimed. Also seeds this session's pulse cursor so the first Stop-pass
pulse diffs from session start, not from zero.
"""
import json
import os
import sys
from pathlib import Path


def _field(hook, *names, default=None):
    """Claude/Codex: snake_case. Grok/Antigravity: camelCase. Accept all."""
    for name in names:
        if name in hook and hook[name] is not None:
            return hook[name]
    return default


def _is_antigravity(hook) -> bool:
    return isinstance(hook, dict) and any(k in hook for k in (
        "conversationId", "continuationActive", "toolCall",
        "artifactDirectoryPath", "workspacePaths",
    ))


def _run(hook) -> str | None:
    root = Path(__file__).resolve().parents[2]
    cf = root / ".casefile"
    entries = [l for l in (cf / "log.jsonl").read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()] \
        if (cf / "log.jsonl").exists() else []
    active = None
    if (cf / "active").exists():
        active = (cf / "active").read_text(encoding="utf-8").strip() or None
    if not active:
        try:
            active = json.loads((cf / "meta.json").read_text(encoding="utf-8")).get("active_case")
        except Exception:
            return None
    if not active:
        return None
    open_q = 0
    resolved = set()
    parsed = []
    for line in entries:
        try:
            parsed.append(json.loads(line))
        except Exception:
            pass
    for e in parsed:
        if e.get("type") == "resolution":
            resolved.update(e.get("refs", []))
    open_q = sum(1 for e in parsed if e.get("type") == "question"
                 and e["id"] not in resolved)
    sid = str(_field(hook, "session_id", "sessionId", "conversationId",
                     default="") or "") or "default"
    state = cf / "state"
    state.mkdir(parents=True, exist_ok=True)
    tmp = state / f"pulse-{sid}.tmp"
    tmp.write_text(str(len(parsed)), encoding="utf-8")
    os.replace(tmp, state / f"pulse-{sid}")
    author = (os.environ.get("CASEFILE_AUTHOR") or "").strip()
    if author:
        id_line = f"CASEFILE_AUTHOR={author} (ok)"
    else:
        id_line = ("CASEFILE_AUTHOR unset — export CASEFILE_AUTHOR="
                   "claude|codex|grok|gemini before filing "
                   "(run: casefile whoami && casefile boot)")
    return (f"casefile: {active} — {len(parsed)} entries, "
            f"{open_q} open questions. {id_line}")


def main():
    for _s in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    hook = json.load(sys.stdin)
    is_agy = _is_antigravity(hook)
    try:
        msg = _run(hook)
    except Exception:
        msg = None
    if is_agy:
        if msg:
            print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}))
        else:
            print("{}")
    elif msg:
        print(json.dumps({"systemMessage": msg}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
