// Price Change Explainer page. Text from the data is always inserted with textContent,
// never as HTML, so a supplier remark cannot run code in the page.
"use strict";

const CSRF = document.querySelector('meta[name="csrf"]').content;
const $ = (id) => document.getElementById(id);
let lastResult = null;
let keyTested = false;

async function api(path, data) {
  const opt = data === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-CSRF-Token": CSRF },
    body: JSON.stringify(data),
  };
  let json = {};
  try {
    const res = await fetch(path, opt);
    try { json = await res.json(); } catch (e) { /* not JSON */ }
    if (!res.ok && !json.error && !json.message) json.error = `The system answered with an error (${res.status}).`;
  } catch (e) {
    json.error = "The program is not running. Start Price Change Explainer again.";
  }
  return json;
}

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = String(text);
  if (cls) e.className = cls;
  return e;
}

const fmt = (n, d = 4) => (n === null || n === undefined) ? "–" : Number(n).toFixed(d);
const signed = (n, d = 4) => (n > 0 ? "+" : "") + fmt(n, d);
const hasReason = (it) => it.rows.some((r) => r.flag === "ok");

// ---------- first-run pop-up ----------

function setMsg(id, ok, text) {
  const p = $(id);
  p.textContent = text || "";
  p.className = "small " + (ok === true ? "good-text" : ok === false ? "bad-text" : "muted");
}

function updateSave() {
  const sample = $("use-sample").checked;
  const foldersOk = sample || ($("exports").dataset.ok === "1" && $("company").dataset.ok === "1");
  $("save-setup").disabled = !(keyTested && foldersOk);
}

async function checkFolder(kind) {
  const input = $(kind);
  input.dataset.ok = "0";
  if (!input.value.trim()) { setMsg(kind + "-msg", null, ""); updateSave(); return; }
  const r = await api("/api/check-folder", { kind, path: input.value });
  input.dataset.ok = r.ok ? "1" : "0";
  setMsg(kind + "-msg", r.ok, r.message);
  updateSave();
}

function toggleSample() {
  const on = $("use-sample").checked;
  for (const id of ["exports", "company"]) {
    $(id).disabled = on;
    document.querySelector(`.pick[data-target="${id}"]`).disabled = on;
  }
  updateSave();
}

async function openSetup(firstRun) {
  const s = await api("/api/state");
  $("settings-path").textContent = s.settings_file || "";
  $("key").value = "";
  $("key").placeholder = s.masked_key ? `Saved key ${s.masked_key} (leave empty to keep it)` : "Paste your key";
  $("model").value = s.model || "";
  $("base-url").value = s.base_url || "";
  $("exports").value = s.exports || "";
  $("company").value = s.company || "";
  $("use-sample").checked = !!s.use_sample;
  keyTested = false;
  setMsg("key-msg", null, "");
  setMsg("save-msg", null, "");
  $("cancel-setup").hidden = !!firstRun;
  await Promise.all([checkFolder("exports"), checkFolder("company")]);
  toggleSample();
  $("setup").showModal();
  $("key").focus();
}

$("test-key").addEventListener("click", async () => {
  $("test-key").disabled = true;
  setMsg("key-msg", null, "Testing the key…");
  const r = await api("/api/test-key", { key: $("key").value, model: $("model").value, base_url: $("base-url").value });
  keyTested = !!r.ok;
  setMsg("key-msg", r.ok, r.message || r.error);
  $("test-key").disabled = false;
  updateSave();
});
for (const id of ["key", "model", "base-url"]) $(id).addEventListener("input", () => { keyTested = false; updateSave(); });
for (const id of ["exports", "company"]) $(id).addEventListener("change", () => checkFolder(id));
$("use-sample").addEventListener("change", toggleSample);
document.querySelectorAll(".pick").forEach((b) => b.addEventListener("click", async () => {
  const r = await api("/api/pick-folder", { kind: b.dataset.target });
  if (r.path) { $(b.dataset.target).value = r.path; checkFolder(b.dataset.target); }
  else if (r.message) setMsg(b.dataset.target + "-msg", null, r.message);
}));
$("save-setup").addEventListener("click", async () => {
  const r = await api("/api/setup", {
    key: $("key").value, model: $("model").value, base_url: $("base-url").value,
    exports: $("exports").value, company: $("company").value, use_sample: $("use-sample").checked,
  });
  if (!r.ok) { setMsg("save-msg", false, r.message || r.error); return; }
  $("setup").close();
  $("key").value = "";
  loadProducts();
});
$("cancel-setup").addEventListener("click", () => $("setup").close());
$("setup").addEventListener("cancel", (e) => { if ($("cancel-setup").hidden) e.preventDefault(); });
$("open-settings").addEventListener("click", () => openSetup(false));

// ---------- products and the answer ----------

function showError(text) {
  $("error").textContent = text || "";
  $("error").hidden = !text;
}

async function loadProducts() {
  const sel = $("product");
  sel.replaceChildren(el("option", "Loading products…"));
  const s = await api("/api/state");
  $("data-note").textContent = s.use_sample ? "Using the built-in sample data (product 200001)." :
    `Data: ${s.exports_msg} ${s.company_msg}`;
  const list = await api("/api/products");
  sel.replaceChildren();
  if (list.error || !Array.isArray(list) || !list.length) {
    sel.append(el("option", "No products found"));
    showError(list.error || "No product is in both the SAP costed BOM and the old product BOM. Check the folders in Settings.");
    return;
  }
  const first = el("option", "Choose a product…");
  first.value = "";
  sel.append(first);
  for (const p of list) {
    const o = el("option", `${p.id}  ${p.description}`);
    o.value = p.id;
    sel.append(o);
  }
}

$("ask-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const product = $("product").value;
  if (!product) { showError("Choose a product first."); $("product").focus(); return; }
  showError("");
  $("ask-btn").disabled = true;
  $("progress").hidden = false;
  $("progress-text").textContent = $("use-ai").checked ?
    "Comparing the BOMs and asking the AI for a summary (up to about 30 seconds)…" : "Comparing the BOMs…";
  const t0 = performance.now();
  const r = await api("/api/explain", { product, use_ai: $("use-ai").checked });
  $("progress").hidden = true;
  $("ask-btn").disabled = false;
  if (r.error) { showError(r.error); return; }
  r.seconds_page = ((performance.now() - t0) / 1000).toFixed(1);
  lastResult = r;
  render(r);
  if (r.key_problem) {
    showError("The AI service rejected the saved key (revoked or no credit). The comparison below is complete; enter a new key to get the summary again.");
    openSetup(false);
  }
});

function citeText(container, text, rowIds) {
  // [R3] becomes a link to that supplier remark; everything else stays plain text.
  container.replaceChildren();
  for (const part of String(text).split(/(\[R\d+(?:\s*,\s*R\d+)*\])/g)) {
    const m = part.match(/^\[(R\d+(?:\s*,\s*R\d+)*)\]$/);
    if (!m) { container.append(document.createTextNode(part)); continue; }
    container.append("[");
    m[1].split(/\s*,\s*/).forEach((id, i) => {
      if (i) container.append(", ");
      if (rowIds.has(id)) {
        const a = el("a", id, "cite");
        a.href = "#row-" + id;
        container.append(a);
      } else container.append(id);
    });
    container.append("]");
  }
}

function render(r) {
  const p = r.payload;
  $("result").hidden = false;
  $("r-product").textContent = `${p.product}  ${p.description}`;
  $("r-old").textContent = fmt(p.old_total);
  $("r-new").textContent = fmt(p.new_total);
  const pct = p.old_total ? (p.change / p.old_total * 100) : 0;
  const ch = $("r-change");
  ch.textContent = `${signed(p.change)} MYR (${signed(pct, 2)}%) compared with last year's BOM`;
  ch.className = "change " + (p.change > 0 ? "up" : p.change < 0 ? "down" : "");
  $("r-counts").textContent = `${p.items_up} items went up, ${p.items_down} went down (of ${p.items_total}).`;
  $("csv-link").href = `/api/export/${encodeURIComponent(p.product)}.csv`;

  const rowIds = new Set();
  p.items.forEach((it) => it.rows.forEach((x) => rowIds.add(x.id)));
  const tag = $("ai-tag");
  if (r.status === "ok") {
    tag.textContent = `AI, checked (${r.model})`; tag.className = "tag good";
    citeText($("ai-text"), r.ai_summary, rowIds);
    $("ai-note").textContent = "Each [R…] link opens the supplier's own words below. The AI only groups the reasons; every number comes from the files.";
  } else {
    tag.textContent = r.status === "no_ai" ? "AI off" : "No AI summary"; tag.className = "tag warn";
    $("ai-text").textContent = r.status === "no_ai" ? "The AI summary was not requested." :
      "The AI summary is not available, but the comparison and every supplier remark below are complete.";
    $("ai-note").textContent = r.message || "";
  }

  // table of changed items
  const tbody = document.querySelector("#items-table tbody");
  tbody.replaceChildren();
  const maxAbs = Math.max(...p.items.map((it) => Math.abs(it.share_of_change_pct)), 1);
  for (const it of p.items) {
    const tr = el("tr");
    const td = el("td");
    const a = el("a", `${it.item} ${it.description}`);
    a.href = "#item-" + it.item;
    td.append(a);
    tr.append(td, el("td", fmt(it.old_cost), "num"), el("td", fmt(it.new_cost), "num"),
      el("td", signed(it.delta), "num " + (it.delta > 0 ? "up" : "down")));
    const tdBar = el("td");
    const bar = el("div", null, "bar");
    const fill = el("span", null, it.delta > 0 ? "fill up" : "fill down");
    fill.style.width = `${Math.min(50, Math.abs(it.share_of_change_pct) / maxAbs * 50)}%`;
    bar.append(fill);
    tdBar.append(bar, el("span", `${it.share_of_change_pct}%`, "small"));
    tr.append(tdBar, hasReason(it) ? el("td", "reason recorded", "good-text") : el("td", "No reason recorded", "bad-text"));
    tbody.append(tr);
  }

  // one card per item
  const box = $("items-detail");
  box.replaceChildren();
  for (const it of p.items) {
    const card = el("article", null, "card item");
    card.id = "item-" + it.item;
    const h = el("h3", `${it.item} ${it.description} `);
    h.append(el("span", `${signed(it.delta)} MYR · ${it.status}`, "tag " + (it.delta > 0 ? "up" : "down")));
    card.append(h);
    if (!hasReason(it)) card.append(el("p", "No reason recorded: no supplier gave a usable reason in 2026.", "small bad-text"));

    if (it.suppliers && it.suppliers.length) {
      const ul = el("ul", null, "suppliers small");
      for (const s of it.suppliers) {
        ul.append(el("li", `${s.supplier}: ${signed(s.effect)} MYR${s.note ? " (" + s.note + ")" : ""}`));
      }
      const d = el("details");
      d.append(el("summary", "Effect of each supplier on this item"), ul);
      card.append(d);
    }

    const list = el("ul", null, "rows");
    if (!it.rows.length) list.append(el("li", "No 2026 price row for this item.", "muted"));
    for (const x of it.rows) {
      const li = el("li", null, x.flag === "ok" ? "row ok" : "row not-ok");
      li.id = "row-" + x.id;
      const head = el("div", null, "row-head");
      head.append(el("span", x.id, "rid"), el("strong", x.supplier),
        el("span", ` ${x.date} · ${x.price ?? "–"} ${x.currency ?? ""}`, "muted"));
      if (x.flag !== "ok") head.append(el("span", x.flag, "tag warn"));
      li.append(head, el("q", x.reason || "(blank)", x.reason ? "" : "muted"), el("div", x.source, "src small"));
      for (const w of x.warnings || []) li.append(el("div", "⚠ " + w, "small bad-text"));
      list.append(li);
    }
    card.append(list);
    box.append(card);
  }

  const warns = r.data_warnings || [];
  $("warn-card").hidden = !warns.length;
  $("warn-count").textContent = warns.length;
  $("warn-list").replaceChildren(...warns.map((w) => el("li", w)));
  $("r-meta").textContent = `Answered in ${r.seconds_page} s (AI ${r.seconds_ai} s). Model ${r.model}.`;
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
}

$("copy-btn").addEventListener("click", async () => {
  if (!lastResult) return;
  let text = lastResult.facts;
  if (lastResult.ai_summary) text += "\n\nSummary by theme (AI, checked):\n" + lastResult.ai_summary;
  try { await navigator.clipboard.writeText(text); $("copy-btn").textContent = "Copied"; }
  catch (e) { $("copy-btn").textContent = "Copy failed"; }
  setTimeout(() => { $("copy-btn").textContent = "Copy answer as text"; }, 2000);
});

(async function start() {
  const s = await api("/api/state");
  if (s.error) { showError(s.error); return; }
  if (!s.configured) await openSetup(true);
  else loadProducts();
})();