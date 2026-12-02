"""Tüm profillerin takipçi sayısını kontrol edip kaydeder. Zamanlanmış iş: python check.py"""
import sys
import time

import db
from fetcher import FetchError, fetch_followers


def check_profile(p: dict) -> dict:
    try:
        n, src = fetch_followers(p["username"])
        db.q("INSERT INTO checks (profile_id, followers, source) VALUES (?, ?, ?)", (p["id"], n, src))
        return {"username": p["username"], "followers": n, "source": src}
    except FetchError as e:
        db.q("INSERT INTO checks (profile_id, error) VALUES (?, ?)", (p["id"], str(e)[:500]))
        return {"username": p["username"], "error": str(e)}


def run_all() -> list[dict]:
    db.init()
    out = []
    for i, p in enumerate(db.q("SELECT id, username FROM profiles ORDER BY id")):
        if i:
            time.sleep(5)  # istekleri yay
        out.append(check_profile(p))
    return out


if __name__ == "__main__":
    results = run_all()
    for r in results:
        print(r, flush=True)
    sys.exit(1 if results and all("error" in r for r in results) else 0)
