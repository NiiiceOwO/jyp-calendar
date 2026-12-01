"""共用工具：讀設定、分類影片、判斷團體。時間一律用台北時間 (Asia/Taipei)。"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
DATA = ROOT / "docs" / "data"
RAW = ROOT / "raw"
TPE = ZoneInfo("Asia/Taipei")


def load_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


ARTISTS = load_json(CONFIG / "artists.json")
CATS = load_json(CONFIG / "categories.json")


def _pattern(keyword):
    """英數字關鍵字用字邊界比對（避免 Log 對到 Blog）；韓/日文直接包含比對。"""
    esc = re.escape(keyword)
    if re.fullmatch(r"[\x20-\x7e]+", keyword):
        pre = r"(?<![A-Za-z0-9])" if keyword[0].isalnum() else ""
        post = r"(?![A-Za-z0-9])" if keyword[-1].isalnum() else ""
        return re.compile(pre + esc + post, re.IGNORECASE)
    return re.compile(esc)


_CAT_RULES = [(c["id"], [_pattern(k) for k in c["keywords"]]) for c in CATS["categories"]]
_GROUP_RULES = [
    (g["id"], [_pattern(k) for k in g["keywords"]], [_pattern(k) for k in g.get("solo_keywords", [])])
    for g in ARTISTS["groups"]
]


_HASHTAG = re.compile(r"(?<!\[)#[^\s#\]]+")  # 「[#2026MAMA]」這種括號裡的當正文，保留


def classify(title, description=""):
    # hashtag 不算數：「#런닝맨」只是標籤，不代表這支是節目本身
    text = _HASHTAG.sub(" ", f"{title}\n{description[:300]}")
    for cid, pats in _CAT_RULES:
        if any(p.search(text) for p in pats):
            return cid
    if title.count("#") >= 2 or "| #" in title:  # 標題一堆 hashtag 的通常是 Shorts
        return "shorts"
    return "other"


_YYMMDD = re.compile(r"(?<!\d)(\d{2})(\d{2})(\d{2})(?![\d번])")  # 「261109번」是歌曲編號不是日期


def event_date(title, upload_date):
    """標題裡有 261127 這種日期碼（實際播出日）就用它，否則用上片日。只接受上片前 60 天內。"""
    up = datetime.strptime(upload_date, "%Y-%m-%d")
    for m in _YYMMDD.finditer(title):
        try:
            d = datetime(2000 + int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            continue
        if 0 <= (up - d).days <= 60:
            return d.strftime("%Y-%m-%d")
    return upload_date


_NOT = re.compile(r"[\w.]+\s*(?:이|가)?\s*아니(?:고|에요|야|라|죠|지만|ㅋ)?|[\w.]+\s*じゃない")


def match_groups(title, description="", allow_solo=False):
    """回傳影片標題提到的團體 id 清單。allow_solo=True 時也比對成員名（只用在 JYP 自家頻道，避免誤判）。"""
    title = _NOT.sub(" ", title)  # 「(ITZY 아니고)」＝不是 ITZY，不能算
    text = f"{title}\n{_NOT.sub(' ', description[:300])}"
    hits = []
    for gid, pats, solo in _GROUP_RULES:
        if any(p.search(text) for p in pats) or (allow_solo and any(p.search(title) for p in solo)):
            hits.append(gid)
    return hits


def to_tpe(iso_utc):
    dt = datetime.fromisoformat(iso_utc.replace("Z", "+00:00"))
    return dt.astimezone(TPE)


def now_tpe():
    return datetime.now(timezone.utc).astimezone(TPE)
