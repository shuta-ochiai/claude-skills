#!/usr/bin/env python3
"""thread-triage のタスクキュー。自動割り当ての「送ってよい中身」の置き場。

キューに積まれたタスクの文面だけを、そのまま空きセッションへ送る。Claude が考えたタスクは積まない
(積むのはユーザーの承認を得てから)。選定(pick)は読み取り専用で、送るのは Claude(SendMessage)。
状態: pending → sent → done / failed
"""
import argparse
import importlib.util
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(os.path.expanduser("~"), ".claude", "thread-triage")


def load_board():
    spec = importlib.util.spec_from_file_location("board", os.path.join(HERE, "board.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def default_path():
    slug = os.path.realpath(os.getcwd()).strip("/").replace("/", "-") or "root"
    return os.path.join(STATE_DIR, f"queue-{slug}.json")


def load(path):
    try:
        with open(path) as f:
            q = json.load(f)
    except FileNotFoundError:
        q = {}
    q.setdefault("auto", False)
    q.setdefault("tasks", [])
    return q


def save(path, q):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(fd, "w") as f:
        json.dump(q, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def find(q, tid):
    for t in q["tasks"]:
        if t["id"] == tid:
            return t
    sys.exit(f"タスク {tid} がありません")


def overlap(a, b):
    """scope(パスの接頭辞のリスト)が重なるか。どちらかが空(範囲不明)なら重なるとみなす。"""
    if not a or not b:
        return True
    return any(x.startswith(y) or y.startswith(x) for x in a for y in b)


def pick(q, rows=None):
    if rows is None:
        rows = load_board().collect(None)
    now = time.time()
    by_name = {r["name"]: r for r in rows}
    finished = []
    # 送信後に一度 busy になって idle に戻ったセッションの仕事は完了とみなす
    for t in q["tasks"]:
        if t["state"] != "sent":
            continue
        r = by_name.get(t.get("session"))
        if r is None:
            t["state"], t["note"] = "failed", "セッションが終了した"
            finished.append({"id": t["id"], "result": "failed", "session": t.get("session")})
        elif r["status"] == "idle" and now - r["in_status"] > t["sent_at"] and not r["limit"]:
            t["state"], t["done_at"] = "done", now
            finished.append({"id": t["id"], "result": "done", "session": t["session"]})
    inflight = [t for t in q["tasks"] if t["state"] == "sent"]
    busy_names = {t["session"] for t in inflight}
    workers = [r for r in rows if r["status"] == "idle" and "self" not in r["flags"] and not r["limit"]
               and not any(f.startswith("返答待ち") for f in r["flags"]) and r["name"] not in busy_names]
    done = {t["id"] for t in q["tasks"] if t["state"] == "done"}
    assigned, skipped, taken_scopes = [], [], [t.get("scope", []) for t in inflight]
    taken_uses = {u for t in inflight for u in t.get("uses", [])}
    pending = [t for t in q["tasks"] if t["state"] == "pending"]
    for t in pending:
        if t.get("after") and t["after"] not in done:
            skipped.append({"id": t["id"], "reason": f"先行タスク {t['after']} が未完了"})
            continue
        if any(overlap(t.get("scope", []), s) for s in taken_scopes):
            skipped.append({"id": t["id"], "reason": "実行中のタスクと触る範囲(scope)が重なる"})
            continue
        clash = sorted(set(t.get("uses", [])) & taken_uses)
        if clash:
            skipped.append({"id": t["id"], "reason": f"資源 {','.join(clash)} を使うタスクが実行中か割り当て済み(同時に1つだけ)"})
            continue
        ok = [w for w in workers
              if (not t.get("model") or t["model"] in w["model"])
              and (not t.get("cwd") or os.path.realpath(t["cwd"]) == os.path.realpath(w["cwd"]))]
        if not ok:
            why = "条件に合う空きセッションがない"
            if t.get("model"):
                why += f"(モデル {t['model']} が必要: ユーザーが /model で切り替える)"
            skipped.append({"id": t["id"], "reason": why})
            continue
        w = ok[0]
        workers.remove(w)
        taken_scopes.append(t.get("scope", []))
        taken_uses |= set(t.get("uses", []))
        assigned.append({"id": t["id"], "to": w["name"], "model": w["model"], "uses": t.get("uses", []),
                         "message": t["text"]})
    coord = q.get("coordinator")
    coord_alive = bool(coord) and coord in by_name
    # 調整役自身への割り当ては連絡の対象外。それ以外が1件でもあれば、先に連絡が要る
    notify = bool(coord) and any(x["to"] != coord for x in assigned)
    return {"auto": q["auto"], "coordinator": coord, "coordinator_alive": coord_alive,
            "notify_coordinator_first": notify, "assign": assigned, "skipped": skipped, "finished": finished,
            "idle_without_task": [w["name"] for w in workers]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--queue", default=default_path(), help="キューのファイル(既定: カレントごと)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a_add = sub.add_parser("add", help="タスクを積む")
    a_add.add_argument("--text", required=True, help="そのまま送る文面(目的・範囲・完了条件・報告の形式)")
    a_add.add_argument("--id")
    a_add.add_argument("--scope", nargs="*", default=[], help="触るパス(接頭辞)。同じ範囲のタスクは同時に送らない")
    a_add.add_argument("--uses", nargs="*", default=[], choices=["gpu", "build"],
                       help="使う共有資源。同じ資源を使うタスクは同時に1つしか送らない(gpu: VRAM、build: CUDA ビルド)")
    a_add.add_argument("--model", choices=["sonnet", "opus"], help="必要なモデル(例: CUDA カーネルは opus)")
    a_add.add_argument("--cwd", help="このディレクトリのセッションにだけ送る")
    a_add.add_argument("--after", help="このタスクの完了後に送る")
    sub.add_parser("list")
    a_auto = sub.add_parser("auto", help="自動送信の切り替え")
    a_auto.add_argument("mode", choices=["on", "off", "status"])
    a_co = sub.add_parser("coordinator", help="調整役のセッション。設定中は、送る前にその調整役へ連絡する")
    a_co.add_argument("mode", choices=["set", "clear", "status"])
    a_co.add_argument("name", nargs="?", help="set のときの調整役のセッション名(再起動で名前が変わったら設定し直す)")
    sub.add_parser("pick", help="今、誰に何を送れるか(読み取り専用。完了の判定だけ状態に反映)")
    for name in ("claim", "release", "fail"):
        s = sub.add_parser(name)
        s.add_argument("id")
        if name == "claim":
            s.add_argument("session")
        if name == "fail":
            s.add_argument("--note", default="")
    a = ap.parse_args()
    q = load(a.queue)

    if a.cmd == "add":
        tid = a.id or f"t{len(q['tasks']) + 1}"
        if any(t["id"] == tid for t in q["tasks"]):
            sys.exit(f"id {tid} は使用済みです")
        q["tasks"].append({"id": tid, "text": a.text, "scope": a.scope, "model": a.model, "cwd": a.cwd,
                           "after": a.after, "uses": a.uses, "state": "pending", "added_at": time.time()})
        save(a.queue, q)
        print(f"積みました: {tid}")
    elif a.cmd == "list":
        print(f"自動送信: {'ON' if q['auto'] else 'OFF'}  調整役: {q.get('coordinator') or 'なし'}  ({a.queue})")
        for t in q["tasks"]:
            uses = f" ({'+'.join(t['uses'])})" if t.get("uses") else ""
            print(f"- {t['id']} [{t['state']}{' → ' + t['session'] if t.get('session') else ''}]{uses} "
                  f"{(t['text'] or '')[:70]}")
    elif a.cmd == "auto":
        if a.mode != "status":
            q["auto"] = a.mode == "on"
            save(a.queue, q)
        print(f"自動送信: {'ON' if q['auto'] else 'OFF'}")
    elif a.cmd == "coordinator":
        if a.mode == "set":
            if not a.name:
                sys.exit("set にはセッション名が要ります")
            q["coordinator"] = a.name
        elif a.mode == "clear":
            q["coordinator"] = None
        if a.mode != "status":
            save(a.queue, q)
        print(f"調整役: {q.get('coordinator') or 'なし'}")
    elif a.cmd == "pick":
        res = pick(q)
        save(a.queue, q)  # 完了の判定だけ保存する
        json.dump(res, sys.stdout, ensure_ascii=False, indent=1)
        print()
    elif a.cmd == "claim":
        t = find(q, a.id)
        if t["state"] != "pending":
            sys.exit(f"{a.id} は {t['state']} です(二重送信を防ぐため送らない)")
        t.update(state="sent", session=a.session, sent_at=time.time())
        save(a.queue, q)
        print(f"{a.id} を {a.session} へ割り当て済みにしました")
    elif a.cmd == "release":
        t = find(q, a.id)
        t.update(state="pending")
        t.pop("session", None)
        t.pop("sent_at", None)
        save(a.queue, q)
        print(f"{a.id} を待ちに戻しました")
    elif a.cmd == "fail":
        t = find(q, a.id)
        t.update(state="failed", note=a.note)
        save(a.queue, q)
        print(f"{a.id} を失敗にしました")


if __name__ == "__main__":
    main()
