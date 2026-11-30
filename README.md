# JYP 物料行事曆

整理 TWICE、Stray Kids、ITZY、NMIXX、DAY6、Xdinary Heroes、NEXZ 的行程和官方影片，用年曆、月曆、日曆查看。製作：妮絲

## 運作方式
- `scraper/jyp_schedule.py`：抓各團官網的行程（未來日程）
- `scraper/youtube.py`：抓團體、JYP、電視台、廣播頻道的新影片，並自動分類
- `scraper/build.py`：把影片接到對應那天的行程上，產生 `docs/data/events.json`
- `.github/workflows/update.yml`：每 2 小時自動跑一次上面三個步驟
- `docs/index.html`：網頁本體（GitHub Pages）

## 第一次設定（約 20 分鐘，用電腦）
1. **GitHub**：註冊帳號 → 右上「+」→ New repository → 名稱填 `jyp-calendar`，選 Public → Create
2. **上傳檔案**：在 repo 頁面按「uploading an existing file」，把整個資料夾的內容拖進去 → Commit
   - `.github` 資料夾的名稱是點開頭，有些電腦會把它隱藏，要確認它有一起上傳
3. **YouTube API key**：
   - 到 console.cloud.google.com → 建立專案
   - 搜尋「YouTube Data API v3」→ 啟用
   - 憑證 → 建立憑證 → API 金鑰 → 複製
4. **把 key 放進 GitHub**：repo → Settings → Secrets and variables → Actions → New repository secret
   - Name：`YT_API_KEY`
   - Secret：貼上剛才的 key
5. **開啟網頁**：Settings → Pages → Branch 選 `main`、資料夾選 `/docs` → Save
6. **第一次執行**：Actions → 「自動更新行程與物料」→ Run workflow → `yt_pages` 填 `10`（先補舊影片）
7. 網址會是 `https://你的帳號.github.io/jyp-calendar/`，手機可以「加入主畫面」，用起來像 app

## 新增團體
在 `config/artists.json` 的 `groups` 加一筆資料，存檔後下次自動更新就會出現。

## 調整分類
修改 `config/categories.json` 的關鍵字。比對順序由上往下，先比對到的分類優先。
