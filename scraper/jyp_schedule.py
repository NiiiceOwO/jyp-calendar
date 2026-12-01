"""抓 JYP 各團官網的行程（未來日程最準的來源）。

JYP 官網背後有一個共用的資料接口：
  https://twice.jype.com/api/schedules?groupId=<編號>&startDate=<UTC>&endDate=<UTC>
各團編號寫在 config/artists.json 的 jype_group_id。
回傳欄位：title, category(SHOW/EVENT/RELEASE/ANNIVERSARY/ETC), isAllDay,
scheduledAt(含 +09:00 韓國時間), scheduledDate, location, artists[{name}]
"""
import sys
from datetime import datetime, timedelta, timezone

import requests

from common import ARTISTS, DATA, RAW, TPE, classify, load_json, now_tpe, save_json

OUT = DATA / "schedule.json"
API = "https://twice.jype.com/api/schedules"
MONTHS_BACK = 2     # 往回抓 2 個月（補過去的行程）
MONTHS_AHEAD = 6    # 往後抓 6 個月
HEADERS = {"User-Agent": "Mozilla/5.0 (jyp-calendar personal project)"}


def month_ranges():
    now = now_tpe()
    y, m = now.year, now.month - MONTHS_BACK
    for _ in range(MONTHS_BACK + MONTHS_AHEAD + 1):
        while m < 1:
            y, m = y - 1, m + 12
        while m > 12:
            y, m = y + 1, m - 12
        start = datetime(y, m, 1, tzinfo=TPE)
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        end = datetime(ny, nm, 1, tzinfo=TPE) - timedelta(seconds=1)
        yield start.astimezone(timezone.utc), end.astimezone(timezone.utc)
        m += 1


def iso_z(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def category_of(item):
    cat = (item.get("category") or "").upper()
    title = item.get("title") or ""
    if cat == "ANNIVERSARY":
        return "anniversary"
    if cat == "RELEASE":
        return "release"
    guessed = classify(title)  # SHOW / EVENT 再用標題細分：音放、廣播、節目、慶典、演唱會…
    if guessed != "other":
        return guessed
    return {"SHOW": "variety", "EVENT": "concert"}.get(cat, "other")


def normalize(item, group_id):
    at = item.get("scheduledAt")
    if at:
        dt = datetime.fromisoformat(at).astimezone(TPE)
        date = item.get("scheduledDate") or dt.strftime("%Y-%m-%d")
        time = None if item.get("isAllDay") else dt.strftime("%H:%M")
    elif item.get("scheduledDate"):
        date, time = item["scheduledDate"], None
    else:
        return None
    members = [a["name"] for a in item.get("artists") or [] if a.get("name")]
    return {
        "id": f"sch_{item['id']}",
        "source": "official_schedule",
        "date": date,
        "time": time,              # 已換算成台北時間
        "groups": [group_id],
        "members": members,
        "category": category_of(item),
        "official_category": item.get("category"),
        "title": (item.get("title") or "").strip(),
        "location": item.get("location"),
        "url": None,
    }


def main():
    old = {e["id"]: e for e in load_json(OUT, [])}
    found = {}
    for g in ARTISTS["groups"]:
        gid = g.get("jype_group_id")
        if not gid:
            continue
        raw, count = [], 0
        for start, end in month_ranges():
            try:
                r = requests.get(API, params={"groupId": gid, "startDate": iso_z(start), "endDate": iso_z(end)},
                                 headers=HEADERS, timeout=30)
                r.raise_for_status()
                items = r.json().get("schedules", [])
            except Exception as e:
                print(f"[錯誤] {g['name_zh']} {start:%Y-%m}：{e}", file=sys.stderr)
                continue
            raw.extend(items)
            for it in items:
                ev = normalize(it, g["id"])
                if ev:
                    found[ev["id"]] = ev
                    count += 1
        save_json(RAW / "schedule" / f"{g['id']}.json", raw)
        print(f"{g['name_zh']}：官網行程 {count} 筆")
    old.update(found)  # 官網刪掉的舊行程仍保留
    save_json(OUT, sorted(old.values(), key=lambda e: (e["date"], e["time"] or "")))
    save_json(DATA / "schedule_meta.json", {"checked_at": now_tpe().isoformat(timespec="minutes")})


if __name__ == "__main__":
    main()
