"""抓 YouTube 官方頻道的新影片。

需要環境變數 YT_API_KEY（GitHub → Settings → Secrets → Actions 設定）。
額度：每個頻道每次約 1~2 單位，免費額度每天 10,000，遠遠夠用。
"""
import os
import sys

import requests

from common import ARTISTS, DATA, classify, event_date, load_json, match_groups, save_json, to_tpe

API = "https://www.googleapis.com/youtube/v3"
KEY = os.environ.get("YT_API_KEY")
RESOLVED = DATA / "channels_resolved.json"
VIDEOS = DATA / "videos.json"
PAGES_PER_CHANNEL = int(os.environ.get("YT_PAGES", "1"))  # 1 頁 = 50 支最新影片；第一次建檔可設大一點補舊片


def api(path, **params):
    params["key"] = KEY
    r = requests.get(f"{API}/{path}", params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def resolve(handle, cache):
    if handle in cache:
        return cache[handle]
    data = api("channels", part="contentDetails,snippet", forHandle=handle)
    items = data.get("items") or []
    if not items:
        print(f"[警告] 找不到頻道 {handle}，請到 config/artists.json 修正 handle", file=sys.stderr)
        cache[handle] = None
        return None
    it = items[0]
    cache[handle] = {
        "id": it["id"],
        "title": it["snippet"]["title"],
        "uploads": it["contentDetails"]["relatedPlaylists"]["uploads"],
    }
    return cache[handle]


def fetch_uploads(playlist_id):
    token = None
    for _ in range(PAGES_PER_CHANNEL):
        data = api("playlistItems", part="snippet,contentDetails", playlistId=playlist_id, maxResults=50, pageToken=token)
        for it in data.get("items", []):
            yield it
        token = data.get("nextPageToken")
        if not token:
            break


def to_video(it, channel, groups):
    sn = it["snippet"]
    vid = it["contentDetails"]["videoId"]
    published = it["contentDetails"].get("videoPublishedAt") or sn["publishedAt"]
    t = to_tpe(published)
    thumbs = sn.get("thumbnails", {})
    thumb = (thumbs.get("medium") or thumbs.get("default") or {}).get("url")
    return {
        "id": f"yt_{vid}",
        "source": "youtube",
        "date": t.strftime("%Y-%m-%d"),
        "time": t.strftime("%H:%M"),
        "groups": groups,
        "category": classify(sn["title"], sn.get("description", "")),
        "title": sn["title"],
        "url": f"https://www.youtube.com/watch?v={vid}",
        "thumbnail": thumb,
        "channel": channel["title"],
    }


def main():
    if not KEY:
        sys.exit("缺少 YT_API_KEY，略過 YouTube。")
    cache = load_json(RESOLVED, {})
    store = {v["id"]: v for v in load_json(VIDEOS, [])}
    before = len(store)

    jobs = []  # (handle, fixed_group or None)
    for g in ARTISTS["groups"]:
        for ch in g["youtube"]:
            jobs.append((ch["handle"], g["id"]))
    for ch in ARTISTS["shared_channels"]:
        jobs.append((ch["handle"], None))

    jyp_handles = {"@JYPEntertainment"}
    for handle, fixed in jobs:
        try:
            ch = resolve(handle, cache)
        except requests.HTTPError as e:
            print(f"[錯誤] {handle}: {e}", file=sys.stderr)
            continue
        if not ch:
            continue
        try:
            items = list(fetch_uploads(ch["uploads"]))
        except requests.HTTPError as e:
            print(f"[錯誤] {handle} 影片清單讀取失敗，跳過：{e}", file=sys.stderr)
            continue
        for it in items:
            sn = it["snippet"]
            if sn.get("title") in ("Private video", "Deleted video"):
                continue
            if fixed:  # 團體自己的頻道：一定屬於該團
                groups = [fixed]
            else:      # 公司/電視台頻道：標題要提到我們追蹤的團體才收
                groups = match_groups(sn["title"], sn.get("description", ""), allow_solo=handle in jyp_handles)
                if not groups:
                    continue
            v = to_video(it, ch, groups)
            store[v["id"]] = v

    for v in store.values():  # 分類規則改了也會套用到舊影片
        v["category"] = classify(v["title"])
        v.setdefault("upload_date", v["date"])  # 保留真正上片日
        v["date"] = event_date(v["title"], v["upload_date"])  # 標題有 261127 → 放實際播出日
    save_json(RESOLVED, cache)
    vids = sorted(store.values(), key=lambda v: (v["date"], v["time"]), reverse=True)
    save_json(VIDEOS, vids)
    print(f"YouTube：共 {len(vids)} 支，本次新增 {len(vids) - before} 支")


if __name__ == "__main__":
    main()
