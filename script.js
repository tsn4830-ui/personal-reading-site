const seedPapers = [
  {
    id: "paper-001",
    source: "RSS: NEJM",
    title: "Semaglutide and Cardiometabolic Outcomes in Obesity-Related Heart Failure",
    journal: "New England Journal of Medicine",
    year: 2026,
    topic: "心衰竭 / GLP-1",
    score: 94,
    oa: true,
    sfx: true,
    zotero: false,
    summary: "肥胖相關 HFpEF 病人的心代謝結果改善，適合放進門診衛教與藥物選擇筆記。",
    take: "先看族群與終點定義，再比較是否能外推到年長、多病共存患者。"
  },
  {
    id: "paper-002",
    source: "RSS: JAMA",
    title: "Blood Pressure Targets in Frail Older Adults With Chronic Kidney Disease",
    journal: "JAMA Internal Medicine",
    year: 2026,
    topic: "腎臟 / 老年醫學",
    score: 88,
    oa: false,
    sfx: true,
    zotero: true,
    summary: "探討 CKD 與衰弱族群的降壓目標，可能影響門診追蹤與跌倒風險評估。",
    take: "重點不是單一血壓數字，而是衰弱、姿勢性低血壓與腎功能變化的權衡。"
  },
  {
    id: "paper-003",
    source: "手動上傳",
    title: "Machine Learning Triage of Open Access Endocrinology Articles",
    journal: "Journal of Medical Internet Research",
    year: 2025,
    topic: "AI / 文獻管理",
    score: 83,
    oa: true,
    sfx: false,
    zotero: false,
    summary: "用簡單特徵預測醫師會不會閱讀某篇文章，可作為個人推薦排序的起點。",
    take: "可先用按讚、略過、收藏這三個訊號訓練個人化排序，不必一開始就做複雜模型。"
  },
  {
    id: "paper-004",
    source: "RSS: Annals",
    title: "Deprescribing Proton Pump Inhibitors in Hospital Discharge Planning",
    journal: "Annals of Internal Medicine",
    year: 2026,
    topic: "住院醫學 / 用藥安全",
    score: 71,
    oa: false,
    sfx: false,
    zotero: false,
    summary: "出院計畫中停用 PPI 的策略，適合整理成病房常用藥提醒。",
    take: "若沒有全文，先讀摘要與 supplementary，再透過 SFX 檢查院內訂閱。"
  }
];

const state = {
  papers: [],
  selectedId: null,
  filter: "all",
  search: "",
  generatedAt: "",
  dataErrors: [],
  settings: {
    keywords: "heart failure\nCKD\nosteoporosis\nGLP-1\nSGLT2 inhibitor\nfrailty",
    zoteroCollection: "Personal Reading",
    sfxUrl: "https://sfx.example.edu/sfx_local"
  }
};

const storageKey = "personal-reading-site-state";
const generatedDataPath = "data/papers.json";
const doiPattern = /\b10\.\d{4,9}\/[-._;()/:A-Z0-9]+\b/i;

async function loadGeneratedData() {
  try {
    const response = await fetch(`${generatedDataPath}?t=${Date.now()}`, { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    if (!Array.isArray(payload.papers)) throw new Error("Missing papers array");
    return {
      papers: payload.papers,
      generatedAt: payload.generatedAt || "",
      errors: payload.errors || []
    };
  } catch (error) {
    console.info("Using built-in sample papers:", error);
    return {
      papers: seedPapers,
      generatedAt: "",
      errors: [`前端未能載入 ${generatedDataPath}: ${error.message}`]
    };
  }
}

// serve.py 提供 /api/*；GitHub Pages 等靜態主機沒有後端，改讀 config/profile.json。
const hasBackend = ["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname);
const staticSiteMessage = "此為靜態網站，沒有後端，資料只保存在這個瀏覽器";

async function loadProfile() {
  const url = hasBackend ? "/api/profile" : `config/profile.json?t=${Date.now()}`;
  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    return (hasBackend ? payload.profile : payload) || null;
  } catch (error) {
    console.info("Profile unavailable; using browser settings:", error);
    return null;
  }
}

async function saveProfileSettings(settings) {
  if (!hasBackend) throw new Error(staticSiteMessage);
  const response = await fetch("/api/profile", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      keywords: settings.keywords,
      zotero_collection: settings.zoteroCollection,
      sfx_resolver: settings.sfxUrl
    })
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || `HTTP ${response.status}`);
  }
  return response.json();
}

function settingsFromProfile(profile) {
  return {
    keywords: (profile.keywords || []).join("\n"),
    zoteroCollection: profile.zotero_collection || "Personal Reading",
    sfxUrl: profile.sfx_resolver || ""
  };
}

function mergeSavedPapers(basePapers, savedPapers) {
  const savedById = new Map((savedPapers || []).map(paper => [paper.id, paper]));
  const merged = basePapers.map(paper => {
    const saved = savedById.get(paper.id);
    if (!saved) return paper;
    return {
      ...paper,
      interested: saved.interested,
      skipped: saved.skipped,
      zotero: saved.zotero,
      note: saved.note,
      score: saved.score ?? paper.score
    };
  });

  const baseIds = new Set(basePapers.map(paper => paper.id));
  const manualPapers = (savedPapers || []).filter(paper => (
    !baseIds.has(paper.id) && (paper.id.startsWith("upload-") || paper.source === "手動上傳")
  ));
  return [...manualPapers, ...merged];
}

async function loadState() {
  const generated = await loadGeneratedData();
  const saved = JSON.parse(localStorage.getItem(storageKey) || "{}");
  const profile = await loadProfile();
  state.papers = mergeSavedPapers(generated.papers, saved.papers);
  state.generatedAt = generated.generatedAt;
  state.dataErrors = generated.errors;
  const profileSettings = profile ? settingsFromProfile(profile) : {};
  // 有後端時 profile.json 是設定的唯一來源；靜態網站上它只是預設值，瀏覽器內儲存的設定優先。
  state.settings = hasBackend
    ? { ...state.settings, ...(saved.settings || {}), ...profileSettings }
    : { ...state.settings, ...profileSettings, ...(saved.settings || {}) };
  state.selectedId = saved.selectedId || null;
}

function saveState() {
  localStorage.setItem(storageKey, JSON.stringify({
    papers: state.papers,
    settings: state.settings,
    selectedId: state.selectedId
  }));
}

function byId(id) {
  return document.getElementById(id);
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, char => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#039;"
  })[char]);
}

function filteredPapers() {
  const query = state.search.trim().toLowerCase();
  return state.papers
    .filter(paper => {
      if (state.filter === "interested") return paper.interested || paper.score >= 80;
      if (state.filter === "fulltext") return paper.oa || paper.sfx;
      return true;
    })
    .filter(paper => {
      if (!query) return true;
      return [paper.title, paper.journal, paper.topic, paper.summary]
        .join(" ")
        .toLowerCase()
        .includes(query);
    })
    .sort((a, b) => Number(Boolean(b.interested)) - Number(Boolean(a.interested)) || b.score - a.score);
}

function paperCard(paper) {
  const selected = paper.id === state.selectedId ? " selected" : "";
  const liked = paper.interested ? " active" : "";
  const skipped = paper.skipped ? " active" : "";
  const saved = paper.zotero ? " active" : "";
  const availability = paper.oa ? "Open Access" : paper.sfx ? "SFX 館藏" : paper.sfxUrl ? "SFX 可查詢" : "待查全文";
  const warn = paper.oa || paper.sfx ? "" : " warn";
  const articleLink = paper.url ? `<a href="${escapeHtml(paper.url)}" target="_blank" rel="noreferrer">原文</a>` : "";
  const fullTextLink = paper.fullTextUrl ? `<a href="${escapeHtml(paper.fullTextUrl)}" target="_blank" rel="noreferrer">全文</a>` : "";
  const sfxLink = paper.sfxUrl ? `<a href="${escapeHtml(paper.sfxUrl)}" target="_blank" rel="noreferrer">SFX</a>` : "";

  return `
    <article class="paper-card${selected}" data-id="${paper.id}">
      <div class="paper-topline">
        <span class="source-pill">${escapeHtml(paper.source)}</span>
        <span class="status-pill${warn}">${availability}</span>
      </div>
      <h4 class="paper-title">${escapeHtml(paper.title)}</h4>
      <div class="paper-meta">
        <span>${escapeHtml(paper.journal)}</span>
        <span>${paper.year}</span>
        <span>${escapeHtml(paper.topic)}</span>
        <span>興趣分數 ${paper.score}</span>
      </div>
      <p class="paper-summary">${escapeHtml(paper.summary)}</p>
      <div class="paper-actions">
        <button class="${liked}" type="button" data-action="interest" data-id="${paper.id}">有興趣</button>
        <button class="${skipped}" type="button" data-action="skip" data-id="${paper.id}">略過</button>
        <button class="${saved}" type="button" data-action="zotero" data-id="${paper.id}">Zotero</button>
        <button type="button" data-action="read" data-id="${paper.id}">評讀</button>
        ${articleLink}
        ${fullTextLink}
        ${sfxLink}
      </div>
    </article>
  `;
}

function renderPapers() {
  byId("paperList").innerHTML = filteredPapers().map(paperCard).join("") || emptyMessage("沒有符合條件的文章。");
  const saved = state.papers.filter(paper => paper.zotero || paper.interested);
  byId("libraryList").innerHTML = saved.map(paperCard).join("") || emptyMessage("還沒有收藏。");
}

function emptyMessage(text) {
  return `<div class="reader-empty"><p>${escapeHtml(text)}</p></div>`;
}

function renderReader() {
  const paper = state.papers.find(item => item.id === state.selectedId);
  const panel = byId("readerPanel");
  const empty = byId("readerEmpty");
  if (!paper) {
    panel.classList.add("hidden");
    empty.classList.remove("hidden");
    return;
  }

  empty.classList.add("hidden");
  panel.classList.remove("hidden");
  panel.innerHTML = `
    <div class="status-row">
      <span class="source-pill">${escapeHtml(paper.source)}</span>
      <span class="status-pill">${paper.oa ? "OA 全文可下載" : paper.sfx ? "院內館藏可取" : paper.sfxUrl ? "可送 SFX 查詢" : "需要人工查詢"}</span>
      <span class="source-pill">${paper.zotero ? "已在 Zotero" : "未收藏"}</span>
    </div>
    <div class="reader-section">
      <h3>${escapeHtml(paper.title)}</h3>
      <p class="paper-meta">${escapeHtml(paper.journal)} · ${paper.year} · ${escapeHtml(paper.topic)}</p>
    </div>
    <div class="reader-section">
      <h4>為什麼推薦</h4>
      <p>${escapeHtml(paper.summary)}</p>
    </div>
    <div class="reader-section">
      <h4>評讀切入點</h4>
      <p>${escapeHtml(paper.take)}</p>
    </div>
    <div class="reader-section">
      <h4>外部連結</h4>
      <p>${paper.url ? `<a href="${escapeHtml(paper.url)}" target="_blank" rel="noreferrer">原文頁面</a>` : "沒有原文 URL"}${paper.fullTextUrl ? ` · <a href="${escapeHtml(paper.fullTextUrl)}" target="_blank" rel="noreferrer">全文</a>` : ""}${paper.doi ? ` · DOI ${escapeHtml(paper.doi)}` : ""}${paper.sfxUrl ? ` · <a href="${escapeHtml(paper.sfxUrl)}" target="_blank" rel="noreferrer">SFX 查詢</a>` : ""}</p>
    </div>
    <div class="reader-section">
      <h4>全文狀態</h4>
      <p>${paper.oa ? "已標示為 Open Access" : "尚未確認 Open Access"}${paper.oaEvidence ? ` · ${escapeHtml(paper.oaEvidence)}` : ""}</p>
    </div>
    <div class="reader-section">
      <h4>我的筆記</h4>
      <textarea data-note-id="${paper.id}" placeholder="寫下臨床用途、研究限制、下次要追的問題">${escapeHtml(paper.note || "")}</textarea>
    </div>
  `;
}

function renderMetrics() {
  const interested = state.papers.filter(paper => paper.interested || paper.score >= 80).length;
  const fullText = state.papers.filter(paper => paper.oa || paper.sfx).length;
  const zotero = state.papers.filter(paper => paper.zotero).length;
  const sfx = state.papers.filter(paper => paper.sfx).length;

  byId("rssCount").textContent = `${state.papers.filter(paper => paper.source.includes("RSS")).length} 篇`;
  byId("zoteroCount").textContent = `${zotero} 收藏`;
  byId("oaCount").textContent = `${state.papers.filter(paper => paper.oa).length} 可下載`;
  byId("sfxCount").textContent = `${sfx} 命中`;
  byId("interestCount").textContent = interested;
  byId("reviewCount").textContent = state.papers.filter(paper => !paper.skipped).length;
  byId("fullTextCount").textContent = fullText;

  const status = byId("dataStatus");
  status.classList.toggle("has-error", state.dataErrors.length > 0);
  if (state.dataErrors.length) {
    status.textContent = `資料來源警告：${state.dataErrors.join("；")}`;
  } else if (state.generatedAt) {
    status.textContent = `更新時間：${new Date(state.generatedAt).toLocaleString("zh-TW")}`;
  } else {
    status.textContent = "使用內建示範資料";
  }
}

function renderSettings() {
  if (document.activeElement === byId("keywordInput") || document.activeElement === byId("zoteroInput") || document.activeElement === byId("sfxInput")) {
    return;
  }
  byId("keywordInput").value = state.settings.keywords;
  byId("zoteroInput").value = state.settings.zoteroCollection;
  byId("sfxInput").value = state.settings.sfxUrl;
}

function renderAll() {
  renderPapers();
  renderReader();
  renderMetrics();
  renderSettings();
}

function mutatePaper(id, updater) {
  state.papers = state.papers.map(paper => paper.id === id ? updater({ ...paper }) : paper);
  saveState();
  renderAll();
}

function addSimulatedPaper() {
  loadGeneratedData().then(generated => {
    state.papers = mergeSavedPapers(generated.papers, state.papers);
    state.generatedAt = generated.generatedAt;
    state.dataErrors = generated.errors;
    state.selectedId = state.papers[0]?.id || null;
    saveState();
    renderAll();
  });
}

function handleUpload(file) {
  const reader = new FileReader();
  reader.onload = () => {
    const content = String(reader.result || "");
    const title = content.match(/(?:TI  -|title\s*=|#)\s*["{]?(.+?)["}]?$/im)?.[1]?.trim() || file.name.replace(/\.[^.]+$/, "");
    const paper = {
      id: `upload-${Date.now()}`,
      source: "手動上傳",
      title,
      journal: "Uploaded Article",
      year: 2026,
      topic: "待分類",
      score: 80,
      oa: false,
      sfx: false,
      zotero: false,
      summary: content.slice(0, 180) || "已建立本機待讀項目。",
      take: "下一步可用 DOI 解析補 metadata，並檢查 Open Access / SFX 全文。"
    };
    state.papers = [paper, ...state.papers];
    state.selectedId = paper.id;
    saveState();
    byId("uploadPreview").innerHTML = paperCard(paper);
    renderAll();
  };
  reader.readAsText(file);
}

function buildManualPaper(value) {
  const trimmed = value.trim();
  const doi = trimmed.match(doiPattern)?.[0]?.replace(/\.$/, "") || "";
  const isUrl = /^https?:\/\//i.test(trimmed);
  const title = doi ? `待整理 DOI: ${doi}` : isUrl ? `待整理文章: ${trimmed}` : trimmed;
  return {
    id: `upload-${Date.now()}`,
    source: "手動上傳",
    title,
    journal: "待補 metadata",
    year: new Date().getFullYear(),
    published: new Date().toISOString().slice(0, 10),
    topic: "待分類",
    score: 78,
    oa: false,
    sfx: false,
    sfxUrl: doi ? `${state.settings.sfxUrl}?sid=reading-site&id=doi:${encodeURIComponent(doi)}` : "",
    fullTextUrl: "",
    oaEvidence: "",
    doi,
    url: isUrl ? trimmed : "",
    zotero: false,
    summary: "已加入待讀。下一步可用 DOI 解析補上期刊、摘要、OA 全文與 Zotero metadata。",
    take: "先確認這篇是否符合目前關鍵字；若值得讀，再補上正式書目資料。"
  };
}

async function queueManualItem(value) {
  if (!hasBackend) throw new Error(staticSiteMessage);
  const response = await fetch("/api/manual-items", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ value })
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || `HTTP ${response.status}`);
  }
  return response.json();
}

async function quickAddArticle(value) {
  const trimmed = value.trim();
  if (!trimmed) return;
  const paper = buildManualPaper(trimmed);
  let queued = false;
  try {
    await queueManualItem(trimmed);
    queued = true;
  } catch (error) {
    console.info("Manual queue API unavailable; keeping item in browser state:", error);
  }
  paper.summary = queued
    ? "已加入後端手動佇列。下次 daily update 會嘗試補上 PubMed metadata、abstract、OA 全文與 Zotero 匯入資料。"
    : paper.summary;
  state.papers = [paper, ...state.papers];
  state.selectedId = paper.id;
  saveState();
  byId("uploadPreview").innerHTML = paperCard(paper);
  renderAll();
}

function bindEvents() {
  document.body.addEventListener("click", event => {
    const button = event.target.closest("button");
    const card = event.target.closest(".paper-card");

    if (card && !button) {
      state.selectedId = card.dataset.id;
      saveState();
      renderAll();
      return;
    }

    if (!button) return;

    if (button.classList.contains("nav-item")) {
      document.querySelectorAll(".nav-item").forEach(item => item.classList.remove("active"));
      button.classList.add("active");
      document.querySelectorAll(".view").forEach(view => view.classList.remove("active-view"));
      byId(`${button.dataset.view}View`).classList.add("active-view");
      byId("viewTitle").textContent = {
        today: "今日論文清單",
        library: "我的收藏庫",
        upload: "文章上傳",
        settings: "來源與自動化設定"
      }[button.dataset.view];
      return;
    }

    if (button.classList.contains("filter-tab")) {
      state.filter = button.dataset.filter;
      document.querySelectorAll(".filter-tab").forEach(item => item.classList.remove("active"));
      button.classList.add("active");
      renderPapers();
      return;
    }

    const id = button.dataset.id;
    if (button.dataset.action === "read") {
      state.selectedId = id;
      saveState();
      renderAll();
    }
    if (button.dataset.action === "interest") mutatePaper(id, paper => ({ ...paper, interested: !paper.interested, skipped: false, score: Math.min(100, paper.score + 4) }));
    if (button.dataset.action === "skip") mutatePaper(id, paper => ({ ...paper, skipped: !paper.skipped, interested: false, score: Math.max(0, paper.score - 8) }));
    if (button.dataset.action === "zotero") mutatePaper(id, paper => ({ ...paper, zotero: !paper.zotero }));
  });

  byId("searchInput").addEventListener("input", event => {
    state.search = event.target.value;
    renderPapers();
  });

  byId("refreshBtn").addEventListener("click", addSimulatedPaper);

  byId("uploadInput").addEventListener("change", event => {
    const file = event.target.files?.[0];
    if (file) handleUpload(file);
  });

  byId("quickAddBtn").addEventListener("click", async () => {
    await quickAddArticle(byId("quickAddInput").value);
    byId("quickAddInput").value = "";
  });

  byId("quickAddInput").addEventListener("keydown", event => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    byId("quickAddBtn").click();
  });

  byId("readerPanel").addEventListener("input", event => {
    const noteId = event.target.dataset.noteId;
    if (!noteId) return;
    state.papers = state.papers.map(paper => (
      paper.id === noteId ? { ...paper, note: event.target.value } : paper
    ));
    saveState();
  });

  byId("saveSettingsBtn").addEventListener("click", async () => {
    state.settings = {
      keywords: byId("keywordInput").value,
      zoteroCollection: byId("zoteroInput").value,
      sfxUrl: byId("sfxInput").value
    };
    try {
      await saveProfileSettings(state.settings);
      state.dataErrors = state.dataErrors.filter(error => !error.startsWith("設定儲存"));
    } catch (error) {
      state.dataErrors = [`設定儲存未寫入 profile.json：${error.message}`, ...state.dataErrors.filter(item => !item.startsWith("設定儲存"))];
    }
    saveState();
    renderAll();
  });

  byId("exportBtn").addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(state.papers.filter(paper => paper.zotero || paper.interested), null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "reading-library.json";
    link.click();
    URL.revokeObjectURL(url);
  });
}

loadState().then(() => {
  bindEvents();
  renderAll();
});
