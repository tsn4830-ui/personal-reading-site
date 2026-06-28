# Quickstart

## 1. Demo mode

The checked-in profile starts in demo mode:

```json
"mode": "demo"
```

Demo mode only reads `samples/sample-rss.xml`, so it runs without internet access:

```bash
/bin/sh tools/daily_update.sh
python3 serve.py
```

Open `http://localhost:4173`.

## 2. Live PubMed mode

Edit `config/profile.json`:

```json
"mode": "live",
"presets": [
  "cardiorenal_metabolic",
  "geriatrics_bone"
]
```

Optional: add your own query:

```json
"custom_pubmed_queries": [
  {
    "name": "My topic",
    "query": "(diabetes) AND (frailty)",
    "max_results": 20,
    "include_abstracts": true
  }
]
```

Then run:

```bash
/bin/sh tools/daily_update.sh
```

You can also edit keywords, Zotero collection, and SFX resolver from the web UI when the site is opened through `python3 serve.py`; those settings are written to `config/profile.json`.

## 3. Add one paper manually

From the web UI, start the local server and paste a DOI or URL on the upload page:

```bash
python3 serve.py
```

The server writes the item to `data/manual_items.json`.

From the command line:

```bash
python3 tools/add_article.py 10.1000/example-doi
/bin/sh tools/daily_update.sh
```

Manual items are stored in `data/manual_items.json`.

## 4. Zotero import

After update, import this file into Zotero:

```text
data/papers.ris
```

## 5. Key files

- `config/profile.json`: personal preferences.
- `config/presets.json`: reusable PubMed query groups.
- `config/sources.json`: generated runtime config.
- `data/papers.json`: site data loaded by the frontend.
- `data/papers.ris`: Zotero import file.
