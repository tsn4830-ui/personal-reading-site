# 個人讀書小站

這是一個本機可跑的論文閱讀工作台雛形，目標是把原本零散的論文 RSS、個人興趣排序、Zotero 收藏、Open Access / SFX 全文狀態與手動文章上傳整合在同一個介面。

## 目前功能

- 今日論文清單：以興趣分數排序，支援搜尋與篩選。
- 個人化回饋：按「有興趣」會提高排序，按「略過」會降低排序。
- 評讀面板：每篇文章都有推薦理由、評讀切入點與本機筆記。
- 收藏庫：顯示已標記 Zotero 或有興趣的文章，並可匯出 JSON。
- 文章上傳：可上傳 `.txt`、`.ris`、`.bib`、`.json`、`.md` 建立待讀項目。
- 快速加入：可貼 DOI 或文章 URL；透過 `python3 serve.py` 開站時會寫入後端 `data/manual_items.json`，直接開 HTML 時則保存在瀏覽器。
- 來源設定：透過本機 API 讀寫 `config/profile.json`，保留 RSS 關鍵字、Zotero collection 與 SFX resolver 設定。
- 資料管線：`tools/fetch_papers.py` 會讀取 RSS 或本機 XML，產生 `data/papers.json` 給前端載入。
- Zotero 匯入：`tools/export_ris.py` 會把目前清單輸出成 RIS。
- 手動佇列：`tools/add_article.py` 可把 DOI、PMID、URL 或標題加入 `data/manual_items.json`，每日更新時一起整理。
- 個人設定：`config/profile.json` 管理關鍵字、主題 preset、SFX、Unpaywall；`tools/configure.py` 會產生 `config/sources.json`。

## 啟動

快速流程可看 `QUICKSTART.md`。

在這個資料夾執行：

```bash
python3 serve.py
```

然後開啟：

```text
http://localhost:4173
```

也可以直接用瀏覽器開啟 `index.html`，但快速加入與來源設定只會保存在瀏覽器，無法寫入 `data/manual_items.json` 或 `config/profile.json`。

## 更新論文清單

編輯 `config/profile.json`。預設是 `mode: "demo"`，只跑本機 sample RSS；改成 `mode: "live"` 後會把 `presets` 展開成 PubMed queries。接著執行：

```bash
/bin/sh tools/daily_update.sh
```

`daily_update.sh` 會依序執行 `tools/configure.py`、`tools/fetch_papers.py`、`tools/export_ris.py --only-interesting`。產出的 `data/papers.json` 會被前端優先載入。若用瀏覽器直接開 `index.html` 而不是透過 `serve.py`，瀏覽器可能阻擋讀取 JSON；這時前端會退回內建示範資料。

可用的 preset 在 `config/presets.json`：

- `cardiorenal_metabolic`
- `geriatrics_bone`
- `hospital_medicine`

要產生 Zotero 可匯入的 RIS：

```bash
python3 tools/export_ris.py --only-interesting
```

輸出位置是 `data/papers.ris`。

要從命令列加入一篇外面看到的文章：

```bash
python3 tools/add_article.py 10.1000/example-doi
```

支援 DOI、PMID、URL 或純標題。若是 DOI/PMID，下一次 `daily_update.sh` 會嘗試用 PubMed 補 metadata 和 abstract；離線或查不到時仍會保留待整理項目。

若小站是用 `python3 serve.py` 開啟，也可以在網頁「文章上傳」頁直接貼 DOI/URL；server 會透過 `/api/manual-items` 寫入同一個手動佇列。

`pubmed_queries` 範例：

```json
{
  "name": "HF and SGLT2i",
  "query": "(heart failure) AND (SGLT2 inhibitor)",
  "max_results": 20
}
```

PubMed 查詢會使用 NCBI ESearch / ESummary / EFetch，補 PMID、期刊、年份、DOI、abstract、SFX 與全文狀態。

每日更新可以先用 macOS `crontab -e` 加一行：

```cron
30 7 * * * /bin/sh /Users/tsengshih-ting/claude/personal-reading-site/tools/daily_update.sh
```

這會每天早上 07:30 重新產生 `data/papers.json`。

## 資料欄位

- `oa`: 已知 Open Access 或可自由取得全文。
- `fullTextUrl`: Unpaywall 或其他來源提供的全文連結。
- `oaEvidence`: OA 判斷來源，例如 Unpaywall 狀態或 RSS 文字推測。
- `sfx`: 已確認院內館藏命中。現在尚未接真實 SFX 檢查，所以預設是 `false`。
- `sfxUrl`: 可送到 SFX resolver 查詢的連結。
- `zotero`: 使用者在前端標記的收藏狀態；目前保存在瀏覽器 `localStorage`。

## 下一步

- 接 PubMed / journal RSS 真實來源。
- 用 DOI 查 Crossref / PubMed metadata。
- 接 Unpaywall 檢查 Open Access 全文。
- 接 Zotero API 或 Zotero local connector 匯入收藏。
- 接學校 SFX resolver 查院內全文。
- 加入每日排程與後端資料庫，讓清單自動更新。
