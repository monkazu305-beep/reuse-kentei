#!/usr/bin/env python3
"""本番模試の結果1件を stats.json に足す（GitHub Actions から呼ばれます）。

入力は環境変数 PAYLOAD（Power Automate が送る client_payload の JSON）:
  {"id": "Formsの応答ID", "ans": "0302○,0315×,...", "score": "92", "result": "合格"}
名前やメールは受け取りませんし、書き込みもしません。
"""
import datetime
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATS = ROOT / "stats.json"
QUESTIONS = ROOT / "questions.json"
PASS = 90
MIN_ASK = 5
SEEN_MAX = 3000
JST = datetime.timezone(datetime.timedelta(hours=9))


def payload():
    raw = os.environ.get("PAYLOAD", "")
    p = raw
    for _ in range(2):  # Power Automate may wrap the object in a JSON string
        if isinstance(p, str):
            try:
                p = json.loads(p) if p.strip() else {}
            except json.JSONDecodeError:
                return {}
    return p if isinstance(p, dict) else {}


def add(stats, p, bank_ids, now):
    items = [(i, m in "○oO") for i, m in re.findall(r"(?:Q-)?(\d{4})\s*([○×oxOX])", str(p.get("ans") or "")) if i in bank_ids]
    if not items:
        return "解答の記録がないので数えません"
    rid = str(p.get("id") or "").strip()
    seen = [str(x) for x in stats.get("seen", [])]
    if rid and rid in seen:
        return f"応答 {rid} はもう数えてあります"

    q = stats.setdefault("q", {})
    for i, ok in items:
        c = q.setdefault(i, [0, 0])
        c[1] += 1
        c[0] += 1 if ok else 0
    stats["q"] = dict(sorted(q.items()))
    stats["responses"] = int(stats.get("responses", 0)) + 1

    digits = re.sub(r"[^\d]", "", str(p.get("score") or ""))
    if digits:
        score = int(digits)
        res = str(p.get("result") or "")
        passed = ("合格" in res and "不合格" not in res) if res else score >= PASS
        ex = stats.setdefault("exams", {"n": 0, "pass": 0, "scoreSum": 0})
        ex["n"] += 1
        ex["pass"] += 1 if passed else 0
        ex["scoreSum"] += score

    if rid:
        seen.append(rid)
        stats["seen"] = seen[-SEEN_MAX:]
    stats["min"] = MIN_ASK
    stats["asOf"] = now.strftime("%Y-%m-%d")
    stats["updated"] = now.isoformat(timespec="minutes")
    return f"{len(items)}問を足しました（{stats['responses']}回分）"


def main():
    bank_ids = {q["id"][2:] for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]}
    stats = json.loads(STATS.read_text(encoding="utf-8")) if STATS.exists() else {}
    before = json.dumps(stats, sort_keys=True)
    msg = add(stats, payload(), bank_ids, datetime.datetime.now(JST))
    print(msg)
    if json.dumps(stats, sort_keys=True) != before:
        order = ["asOf", "updated", "responses", "min", "exams", "q", "seen"]
        out = {k: stats[k] for k in order if k in stats} | {k: v for k, v in stats.items() if k not in order}
        STATS.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
