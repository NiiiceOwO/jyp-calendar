"""把「官網行程」和「YouTube 影片」合併成網頁要讀的 events.json。

配對規則：同一天（或隔天）、同團體、同分類的影片 → 掛到那筆行程底下，
行程就從「待上片」變成「可觀看」。沒配到行程的影片自己成為一筆。
"""
from datetime import date, timedelta

from common import ARTISTS, CATS, CONFIG, DATA, load_json, now_tpe, save_json


def main():
    schedule = load_json(DATA / "schedule.json", [])
    for i, m in enumerate(load_json(CONFIG / "manual_events.json", {}).get("events", [])):
        schedule.append({"id": f"man_{i}", "source": "manual", "time": None, "members": [],
                         "location": None, "url": None, **m})
    videos = load_json(DATA / "videos.json", [])

    by_key = {}
    for s in schedule:
        s = dict(s, videos=[])
        for g in s["groups"]:
            by_key.setdefault((s["date"], g, s["category"]), []).append(s)
    sched_out = {id(x): x for lst in by_key.values() for x in lst}

    loose = []
    for v in videos:
        d = date.fromisoformat(v["date"])
        target = None
        for delta in (0, -1):  # 影片常在行程當天或隔天上傳
            key_day = (d + timedelta(days=delta)).isoformat()
            for g in v["groups"]:
                cands = by_key.get((key_day, g, v["category"]))
                if cands:
                    target = cands[0]
                    break
            if target:
                break
        if target:
            target["videos"].append({k: v[k] for k in ("title", "url", "thumbnail", "channel", "time")})
        else:
            loose.append(v)

    events = list(sched_out.values()) + loose
    for e in events:
        e["status"] = "available" if (e.get("url") or e.get("videos")) else "scheduled"
    events.sort(key=lambda e: (e["date"], e.get("time") or ""))

    save_json(DATA / "events.json", {
        "updated_at": now_tpe().isoformat(timespec="minutes"),
        "timezone": "Asia/Taipei",
        "groups": [{k: g[k] for k in ("id", "name_zh", "name_ko", "color")} for g in ARTISTS["groups"]],
        "categories": [{k: c[k] for k in ("id", "zh", "ko", "color")} for c in CATS["categories"]],
        "events": events,
    })
    print(f"events.json：{len(events)} 筆（行程 {len(sched_out)}、獨立影片 {len(loose)}）")


if __name__ == "__main__":
    main()
