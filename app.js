/* Fathom. Playground UI. No framework, no build step. */

const state = {
  baseUrl: "",
  apiKey: "",
  protocol: "auto",
  models: [],
  running: false,
  lang: "id",
  jobId: null,
  order: [],
  logs: {},
  search: "",
  history: { endpoints: [], checks: [] },
  activeKey: null,
};

const $ = (id) => document.getElementById(id);
const el = (tag, attrs, text) => {
  const node = document.createElement(tag);
  if (attrs) for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text != null) node.textContent = text;
  return node;
};

/* ------------------------------------------------------------ strings */

const S = {
  id: {
    load: "Muat model",
    loading: "Memuat...",
    checking: "Memeriksa...",
    selectAll: "Pilih semua",
    clear: "Kosongkan",
    add: "Tambah",
    manualLabel: "Nama model manual",
    modelsMeta: (n) => n + " model",
    chosenMeta: (n, c) => c + "/" + n + " dipilih",
    errBase: "Gunakan URL HTTPS (HTTP hanya untuk localhost), tanpa kredensial, kueri, atau fragmen.",
    errKey: "Isi kunci API untuk endpoint ini.",
    errLocal: "Server Fathom lokal tidak menjawab.",
    errModels: "Daftar model gagal dimuat.",
    errHttp: (c) => "Server balas HTTP " + c + ".",
    listEmpty: "Endpoint ini tidak mengembalikan daftar model.",
    emptyHint: "Muat daftar model atau masukkan nama secara manual.",
    manualProvider: "Dimasukkan manual",
    searchPh: "Cari model...",
    searchNone: "Tidak ada model yang cocok.",
    historyTitle: "Riwayat pemeriksaan",
    histEndpoints: "Endpoint terakhir",
    histChecks: "Model sudah dicek",
    histClear: "Hapus riwayat",
    histEmpty: "Belum ada pemeriksaan. Jalankan cek model dulu.",
    latency: (ms) => ms + " ms latensi",
    tpsLabel: (n) => n + " token/detik",
    welcomeTitle: "Periksa perilaku endpoint",
    limit: "Hasil menunjukkan perilaku yang teramati, bukan bukti identitas model. Pemeriksaan mengirim beberapa permintaan dan dapat memakai kuota.",
    endpointLabel: "Endpoint pengujian",
    disconnected: "Belum terhubung",
    logTitle: "Proses dan hasil",
    auto: "Deteksi otomatis",
    light: "Gunakan tema terang", dark: "Gunakan tema gelap",
    serverNote: "Catatan dari server",
    verdict: {
      "NO CONTRADICTION": "Tanpa kontradiksi kuat",
      "LIKELY MISMATCH": "Indikasi ketidaksesuaian",
      SUSPICIOUS: "Mencurigakan",
      INCONCLUSIVE: "Belum bisa dinilai",
    },
    mark: { pass: "lolos", fail: "gagal", skip: "dilewati" },
    probeName: {
      shape: "Bentuk respons",
      echo: "Nama model di respons",
      identity: "Model yang mengaku",
      tools: "Function calling",
      tokenizer: "Sidik tokenizer",
      speed: "Latensi dan kecepatan",
      error: "Format error",
      params: "max_tokens dihormati",
      headers: "Header upstream",
      vision: "Input gambar",
      cache: "Prompt caching",
      thinking: "Extended thinking",
      reasoning: "Reasoning token",
    },
    fallback: (a, b) => "Protokol " + a + " tidak menjawab. Mencoba " + b + ".",
    retry: (n, why) => "Percobaan " + n + " gagal (" + why + "). Coba lagi.",
    protocol: (p) => "Protokol terpilih: " + p,
    protocolAnthropic: "Anthropic",
    protocolOpenAI: "OpenAI",
    elapsed: (s) => s + " detik",
    pass: "pass",
    fail: "fail",
    skip: "skip",
    run: "run",
    unknownError: "Galat tidak diketahui",
    setupTitle: "Hubungkan endpoint",
    setupSub: "Gunakan endpoint yang Anda percaya.",
    setupBase: "Endpoint",
    setupKey: "Kunci API",
    setupProtocol: "Protokol",
    setupRemember: "Ingat endpoint dan daftar model, tanpa kunci",
    setupNote: "Server lokal Fathom menerima kunci untuk menghubungi endpoint ini. Kunci hanya digunakan selama halaman terbuka, bukan disimpan di localStorage.",
    setupSave: "Gunakan koneksi",
    setupForget: "Lupakan koneksi",
    showKey: "Tampilkan kunci",
    hideKey: "Sembunyikan kunci",
    close: "Tutup",
    settings: "Pengaturan koneksi",
    hintSaved: "Endpoint diingat di browser ini. Kunci tidak disimpan.",
    hintFresh: "Koneksi tidak disimpan di browser ini.",
    probePass: "lolos",
    probeFail: "gagal",
    probeSkip: "dilewati",
    verdictTitle: {
      "NO CONTRADICTION": "Tidak ditemukan kontradiksi kuat",
      "LIKELY MISMATCH": "Ada indikasi ketidaksesuaian",
      SUSPICIOUS: "Ada sinyal mencurigakan",
      INCONCLUSIVE: "Belum bisa dinilai",
    },
    verdictSub: {
      "NO CONTRADICTION": "Tidak ada kontradiksi kuat dari probe yang berjalan.",
      "LIKELY MISMATCH": "Beberapa probe kuat bertentangan dengan klaim.",
      SUSPICIOUS: "Satu sinyal kuat gagal, sisanya belum cukup untuk memastikan.",
      INCONCLUSIVE: "Data belum cukup untuk memberi vonis.",
    },
    checkIdle: "Cek model",
    checkN: (n) => "Cek " + n + " model",
    selectedCount: (n) => n + " dipilih",
    selectedMeta: (c, n) => c + " dari " + n + " dipilih",
    manage: "Kelola",
    storageSaved: (url) => "Tersimpan di browser ini: " + url,
    storageNone: "Belum ada data tersimpan. Isi endpoint dan kunci untuk mulai.",
    histSub: "Dicatat server lokal di memori. Hilang saat server dimatikan.",
    histHint: "Klik item untuk memakai endpoint atau model itu lagi.",
    welcomeSteps: [
      "Hubungkan endpoint, lalu muat atau tambahkan model.",
      "Pilih model yang ingin diperiksa.",
      "Tekan Cek model dan baca hasil tiap uji.",
    ],
    inconclusiveHint: "Coba lagi setelah endpoint stabil, atau uji model lain.",
    historyOpen: "Riwayat pemeriksaan",
  },
  en: {
    load: "Load models",
    loading: "Loading...",
    checking: "Checking...",
    selectAll: "Select all",
    clear: "Clear selection",
    add: "Add",
    manualLabel: "Manual model name",
    modelsMeta: (n) => n + (n === 1 ? " model" : " models"),
    chosenMeta: (n, c) => c + "/" + n + " selected",
    errBase: "Use an HTTPS URL (HTTP only for localhost), without credentials, query or fragment.",
    errKey: "API key is required",
    errLocal: "The local Fathom server did not answer.",
    errModels: "Could not load the model list.",
    errHttp: (c) => "Server returned HTTP " + c + ".",
    listEmpty: "This endpoint returned no model list.",
    emptyHint: "Load a model list or type a model name manually.",
    manualProvider: "Entered manually",
    searchPh: "Search models...",
    searchNone: "No models match.",
    historyTitle: "Check history",
    histEndpoints: "Recent endpoints",
    histChecks: "Models checked",
    histClear: "Clear history",
    histEmpty: "No checks yet. Run a model check first.",
    latency: (ms) => ms + " ms latency",
    tpsLabel: (n) => n + " tokens/sec",
    welcomeTitle: "Check endpoint behavior",
    limit: "Results describe observed behavior, not proof of model identity. Checks send multiple requests and may use your quota.",
    endpointLabel: "Endpoint under test",
    disconnected: "Not connected",
    logTitle: "Activity and results",
    auto: "Auto-detect",
    light: "Use light theme", dark: "Use dark theme",
    serverNote: "Server note (original language)",
    verdict: {
      "NO CONTRADICTION": "No strong contradiction",
      "LIKELY MISMATCH": "Likely mismatch",
      SUSPICIOUS: "Suspicious",
      INCONCLUSIVE: "Not enough evidence",
    },
    mark: { pass: "match", fail: "mismatch", skip: "skipped" },
    probeName: {
      shape: "Response shape",
      echo: "Model name in response",
      identity: "Model self-report",
      tools: "Function calling",
      tokenizer: "Tokenizer fingerprint",
      speed: "Latency and speed",
      error: "Error format",
      params: "max_tokens respected",
      headers: "Upstream headers",
      vision: "Image input",
      cache: "Prompt caching",
      thinking: "Extended thinking",
      reasoning: "Reasoning tokens",
    },
    fallback: (a, b) => "Protocol " + a + " did not answer. Trying " + b + ".",
    retry: (n, why) => "Attempt " + n + " failed (" + why + "). Retrying.",
    protocol: (p) => "Protocol: " + p,
    protocolAnthropic: "Anthropic",
    protocolOpenAI: "OpenAI",
    elapsed: (s) => s + "s",
    unknownError: "Unknown error",
    setupTitle: "Connect an endpoint",
    setupSub: "Use an endpoint you trust.",
    setupBase: "Endpoint",
    setupKey: "API key",
    setupProtocol: "Protocol",
    setupRemember: "Remember endpoint and model list, not the key",
    setupNote: "The local Fathom server receives the key to contact this endpoint. The key is used only while this page is open, not saved to localStorage.",
    setupSave: "Use connection",
    setupForget: "Forget connection",
    showKey: "Show key",
    hideKey: "Hide key",
    close: "Close",
    settings: "Connection settings",
    hintSaved: "Endpoint remembered in this browser. Key not saved.",
    hintFresh: "Connection not saved in this browser.",
    probePass: "passed",
    probeFail: "failed",
    probeSkip: "skipped",
    verdictTitle: {
      "NO CONTRADICTION": "No strong contradiction observed",
      "LIKELY MISMATCH": "Evidence of a possible mismatch",
      SUSPICIOUS: "Something looks off",
      INCONCLUSIVE: "Not enough evidence",
    },
    verdictSub: {
      "NO CONTRADICTION": "No strong contradiction came from the probes that ran.",
      "LIKELY MISMATCH": "Several strong probes contradict the claim.",
      "SUSPICIOUS": "One strong signal failed; the rest cannot confirm it.",
      "INCONCLUSIVE": "There is not enough data to decide.",
    },
    checkIdle: "Check models",
    checkN: (n) => "Check " + n + " model" + (n === 1 ? "" : "s"),
    selectedCount: (n) => n + " selected",
    selectedMeta: (c, n) => c + " of " + n + " selected",
    manage: "Manage",
    storageSaved: (url) => "Saved in this browser: " + url,
    storageNone: "Nothing saved yet. Enter an endpoint and key to start.",
    histSub: "Recorded by the local server in memory. Lost when the server stops.",
    histHint: "Click an item to reuse that endpoint or model.",
    welcomeSteps: [
      "Connect an endpoint, then load or add a model.",
      "Select the models you want to test.",
      "Press Check models and review each test result.",
    ],
    inconclusiveHint: "Try again once the endpoint is stable, or test another model.",
    historyOpen: "Check history",
  },
};

const t = () => S[state.lang];

/* ------------------------------------------------------------ chrome */

const root = document.documentElement;
const themeBtn = $("theme");
const themeIcon = $("theme-icon");
const langBtn = $("lang");
const langLabel = $("lang-label");

function applyChrome() {
  const s = t();
  const dark = root.dataset.theme === "dark";
  themeBtn.title = dark ? s.light : s.dark;
  themeBtn.setAttribute("aria-label", themeBtn.title);
  themeIcon.replaceChildren(icon(dark ? "i-sun" : "i-moon"));
  const toEn = state.lang === "id";
  langBtn.setAttribute("aria-label", toEn ? "Switch to English" : "Ganti ke bahasa Indonesia");
  langBtn.title = toEn ? "English" : "Bahasa Indonesia";
  langLabel.textContent = toEn ? "EN" : "ID";
  $("lang-flag").replaceChildren(icon(toEn ? "i-flag-en" : "i-flag-id"));
  root.lang = state.lang;

  $("settings").title = s.settings;
  $("settings").setAttribute("aria-label", s.settings);
  $("history-open").title = s.historyOpen;
  $("history-open").setAttribute("aria-label", s.historyOpen);
  $("history-label").textContent = state.lang === "id" ? "Riwayat" : "History";
  $("connect-hint").textContent = savedConn() ? s.hintSaved : s.hintFresh;
  $("connection-label").textContent = s.endpointLabel;
  $("connection-name").textContent = state.baseUrl || s.disconnected;
  $("log-title").textContent = s.logTitle;
  $("history-close").setAttribute("aria-label", s.close);
  $("setup-protocol").options[0].textContent = s.auto;
  $("manual-model").placeholder = s.manualLabel;
  $("manual-model").setAttribute("aria-label", s.manualLabel);
  $("model-search").setAttribute("aria-label", s.searchPh);
  $("hint-manage").textContent = s.manage;

  const loadLabel = $("load").querySelector(".btn-label");
  if (loadLabel) loadLabel.textContent = state.running === "load" ? s.loading : s.load;

  $("manual-add").title = s.add;
  $("manual-add").setAttribute("aria-label", s.add);
  $("model-search").placeholder = s.searchPh;
  $("models-title").textContent = state.lang === "id" ? "Model" : "Models";
  $("select-all").textContent = s.selectAll;
  $("clear").textContent = s.clear;
  $("history-sub").textContent = s.histSub;
  $("history-hint").textContent = s.histHint;
  $("history-clear-label").textContent = s.histClear;
  updateStorageStatus();
  updateCheckButton();
  syncSetupText();
}

themeBtn.addEventListener("click", () => setTheme(root.dataset.theme === "dark" ? "light" : "dark"));
langBtn.addEventListener("click", () => setLang(state.lang === "id" ? "en" : "id"));

function setTheme(name) {
  root.dataset.theme = name;
  try { localStorage.setItem("fathom-theme", name); } catch (e) {}
  applyChrome();
}

function setLang(name) {
  state.lang = name;
  try { localStorage.setItem("fathom-lang", name); } catch (e) {}
  applyChrome();
  renderModels();
  renderLogs();
  renderHistory();
}

/* ------------------------------------------------------------ helpers */

const SVGNS = "http://www.w3.org/2000/svg";
const CONN_KEY = "fathom-connection";
const MODELS_KEY = "fathom-models";

function icon(name, cls) {
  const svg = document.createElementNS(SVGNS, "svg");
  svg.setAttribute("class", cls || "icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVGNS, "use");
  use.setAttribute("href", "#" + name);
  svg.append(use);
  return svg;
}

function readJSON(key) {
  try { return JSON.parse(localStorage.getItem(key) || "null"); } catch (e) { return null; }
}

function writeJSON(key, value) {
  try {
    if (value == null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch (e) {}
}

function savedConn() {
  const c = readJSON(CONN_KEY);
  return c && typeof c.base_url === "string" && c.base_url ? c : null;
}

function forgetConn() {
  writeJSON(CONN_KEY, null);
  writeJSON(MODELS_KEY, null);
}

function cachedModels(base) {
  const all = readJSON(MODELS_KEY) || {};
  const rows = all[base];
  return Array.isArray(rows) && rows.length ? rows : null;
}

function cacheModels() {
  if (savedConn()?.base_url !== state.baseUrl) return;
  writeJSON(MODELS_KEY, { [state.baseUrl]: state.models.map(({ id, provider, logo, manual }) => ({ id, provider, logo, manual })) });
}

function updateStorageStatus() {
  const c = savedConn();
  $("setup-status-text").textContent = c ? t().storageSaved(c.base_url) : t().storageNone;
  $("setup-status").dataset.saved = c ? "yes" : "no";
}

function syncEye() {
  const showing = $("setup-key").type === "text";
  $("setup-eye").setAttribute("aria-label", showing ? t().hideKey : t().showKey);
  $("setup-eye").replaceChildren(icon(showing ? "i-eye-off" : "i-eye"));
}

function syncSetupText() {
  const s = t();
  $("setup-title").textContent = s.setupTitle;
  $("setup-sub").textContent = s.setupSub;
  $("setup-base-label").textContent = s.setupBase;
  $("setup-key-label").textContent = s.setupKey;
  $("setup-protocol-label").textContent = s.setupProtocol;
  $("setup-remember-label").textContent = s.setupRemember;
  $("setup-note").textContent = s.setupNote;
  $("setup-save-label").textContent = s.setupSave;
  $("setup-forget").textContent = s.setupForget;
  $("setup-close").setAttribute("aria-label", s.close);
  syncEye();
}

function showError(message) {
  const node = $("connect-error");
  node.textContent = message || "";
  node.hidden = !message;
}

function initials(provider) {
  const parts = String(provider || "?").split(/\s+/).filter(Boolean);
  return parts.slice(0, 2).map((p) => p[0]).join("").toUpperCase();
}

// Hue stabil dari nama provider: nama sama selalu dapat warna sama.
function providerHue(provider) {
  let h = 0;
  for (const ch of String(provider || "?")) h = (h * 31 + ch.charCodeAt(0)) % 360;
  return h;
}

function initialsNode(model) {
  const node = el("span", { class: "model-initials" }, initials(model.provider));
  node.style.setProperty("--hue", String(providerHue(model.provider)));
  return node;
}

function logoNode(model, small) {
  const box = el("span", { class: "model-logo" });
  if (model.logo) {
    const img = el("img", { src: "/logos/" + model.logo, alt: "", loading: "lazy" });
    img.addEventListener("error", () => {
      box.replaceChildren(initialsNode(model));
    });
    box.append(img);
  } else {
    box.append(initialsNode(model));
  }
  return box;
}

function pillKind(verdict) {
  if (verdict === "NO CONTRADICTION") return "pass";
  if (verdict === "LIKELY MISMATCH") return "fail";
  if (verdict === "SUSPICIOUS") return "warn";
  return "skip";
}

/* ------------------------------------------------------------ model list */

const listWrap = $("models-list-wrap");
const modelsMeta = $("models-meta");
const checkBtn = $("check");
const loadBtn = $("load");
const manualRow = $("manual-row");

function setRunning(value) {
  state.running = value;
  $("settings").disabled = !!value;
  $("hint-manage").disabled = !!value;
  $("history-open").disabled = !!value;
  $("manual-model").disabled = value;
  $("manual-add").disabled = value;
  $("select-all").disabled = value;
  $("clear").disabled = value;
  loadBtn.disabled = value;
  applyChrome();
  updateCheckButton();
}

function updateCheckButton() {
  const chosen = state.models.filter((m) => m.checked).length;
  checkBtn.disabled = state.running || !chosen;
  $("select-all").disabled = state.running || !state.models.length;
  $("clear").disabled = state.running || !chosen;
  const label = checkBtn.querySelector(".btn-label");
  if (label) {
    label.textContent = state.running === "check"
      ? t().checking
      : chosen ? t().checkN(chosen) : t().checkIdle;
  }
  const count = $("selection-count");
  if (count) count.textContent = t().selectedCount(chosen);
}

function visibleModels() {
  const q = state.search.trim().toLowerCase();
  if (!q) return state.models;
  return state.models.filter((m) => (m.id + " " + (m.provider || "")).toLowerCase().includes(q));
}

function renderModels() {
  const s = t();
  const keepTop = listWrap.scrollTop;
  listWrap.replaceChildren();
  const chosen = state.models.filter((m) => m.checked).length;
  const shown = visibleModels();

  if (state.models.length === 0) {
    modelsMeta.textContent = s.modelsMeta(0);
    listWrap.append(el("p", { class: "empty-hint" }, s.emptyHint));
  } else if (shown.length === 0) {
    modelsMeta.textContent = s.modelsMeta(state.models.length);
    listWrap.append(el("p", { class: "empty-hint" }, s.searchNone));
  } else {
    modelsMeta.textContent = chosen
      ? s.selectedMeta(chosen, state.models.length)
      : s.modelsMeta(state.models.length);
    for (const model of shown) {
      const row = el("label", { class: "model-item", "data-selected": String(!!model.checked) });
      const box = el("input", { class: "model-check", type: "checkbox", "aria-label": model.id });
      box.checked = !!model.checked;
      box.disabled = state.running;
      box.addEventListener("change", () => {
        model.checked = box.checked;
        row.dataset.selected = String(box.checked);
        const count = state.models.filter((m) => m.checked).length;
        modelsMeta.textContent = s.selectedMeta(count, state.models.length);
        updateCheckButton();
      });

      const text = el("span", { class: "model-text" });
      text.append(el("span", { class: "model-id" }, model.id));
      text.append(el("span", { class: "model-provider" }, model.manual ? s.manualProvider : model.provider));

      row.append(box, logoNode(model), text);

      if (model.status === "running") {
        row.append(el("span", { class: "model-verdict", "data-kind": "run" }, s.checking));
      } else if (model.result) {
        const v = model.result.verdict;
        row.append(el("span", { class: "model-verdict", "data-kind": pillKind(v) }, s.verdict[v] || v));
      } else if (model.error) {
        row.append(el("span", { class: "model-verdict", "data-kind": "fail" }, state.lang === "id" ? "Galat" : "Error"));
      }
      listWrap.append(row);
    }
  }
  listWrap.scrollTop = keepTop;
  updateCheckButton();
}

function addManual() {
  const input = $("manual-model");
  const id = input.value.trim();
  if (!id) { input.focus(); return; }
  if (state.models.some((m) => m.id === id)) { input.value = ""; return; }
  state.models.push({ id, provider: t().manualProvider, logo: null, manual: true, checked: true });
  input.value = "";
  cacheModels();
  renderModels();
  showError("");
}

$("manual-add").addEventListener("click", addManual);
$("manual-model").addEventListener("keydown", (e) => {
  if (e.key === "Enter") { e.preventDefault(); addManual(); }
});

$("select-all").addEventListener("click", () => {
  for (const m of state.models) m.checked = true;
  renderModels();
});

$("clear").addEventListener("click", () => {
  for (const m of state.models) m.checked = false;
  renderModels();
});

/* ------------------------------------------------------------ load models */

loadBtn.addEventListener("click", async () => {
  if (!state.apiKey) { openSetup(); return; }
  const { baseUrl, apiKey, protocol } = state;
  showError("");
  setRunning("load");
  renderModels();

  let data;
  try {
    const res = await fetch("/api/models", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ base_url: baseUrl, api_key: apiKey, protocol }),
    });
    data = await res.json().catch(() => null);
    if (!res.ok || !data || data.error) {
      throw new Error((data && data.error) || t().errHttp(res.status));
    }
  } catch (exc) {
    setRunning(false);
    // Preserve manually added models when discovery is unavailable.
    renderModels();
    showError(exc.message || t().errModels);
    return;
  }

  setRunning(false);
  state.models = (data.models || []).map((m) => ({ ...m, checked: false, status: "idle" }));
  cacheModels();
  renderModels();
  if (state.models.length === 0) showError(t().listEmpty);
});

/* ------------------------------------------------------------ job polling */

function modelKey(id) { return state.baseUrl + "|" + id; }

function renderLogs() {
  const s = t();
  const view = $("log-view");
  // replaceChildren mengosongkan scrollTop. Simpan dulu supaya orang yang
  // sedang membaca ke atas tidak terlempar ke puncak tiap polling.
  const keepTop = view.scrollTop;
  const atBottom = view.scrollHeight - keepTop - view.clientHeight < 120;
  view.replaceChildren();

  const cards = state.order.filter((id) => state.logs[id]);
  if (!cards.length) {
    const wrap = el("div", { class: "log-welcome" });
    wrap.append(el("img", { src: "/logo.svg", alt: "", width: "48", height: "48", style: "opacity:0.25" }));
    $("log-meta").textContent = "";
    wrap.append(el("p", { class: "log-welcome-title" }, s.welcomeTitle));
    const list = el("ol", { class: "welcome-steps" });
    s.welcomeSteps.forEach((text, i) => {
      const li = el("li");
      li.append(el("span", { class: "welcome-num" }, String(i + 1)));
      li.append(el("span", {}, text));
      list.append(li);
    });
    wrap.append(list);
    view.append(wrap);
    wrap.append(el("p", { class: "log-welcome-sub" }, s.limit));
    return;
  }

  for (const id of cards) {
    const entry = state.logs[id];
    const card = el("div", { class: "log-card" });

    const head = el("div", { class: "log-card-head" });
    const shownId = entry.model && entry.model.id ? entry.model.id : id.split("|").pop();
    head.append(logoNode(entry.model, true), el("span", { class: "log-card-id" }, shownId));
    head.append(el("span", { class: "log-card-time" }, s.elapsed(entry.seconds || 0)));
    card.append(head);

    const steps = el("ol", { class: "steps" });
    for (const step of entry.steps) {
      const li = el("li", { class: "step", "data-kind": step.kind || "" });
      const mark = el("span", { class: "step-icon", "data-s": step.status || "run" });
      if (step.status === "pass") mark.append(icon("i-check", "icon step-glyph"));
      else if (step.status === "fail") mark.append(icon("i-x", "icon step-glyph"));
      else if (step.status === "skip") mark.append(icon("i-none", "icon step-glyph"));
      const body = el("div", { class: "step-body" });
      body.append(el("span", { class: "step-label" }, s.probeName[step.id] || step.label || step.id));
      if (step.detail) body.append(el("span", { class: "step-detail" }, step.detail));
      li.append(mark, body);
      steps.append(li);
    }
    if (entry.jobActive && entry.retryNote) {
      const li = el("li", { class: "step step-retry" });
      const mark = el("span", { class: "step-icon", "data-s": "run" });
      const body = el("div", { class: "step-body" });
      body.append(el("span", { class: "step-detail" }, entry.retryNote));
      li.append(mark, body);
      steps.append(li);
    }
    card.append(steps);

    if (entry.result) {
      const r = entry.result;
      const kind = pillKind(r.verdict);
      const probes = Array.isArray(r.probes) ? r.probes : [];
      const passed = probes.filter((p) => p.status === "pass").length;
      const failed = probes.filter((p) => p.status === "fail").length;
      const skipped = probes.filter((p) => p.status === "skip").length;

      const hero = el("div", { class: "verdict-hero", "data-kind": kind });
      const badge = el("span", { class: "verdict-badge" });
      badge.append(icon(kind === "pass" ? "i-check" : kind === "fail" ? "i-x" : kind === "warn" ? "i-alert" : "i-help"));
      const headline = el("div", { class: "verdict-headline" });
      headline.append(el("span", { class: "verdict-title" }, s.verdictTitle[r.verdict] || s.verdict[r.verdict] || r.verdict));
      headline.append(el("span", { class: "verdict-subtitle" }, s.verdictSub[r.verdict] || ""));
      hero.append(badge, headline);
      card.append(hero);


      const meta = el("div", { class: "verdict-meta" });
      const chip = (text, ckind, glyph) => {
        const node = el("span", { class: "verdict-chip", "data-kind": ckind || "" });
        if (glyph) node.append(icon(glyph));
        node.append(document.createTextNode(text));
        return node;
      };
      if (passed) meta.append(chip(passed + " " + s.probePass, "pass", "i-check"));
      if (failed) meta.append(chip(failed + " " + s.probeFail, "fail", "i-x"));
      if (skipped) meta.append(chip(skipped + " " + s.probeSkip, "", "i-none"));
      meta.append(chip(s.protocol(r.protocol), "", "i-link"));
      const bits = [];
      if (r.latency_ms) bits.push(s.latency(r.latency_ms));
      if (r.tps) bits.push(s.tpsLabel(r.tps));
      if (bits.length) meta.append(chip(bits.join(" · "), "", "i-shield"));
      card.append(meta);

      if (r.summary) card.append(el("p", { class: "verdict-summary" }, s.serverNote + ": " + r.summary));
      card.append(el("p", { class: "verdict-hint" }, s.limit));
      if (r.verdict === "INCONCLUSIVE") {
        card.append(el("p", { class: "verdict-hint" }, s.inconclusiveHint));
      }
    }
    view.append(card);
  }
  view.scrollTop = atBottom ? view.scrollHeight : keepTop;
  $("log-meta").textContent = cards.length
    ? (state.lang === "id" ? cards.length + " hasil" : cards.length + " result" + (cards.length === 1 ? "" : "s"))
    : "";
}

function ensureLog(id) {
  if (!state.logs[id]) {
    state.logs[id] = { model: { provider: t().manualProvider, logo: null }, steps: [], seconds: 0 };
    state.order.unshift(id);
  }
  return state.logs[id];
}

function upsertStep(entry, id, patch) {
  let step = entry.steps.find((s) => s.id === id);
  if (!step) {
    step = { id };
    entry.steps.push(step);
  }
  Object.assign(step, patch);
}

function applyEvents(events) {
  const s = t();
  for (const ev of events) {
    const kind = ev.kind;
    if (kind === "start" || kind === "probe" || kind === "step") {
      const probe = ev.probe || {};
      const id = probe.id;
      if (!id) continue;
      for (const entry of Object.values(state.logs)) {
        if (entry.jobActive) upsertStep(entry, id, {
          label: s.probeName[id] || id,
          status: probe.status || "run",
          detail: probe.detail || "",
        });
      }
    } else if (kind === "retry") {
      // Satu baris catatan, bukan satu baris per percobaan. Endpoint mati bisa
      // memicu belasan retry dan membanjiri daftar langkah.
      for (const entry of Object.values(state.logs)) {
        if (entry.jobActive) entry.retryNote = ev.text;
      }
    } else if (kind === "fallback") {
      for (const entry of Object.values(state.logs)) {
        if (entry.jobActive) entry.steps.push({ kind: "fallback", id: "f" + ev.n, label: ev.text, status: "run" });
      }
    }
  }
}

function finishModel(id, result) {
  const model = state.models.find((m) => m.id === id);
  if (model) {
    model.status = "done";
    if (result) { model.result = result; model.error = null; } else { model.error = "gagal"; }
  }
}

async function runJob(model) {
  const key = modelKey(model.id);
  const entry = ensureLog(key);
  entry.jobActive = true;
  entry.model = model;
  entry.steps = [];
  entry.retryNote = "";
  entry.result = null;
  entry.seconds = 0;
  state.activeKey = key;
  model.status = "running";
  renderModels();
  renderLogs();

  let jobId;
  try {
    const res = await fetch("/api/check", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        base_url: state.baseUrl,
        api_key: state.apiKey,
        model: model.id,
        protocol: state.protocol,
      }),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || !data || data.error) throw new Error((data && data.error) || t().errHttp(res.status));
    jobId = data.job;
  } catch (exc) {
    entry.jobActive = false;
    model.status = "done";
    model.error = exc.message || t().unknownError;
    entry.steps.push({ id: "err", label: exc.message, status: "fail" });
    renderModels();
    renderLogs();
    return;
  }

  let after = 0;
  let misses = 0;
  for (;;) {
    await new Promise((r) => setTimeout(r, 300));
    let poll;
    try {
      const res = await fetch("/api/job", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ id: jobId, after }),
      });
      poll = await res.json();
      if (!res.ok || poll.error) throw new Error(poll.error || t().errHttp(res.status));
      misses = 0;
    } catch (exc) {
      if (++misses < 3 && !poll) continue;
      entry.jobActive = false;
      model.status = "done";
      model.error = exc.message || t().errLocal;
      entry.steps.push({ id: "err", label: model.error, status: "fail" });
      renderModels();
      renderLogs();
      return;
    }
    after = poll.next;
    applyEvents(poll.events);
    entry.seconds = poll.events.length ? poll.events[poll.events.length - 1].t : entry.seconds;
    if (poll.result) entry.result = poll.result;
    renderLogs();
    if (poll.done) {
      entry.jobActive = false;
      if (poll.result) finishModel(model.id, poll.result);
      else {
        model.status = "done";
        model.error = poll.error || t().unknownError;
      }
      renderModels();
      renderLogs();
      return;
    }
  }
}

/* ------------------------------------------------------------ search */

$("model-search").addEventListener("input", (e) => {
  state.search = e.target.value;
  renderModels();
});

/* ------------------------------------------------------------ history */

async function loadHistory(clear = false) {
  try {
    const res = await fetch("/api/history", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ clear }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || t().errHttp(res.status));
    state.history = data;
    renderHistory();
  } catch (exc) {
    $("history-body").replaceChildren(el("p", { role: "alert" }, exc.message || t().errLocal));
  }
}

function shortTime(ts) {
  const d = new Date(ts * 1000);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}

function renderHistory() {
  const s = t();
  const body = $("history-body");
  body.replaceChildren();
  $("history-title").textContent = s.historyTitle;
  $("history-clear-label").textContent = s.histClear;

  const endpoints = state.history.endpoints || [];
  const checks = state.history.checks || [];
  if (!endpoints.length && !checks.length) {
    body.append(el("p", { class: "hist-sub" }, s.histEmpty));
    return;
  }

  if (endpoints.length) {
    body.append(el("span", { class: "hist-label" }, s.histEndpoints));
    for (const item of endpoints.slice(0, 8)) {
      const btn = el("button", { class: "hist-item", type: "button" });
      btn.append(el("span", {}, item.base_url));
      btn.append(el("span", { class: "hist-sub" }, s.modelsMeta(item.count) + " · " + shortTime(item.at)));
      btn.addEventListener("click", () => reuseHistory(item));
      body.append(btn);
    }
  }

  if (checks.length) {
    body.append(el("span", { class: "hist-label" }, s.histChecks));
    for (const item of checks.slice(0, 12)) {
      const btn = el("button", { class: "hist-item", type: "button" });
      btn.append(el("span", {}, item.model));
      const bits = [s.verdict[item.verdict] || item.verdict];
      if (item.latency_ms) bits.push(item.latency_ms + " ms");
      if (item.tps) bits.push(item.tps + " tps");
      btn.append(el("span", { class: "hist-sub" }, bits.join(" · ") + " · " + shortTime(item.at)));
      btn.addEventListener("click", () => reuseHistory(item));
      body.append(btn);
    }
  }
}

const historyModal = $("history-modal");

function reuseHistory(item) {
  closeHistory();
  openSetup(item);
}

function openHistory() {
  historyModal.showModal();
  renderHistory();
  loadHistory();
}

function closeHistory() { historyModal.close(); }

$("history-open").addEventListener("click", openHistory);
$("history-close").addEventListener("click", closeHistory);

$("history-clear").addEventListener("click", () => loadHistory(true));

checkBtn.addEventListener("click", async () => {
  const targets = state.models.filter((m) => m.checked);
  if (!targets.length || state.running) return;
  if (!state.apiKey) { openSetup(); return; }
  setRunning("check");
  showError("");
  try {
    for (const model of targets) {
      model.result = null;
      model.error = null;
      await runJob(model);
    }
  } finally {
    setRunning(false);
    renderModels();
    renderLogs();
  }
});

/* ------------------------------------------------------------ setup modal */

const setupModal = $("setup");

function setupError(message) {
  const node = $("setup-error");
  node.textContent = message || "";
  node.hidden = !message;
}

function endpointUrl(value) {
  try {
    const u = new URL(value);
    if (u.username || u.password || /[?#]/.test(u.href)) return "";
    if (u.protocol !== "https:" && !(u.protocol === "http:" && ["localhost", "127.0.0.1", "[::1]"].includes(u.hostname))) return "";
    return u.href.replace(/\/$/, "");
  } catch { return ""; }
}

function openSetup(item) {
  const base = item?.base_url || state.baseUrl;
  updateStorageStatus();
  $("setup-base").value = base;
  $("setup-key").value = base === state.baseUrl ? state.apiKey : "";
  $("setup-protocol").value = item?.protocol || (base === state.baseUrl ? state.protocol : "auto");
  $("setup-remember").checked = !!base && savedConn()?.base_url === base;
  $("setup-forget").disabled = !state.baseUrl && !savedConn();
  setupModal.dataset.model = item?.model || "";
  $("setup-key").type = "password";
  setupError("");
  syncEye();
  setupModal.showModal();
  (base ? $("setup-key") : $("setup-base")).focus();
}

$("setup-base").addEventListener("input", () => { $("setup-key").value = ""; });
setupModal.addEventListener("close", () => { $("setup-key").value = ""; });
function closeSetup() { setupModal.close(); }

function saveSetup() {
  const base = endpointUrl($("setup-base").value.trim());
  const key = $("setup-key").value.trim();
  const protocol = $("setup-protocol").value;
  if (!base) { setupError(t().errBase); $("setup-base").focus(); return; }
  if (!key) { setupError(t().errKey); $("setup-key").focus(); return; }

  const changed = !!state.baseUrl && (base !== state.baseUrl || protocol !== state.protocol || (!!state.apiKey && key !== state.apiKey));
  if (changed) resetWorkspace();
  state.baseUrl = base;
  state.apiKey = key;
  state.protocol = protocol;
  const manual = setupModal.dataset.model;
  showError("");

  forgetConn();
  if ($("setup-remember").checked) {
    writeJSON(CONN_KEY, { base_url: base, protocol });
    cacheModels();
  }
  closeSetup();
  if (manual) {
    const existing = state.models.find((m) => m.id === manual);
    if (existing) existing.checked = true;
    else { $("manual-model").value = manual; addManual(); }
  }
  applyChrome();
  renderModels();
  if (!state.models.length) loadBtn.click();
}

$("settings").addEventListener("click", openSetup);
$("hint-manage").addEventListener("click", openSetup);
$("setup-close").addEventListener("click", closeSetup);

$("setup-form").addEventListener("submit", (e) => {
  e.preventDefault();
  saveSetup();
});

$("setup-eye").addEventListener("click", () => {
  $("setup-key").type = $("setup-key").type === "password" ? "text" : "password";
  syncEye();
});

function resetWorkspace() {
  state.models = [];
  state.logs = {};
  state.order = [];
  state.search = "";
  $("model-search").value = $("manual-model").value = "";
  showError("");
  renderModels();
  renderLogs();
}

$("setup-forget").addEventListener("click", () => {
  forgetConn();
  state.apiKey = state.baseUrl = "";
  state.protocol = "auto";
  resetWorkspace();
  closeSetup();
  applyChrome();
});

/* ------------------------------------------------------------ boot */

(function init() {
  let theme = null;
  let lang = null;
  try {
    theme = localStorage.getItem("fathom-theme");
    lang = localStorage.getItem("fathom-lang");
  } catch (e) {}
  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  root.dataset.theme = theme || (prefersDark ? "dark" : "light");
  state.lang = S[lang] ? lang : "id";

  const c = savedConn();
  if (c) {
    const base = endpointUrl(c.base_url);
    // Drop secrets and legacy caches saved by older versions.
    if (!base || Object.hasOwn(c, "api_key")) {
      forgetConn();
    } else {
      state.baseUrl = base;
      state.protocol = c.protocol || "auto";
      const rows = cachedModels(base);
      if (rows) state.models = rows.map((m) => ({ ...m, checked: false, status: "idle" }));
    }
  } else {
    forgetConn();
  }

  applyChrome();
  renderModels();
  renderLogs();
  openSetup();
})();
