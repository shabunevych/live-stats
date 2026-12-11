"""Збирає перегляди з Notion (TikTok, вносяться зі скрінів) і YouTube API
та записує docs/data.json для сторінки Mini App.

Змінні середовища (секрети GitHub):
  NOTION_TOKEN     — токен інтеграції Notion
  NOTION_DB_ID     — ID бази "Live stats"
  YOUTUBE_API_KEY  — ключ YouTube Data API v3 (необов'язково)
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(ROOT, "docs", "data.json")
HISTORY_LIMIT = 72


def http_json(url, method="GET", headers=None, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def now_ts():
    return int(time.time())


def iso_to_ts(value):
    if not value:
        return None
    try:
        if len(value) == 10:
            value += "T12:00:00+00:00"
        return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())
    except ValueError:
        return None


def prop_text(p):
    if not p:
        return ""
    t = p.get("type")
    if t in ("title", "rich_text"):
        return "".join(x.get("plain_text", "") for x in p.get(t, []))
    if t == "select":
        return (p.get("select") or {}).get("name", "")
    if t == "url":
        return p.get("url") or ""
    return ""


def notion_rows(token, db_id):
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json",
    }
    rows, cursor = [], None
    while True:
        body = {"page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        res = http_json(f"https://api.notion.com/v1/databases/{db_id}/query", "POST", headers, body)
        for page in res.get("results", []):
            p = page["properties"]
            if not (p.get("Показувати") or {}).get("checkbox"):
                continue
            rows.append({
                "id": page["id"],
                "type": prop_text(p.get("Тип")) or "Акаунт",
                "auto_yt": bool((p.get("Авто YouTube") or {}).get("checkbox")),
                "name": prop_text(p.get("Акаунт")),
                "client": prop_text(p.get("Клієнт")),
                "platform": prop_text(p.get("Платформа")) or "TikTok",
                "phone": prop_text(p.get("Телефон")),
                "link": prop_text(p.get("Посилання")),
                "total": (p.get("Перегляди всього") or {}).get("number"),
                "d30": (p.get("Перегляди за 30 днів") or {}).get("number"),
                "extra": (p.get("Додатково") or {}).get("number") or 0,
                "updated": iso_to_ts(((p.get("Оновлено") or {}).get("date") or {}).get("start")),
            })
        if not res.get("has_more"):
            return rows
        cursor = res.get("next_cursor")


def youtube_views(link, key):
    """Повертає загальну кількість переглядів каналу або None."""
    params = {"part": "statistics", "key": key}
    m = re.search(r"/channel/(UC[\w-]+)", link)
    h = re.search(r"/@([\w.\-]+)", link)
    if m:
        params["id"] = m.group(1)
    elif h:
        params["forHandle"] = "@" + h.group(1)
    else:
        return None
    url = "https://www.googleapis.com/youtube/v3/channels?" + urllib.parse.urlencode(params)
    items = http_json(url).get("items") or []
    if not items:
        return None
    return int(items[0]["statistics"]["viewCount"])


def rate_from_history(history, d30=None):
    """Перегляди за секунду: з історії знімків (якщо між ними хоча б 6 годин),
    інакше — середній темп за 30 днів (перегляди свіжих відео / 30 діб)."""
    if len(history) >= 2:
        (t0, v0), (t1, v1) = history[0], history[-1]
        if t1 - t0 >= 6 * 3600 and v1 > v0:
            return round((v1 - v0) / (t1 - t0), 5)
    if d30:
        return round(d30 / (30 * 86400), 5)
    return 0.0


def main():
    token = os.environ.get("NOTION_TOKEN")
    db_id = os.environ.get("NOTION_DB_ID")
    yt_key = os.environ.get("YOUTUBE_API_KEY")
    if not token or not db_id:
        sys.exit("Немає NOTION_TOKEN або NOTION_DB_ID")

    old = {}
    if os.path.exists(DATA_PATH):
        with open(DATA_PATH, encoding="utf-8") as f:
            for a in json.load(f).get("accounts", []):
                old[a.get("id") or a["name"]] = a

    accounts, clips = [], []
    for r in notion_rows(token, db_id):
        if r["type"] == "Кліп":
            if r["total"] is not None:
                clips.append({"name": r["name"], "client": r["client"], "platform": r["platform"],
                              "link": r["link"], "views": int(r["total"])})
            continue
        total, updated = r["total"], r["updated"]
        if r["platform"] == "YouTube" and r["auto_yt"] and yt_key and r["link"]:
            try:
                v = youtube_views(r["link"], yt_key)
                if v is not None:
                    total, updated = v + int(r["extra"]), now_ts()
            except Exception as e:  # канал тимчасово недоступний — лишаємо старе значення
                print(f"YouTube {r['name']}: {e}")
        if total is None:
            continue
        prev = old.get(r["id"], {})
        history = list(prev.get("history", []))
        if history and total < history[-1][1]:
            history = []  # цифра зменшилась (перерахунок) — темп рахуємо заново
        if not history or history[-1][1] != total:
            history.append([updated or now_ts(), int(total)])
        history = history[-HISTORY_LIMIT:]
        accounts.append({
            "id": r["id"],
            "link": r["link"],
            "name": r["name"],
            "client": r["client"],
            "platform": r["platform"],
            "phone": r["phone"],
            "total": int(total),
            "d30": int(r["d30"]) if r["d30"] is not None else None,
            "updated_at": history[-1][0],
            "rate": rate_from_history(history, r["d30"]),
            "history": history,
        })

    accounts.sort(key=lambda a: a["total"], reverse=True)
    clips.sort(key=lambda c: c["views"], reverse=True)
    new_state = {"accounts": accounts, "clips": clips}
    prev_clips = []
    if os.path.exists(DATA_PATH):
        with open(DATA_PATH, encoding="utf-8") as f:
            prev_clips = json.load(f).get("clips", [])
    if len(old) == len(accounts) and all(old.get(a["id"]) == a for a in accounts) and prev_clips == clips:
        print("Без змін")
        return
    new_state["generated_at"] = now_ts()
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(new_state, f, ensure_ascii=False, indent=1)
    print(f"Оновлено {len(accounts)} акаунтів")


if __name__ == "__main__":
    main()
