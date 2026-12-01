# JYP 物料行事曆 — 專案交接（給 Claude Code）

擁有者：妮絲（Eunice）｜最後更新：2026-12-01 12:00（台北時間）

## 和妮絲合作的方式
- 用繁體中文回答，條列清楚；專業英文術語和縮寫保持原文
- 她不是工程師：用白話和比喻解釋
- 重要的開發動作（改架構、刪檔案、push）先列出計畫，等她確認再做
- 沒把握或有更好的做法時，先上網查，再直接提出建議
- 時間一律用台北時間（Asia/Taipei, UTC+8）；用到日期前先用 `date` 確認
- 署名、檔名、對外內容用「妮絲」

## 專案目標
用網頁／app 整理 JYP 藝人的行程和官方物料（影片），以年曆、月曆、日曆顯示。
- 追蹤團體：TWICE、Stray Kids、ITZY、NMIXX、DAY6、Xdinary Heroes、NEXZ（之後要能輕鬆新增）
- 物料種類：音放、廣播、慶典、節目、演唱會、見面會、官方花絮、MV、預告、練習室、直拍、頒獎／年末、發行、生日／紀念日
- 未來的行程先顯示「待上片」，時間到了、有影片之後自動補上連結
- 要有團體和物料種類兩個下拉選單，加上搜尋
- 新物料自動更新
- 手機和電腦都會用；介面中韓並列（她在練韓文），覺得太亂再調整

她已確認的需求：
- 影片來源包含電視台／廣播官方頻道（M2、KBS Kpop、MBCkpop、SBS KPOP、1theK 等）
- 包含日本活動（TWICE JAPAN、Stray Kids JAPAN 等頻道）
- 包含成員個人／solo 活動

## 架構
```
GitHub Actions（每 2 小時）
 ├─ scraper/jyp_schedule.py  → 官網行程   → docs/data/schedule.json（原始資料存在 raw/schedule/）
 ├─ scraper/youtube.py       → YouTube 影片 → docs/data/videos.json
 └─ scraper/build.py         → 合併、配對  → docs/data/events.json
docs/index.html（GitHub Pages）讀 events.json，畫年曆、月曆、日曆
```
- `config/artists.json`：團體設定（顏色、jype_group_id、YouTube handle、比對用關鍵字、成員名）
- `config/categories.json`：分類和標題關鍵字。由上往下比對，先中先贏；英數關鍵字用字邊界比對
- 配對規則（build.py）：影片在行程的同一天或隔天上傳，而且同團、同分類，就掛到那筆行程底下

## 重要發現：JYP 官網行程 API（2026-11-30 已實測）
- 共用接口：`GET https://twice.jype.com/api/schedules?groupId=<id>&startDate=<UTC ISO>&endDate=<UTC ISO>`
- 團體編號（`/api/groups/<key>` 查到的）：twice 9、straykids 10、itzy 11、nmixx 14、day6 8、xdinaryheroes 13、nexz 34、J.Y. Park 2
- 回傳 `{"schedules":[...]}`，欄位：`id, title, body, category(SHOW/EVENT/RELEASE/ANNIVERSARY/ETC), isAllDay, scheduledAt(+09:00), scheduledDate(可能是 null), location, artists[{name}]`
- `scheduledDate` 常常是 null，要用 `scheduledAt` 換算日期（程式已處理，統一換成台北時間）
- 注意：TWICE 在官網 2026 年的行程是 0 筆，官網似乎沒在更新她們的行程。TWICE 要靠 YouTube 或其他來源補（待討論）
- 其他團的資料很完整，例如 ITZY 約 294 筆、DAY6 131 筆、NMIXX 77 筆（2026-01 到 2027-03）

## 目前進度
- [x] 程式全部寫好，分類器和合併邏輯都測試過
- [x] 範例預覽頁：https://claude.ai/artifact/87sa919Y1ff5FbcfaSQEnd
- [x] GitHub 帳號 NiiiceOwO、repo `jyp-calendar`（Public）已建立
- [x] 已上傳第一版：config、docs、scraper、README.md、requirements.txt
- [x] 重新上傳更新版（jyp_schedule.py 改成直接打 API；artists.json 加 jype_group_id；categories.json 加發行、生日／紀念日，並調整順序；requirements.txt 拿掉 playwright；index.html 顯示成員和地點）
- [x] 建立 `.github/workflows/update.yml`。網頁上傳會略過點開頭的資料夾，要用 git push 或在網頁上「Create new file」建立
- [x] 申請 YouTube Data API v3 key，設成 repo secret `YT_API_KEY`
- [x] Settings → Pages：選 main 分支、/docs 資料夾
- [x] 手動跑一次 workflow（12/01 第一次：官網 202 筆 OK；YouTube 因單一頻道 404 整支中斷，已改成跳過出錯頻道），`yt_pages=10` 先補舊影片
- [x] 核對 YouTube handle：artists.json 裡標 `verify:true` 的都是推測的，第一次執行的 log 會列出找不到的
- [ ] 看實際資料調整分類關鍵字

## 12/01 下午更新
- 頻道全部核對過（XH=@xdinaryheroesofficial、SKZ JAPAN=@StrayKidsJapanOfficial、Mnet=@Mnet、dingo=@dingomusic）；廣播：@idolradio、@radiombc、@SBS_Radio、@KBS_CoolFM
- 分類新增「短影音 shorts」（標題 2 個以上 # 或「| #」）；youtube.py 每次會用新規則重新分類舊影片
- scraper/yt_search.py：每日一次搜尋團名補外部頻道影片（訂閱>=10萬、標題/頻道要有韓日文、排除 reaction/#fyp），source=youtube_search，網頁標「其他頻道」
- docs/data/external_channels.json：外部頻道出現次數，妮絲說「飯糰 外部頻道」就列給她挑要不要加進正式清單
- 妮絲看到已知頻道會直接丟 @handle，確認官方後加入 artists.json shared_channels
- 待辦：日文標題（JAPAN 頻道）多落在「其他」，要補日文分類關鍵字

## 待解決／想法
- TWICE 的未來行程來源（官網是空的）：可以考慮官方 X、Weverse、fans.jype.com（API 回傳的 fansKey 有提示）
- 年末頒獎季（12 月）的行程很多，可以順便驗證分類準不準
- 之後可以做成 PWA，加到手機主畫面

## 在本機跑
```bash
pip install -r requirements.txt
python scraper/jyp_schedule.py          # 不需要 key
YT_API_KEY=xxx python scraper/youtube.py
python scraper/build.py
cd docs && python -m http.server        # 打開 http://localhost:8000
```
