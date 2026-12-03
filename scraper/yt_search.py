"""每日搜尋補漏：用團名搜尋 YouTube，抓「不在追蹤清單上的頻道」的新影片。

- 一天只跑一次（搜尋很貴：1 次 100 點，7 團約 700 點；每日免費額度 10,000）
- 只收：標題有提到團名、頻道訂閱數 >= MIN_SUBS（擋掉粉絲剪輯帳號）
- 順便統計外部頻道出現次數 → docs/data/external_channels.json，給妮絲挑要不要正式加進清單
"""
import html
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import requests

from common import ARTISTS, DATA, load_json, match_groups, now_tpe, save_json
from youtube import KEY, RESOLVED, VIDEOS, api, to_video

META = DATA / "search_meta.json"
EXTERNAL = DATA / "external_channels.json"
MIN_SUBS = int(os.environ.get("YT_SEARCH_MIN_SUBS", "100000"))
LOOKBACK_DAYS = 2
_ASIAN = re.compile(r"[가-힣぀-ヿ]")  # 韓文、日文假名
_NOISE = re.compile(r"react|reaction|리액션|#fyp|#viral|#kpopedit|fancall|POV", re.I)


def keep(title, channel):
    """外部頻道過濾：韓/日媒體或節目才收；歐美 reaction、八卦剪輯、二創 Shorts 不收。"""
    if _NOISE.search(title):
        return False
    return bool(_ASIAN.search(title) or _ASIAN.search(channel))


def main():
    if not KEY:
        sys.exit("缺少 YT_API_KEY，略過搜尋。")
    today = now_tpe().strftime("%Y-%m-%d")
    meta = load_json(META, {})
    if meta.get("last_run") == today and not os.environ.get("YT_SEARCH_FORCE"):
        print(f"今天（{today}）已搜尋過，略過。")
        return

    known = {c["id"] for c in load_json(RESOLVED, {}).values() if c}
    after = (datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")

    hits = []  # (search item, groups)
    for g in ARTISTS["groups"]:
        q = f'"{g["name_zh"]}"|"{g["name_ko"]}"'
        try:
            data = api("search", part="snippet", q=q, type="video", order="date",
                       publishedAfter=after, maxResults=50, regionCode="KR")
        except requests.HTTPError as e:
            print(f"[錯誤] 搜尋 {g['name_zh']} 失敗：{e}", file=sys.stderr)
            continue
        for it in data.get("items", []):
            sn = it["snippet"]
            sn["title"] = html.unescape(sn["title"])
            sn["channelTitle"] = html.unescape(sn["channelTitle"])
            if sn["channelId"] in known or not keep(sn["title"], sn["channelTitle"]):
                continue
            groups = match_groups(sn["title"])  # 只看標題，描述太容易誤中
            # 外部頻道要大小寫完全一致（「Day6～9」是遊戲天數，不是 DAY6）
            exact = any(k in sn["title"] for k in g["keywords"] + [g["name_ko"]])
            if g["id"] in groups and exact:
                hits.append((it, groups))

    # 查訂閱數（1 次 1 點，50 個頻道一批），擋掉小帳號
    cids = sorted({it["snippet"]["channelId"] for it, _ in hits})
    subs = {}
    for i in range(0, len(cids), 50):
        data = api("channels", part="statistics", id=",".join(cids[i:i + 50]))
        for c in data.get("items", []):
            st = c.get("statistics", {})
            subs[c["id"]] = 0 if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0))

    store = {v["id"]: v for v in load_json(VIDEOS, [])
             if v.get("source") != "youtube_search" or keep(v["title"], v["channel"])}
    ext = load_json(EXTERNAL, {})
    added = 0
    for it, groups in hits:
        sn = it["snippet"]
        cid = sn["channelId"]
        if subs.get(cid, 0) < MIN_SUBS:
            continue
        item = {"snippet": sn, "contentDetails": {"videoId": it["id"]["videoId"]}}
        v = to_video(item, {"title": sn["channelTitle"]}, groups)
        v["source"] = "youtube_search"
        if v["id"] not in store:
            added += 1
            e = ext.setdefault(cid, {"title": sn["channelTitle"], "subs": 0, "count": 0, "last_seen": ""})
            e.update(title=sn["channelTitle"], subs=subs[cid], last_seen=v["date"])
            e["count"] += 1
        store[v["id"]] = v

    vids = sorted(store.values(), key=lambda v: (v["date"], v["time"]), reverse=True)
    save_json(VIDEOS, vids)
    save_json(EXTERNAL, dict(sorted(ext.items(), key=lambda kv: -kv[1]["count"])))
    save_json(META, {"last_run": today})
    print(f"搜尋補漏：候選 {len(hits)} 支，新增 {added} 支（外部頻道訂閱 >= {MIN_SUBS:,}）")


if __name__ == "__main__":
    main()
