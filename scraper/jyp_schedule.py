"""抓 JYP 各團官網的行程（未來日程最準的來源）。

官網行事曆是網頁載入後才用 JavaScript 去拿資料，所以用 Playwright 開一個看不見的瀏覽器，
把頁面背後拿到的資料（JSON）全部攔下來。
第一次執行會把原始資料存到 raw/schedule/，用來確認官網真正的資料格式；
之後若官網改版，只要調整 parse_payload() 即可。
"""
import hashlib
import re
import sys

from playwright.sync_api import sync_playwright

from common import ARTISTS, CATS, DATA, RAW, load_json, now_tpe, save_json

OUT = DATA / "schedule.json"
MONTHS_AHEAD = 3
DATE_RE = re.compile(r"(20\d{2})[-./]?(\d{2})[-./]?(\d{2})")
TITLE_KEYS = ("title", "subject", "name", "schedule_title", "scheduletitle", "contents", "content", "sc_title")
DATE_KEYS = ("date", "sdate", "start", "startdate", "schedule_date", "scheduledate", "day", "sc_date", "regdate")
CAT_KEYS = ("category", "type", "gubun", "kind", "cate", "sc_type")
TIME_KEYS = ("time", "stime", "starttime", "schedule_time")


def _pick(obj, keys):
    low = {k.lower(): v for k, v in obj.items()}
    for k in keys:
        if k in low and low[k] not in (None, ""):
            return low[k]
    return None


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def parse_payload(payload, group_id):
    """從任意 JSON 結構裡找出「有日期＋有標題」的物件，當成一筆行程。"""
    cmap = CATS["schedule_category_map"]
    for obj in _walk(payload):
        d = _pick(obj, DATE_KEYS)
        t = _pick(obj, TITLE_KEYS)
        if not d or not t or not isinstance(t, str):
            continue
        m = DATE_RE.search(str(d))
        if not m:
            continue
        date = f"{m[1]}-{m[2]}-{m[3]}"
        raw_cat = str(_pick(obj, CAT_KEYS) or "")
        cat = next((v for k, v in cmap.items() if not k.startswith("_") and k.lower() in raw_cat.lower()), "other")
        tm = _pick(obj, TIME_KEYS)
        tm = re.search(r"\d{1,2}:\d{2}", str(tm)) if tm else None
        title = re.sub(r"<[^>]+>", " ", t).strip()
        yield {
            "id": f"sch_{group_id}_{date}_{hashlib.md5(title.encode()).hexdigest()[:8]}",
            "source": "official_schedule",
            "date": date,
            "time": tm[0] if tm else None,  # 官網時間通常是韓國時間 (KST)
            "time_zone": "KST",
            "groups": [group_id],
            "category": cat,
            "official_category": raw_cat or None,
            "title": title,
            "url": None,
        }


def scrape_group(page, group):
    captured = []

    def on_response(resp):
        ctype = resp.headers.get("content-type", "")
        if resp.request.resource_type in ("xhr", "fetch") or "json" in ctype:
            try:
                captured.append({"url": resp.url, "body": resp.json()})
            except Exception:
                pass

    page.on("response", on_response)
    page.goto(group["schedule_url"], wait_until="networkidle", timeout=60000)
    # 往後翻幾個月，讓網頁去拿未來月份的資料
    for _ in range(MONTHS_AHEAD):
        btn = page.locator("[class*=next], button:has-text('>'), a:has-text('NEXT')").first
        if btn.count() == 0:
            break
        try:
            btn.click(timeout=5000)
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            break
    page.remove_listener("response", on_response)

    save_json(RAW / "schedule" / f"{group['id']}.json", captured)
    items = []
    for c in captured:
        items.extend(parse_payload(c["body"], group["id"]))
    if not items:
        # 備案：資料直接寫在 HTML 裡的情況，存下來給人工檢查
        (RAW / "schedule" / f"{group['id']}.html").write_text(page.content(), encoding="utf-8")
    return items


def main():
    old = {e["id"]: e for e in load_json(OUT, [])}
    found = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for g in ARTISTS["groups"]:
            page = browser.new_page(locale="ko-KR")
            try:
                items = scrape_group(page, g)
                print(f"{g['name_zh']}：官網行程 {len(items)} 筆")
                for it in items:
                    found[it["id"]] = it
            except Exception as e:
                print(f"[錯誤] {g['name_zh']} 官網抓取失敗：{e}", file=sys.stderr)
            finally:
                page.close()
        browser.close()
    old.update(found)  # 舊行程保留（官網通常只顯示當月，過去的不要弄丟）
    save_json(OUT, sorted(old.values(), key=lambda e: e["date"]))
    save_json(DATA / "schedule_meta.json", {"checked_at": now_tpe().isoformat()})


if __name__ == "__main__":
    main()
