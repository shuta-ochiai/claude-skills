#!/usr/bin/env python3
"""Rate-limit watchdog for parallel Claude Code sessions, meant to run from cron.

Every run reads `board.py --limited` (transcripts only, no API). For each session whose last
record is a rate-limit error and whose reset time has passed, it starts one short headless
`claude -p` that sends the fixed resume message with SendMessage. Any Claude session acting as a
watchdog would be rate-limited together with the others (limits are account-wide), so the
watching lives in cron and Claude is only started after the reset.

Each (session, hit time) is nudged at most MAX_NUDGES times, at least RETRY_MIN minutes apart.
State and log live in ~/.claude/thread-triage/.

crontab:  */5 * * * * /usr/bin/python3 $HOME/claude-skills/skills/thread-triage/scripts/watchdog.py
"""
import fcntl
import glob
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.expanduser("~/.claude/thread-triage")
STATE = os.path.join(STATE_DIR, "watchdog-state.json")
LOG = os.path.join(STATE_DIR, "watchdog.log")
LOCK = os.path.join(STATE_DIR, "watchdog.lock")
MAX_NUDGES = 3
RETRY_MIN = 10
GRACE_S = 180  # wait this long past the reset before nudging
RESUME_MESSAGE = (
    "レート制限が解除されました。制限で中断した作業を、直前の続きから再開してください。\n"
    "(thread-triage からの自動送信です。新しい指示はありません)"
)


def log(msg):
    with open(LOG, "a") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")


def claude_binary():
    found = os.environ.get("CLAUDE_BIN")
    if found and os.access(found, os.X_OK):
        return found
    cands = glob.glob(os.path.expanduser(
        "~/.vscode-server/extensions/anthropic.claude-code-*/resources/native-binary/claude"))
    cands += [p for p in (os.path.expanduser("~/.local/bin/claude"), "/usr/local/bin/claude")
              if os.access(p, os.X_OK)]
    if not cands:
        return None
    return sorted(cands, key=os.path.getmtime)[-1]


def limited_sessions():
    out = subprocess.run([sys.executable, os.path.join(HERE, "board.py"), "--limited"],
                         capture_output=True, text=True, timeout=120)
    if out.returncode != 0:
        log(f"board.py failed: {out.stderr.strip()[:300]}")
        return []
    try:
        return json.loads(out.stdout or "[]")
    except json.JSONDecodeError:
        log(f"board.py output not JSON: {out.stdout[:200]}")
        return []


def send(names, message):
    """One headless claude -p that sends `message` to each session in `names`. Returns its stdout."""
    binary = claude_binary()
    if not binary:
        log("no claude binary found; cannot send to " + ", ".join(names))
        return None
    prompt = (
        'Load SendMessage with ToolSearch ("select:SendMessage"). Then, for each session name '
        "below, call SendMessage once with `to` set to that exact name and `message` set to the "
        "exact text between the markers, unchanged. Do nothing else: no other tools, no other "
        "messages. Finally print one line per session: the name and whether the send succeeded."
        "\n\nSessions:\n" + "\n".join(f"- {n}" for n in names)
        + "\n\n<<<MESSAGE\n" + message + "\nMESSAGE>>>"
    )
    try:
        run = subprocess.run(
            [binary, "-p", "--model", "sonnet", "--name", "thread-triage-watchdog",
             "--allowedTools", "ToolSearch", "SendMessage", "--", prompt],
            capture_output=True, text=True, timeout=600, cwd=STATE_DIR)
    except subprocess.TimeoutExpired:
        log(f"claude -p timed out sending to {', '.join(names)}")
        return None
    log(f"sent to {', '.join(names)} (exit {run.returncode}): "
        + " | ".join(run.stdout.strip().splitlines()[-len(names):])[:500])
    if run.returncode != 0:
        log(f"stderr: {run.stderr.strip()[:500]}")
    return run.stdout


def main():
    os.makedirs(STATE_DIR, exist_ok=True)
    if len(sys.argv) == 3 and sys.argv[1] == "--test-send":
        print(send([sys.argv[2]], "thread-triage watchdog: test message (no action needed)"))
        return
    with open(LOCK, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return  # a previous run is still sending
        state = {}
        if os.path.exists(STATE):
            with open(STATE) as f:
                state = json.load(f)
        now = time.time()
        targets = []
        for s in limited_sessions():
            name = s.get("name")
            if not name or not s.get("due") or now < float(s.get("resets_at") or 0) + GRACE_S:
                continue
            key = f"{name}|{s.get('hit_at')}"
            rec = state.get(key, {"nudges": 0, "last": 0})
            if rec["nudges"] >= MAX_NUDGES:
                if not rec.get("gave_up"):
                    log(f"giving up on {name} after {MAX_NUDGES} nudges (hit {s.get('hit_at')})")
                    rec["gave_up"] = True
                    state[key] = rec
                continue
            if now - rec["last"] < RETRY_MIN * 60:
                continue
            targets.append((name, key, rec))
        if targets:
            send([t[0] for t in targets], RESUME_MESSAGE)
            for _, key, rec in targets:
                rec["nudges"] += 1
                rec["last"] = now
                state[key] = rec
        # Forget records older than two days.
        state = {k: v for k, v in state.items() if now - v.get("last", now) < 2 * 86400}
        with open(STATE, "w") as f:
            json.dump(state, f, indent=1)


if __name__ == "__main__":
    main()
