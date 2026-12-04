/* Exam Block Reviewer — Study Analytics dashboard.
 * Copyright (C) 2026 Exam Block Reviewer contributors. SPDX-License-Identifier: AGPL-3.0-or-later
 * Read-only over the Anki collection. Writes only to the add-on's local store via the Python bridge.
 */
(function () {
  "use strict";
  const D = { seq: 0, pending: {}, init: null, cfg: {}, page: "overview", range: "30", start: "", end: "", deck: "", sort: "difficulty", cache: {} };
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmtPct = (v) => (v == null ? "–" : v + "%");
  const num = (v) => (v == null ? "–" : Number(v).toLocaleString());
  // Anki installs pycmd once its web channel is ready, which can be after this script runs.
  const bridgeReady = new Promise((res) => { (function wait() { if (typeof window.pycmd === "function") res(); else setTimeout(wait, 20); })(); });
  function call(cmd, arg) {
    return bridgeReady.then(() => new Promise((res) => { const id = ++D.seq; D.pending[id] = res; window.pycmd(`dash:${id}:${cmd}:${JSON.stringify(arg || {})}`); }));
  }
  window.Dash = {
    reply(id, data) { const f = D.pending[id]; delete D.pending[id]; if (f) f(data); },
    go(p) { nav(p); },
  };
  const RK = ["again", "hard", "good", "easy"];
  const RL = { again: "Again", hard: "Hard", good: "Good", easy: "Easy" };
  const PAL = {
    standard: { again: "#b42318", hard: "#8a5a00", good: "#1e6b3a", easy: "#1f5aa6" },
    colorblind: { again: "#a63d00", hard: "#7a5d00", good: "#00694a", easy: "#004f8c" },
  };
  function colors() {
    const c = D.cfg;
    const base = PAL[c.rating_palette] || PAL.standard;
    return c.rating_palette === "custom" ? Object.assign({}, PAL.standard, c.rating_colors || {}) : base;
  }
  const qs = () => ({ range: D.range, start: D.start, end: D.end, deck: D.deck, flag: D.flag || "", marked: D.marked || "" });

  // ---------------------------------------------------------------- shell
  const PAGES = [
    ["overview", "Overview"], ["topics", "Topics"], ["weak", "Weaknesses"], ["review", "Mistake Review"],
    ["notebook", "Notebook"], ["planner", "Planner"], ["report", "Last Session"], ["settings", "Settings"], ["about", "Help & About"],
  ];
  function shell() {
    document.body.innerHTML = `
<a href="#view" class="skip">Skip to content</a>
<header id="top"><div class="brand"><span class="logo" aria-hidden="true"></span><b>Exam Block Reviewer</b><span class="sub">Study Analytics</span></div>
 <div class="filters" role="group" aria-label="Filters">
  <label>Range <select id="f-range">
   <option value="session">Last session</option><option value="today">Today</option><option value="yesterday">Yesterday</option>
   <option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option>
   <option value="all">All history</option><option value="custom">Custom…</option></select></label>
  <span id="f-custom" hidden><input type="date" id="f-start" aria-label="Start date"> – <input type="date" id="f-end" aria-label="End date"></span>
  <label>Deck <select id="f-deck"><option value="">All decks</option></select></label>
  <label title="Anki's own card flag (current)">Flag <select id="f-flag"><option value="">Any</option><option value="any">Any flag</option><option value="none">No flag</option>${["Red", "Orange", "Green", "Blue", "Pink", "Turquoise", "Purple"].map((n, i) => `<option value="${i + 1}">${n}</option>`).join("")}</select></label>
  <label title="Anki's marked tag (current)">Marked <select id="f-marked"><option value="">Any</option><option value="1">Marked</option><option value="0">Not marked</option></select></label>
 </div></header>
<nav id="side" aria-label="Sections">${PAGES.map(([k, l]) => `<button data-p="${k}">${l}</button>`).join("")}</nav>
<main id="view" tabindex="-1"></main><div id="modal-bg" hidden><div id="modal" role="dialog" aria-modal="true"></div></div><div id="toast" role="status"></div>`;
    $("#f-range").value = D.range;
    D.init.decks.forEach((d) => { const o = document.createElement("option"); o.value = d.id; o.textContent = d.name; $("#f-deck").appendChild(o); });
    $("#f-range").addEventListener("change", (e) => { D.range = e.target.value; $("#f-custom").hidden = D.range !== "custom"; if (D.range !== "custom") render(); });
    $("#f-start").addEventListener("change", (e) => { D.start = e.target.value; if (D.start) render(); });
    $("#f-end").addEventListener("change", (e) => { D.end = e.target.value; if (D.start) render(); });
    $("#f-deck").addEventListener("change", (e) => { D.deck = e.target.value; render(); });
    $("#f-flag").addEventListener("change", (e) => { D.flag = e.target.value; render(); });
    $("#f-marked").addEventListener("change", (e) => { D.marked = e.target.value; render(); });
    $("#side").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) nav(b.dataset.p); });
    document.addEventListener("keydown", (e) => {
      if ($("#modal-bg").hidden) return;
      if (e.key === "Escape") closeModal();
      else if (e.key === "Tab") {
        const f = $$("#modal button, #modal input, #modal select, #modal textarea, #modal iframe").filter((x) => !x.disabled && x.offsetParent !== null);
        if (!f.length) return;
        const i = f.indexOf(document.activeElement);
        if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); } else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
      }
    });
  }
  function nav(p) {
    D.page = PAGES.some(([k]) => k === p) || p === "welcome" ? p : "overview";
    $$("#side button").forEach((b) => b.setAttribute("aria-current", b.dataset.p === D.page ? "page" : "false"));
    render();
  }
  // Each render gets a fresh #view: pages attach their listeners to it, and reusing the element made
  // them pile up (one Reset click could open dozens of confirmations, #2).
  function setView(html) { const old = $("#view"); const v = old.cloneNode(false); old.replaceWith(v); v.innerHTML = html; return v; }
  function loading(msg) { setView(`<div class="loading" role="status">${esc(msg || "Calculating from your review history…")}</div>`); }
  function toast(t) { const el = $("#toast"); el.textContent = t; el.classList.add("on"); clearTimeout(D.tt); D.tt = setTimeout(() => el.classList.remove("on"), 2600); }
  function modal(html) {
    D.modalReturn = document.activeElement;
    $("#modal").innerHTML = html; $("#modal-bg").hidden = false;
    const f = $("#modal input, #modal select, #modal textarea, #modal button"); if (f) f.focus();
  }
  function closeModal() {
    $("#modal-bg").hidden = true; $("#modal").innerHTML = "";
    if (D.modalReturn && document.contains(D.modalReturn)) D.modalReturn.focus();
  }
  function render() {
    applyTheme();
    const f = { overview: pOverview, topics: pTopics, weak: pWeak, review: pReview, notebook: pNotebook, planner: pPlanner, report: pReport, settings: pSettings, about: pAbout, welcome: pWelcome }[D.page];
    f();
  }
  function applyTheme() {
    const c = colors();
    const r = document.documentElement.style;
    RK.forEach((k) => r.setProperty("--r-" + k, c[k]));
    if (D.cfg.accent_color) r.setProperty("--accent", D.cfg.accent_color); else r.removeProperty("--accent");
    document.documentElement.classList.toggle("reduce-motion", !!D.cfg.reduced_motion);
  }

  // ---------------------------------------------------------------- widgets
  function bar(counts, opts) {
    const tot = RK.reduce((a, k) => a + (counts[k] || 0), 0);
    if (!tot) return `<div class="rbar empty" aria-label="No reviews"></div>`;
    const lab = RK.map((k) => `${RL[k]} ${counts[k] || 0}`).join(", ");
    return `<div class="rbar${opts && opts.big ? " big" : ""}" role="img" aria-label="${lab}">` + RK.map((k) => counts[k] ? `<span class="seg ${k}" style="flex:${counts[k]}" title="${RL[k]}: ${counts[k]} (${Math.round(100 * counts[k] / tot)}%)">${opts && opts.big && counts[k] / tot > 0.07 ? k[0].toUpperCase() : ""}</span>` : "").join("") + "</div>";
  }
  function legend() { return `<div class="legend">${RK.map((k) => `<span><i class="sw ${k}"></i>${k[0].toUpperCase()} ${RL[k]}</span>`).join("")}</div>`; }
  function tile(label, value, hint) { return `<div class="tile"><div class="v">${value}</div><div class="l">${esc(label)}</div>${hint ? `<div class="h">${hint}</div>` : ""}</div>`; }
  function small(m) { return m && m.small_sample ? ` <span class="badge" title="Fewer than 20 reviews: treat percentages with caution">small sample</span>` : ""; }
  function trendTxt(t) {
    if (!t || t.change == null) return `<span class="muted" title="Not enough reviews in both periods">–</span>`;
    const better = t.change < 0;
    return `<span class="${better ? "good-t" : t.change > 0 ? "bad-t" : ""}" title="Again % last 7 days (${t.recent_again_pct}%, n=${t.recent_n}) vs the 23 days before (${t.prior_again_pct}%, n=${t.prior_n})">${better ? "▼" : t.change > 0 ? "▲" : "■"} ${Math.abs(t.change)} pts</span>`;
  }
  function chartDaily(series) {
    if (!series.length) return `<p class="muted">No reviews in this range.</p>`;
    const W = 760, Hh = 160, pad = 26, n = series.length, bw = Math.max(2, (W - pad * 2) / n - 2);
    const max = Math.max(...series.map((d) => d.reviews), 1);
    const c = colors();
    let g = "";
    series.forEach((d, i) => {
      let y = Hh - pad;
      const x = pad + i * ((W - pad * 2) / n);
      RK.forEach((k) => { const h = (d[k] / max) * (Hh - pad * 2); if (h > 0) { y -= h; g += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" fill="${c[k]}"><title>${d.day}: ${d.reviews} reviews (A ${d.again}, H ${d.hard}, G ${d.good}, E ${d.easy}), ${d.minutes} min</title></rect>`; } });
    });
    const lbl = (i) => `<text x="${(pad + i * ((W - pad * 2) / n)).toFixed(0)}" y="${Hh - 6}" class="ax">${series[i].day.slice(5)}</text>`;
    return `<svg class="chart" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Daily reviews by rating">${g}<text x="2" y="${pad - 8}" class="ax">${max}</text>${lbl(0)}${n > 1 ? lbl(n - 1) : ""}</svg>`;
  }
  function chartForecast(fc) {
    const W = 760, Hh = 140, pad = 24, n = fc.length, bw = (W - pad * 2) / n - 2;
    const max = Math.max(...fc.map((d) => d.due), 1);
    const g = fc.map((d, i) => { const h = (d.due / max) * (Hh - pad * 2); return `<rect x="${(pad + i * ((W - pad * 2) / n)).toFixed(1)}" y="${(Hh - pad - h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" class="fc"><title>${d.offset === 0 ? "Today (incl. overdue)" : "In " + d.offset + " days"}: ${d.due} reviews due</title></rect>`; }).join("");
    return `<svg class="chart" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Review forecast">${g}<text x="2" y="${pad - 8}" class="ax">${max}</text><text x="${pad}" y="${Hh - 6}" class="ax">today</text><text x="${W - pad - 40}" y="${Hh - 6}" class="ax">+${n - 1} d</text></svg>`;
  }
  function cardRows(rows, opts) {
    if (!rows || !rows.length) return `<p class="muted">None in this range.</p>`;
    return `<table class="tbl cards"><thead><tr><th>Card</th><th title="Reviews in range">Rev.</th><th>A</th><th>H</th><th>G</th><th>E</th><th title="Review-card lapses">Lapses</th><th title="Median answer time recorded by Anki">Median</th><th></th></tr></thead><tbody>` +
      rows.map((c) => `<tr><td class="snip">${c.flagged ? '<span class="flagdot" title="Flagged in Anki">⚑</span> ' : ""}${esc(c.text || "")}</td><td>${c.reviews}</td><td>${c.again}</td><td>${c.hard}</td><td>${c.good}</td><td>${c.easy}</td><td>${c.lapses}</td><td>${c.median_s == null ? "–" : c.median_s + " s"}</td>` +
        `<td class="act"><button class="lnk" data-view="${c.cid}">Review</button> <button class="lnk" data-browse="${c.cid}">Browse</button></td></tr>`).join("") + "</tbody></table>" +
      (opts && opts.exportName ? `<button class="btn ghost" data-exportcards="${opts.exportName}">Export CSV</button>` : "");
  }
  function wireCards(root, rows) {
    root.addEventListener("click", (e) => {
      const v = e.target.closest("[data-view]"), b = e.target.closest("[data-browse]"), x = e.target.closest("[data-exportcards]");
      if (v) openViewer(+v.dataset.view);
      if (b) call("browse", { cids: [+b.dataset.browse] });
      if (x && rows) call("export", { kind: x.dataset.exportcards, rows: [["card_id", "card", "reviews", "again", "hard", "good", "easy", "lapses", "median_s", "flagged"]].concat(rows.map((c) => [c.cid, c.text, c.reviews, c.again, c.hard, c.good, c.easy, c.lapses, c.median_s, c.flagged ? 1 : 0])) });
    });
  }
  const NOTE_HIST = `<p class="fine">Ratings are your own Anki button presses (subjective), not exam scores. Topic grouping, the Flag filter and the Marked filter use each card's <b>current</b> tags, flag and marked status; Anki does not record these at review time.</p>`;

  // ---------------------------------------------------------------- overview
  async function pOverview() {
    loading();
    const r = await call("overview", qs());
    if (r.error) return setView(`<p class="err">${esc(r.error)}</p>`);
    const m = r.metrics;
    const v = setView(`<h1>Overview</h1>
<div class="tiles">${tile("Reviews", num(m.reviews))}${tile("Unique cards", num(m.cards))}${tile("Study time (Anki-recorded)", Math.round(m.time_total_s / 60) + " min")}
${tile("Again", fmtPct(m.again_pct))}${tile("Good + Easy", fmtPct(m.good_easy_pct))}${tile("Median answer time", m.time_median_s == null ? "–" : m.time_median_s + " s", m.reveal_samples ? `time to reveal: ${m.reveal_median_s} s (n=${m.reveal_samples})` : "")}
${tile("First-attempt Again", fmtPct(m.first.again_pct), `repeats same day: ${fmtPct(m.repeat.again_pct)}`)}
${tile("Retention (review cards)", fmtPct(r.retention.mature), `mature n=${r.retention.mature_n} · young ${fmtPct(r.retention.young)}`)}
${tile("Study days", `${r.consistency.days_studied}/${r.consistency.days}`, `streak ${r.consistency.streak} d`)}</div>
${small(m)}<section><h2>Rating distribution</h2>${bar(m.counts, { big: true })}${legend()}</section>
<section><h2>Daily reviews</h2>${chartDaily(r.series)}<button class="btn ghost" id="exp-daily">Export daily CSV</button></section>
<div class="cols"><section><h2>By card type</h2><table class="tbl"><thead><tr><th>Type</th><th>Reviews</th><th>Again %</th></tr></thead><tbody>${r.by_kind.map((k) => `<tr><td>${k.kind}</td><td>${num(k.reviews)}</td><td>${fmtPct(k.again_pct)}</td></tr>`).join("") || '<tr><td colspan="3" class="muted">No reviews</td></tr>'}</tbody></table>
<p class="fine">Retention = share of review-card answers not rated Again (mature = interval ≥ 21 days). ${r.fsrs ? "FSRS is enabled; Anki's own Statistics screen shows FSRS retrievability and true retention." : "FSRS is off in this collection."}</p></section>
<section><h2>Decks</h2><table class="tbl"><thead><tr><th>Deck</th><th>Reviews</th><th>Ratings</th><th>Again %</th><th>Min</th></tr></thead><tbody>${r.decks.map((d) => `<tr><td>${esc(d.name)}</td><td>${num(d.reviews)}</td><td style="min-width:120px">${bar(d.counts)}</td><td>${fmtPct(d.again_pct)}</td><td>${d.minutes}</td></tr>`).join("") || '<tr><td colspan="5" class="muted">No reviews</td></tr>'}</tbody></table></section></div>
${NOTE_HIST}<p class="fine">Computed in ${r.ms} ms in the background from Anki's review log (includes reviews made before this add-on was installed).</p>`);
    $("#exp-daily", v).addEventListener("click", () => call("export", { kind: "daily_reviews", rows: [["day", "reviews", "unique_cards", "again", "hard", "good", "easy", "minutes"]].concat(r.series.map((d) => [d.day, d.reviews, d.cards, d.again, d.hard, d.good, d.easy, d.minutes])) }));
  }

  // ---------------------------------------------------------------- topics
  const SORTS = { difficulty: "Difficulty (Again %)", volume: "Review volume", speed: "Recall speed (slowest first)", improvement: "Recent improvement", alpha: "Alphabetical" };
  function sortRows(rows, key) {
    const f = {
      difficulty: (a, b) => (b.metrics.again_pct || 0) - (a.metrics.again_pct || 0),
      volume: (a, b) => b.metrics.reviews - a.metrics.reviews,
      speed: (a, b) => (b.metrics.time_median_s || 0) - (a.metrics.time_median_s || 0),
      improvement: (a, b) => ((a.trend && a.trend.change) ?? 99) - ((b.trend && b.trend.change) ?? 99),
      alpha: (a, b) => String(a.name || a.label).localeCompare(String(b.name || b.label)),
    }[key];
    return rows.slice().sort(f);
  }
  function topicTable(rows, clickAttr) {
    return `<table class="tbl topics"><thead><tr><th>Category</th><th>Reviews</th><th>Cards</th><th style="width:28%">Ratings</th><th>Again</th><th>Good+Easy</th><th title="First rating of a card on a study day">1st-try Again</th><th>Median</th><th title="Again % change, last 7 days vs the 23 days before">Trend</th><th></th></tr></thead><tbody>` +
      rows.map((r) => { const m = r.metrics; return `<tr><td><button class="lnk strong" ${clickAttr(r)}>${esc(r.name || r.label)}</button>${small(m)}${r.has_children ? ' <span class="muted" title="Has sub-categories">▸</span>' : ""}</td><td>${num(m.reviews)}</td><td>${num(m.cards)}</td><td>${bar(m.counts)}</td><td>${fmtPct(m.again_pct)}</td><td>${fmtPct(m.good_easy_pct)}</td><td>${fmtPct(m.first.again_pct)}</td><td>${m.time_median_s == null ? "–" : m.time_median_s + " s"}</td><td>${trendTxt(r.trend)}</td><td class="act">${r.index != null ? `<button class="lnk" data-edit="${r.index}" title="Edit group">Edit</button> <button class="lnk" data-up="${r.index}" title="Move up" aria-label="Move up">↑</button><button class="lnk" data-down="${r.index}" title="Move down" aria-label="Move down">↓</button> <button class="lnk danger" data-del="${r.index}">Delete</button>` : ""}</td></tr>`; }).join("") + "</tbody></table>";
  }
  function topicCsv(rows) {
    return [["category", "reviews", "cards", "again", "hard", "good", "easy", "again_pct", "good_easy_pct", "first_try_again_pct", "median_s", "trend_change_pts", "small_sample"]].concat(rows.map((r) => { const m = r.metrics; return [r.name || r.tag, m.reviews, m.cards, m.counts.again, m.counts.hard, m.counts.good, m.counts.easy, m.again_pct, m.good_easy_pct, m.first.again_pct, m.time_median_s, r.trend ? r.trend.change : "", m.small_sample ? 1 : 0]; }));
  }
  async function pTopics(sel) {
    if (sel && (sel.index != null || sel.tag)) return pTopicDetail(sel);
    loading();
    const r = await call("topics", qs());
    if (r.error) return setView(`<p class="err">${esc(r.error)}</p>`);
    const rows = sortRows(r.rows, D.sort);
    const v = setView(`<h1>Topics</h1>
<div class="bar-row"><button class="btn" id="new-group">New analytics group</button>
<label>Sort <select id="sort">${Object.entries(SORTS).map(([k, l]) => `<option value="${k}"${k === D.sort ? " selected" : ""}>${l}</option>`).join("")}</select></label>
<button class="btn ghost" id="exp-topics">Export CSV</button></div>
${r.auto ? `<div class="note">Showing your most-reviewed tag families automatically. <b>Create a group</b> to track exactly the tags you choose (e.g. a whole resource tag family, one subject, or any combination), with a breakdown of every sub-topic beneath it.</div>` : ""}
${rows.length ? topicTable(rows, (x) => (r.auto ? `data-tag="${esc(x.group.include[0])}"` : `data-open="${x.index}"`)) : `<p class="muted">No reviews in this range.</p>`}
<p class="fine">A card can belong to several categories; each category counts it once, and overall totals (Overview) are never inflated by overlaps. Overall Again rate in this range: ${fmtPct(r.overall.again_pct)} (${num(r.overall.reviews)} reviews).</p>${NOTE_HIST}`);
    if (r.auto) rows.forEach((x) => delete x.index);
    $("#new-group", v).addEventListener("click", () => groupEditor(null));
    $("#sort", v).addEventListener("change", (e) => { D.sort = e.target.value; pTopics(); });
    $("#exp-topics", v).addEventListener("click", () => call("export", { kind: "topic_performance", rows: topicCsv(rows) }));
    v.addEventListener("click", async (e) => {
      const t = e.target.closest("button");
      if (!t) return;
      const d = t.dataset;
      if (d.open != null) pTopicDetail({ index: +d.open });
      else if (d.tag) pTopicDetail({ tag: d.tag });
      else if (d.edit != null) groupEditor(+d.edit);
      else if (d.up != null || d.down != null) { const g = await call("group_move", { index: +(d.up ?? d.down), dir: d.up != null ? -1 : 1 }); D.init.groups = g.groups; pTopics(); }
      else if (d.del != null) { if (confirm("Delete this analytics group? Your Anki tags are not affected.")) { const g = await call("group_delete", { index: +d.del }); D.init.groups = g.groups; pTopics(); } }
    });
  }
  async function pTopicDetail(sel) {
    loading();
    const r = await call("topics", Object.assign(qs(), sel));
    if (r.error) return setView(`<p class="err">${esc(r.error)}</p>`);
    const m = r.metrics;
    const crumbs = [`<button class="lnk" data-back="1">Topics</button>`, `<button class="lnk" data-drill="">${esc(r.name)}</button>`];
    if (sel.drill) { const parts = sel.drill.split("::"); crumbs.push(`<span>${esc(parts[parts.length - 1])}</span>`); }
    const kids = sortRows(r.children.map((c) => Object.assign({ name: c.label }, c)), D.sort);
    const v = setView(`<nav class="crumbs" aria-label="Breadcrumb">${crumbs.join(" › ")}</nav><h1>${esc(sel.drill ? sel.drill.split("::").pop() : r.name)}</h1>
<div class="tiles">${tile("Reviews", num(m.reviews))}${tile("Cards reviewed", num(m.cards), r.available ? `of ${num(r.available)} unsuspended cards in this category` : "")}
${tile("Again", fmtPct(m.again_pct))}${tile("Good + Easy", fmtPct(m.good_easy_pct))}${tile("1st-try Again", fmtPct(m.first.again_pct))}${tile("Median time", m.time_median_s == null ? "–" : m.time_median_s + " s")}
${tile("Lapses", num(m.lapses))}${tile("Again % trend (7 d vs prior)", trendTxt(r.trend))}</div>${small(m)}
${bar(m.counts, { big: true })}${legend()}
${r.weak.length ? `<section><h2>Needs attention</h2><ul class="reasons">${r.weak.slice(0, 8).map((w) => `<li><button class="lnk strong" data-drill="${esc(w.tag)}">${esc(w.label)}</button> — ${w.reasons.map(esc).join("; ")}</li>`).join("")}</ul></section>` : ""}
<section><h2>${kids.length ? "Sub-categories" : "No sub-categories"}</h2>${kids.length ? `<label>Sort <select id="sort">${Object.entries(SORTS).map(([k, l]) => `<option value="${k}"${k === D.sort ? " selected" : ""}>${l}</option>`).join("")}</select></label> <button class="btn ghost" id="exp-kids">Export CSV</button>` + topicTable(kids, (x) => `data-drill="${esc(x.tag)}"`) : ""}</section>
<section id="cardsec"><h2>Cards (most-missed first)</h2>${cardRows(r.cards, { exportName: "topic_cards" })}</section>
<div class="bar-row"><button class="btn ghost" data-browsetag="${esc(sel.drill || (r.group.include || [])[0] || "")}">Open these tags in Browser</button></div>${NOTE_HIST}`);
    wireCards($("#cardsec", v), r.cards);
    const s = $("#sort", v); if (s) s.addEventListener("change", (e) => { D.sort = e.target.value; pTopicDetail(sel); });
    const ek = $("#exp-kids", v); if (ek) ek.addEventListener("click", () => call("export", { kind: "subtopic_performance", rows: topicCsv(kids) }));
    v.addEventListener("click", (e) => {
      const t = e.target.closest("button"); if (!t) return;
      if (t.dataset.back) pTopics();
      else if (t.dataset.drill != null) pTopicDetail(Object.assign({}, sel, { drill: t.dataset.drill || undefined }));
      else if (t.dataset.browsetag) call("browse", { tag: t.dataset.browsetag });
    });
  }

  // group editor with hierarchical tag picker
  function groupEditor(index) {
    const g0 = index != null ? D.init.groups[index] : { name: "", include: [], exclude: [], mode: "any", breakdown: true, deck: "" };
    const g = JSON.parse(JSON.stringify(g0));
    modal(`<h2>${index != null ? "Edit" : "New"} analytics group</h2>
<label class="row">Display name <input id="g-name" value="${esc(g.name)}" placeholder="e.g. Cardiology"></label>
<div class="row">Match <label><input type="radio" name="g-mode" value="any"${g.mode !== "all" ? " checked" : ""}> any included tag (OR)</label> <label><input type="radio" name="g-mode" value="all"${g.mode === "all" ? " checked" : ""}> all included tags (AND)</label></div>
<div class="row"><b>Include</b> <span id="g-inc" class="chips"></span></div><div class="row"><b>Exclude</b> <span id="g-exc" class="chips"></span></div>
<label class="row">Only cards in deck <select id="g-deck"><option value="">Any deck</option>${D.init.decks.map((d) => `<option value="${d.id}"${String(g.deck) === String(d.id) ? " selected" : ""}>${esc(d.name)}</option>`).join("")}</select></label>
<label class="row"><input type="checkbox" id="g-break"${g.breakdown !== false ? " checked" : ""}> Break down into each included tag's sub-categories</label>
<div class="tagpick"><input id="g-search" type="search" placeholder="Search your tags…" aria-label="Search tags"><div id="g-tree" role="tree" aria-label="Your tags"></div></div>
<p class="fine">Tags include all their descendants (e.g. choosing a parent tag includes every tag beneath it, including ones added later). Your Anki tags are never changed.</p>
<div class="btns"><button class="btn" id="g-save">Save group</button><button class="btn ghost" id="g-cancel">Cancel</button></div><p id="g-err" class="err" role="alert"></p>`);
    const chips = () => {
      ["inc", "exc"].forEach((w) => {
        const list = w === "inc" ? g.include : g.exclude;
        $("#g-" + w).innerHTML = list.length ? list.map((t, i) => `<span class="chip">${esc(t)}<button aria-label="Remove ${esc(t)}" data-rm="${w}:${i}">×</button></span>`).join("") : `<span class="muted">none</span>`;
      });
    };
    chips();
    const nodeHtml = (n) => `<div class="tn" role="treeitem" aria-expanded="false" data-tag="${esc(n.tag)}"><button class="tw" aria-label="Expand ${esc(n.label)}" ${n.descendants > 1 ? "" : "disabled"}>${n.descendants > 1 ? "▸" : "·"}</button><span class="tl">${esc(n.label)}</span>${n.descendants > 1 ? `<span class="muted"> ${n.descendants - 1} below</span>` : ""}<button class="mini" data-inc="${esc(n.tag)}">+ include</button><button class="mini" data-exc="${esc(n.tag)}">− exclude</button><div class="kids"></div></div>`;
    const load = async (prefix, el) => { const r = await call("tags", { prefix }); el.innerHTML = r.children.map(nodeHtml).join("") || `<span class="muted">No tags</span>`; };
    load("", $("#g-tree"));
    let st;
    $("#g-search").addEventListener("input", (e) => {
      clearTimeout(st);
      const q = e.target.value.trim();
      st = setTimeout(async () => {
        if (!q) return load("", $("#g-tree"));
        const r = await call("tags", { q });
        $("#g-tree").innerHTML = r.search.map((t) => nodeHtml({ tag: t, label: t, descendants: 1 })).join("") || `<span class="muted">No matching tags</span>`;
      }, 200);
    });
    $("#modal").onclick = async (e) => {
      const b = e.target.closest("button"); if (!b) return;
      const d = b.dataset;
      if (b.classList.contains("tw")) {
        const tn = b.closest(".tn"); const kids = $(".kids", tn);
        const open = tn.getAttribute("aria-expanded") === "true";
        tn.setAttribute("aria-expanded", open ? "false" : "true"); b.textContent = open ? "▸" : "▾";
        if (!open && !kids.childElementCount) await load(tn.dataset.tag, kids);
        kids.hidden = open;
      } else if (d.inc) { if (!g.include.includes(d.inc)) g.include.push(d.inc); if (!$("#g-name").value) $("#g-name").value = d.inc.split("::").pop(); chips(); }
      else if (d.exc) { if (!g.exclude.includes(d.exc)) g.exclude.push(d.exc); chips(); }
      else if (d.rm) { const [w, i] = d.rm.split(":"); (w === "inc" ? g.include : g.exclude).splice(+i, 1); chips(); }
      else if (b.id === "g-cancel") closeModal();
      else if (b.id === "g-save") {
        g.name = $("#g-name").value.trim() || (g.include[0] || "Group").split("::").pop();
        g.mode = $("input[name=g-mode]:checked").value; g.breakdown = $("#g-break").checked; g.deck = $("#g-deck").value;
        const r = await call("group_save", { group: g, index });
        if (r.error) { $("#g-err").textContent = r.error; return; }
        D.init.groups = r.groups; closeModal(); toast("Group saved"); pTopics();
      }
    };
  }

  // ---------------------------------------------------------------- weaknesses
  async function pWeak() {
    loading("Looking for patterns in your review history…");
    const r = await call("weaknesses", qs());
    if (r.error) return setView(`<p class="err">${esc(r.error)}</p>`);
    const sec = (id, title, rows, why) => `<section id="${id}"><h2>${title}</h2><p class="fine">${why}</p>${cardRows(rows, { exportName: id })}</section>`;
    const v = setView(`<h1>Weaknesses</h1>
<div class="note">Each item says exactly why it is listed, using simple rules over your own ratings (overall Again rate in this range: ${fmtPct(r.overall_again)}). Difficult cards are not the same as mastery of a whole subject, and nothing here predicts exam readiness.</div>
<section><h2>Topics to revisit</h2>${r.topics.length ? `<ul class="reasons">${r.topics.map((w) => `<li><button class="lnk strong" data-tag="${esc(w.tag)}">${esc(w.label)}</button> <span class="muted">(${w.reviews} reviews, ${w.cards} cards)</span><br>${w.reasons.map(esc).join(" · ")} <button class="lnk" data-review="${esc(w.tag)}">Review these cards</button></li>`).join("")}</ul>` : `<p class="muted">No topic stands out with at least 20 reviews in this range.</p>`}</section>
${r.low_exposure.length ? `<section><h2>Little exposure</h2><ul>${r.low_exposure.map((x) => `<li>${esc(x.name)}: ${x.reviews} reviews in range, ${x.available} unsuspended cards</li>`).join("")}</ul></section>` : ""}
${sec("forgotten", "Frequently forgotten", r.forgotten, "Rated Again two or more times in this range.")}
${sec("mature", "Mature cards forgotten", r.mature_lapses, "Again on a review with a previous interval of 21+ days.")}
${sec("slow", "Slow recall", r.slow, "Median answer time at least twice your median in this range (Anki-recorded time).")}
${sec("highconf", "High-confidence mistakes", r.high_conf, "You marked high confidence before revealing, then rated Again (only when confidence prompts are on).")}
${sec("flagged", "Flagged in Anki", r.flagged, "Cards with any Anki flag that you reviewed in this range.")}`);
    const all = [].concat(r.forgotten, r.mature_lapses, r.slow, r.high_conf, r.flagged);
    wireCards(v, null);
    v.addEventListener("click", (e) => {
      const t = e.target.closest("button"); if (!t) return;
      if (t.dataset.tag) { D.page = "topics"; pTopicDetail({ tag: t.dataset.tag }); }
      if (t.dataset.review) { D.page = "review"; D.reviewFilter = { kind: "again", tag: t.dataset.review }; nav("review"); }
      const x = t.dataset.exportcards; if (x) { const rows = { forgotten: r.forgotten, mature: r.mature_lapses, slow: r.slow, highconf: r.high_conf, flagged: r.flagged }[x] || all; call("export", { kind: "weak_" + x, rows: [["card_id", "card", "reviews", "again", "hard", "good", "easy", "lapses", "median_s"]].concat(rows.map((c) => [c.cid, c.text, c.reviews, c.again, c.hard, c.good, c.easy, c.lapses, c.median_s])) }); }
    }, true);
  }

  // ---------------------------------------------------------------- mistake review (read-only)
  const KINDS = { again: "Rated Again", hard: "Rated Hard", flagged: "Flagged in Anki", bookmarked: "Bookmarked", slow: "Slow recall", notes: "Has a personal note", lapses: "Repeated lapses (2+)", high_conf: "High-confidence mistakes", classified: "Already classified" };
  async function pReview() {
    const f = D.reviewFilter || (D.reviewFilter = { kind: "again", tag: "" });
    setView(`<h1>Mistake Review</h1><p class="fine">Read-only: revealing answers here never records an Anki review or changes scheduling.</p>
<div class="bar-row"><label>Show <select id="mk">${Object.entries(KINDS).map(([k, l]) => `<option value="${k}"${k === f.kind ? " selected" : ""}>${l}</option>`).join("")}</select></label>
<label>Tag <input id="mt" value="${esc(f.tag)}" placeholder="optional, e.g. a topic tag"></label><button class="btn ghost" id="mgo">Apply</button><button class="btn ghost" id="mexp">Export list</button></div>
<div class="split"><div id="mlist" class="list" role="listbox" aria-label="Cards"><div class="loading">Loading…</div></div><div id="mview" class="viewer"><p class="muted">Choose a card.</p></div></div>`);
    const go = () => { f.kind = $("#mk").value; f.tag = $("#mt").value.trim(); pReview(); };
    $("#mgo").addEventListener("click", go); $("#mk").addEventListener("change", go);
    $("#mt").addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
    const r = await call("mistakes", Object.assign(qs(), { filter: f }));
    if (r.error) { $("#mlist").innerHTML = `<p class="err">${esc(r.error)}</p>`; return; }
    D.mrows = r.rows;
    $("#mexp").onclick = () => call("export", { kind: "mistake_review", rows: [["card_id", "card", "reviews", "again", "hard", "lapses", "median_s", "error_type", "explanation"]].concat(r.rows.map((c) => [c.cid, c.text, c.reviews, c.again, c.hard, c.lapses, c.median_s, c.mistake ? c.mistake.type : "", c.mistake ? c.mistake.why : ""])) });
    $("#mlist").innerHTML = (r.total > r.rows.length ? `<p class="fine">Showing ${r.rows.length} of ${r.total}</p>` : "") + (r.rows.map((c, i) => `<button class="li" role="option" data-i="${i}"><span class="snip">${esc(c.text)}</span><span class="meta">${c.again ? `A×${c.again} ` : ""}${c.hard ? `H×${c.hard} ` : ""}${c.lapses ? `lapses ${c.lapses} ` : ""}${c.mistake ? "· " + esc(c.mistake.type) : ""}${c.bookmarked ? " ★" : ""}</span></button>`).join("") || `<p class="muted">No cards match.</p>`);
    $("#mlist").onclick = (e) => { const b = e.target.closest(".li"); if (b) { $$("#mlist .li").forEach((x) => x.setAttribute("aria-selected", "false")); b.setAttribute("aria-selected", "true"); showCard(D.mrows[+b.dataset.i].cid, $("#mview")); } };
  }
  function frameHtml(html, bodyclass) {
    return `<!doctype html><html><head><meta charset="utf-8"><base href="${location.origin}/"><style>body{margin:12px;font-family:-apple-system,Segoe UI,sans-serif}img{max-width:100%;height:auto}</style></head><body class="${esc(bodyclass)}"><div id="qa">${html}</div><script>window.pycmd=window.bridgeCommand=function(){return false};<\/script></body></html>`;
  }
  async function showCard(cid, el) {
    el.innerHTML = `<div class="loading">Loading card…</div>`;
    const c = await call("card", { cid });
    if (c.error) { el.innerHTML = `<p class="err">${esc(c.error)}</p>`; return; }
    const m = c.mistake || {};
    el.innerHTML = `<div class="vhead"><span class="muted">${esc(c.deck)}</span><span><button class="btn ghost" id="v-bm" aria-pressed="${c.bookmarked}">${c.bookmarked ? "★ Bookmarked" : "☆ Bookmark"}</button> <button class="btn ghost" id="v-br">Open in Browser</button></span></div>
<iframe id="v-frame" sandbox="allow-scripts" title="Card (read-only)"></iframe>
<div class="bar-row"><button class="btn" id="v-rev">Reveal answer</button><span class="fine">No review is recorded.</span></div>
<fieldset><legend>Why did I miss it? (optional)</legend>
<label class="row">Type <select id="v-type"><option value="">—</option>${D.init.error_types.map((t) => `<option${t === m.type ? " selected" : ""}>${esc(t)}</option>`).join("")}</select></label>
<label class="row col">Explanation <textarea id="v-why" rows="3" placeholder="What tripped you up?">${esc(m.why || "")}</textarea></label>
<label class="row col">Teach-back <textarea id="v-teach" rows="3" placeholder="Explain the concept or mechanism in your own words">${esc(m.teach || "")}</textarea></label>
<button class="btn" id="v-save">Save</button></fieldset>
<div class="row">Related: ${(c.tags || []).slice(0, 12).map((t) => `<button class="chip lnk" data-rel="${esc(t)}">${esc(t.split("::").slice(-2).join("::"))}</button>`).join(" ") || '<span class="muted">no tags</span>'}</div>`;
    const fr = $("#v-frame", el);
    let side = "q";
    const draw = () => { fr.srcdoc = frameHtml(side === "q" ? c.q : c.a, c.bodyclass); };
    draw();
    $("#v-rev", el).onclick = () => { side = side === "q" ? "a" : "q"; $("#v-rev", el).textContent = side === "q" ? "Reveal answer" : "Show question"; draw(); };
    $("#v-br", el).onclick = () => call("browse", { cids: [cid] });
    $("#v-bm", el).onclick = async () => { c.bookmarked = !c.bookmarked; await call("bookmark", { cid, nid: c.nid, on: c.bookmarked }); $("#v-bm", el).textContent = c.bookmarked ? "★ Bookmarked" : "☆ Bookmark"; $("#v-bm", el).setAttribute("aria-pressed", c.bookmarked); };
    $("#v-save", el).onclick = async () => { await call("mistake_save", { cid, type: $("#v-type", el).value, why: $("#v-why", el).value, teach: $("#v-teach", el).value }); toast("Saved locally"); };
    el.onclick = (e) => { const b = e.target.closest("[data-rel]"); if (b) call("browse", { tag: b.dataset.rel }); };
  }
  function openViewer(cid) {
    modal(`<div class="mhead"><h2>Card (read-only)</h2><button class="btn ghost" id="mx">Close</button></div><div id="mv" class="viewer"></div>`);
    $("#mx").onclick = closeModal;
    showCard(cid, $("#mv"));
  }

  // ---------------------------------------------------------------- notebook
  async function pNotebook() {
    const r = await call("notebook");
    const entries = r.entries || [];
    const folders = Array.from(new Set(entries.map((e) => e.folder || "General"))).sort();
    const v = setView(`<h1>Notebook</h1><p class="fine">Personal notes are stored only on this computer, in this profile's add-on data folder. They do not sync through AnkiWeb; use Settings → Data, backup &amp; reset to back them up.</p>
<div class="bar-row"><button class="btn" id="n-new">New note</button><input id="n-q" type="search" placeholder="Search notes, tags, dates…" aria-label="Search notes" value="${esc(D.nq || "")}">
<select id="n-f" aria-label="Folder"><option value="">All folders</option>${folders.map((f) => `<option${f === D.nf ? " selected" : ""}>${esc(f)}</option>`).join("")}</select>
<label><input type="checkbox" id="n-bm"${D.nbm ? " checked" : ""}> Bookmarked only</label>
<button class="btn ghost" id="n-csv">Export CSV</button><button class="btn ghost" id="n-md">Export Markdown</button></div><div id="n-list"></div>`);
    const draw = () => {
      const q = ($("#n-q").value || "").toLowerCase(); D.nq = q; D.nf = $("#n-f").value; D.nbm = $("#n-bm").checked;
      const rows = entries.filter((e) => (!D.nf || (e.folder || "General") === D.nf) && (!D.nbm || e.bookmark) &&
        (!q || [e.title, e.text, e.tag, e.folder, new Date((e.updated || 0) * 1000).toISOString().slice(0, 10)].join(" ").toLowerCase().includes(q)))
        .sort((a, b) => (b.updated || 0) - (a.updated || 0));
      $("#n-list").innerHTML = rows.map((e) => `<article class="note-card"><header><b>${esc(e.title || (e.kind === "card" ? "Card note" : "Note"))}</b> <span class="muted">${esc(e.folder || "General")}${e.tag ? " · " + esc(e.tag) : ""} · ${new Date((e.updated || 0) * 1000).toLocaleDateString()}</span>${e.bookmark ? " ★" : ""}</header><p>${esc(e.text).replace(/\n/g, "<br>")}</p><div class="btns">${e.cid ? `<button class="lnk" data-view="${e.cid}">View card</button>` : ""}<button class="lnk" data-edit="${esc(e.id)}">Edit</button><button class="lnk danger" data-del="${esc(e.id)}">Delete</button></div></article>`).join("") || `<p class="muted">No notes yet. Notes you write in the reviewer's Notes window are saved here too.</p>`;
    };
    draw();
    ["#n-q", "#n-f", "#n-bm"].forEach((s) => $(s, v).addEventListener("input", draw));
    $("#n-new").onclick = () => noteEditor({});
    $("#n-csv").onclick = () => call("export", { kind: "notebook", rows: [["id", "kind", "title", "folder", "tag", "card_id", "text", "updated"]].concat(entries.map((e) => [e.id, e.kind, e.title || "", e.folder || "", e.tag || "", e.cid || "", e.text || "", new Date((e.updated || 0) * 1000).toISOString()])) });
    $("#n-md").onclick = () => call("export", { kind: "notes_md" });
    $("#n-list").onclick = async (e) => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.view) openViewer(+b.dataset.view);
      if (b.dataset.edit) noteEditor(entries.find((x) => x.id === b.dataset.edit));
      if (b.dataset.del && confirm("Delete this note?")) { await call("note_delete", { id: b.dataset.del }); pNotebook(); }
    };
  }
  function noteEditor(e) {
    modal(`<h2>${e.id ? "Edit note" : "New note"}</h2><label class="row">Title <input id="ne-t" value="${esc(e.title || "")}"></label>
<label class="row">Folder <input id="ne-f" value="${esc(e.folder || "General")}" list="ne-fl"></label><label class="row">Topic tag <input id="ne-g" value="${esc(e.tag || "")}" placeholder="optional"></label>
<label class="row col">Note <textarea id="ne-x" rows="9">${esc(e.text || "")}</textarea></label><label class="row"><input type="checkbox" id="ne-b"${e.bookmark ? " checked" : ""}> Bookmark</label>
<div class="btns"><button class="btn" id="ne-s">Save</button><button class="btn ghost" id="ne-c">Cancel</button></div>`);
    $("#ne-c").onclick = closeModal;
    $("#ne-s").onclick = async () => { await call("note_save", { entry: Object.assign({}, e, { title: $("#ne-t").value, folder: $("#ne-f").value, tag: $("#ne-g").value, text: $("#ne-x").value, bookmark: $("#ne-b").checked }) }); closeModal(); pNotebook(); };
  }

  // ---------------------------------------------------------------- planner
  async function pPlanner() {
    loading();
    const r = await call("planner");
    if (r.error) return setView(`<p class="err">${esc(r.error)}</p>`);
    const g = Object.assign({ reviews: 0, new: 0, minutes: 0, weekly: 0 }, r.goals);
    const today = new Date(); today.setHours(0, 0, 0, 0);
    const exams = (r.exams || []).map((e) => { const d = new Date(e.date + "T00:00:00"); return Object.assign({ days: Math.round((d - today) / 86400000) }, e); }).sort((a, b) => a.days - b.days);
    const prog = (label, v, goal, unit) => `<div class="prog"><div class="pl">${label}: <b>${num(v)}</b>${goal ? ` / ${num(goal)} ${unit || ""}` : ` ${unit || ""}`}</div>${goal ? `<div class="pb" role="progressbar" aria-valuemin="0" aria-valuemax="${goal}" aria-valuenow="${v}"><span style="width:${Math.min(100, (100 * v) / goal)}%"></span></div>` : ""}</div>`;
    const estMin = Math.round((r.due_now * r.sec_per_card) / 60);
    const v = setView(`<h1>Planner</h1>
<div class="cols"><section><h2>Upcoming exams</h2>${exams.map((e, i) => `<div class="exam"><b>${esc(e.name)}</b> <span class="muted">${esc(e.date)}</span> <span class="count">${e.days >= 0 ? e.days + " days" : "past"}</span>${e.days >= 0 && e.days <= 60 ? `<div class="fine">Native forecast until then: ${num(r.forecast.slice(0, e.days + 1).reduce((a, d) => a + d.due, 0))} reviews ≈ ${Math.round((r.forecast.slice(0, e.days + 1).reduce((a, d) => a + d.due, 0) * r.sec_per_card) / 3600)} h at your pace (excludes new cards)</div>` : ""}<button class="lnk danger" data-delx="${i}">Remove</button></div>`).join("") || '<p class="muted">No exams yet.</p>'}
<div class="row"><input id="x-name" placeholder="Exam name (e.g. boards, shelf exam)"><input id="x-date" type="date" aria-label="Exam date"><button class="btn" id="x-add">Add</button></div></section>
<section><h2>Today</h2>${prog("Reviews", r.today.reviews, g.reviews)}${prog("New cards", r.today.new, g.new)}${prog("Study minutes (Anki-recorded)", r.today.minutes, g.minutes, "min")}${prog("This week (7 days)", r.week_reviews, g.weekly, "reviews")}
<p>Due now across all decks: <b>${num(r.due_now)}</b> ≈ <b>${estMin} min</b> at your recent pace (${r.sec_per_card} s/card). Study streak: <b>${r.streak}</b> day${r.streak === 1 ? "" : "s"}.</p></section></div>
<section><h2>Goals</h2><div class="row">${[["reviews", "Daily reviews"], ["new", "Daily new cards"], ["minutes", "Daily minutes"], ["weekly", "Weekly reviews"]].map(([k, l]) => `<label>${l} <input type="number" min="0" max="100000" id="g-${k}" value="${g[k] || 0}" style="width:90px"></label>`).join(" ")}<button class="btn" id="g-save">Save goals</button></div>
<p class="fine">Goals only track progress. They never change Anki's daily limits, scheduling or suspended cards. The reviews goal also appears in the reviewer's progress display.</p></section>
<section><h2>Review forecast (next 60 days, from Anki's scheduler)</h2>${chartForecast(r.forecast)}</section>`);
    const save = async (exList) => { await call("planner_save", { goals: { reviews: +$("#g-reviews").value, new: +$("#g-new").value, minutes: +$("#g-minutes").value, weekly: +$("#g-weekly").value }, exams: exList }); toast("Saved"); pPlanner(); };
    $("#g-save", v).onclick = () => save(r.exams);
    $("#x-add", v).onclick = () => { const n = $("#x-name").value.trim(), d = $("#x-date").value; if (!d) return toast("Pick a date"); save((r.exams || []).concat([{ name: n || "Exam", date: d }])); };
    v.addEventListener("click", (e) => { const b = e.target.closest("[data-delx]"); if (b) { const ex = exams.slice(); ex.splice(+b.dataset.delx, 1); save(ex.map((x) => ({ name: x.name, date: x.date }))); } });
  }

  // ---------------------------------------------------------------- last session report
  async function pReport() {
    loading();
    const r = await call("report");
    if (!r || !r.reviews) return setView(`<h1>Last Session</h1><p class="muted">No session recorded yet. Reports are created when you finish reviewing in Exam Block mode.</p>`);
    const c = r.counts || {};
    const recs = [];
    if (r.difficult_cards && r.difficult_cards.length) recs.push(`Revisit the ${r.difficult_cards.length} card(s) you missed more than once in <b>Mistake Review</b>.`);
    const worst = (r.groups || []).filter((g) => g.reviews >= 10).sort((a, b) => (b.again_pct || 0) - (a.again_pct || 0))[0];
    if (worst && worst.again_pct > (r.again_pct || 0)) recs.push(`Highest Again rate among your groups this session: <b>${esc(worst.name)}</b> (${worst.again_pct}%).`);
    if (r.goal && r.today < r.goal) recs.push(`${r.goal - r.today} more reviews to reach today's goal.`);
    const v = setView(`<h1>Last Session</h1><p class="muted">${esc(r.deck || "")} · ${new Date(r.t * 1000).toLocaleString()}</p>
<div class="tiles">${tile("Reviews", num(r.reviews))}${tile("Unique cards", num(r.cards))}${tile("Active time", r.active_min + " min", "pauses excluded")}${tile("Per review", r.per_card_s == null ? "–" : r.per_card_s + " s", "active time ÷ reviews")}
${tile("Time to reveal (median)", r.q_median_s == null ? "–" : r.q_median_s + " s")}${tile("Time on answer (median)", r.a_median_s == null ? "–" : r.a_median_s + " s")}${tile("Again", fmtPct(r.again_pct), `first attempts: ${fmtPct(r.first_again_pct)}`)}${tile("Flagged / notes", `${r.flagged} / ${r.notes}`)}
${r.goal ? tile("Daily goal", `${r.today}/${r.goal}`) : ""}</div>${bar(c, { big: true })}${legend()}
${r.comparison ? `<p>Compared with your previous ${r.comparison.sessions} session(s) on this deck: Again ${fmtPct(r.comparison.again_pct)} → ${fmtPct(r.again_pct)}, ${r.comparison.per_card_s} s → ${r.per_card_s} s per review.</p>` : ""}
${recs.length ? `<section><h2>Suggestions</h2><ul>${recs.map((x) => `<li>${x}</li>`).join("")}</ul></section>` : ""}
${(r.groups || []).length ? `<section><h2>Your analytics groups</h2><table class="tbl"><thead><tr><th>Group</th><th>Reviews</th><th style="width:40%">Ratings</th><th>Again</th></tr></thead><tbody>${r.groups.map((g) => `<tr><td>${esc(g.name)}</td><td>${g.reviews}</td><td>${bar(g.counts)}</td><td>${fmtPct(g.again_pct)}</td></tr>`).join("")}</tbody></table></section>` : ""}
${(r.difficult_cards || []).length ? `<section id="dc"><h2>Difficult this session</h2><ul>${r.difficult_cards.map((d) => `<li>${esc(d.text)} <button class="lnk" data-view="${d.cid}">Review</button></li>`).join("")}</ul></section>` : ""}
<div class="bar-row"><button class="btn ghost" id="r-exp">Export CSV</button><label>Show this summary <select id="r-trig">${[["deck", "when a deck is finished"], ["session", "after every session"], ["daily", "when all of today's reviews are done"], ["block", "as a short note after each block"], ["manual", "only when I open it"], ["never", "never"]].map(([k, l]) => `<option value="${k}"${D.cfg.summary_trigger === k ? " selected" : ""}>${l}</option>`).join("")}</select></label></div>`);
    v.addEventListener("click", (e) => { const b = e.target.closest("[data-view]"); if (b) openViewer(+b.dataset.view); });
    $("#r-trig", v).onchange = async (e) => { const x = await call("set", { values: { summary_trigger: e.target.value } }); D.cfg = x.cfg; toast("Saved"); };
    $("#r-exp", v).onclick = () => call("export", { kind: "session_report", rows: [["metric", "value"], ["deck", r.deck], ["when", new Date(r.t * 1000).toISOString()], ["reviews", r.reviews], ["unique_cards", r.cards], ["again", c.again], ["hard", c.hard], ["good", c.good], ["easy", c.easy], ["again_pct", r.again_pct], ["active_min", r.active_min], ["per_card_s", r.per_card_s], ["median_reveal_s", r.q_median_s], ["median_answer_s", r.a_median_s], ["flagged", r.flagged], ["notes", r.notes]].concat((r.groups || []).map((g) => ["group:" + g.name, `${g.reviews} reviews, Again ${g.again_pct}%`])) });
  }

  // ---------------------------------------------------------------- settings
  const VIS_LABELS = {
    show_remaining_counts: "Remaining new / learning / review counts", show_block_total: "Total number of blocks", show_block_number: "Current block number",
    show_card_position: "Current card position", show_sidebar_numbers: "Sidebar question numbers", show_block_timer: "Block timer",
    show_session_timer: "Session timer", show_eta: "Estimated time remaining", show_goal_progress: "Daily goal progress", show_intervals: "Rating interval labels (e.g. 10m, 3d)",
  };
  const SHORTCUT_ACTIONS = { labs: "Labs", notes: "Notes", calc: "Calculator", settings: "Settings menu", pause: "Pause", end: "End session", flag: "Flag", bookmark: "Bookmark", highlight: "Highlight selection", strike: "Strike out selection", reveal: "Reveal hidden progress", image: "Image viewer", prev: "Previous", next: "Next", sidebar: "Collapse sidebar", conf1: "Confidence low", conf2: "Confidence medium", conf3: "Confidence high" };
  const SHORTCUT_DEFAULTS = { labs: "L", notes: "N", calc: "C", settings: "S", pause: "P", end: "E", flag: "F", bookmark: "B", highlight: "H", strike: "X", reveal: "R", image: "I", prev: "[", next: "]", sidebar: "K", conf1: "1", conf2: "2", conf3: "3" };
  function pSettings() {
    const c = D.cfg;
    const tg = (k, l, hint) => `<label class="set" data-s="${esc(l)}"><input type="checkbox" data-k="${k}"${c[k] !== false && c[k] ? " checked" : ""}> ${esc(l)}${hint ? `<span class="fine"> — ${hint}</span>` : ""}</label>`;
    const sel = (k, l, opts) => `<label class="set" data-s="${esc(l)}">${esc(l)} <select data-k="${k}">${opts.map(([v, t]) => `<option value="${v}"${String(c[k]) === String(v) ? " selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`;
    const numIn = (k, l, min, max, unit) => `<label class="set" data-s="${esc(l)}">${esc(l)} <input type="number" data-k="${k}" data-num="1" min="${min}" max="${max}" value="${c[k] ?? ""}" style="width:80px"> ${unit || ""}</label>`;
    const sc = Object.assign({}, SHORTCUT_DEFAULTS, c.shortcuts || {});
    const userPresets = D.init.presets || [];
    const modes = Object.entries(D.init.builtin_presets);
    const curMode = modes.some(([k]) => k === c.study_preset) ? c.study_preset : "custom";
    const op = (k) => (D.open && D.open[k] ? " open" : "");
    const v = setView(`<h1>Settings</h1><input id="s-q" type="search" placeholder="Search settings…" aria-label="Search settings" class="wide">
<p class="fine">Settings only change how this add-on looks and behaves. They never change Anki scheduling, FSRS, deck options or your cards, and they apply instantly.</p>
<section class="sect" data-sect="mode"><h2>Study mode</h2>
<div class="presets" role="radiogroup" aria-label="Study mode">${modes.map(([k, p]) => `<button role="radio" aria-checked="${curMode === k}" class="pcard mode${curMode === k ? " on" : ""}" data-apply="${k}"><b>${esc(p.name)}</b><span>${esc(p.desc)}</span></button>`).join("")}<div class="pcard mode${curMode === "custom" ? " on" : ""}" role="radio" aria-checked="${curMode === "custom"}" aria-disabled="true"><b>Custom</b><span>${curMode === "custom" ? "You have adjusted individual settings." : "Change any setting below and your mix is kept as Custom."}</span></div></div>
<p class="fine">A study mode sets layout, progress display, sidebar colours and the timer together. Your notes, bookmarks and history are never affected.</p></section>
<section class="sect" data-sect="everyday"><h2>Everyday</h2>
${sel("color_theme", "Theme", [["default", "Light"], ["dark", "Dark"], ["system", "Follow Anki / system"]])}
${sel("text_scale", "Text size", [[90, "90%"], [100, "100%"], [115, "115%"], [125, "125%"], [150, "150%"], [175, "175%"], [200, "200%"]])}
${sel("card_position", "Card position", [["center", "Centered"], ["original", "Left (original)"], ["left", "Left, adjustable width"], ["right", "Right"], ["full", "Full width"]])}
${sel("sidebar_mode", "Sidebar", [["dots", "Coloured by your rating"], ["classic", "Plain (exam style)"], ["numbers", "Coloured numbers"], ["rows", "Coloured rows"]])}
<div class="set" data-s="progress visibility hide numbers counts timers"><span>Progress</span><div class="presets compact" role="radiogroup" aria-label="Progress visibility">${[["full", "Show all", "Counts, timers and totals"], ["block", "This block only", "Hide overall workload"], ["onecard", "Hide all", "One card at a time, no numbers"], ["custom", "Custom", "Choose items under Advanced"]].map(([k, l, d]) => `<button role="radio" aria-checked="${c.progress_preset === k}" class="pcard${c.progress_preset === k ? " on" : ""}" data-pp="${k}"><b>${l}</b><span>${d}</span></button>`).join("")}</div></div>
${tg("show_intervals", "Show next-review times on the rating buttons (e.g. 10m, 3d)")}
${tg("show_native_mark", "Show Anki's marked star", "display only")}${tg("show_native_flag", "Show Anki's coloured flag", "display only")}
</section>
<details class="adv" data-d="adv"${op("adv")}><summary>Advanced settings</summary>
<section class="sect" data-sect="progress"><h2>Progress details</h2>
${Object.entries(VIS_LABELS).filter(([k]) => k !== "show_intervals").map(([k, l]) => tg(k, l)).join("")}${tg("show_card_timer", "Per-card question/answer timer")}
<p class="fine">Hidden statistics are still calculated. Press Alt+${esc(sc.reveal)} (or the eye button in the toolbar) to reveal them for a few seconds.</p><button class="btn ghost" data-reset="progress">Reset section</button></section>
<section class="sect" data-sect="layout"><h2>Card layout &amp; readability</h2>
<div class="lay-wrap"><div class="lay-controls">
<div class="row"><button class="btn" data-lay="comfortable">Centered, comfortable width</button><button class="btn ghost" data-lay="original">Original Anki-style layout</button></div>
${sel("question_max_width", "Reading width", [[600, "Narrow (600 px)"], [700, "Original (700 px)"], [760, "Comfortable (760 px)"], [1000, "Wide (1000 px)"], [0, "Full width"]].concat([600, 700, 760, 1000, 0].includes(+c.question_max_width) ? [] : [[c.question_max_width, `Custom (${c.question_max_width} px)`]]))}
<label class="set" data-s="custom width">Custom width <input type="range" min="400" max="1600" step="20" data-k="question_max_width" data-num="1" value="${+c.question_max_width || 1600}"> <span id="cw">${+c.question_max_width ? c.question_max_width + " px" : "full"}</span></label>
<label class="set" data-s="horizontal padding">Side padding <input type="range" min="0" max="120" step="2" data-k="card_padding" data-num="1" value="${c.card_padding ?? 30}"> <span id="cp">${c.card_padding ?? 30} px</span></label>
${sel("text_align", "Text alignment", [["left", "Left aligned (original)"], ["template", "As in the card template"], ["center", "Centered"]])}
${tg("center_rating_buttons", "Center the rating buttons under the card")}
<p class="fine">Position and text alignment are independent: you can center the card on screen and keep paragraphs left aligned. These settings only move the add-on's own containers and never change card templates or your collection.</p></div>
<div class="lay-preview" aria-label="Live preview of the card layout">${layoutPreview(c)}</div></div></section>
<section class="sect" data-sect="appearance"><h2>Sidebar, colours &amp; toolbar</h2>
${sel("rating_palette", "Sidebar rating colours", [["standard", "Standard (red / amber / green / blue)"], ["colorblind", "Colour-blind friendly"], ["custom", "Custom…"]])}
<div class="set custom-colors" data-s="custom rating colours" ${c.rating_palette === "custom" ? "" : "hidden"}>${RK.map((k) => `<label>${RL[k]} <input type="color" data-color="${k}" value="${(c.rating_colors || {})[k] || PAL.standard[k]}"></label>`).join(" ")}<span id="contrast" class="fine"></span></div>
${tg("color_rating_buttons", "Colour-code rating buttons", "Again/Hard/Good/Easy use the colours above; off keeps the exam-style buttons")}
<label class="set" data-s="sidebar width">Sidebar width <input type="range" min="70" max="260" data-k="sidebar_width" data-num="1" value="${c.sidebar_width || 105}"> <span id="sbw">${c.sidebar_width || 105}px</span></label>
${tg("sidebar_compact", "Compact sidebar (smaller rows, for small screens)")}${tg("sidebar_native_indicators", "Small Anki star/flag beside sidebar numbers")}${tg("sidebar_collapsed", "Collapse the sidebar")}
<label class="set" data-s="accent colour">Accent colour <input type="color" id="accent" value="${c.accent_color || "#1d4a5a"}"> <button class="lnk" id="accent-reset">Default</button></label>
${tg("reduced_motion", "Reduce motion")}${tg("show_labs_button", "Toolbar: Labs button")}${tg("show_notes_button", "Toolbar: Notes button")}${tg("show_calc_button", "Toolbar: Calculator button")}
${tg("pin_rating_buttons", "Keep rating buttons pinned at the bottom")}${tg("hide_side_panels", "Hide other add-ons' side panels during Exam Block mode")}${tg("toolbar_link", "Show an Analytics link in Anki's top toolbar", "applies after restart")}
<button class="btn ghost" data-reset="appearance">Reset section</button></section>
<section class="sect" data-sect="blocks"><h2>Blocks &amp; timers</h2><h2>Blocks &amp; timers</h2>${numIn("block_size", "Block size", 1, 100, "cards")}${sel("timer_mode", "Block timer", [["untimed", "Untimed"], ["timed", "Timed (countdown, display only)"]])}${numIn("block_minutes", "Timed block length", 1, 600, "min")}
${numIn("auto_pause_minutes", "Pause automatically after inactivity", 0, 240, "min (0 = off)")}${numIn("break_minutes", "Suggest a short break every", 0, 240, "min of active study (0 = off; a quiet note, never a pause)")}
<p class="fine">Timers never reveal or rate a card. Blocks roll over seamlessly; nothing interrupts you between blocks.</p><button class="btn ghost" data-reset="blocks">Reset section</button></section>
<section class="sect" data-sect="tools"><h2>Study tools</h2><h2>Study tools</h2>${tg("confidence_prompt", "Ask for confidence (low / medium / high) before revealing", "optional; never required to continue")}
${tg("show_strikeout", "Allow strike-outs (hold Alt while selecting card text)")}${tg("persist_notes", "Keep card notes between sessions (Notebook)")}${tg("record_review_times", "Record time-to-reveal and confidence for analytics (local only)")}${tg("image_viewer", "Image viewer (double-click an image: zoom, pan, rotate, brightness)")}
<h3>Reference links</h3><p class="fine">Open with selected text from the Settings menu → Look up selected text. Must start with https://; {q} is replaced by your selection.</p><div id="links">${(c.reference_links || []).map((l, i) => `<div class="row"><input data-ln="${i}" value="${esc(l.name)}" aria-label="Name" style="width:140px"><input data-lu="${i}" value="${esc(l.url)}" aria-label="URL" class="wide"><button class="lnk danger" data-lrm="${i}">Remove</button></div>`).join("")}</div>
<div class="row"><button class="btn ghost" id="l-add">Add link</button><button class="btn" id="l-save">Save links</button></div><button class="btn ghost" data-reset="tools">Reset section</button></section>
<section class="sect" data-sect="reports"><h2>Session summary</h2><h2>Reports</h2>${sel("summary_trigger", "Show a session summary", [["deck", "When a deck's available reviews are finished (default)"], ["session", "After every session"], ["daily", "When all of today's reviews are done"], ["block", "Short note after each block"], ["manual", "Only when I open it"], ["never", "Never"]])}
<p class="fine">The summary appears as a small card on Anki's own deck screen — never between blocks.</p></section>
<section class="sect" data-sect="keys"><h2>Keyboard shortcuts</h2><h2>Keyboard shortcuts</h2><p class="fine">All exam shortcuts use Alt (Option on macOS) + a key, so they never collide with Anki's own keys (Space, 1–4, E, U…). They are ignored while you type in a text field.</p>
<table class="tbl"><tbody>${Object.entries(SHORTCUT_ACTIONS).map(([k, l]) => `<tr><td>${l}</td><td>Alt + <input data-sc="${k}" value="${esc(sc[k])}" maxlength="1" style="width:34px;text-align:center" aria-label="${l} key"></td></tr>`).join("")}</tbody></table>
<p id="sc-msg" class="err" role="alert"></p><button class="btn" id="sc-save">Save shortcuts</button> <button class="btn ghost" id="sc-reset">Defaults</button>
<p class="fine">Anki's own keys are unchanged: Space/Enter show the answer, 1–4 rate, U undo, E edit, M more actions. F6 focuses the exam toolbar; Shift+F6 the sidebar.</p></section>
<section class="sect" data-sect="presets"><h2>Your saved settings</h2><p class="fine">Save your current mix to switch back to it later, or share it as a file.</p>${userPresets.map((p) => `<div class="urow"><b>${esc(p.name)}</b>${c.study_preset === p.id ? ' <span class="badge">active</span>' : ""} <button class="lnk" data-apply="${esc(p.id)}">Apply</button> <button class="lnk" data-prename="${esc(p.id)}">Rename</button> <button class="lnk" data-pdup="${esc(p.id)}">Duplicate</button> <button class="lnk" data-pupd="${esc(p.id)}">Update from current</button> <button class="lnk" data-pexp="${esc(p.id)}">Export</button> <button class="lnk danger" data-pdel="${esc(p.id)}">Delete</button></div>`).join("") || '<p class="muted">None yet.</p>'}
<div class="row"><button class="btn" id="p-save">Save current settings…</button><button class="btn ghost" id="p-imp">Import…</button></div></section>
</details>
<details class="adv" data-d="data"${op("data")}><summary>Data, backup &amp; reset</summary>
<section class="sect" data-sect="reset"><h2>Restore default settings</h2><p>Returns every setting on this page to the Standard mode defaults. Notes, bookmarks, goals, topic groups and history are kept.</p><button class="btn ghost" data-reset="all">Restore default settings</button></section>
<section class="sect" data-sect="data"><h2>Privacy &amp; data</h2><h2>Privacy &amp; data</h2>
<p>Everything this add-on stores stays on this computer, separately for each Anki profile (profile <b>${esc(D.init.profile)}</b>):<br><code class="path">${esc(D.init.store_dir)}</code></p>
<p>It never sends data anywhere: no accounts, telemetry, tracking or AI services. It stores card IDs, timings, your settings and the text you write — not card content or media. This data does <b>not</b> sync between devices through AnkiWeb; use Backup to move it.</p>
<div class="row"><button class="btn" data-exp="backup">Back up all add-on data…</button><button class="btn ghost" data-imp="backup">Restore from backup…</button></div>
<div class="row"><button class="btn ghost" data-exp="settings">Export settings…</button><button class="btn ghost" data-imp="settings">Import settings…</button></div>
<div class="row">${[["reviews", "Clear recorded timings & confidence"], ["sessions", "Clear session history"], ["mistakes", "Clear mistake classifications"], ["bookmarks", "Clear bookmarks"]].map(([k, l]) => `<button class="btn ghost danger" data-clear="${k}">${l}</button>`).join("")}</div>
<div class="row"><button class="btn danger" data-clear="all">Delete all supplemental data for this profile</button></div>
<p class="fine">Analytics always come from Anki's own review log; clearing add-on data never touches your collection.</p></section>
</details>`);
    v.addEventListener("toggle", (e) => { const d = e.target; if (d.dataset && d.dataset.d) { D.open = D.open || {}; D.open[d.dataset.d] = d.open; } }, true);
    $("#s-q", v).addEventListener("input", (e) => {
      const q = e.target.value.toLowerCase();
      if (q) $$("details.adv", v).forEach((d) => { d.open = true; });
      $$(".sect", v).forEach((s) => { let any = false; $$(".set, .pcard, .urow, tr", s).forEach((x) => { const hit = !q || x.textContent.toLowerCase().includes(q) || (x.dataset.s || "").toLowerCase().includes(q); x.style.display = hit ? "" : "none"; any = any || hit; }); s.style.display = !q || any || $("h2", s).textContent.toLowerCase().includes(q) ? "" : "none"; });
    });
    const set = async (values) => { const r = await call("set", { values }); D.cfg = r.cfg; applyTheme(); return r; };
    v.addEventListener("change", async (e) => {
      const t = e.target;
      if (t.dataset.k) {
        const k = t.dataset.k;
        let val = t.type === "checkbox" ? t.checked : t.dataset.num || /^(text_scale|question_max_width)$/.test(k) ? +t.value : t.value;
        await set({ [k]: val });
        const y = window.scrollY; pSettings(); window.scrollTo(0, y);
        const f = $(`[data-k="${k}"]`); if (f) f.focus();
        toast("Saved");
      } else if (t.dataset.color) {
        const cols = Object.assign({}, D.cfg.rating_colors || {}); cols[t.dataset.color] = t.value; await set({ rating_colors: cols }); toast("Saved");
      } else if (t.id === "accent") { await set({ accent_color: t.value }); toast("Saved"); }
    });
    v.addEventListener("input", (e) => {
      const k = e.target.dataset.k;
      if (k === "question_max_width" || k === "card_padding") {
        const tmp = Object.assign({}, D.cfg, { [k]: +e.target.value });
        if (k === "question_max_width") $("#cw").textContent = e.target.value + " px"; else $("#cp").textContent = e.target.value + " px";
        const pv = $(".lay-preview"); if (pv) pv.innerHTML = layoutPreview(tmp);
      }
      if (e.target.dataset.k === "sidebar_width") $("#sbw").textContent = e.target.value + "px"; if (e.target.dataset.color) contrastCheck(); });
    const SECTIONS = { progress: Object.keys(VIS_LABELS).concat(["progress_preset", "show_card_timer"]), layout: ["card_position", "question_max_width", "card_padding", "text_align", "center_rating_buttons"], appearance: ["show_native_mark", "show_native_flag", "sidebar_native_indicators", "sidebar_mode", "rating_palette", "rating_colors", "color_rating_buttons", "sidebar_width", "sidebar_compact", "sidebar_collapsed", "color_theme", "text_scale", "question_max_width", "accent_color", "reduced_motion", "show_labs_button", "show_notes_button", "show_calc_button", "pin_rating_buttons", "hide_side_panels", "toolbar_link"], blocks: ["block_size", "timer_mode", "block_minutes", "auto_pause_minutes", "break_minutes"], tools: ["confidence_prompt", "persist_notes", "record_review_times", "image_viewer"] };
    v.addEventListener("click", async (e) => {
      const b = e.target.closest("button"); if (!b) return;
      const d = b.dataset;
      if (d.lay) { const P = { comfortable: { card_position: "center", question_max_width: 760, text_align: "left", card_padding: 30, center_rating_buttons: true }, original: { card_position: "original", question_max_width: 700, text_align: "left", card_padding: 30, center_rating_buttons: false, text_scale: 100 } }[d.lay]; await set(P); pSettings(); toast(d.lay === "original" ? "Original layout restored" : "Comfortable Centered applied"); }
      else if (d.pp) { await set({ progress_preset: d.pp }); pSettings(); toast("Applied"); }
      else if (d.apply) { const r = await call("preset_apply", { id: d.apply }); if (r.error) return toast(r.error); D.cfg = r.cfg; pSettings(); toast(D.init.builtin_presets[d.apply] ? D.init.builtin_presets[d.apply].name + " mode" : "Applied"); }
      else if (d.reset) { if (!confirm(d.reset === "all" ? "Restore all settings to the Standard defaults? Notes, bookmarks and history are kept." : "Reset this section to defaults?")) return; const r = await call("reset", { keys: d.reset === "all" ? null : SECTIONS[d.reset] }); D.cfg = r.cfg; pSettings(); toast("Reset"); }
      else if (b.id === "p-save") { const name = prompt("Preset name:", "My preset"); if (!name) return; const r = await call("preset_save", { preset: { name } }); D.init.presets = r.presets; pSettings(); }
      else if (b.id === "p-imp") { const r = await call("import", { kind: "preset" }); if (r.presets) { D.init.presets = r.presets; pSettings(); } else if (r.error) toast(r.error); }
      else if (d.prename || d.pdup || d.pupd || d.pexp || d.pdel) {
        const p = userPresets.find((x) => x.id === (d.prename || d.pdup || d.pupd || d.pexp || d.pdel)); if (!p) return;
        let r;
        if (d.prename) { const n = prompt("New name:", p.name); if (!n) return; r = await call("preset_save", { preset: Object.assign({}, p, { name: n }) }); }
        if (d.pdup) r = await call("preset_save", { preset: Object.assign({}, p, { id: "", name: p.name + " (copy)" }) });
        if (d.pupd) r = await call("preset_save", { preset: { id: p.id, name: p.name, desc: p.desc } });
        if (d.pexp) return call("export", { kind: "preset", preset: { name: p.name, desc: p.desc, values: p.values } });
        if (d.pdel) { if (!confirm("Delete preset?")) return; r = await call("preset_delete", { id: p.id }); }
        D.init.presets = r.presets; pSettings();
      }
      else if (b.id === "accent-reset") { await set({ accent_color: "" }); pSettings(); }
      else if (b.id === "l-add") { $("#links").insertAdjacentHTML("beforeend", `<div class="row"><input data-ln="n" placeholder="Name" style="width:140px"><input data-lu="n" placeholder="https://…{q}" class="wide"></div>`); }
      else if (d.lrm != null) { b.parentElement.remove(); }
      else if (b.id === "l-save") {
        const links = $$("#links .row").map((r) => ({ name: $("[data-ln]", r).value.trim(), url: $("[data-lu]", r).value.trim() })).filter((l) => l.name && l.url);
        const bad = links.find((l) => !/^https:\/\//.test(l.url)); if (bad) return toast("Links must start with https://");
        await call("set", { values: {} }); const r = await call("set_links", { links }); if (r.error) toast(r.error); else { D.cfg = r.cfg; toast("Links saved"); }
      }
      else if (b.id === "sc-save" || b.id === "sc-reset") {
        const vals = {};
        $$("[data-sc]", v).forEach((i) => { vals[i.dataset.sc] = b.id === "sc-reset" ? SHORTCUT_DEFAULTS[i.dataset.sc] : i.value.toUpperCase(); });
        const seen = {}; let dup = "";
        Object.entries(vals).forEach(([k, x]) => { if (!/^[A-Z0-9\[\]]$/.test(x)) dup = dup || `“${x || "(empty)"}” is not a single letter, digit or bracket (${SHORTCUT_ACTIONS[k]}).`; if (seen[x]) dup = dup || `Alt+${x} is used by both ${SHORTCUT_ACTIONS[seen[x]]} and ${SHORTCUT_ACTIONS[k]}.`; seen[x] = k; });
        if (dup) { $("#sc-msg").textContent = dup; return; }
        $("#sc-msg").textContent = ""; await set({ shortcuts: vals }); pSettings(); toast("Shortcuts saved");
      }
      else if (d.exp) call("export", { kind: d.exp });
      else if (d.imp) { if (d.imp === "backup" && !confirm("Restoring replaces this profile's add-on data (groups, notebook, goals, presets, session history). Continue?")) return; const r = await call("import", { kind: d.imp }); if (r.error) toast(r.error); else if (r.ok) { toast("Imported"); boot(true); } }
      else if (d.clear) { if (!confirm(d.clear === "all" ? "Delete ALL of this add-on's data for this profile (notebook, groups, presets, goals, timings, history)? Your Anki collection is not affected. This cannot be undone." : "Clear this data? Your Anki collection is not affected.")) return; await call("clear", { section: d.clear }); toast("Cleared"); boot(true); }
    });
    contrastCheck();
  }
  // schematic live preview: sidebar, card container (position/width/padding), text lines (alignment), rating buttons
  function layoutPreview(c) {
    const W = 340, Hh = 190, side = 24, canvasW = W - side, scale = canvasW / 1240;
    const pad = Math.max(4, (+c.card_padding || 30) * scale), maxW = +c.question_max_width ? +c.question_max_width * scale : canvasW - 2 * pad;
    const avail = canvasW - 2 * pad, w = c.card_position === "full" ? avail : Math.min(maxW, avail);
    const pos = c.card_position || "original";
    const x = side + pad + (pos === "center" ? (avail - w) / 2 : pos === "right" ? avail - w : 0);
    const ta = c.text_align || "left";
    const lines = [0.92, 0.75, 0.85, 0.6, 0.8].map((f, i) => { const lw = w * f; const lx = ta === "center" ? x + (w - lw) / 2 : x; return `<rect x="${lx.toFixed(1)}" y="${48 + i * 14}" width="${lw.toFixed(1)}" height="6" rx="3" class="pl"/>`; }).join("");
    const bw = 4 * 22 + 3 * 4, bx = c.center_rating_buttons ? x + (w - bw) / 2 : x;
    const btns = [0, 1, 2, 3].map((i) => `<rect x="${(bx + i * 26).toFixed(1)}" y="${Hh - 26}" width="22" height="12" rx="2" class="pb${i}"/>`).join("");
    return `<svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Preview: ${pos} position, ${+c.question_max_width || "full"} width, text ${ta}${c.center_rating_buttons ? ", centered rating buttons" : ""}">
      <rect x="0" y="0" width="${W}" height="${Hh}" rx="8" class="pbg"/><rect x="0" y="0" width="${side}" height="${Hh}" class="pside"/><rect x="${side}" y="0" width="${canvasW}" height="16" class="ptop"/>
      <rect x="${x.toFixed(1)}" y="30" width="${w.toFixed(1)}" height="${Hh - 66}" rx="3" class="pcard"/><circle cx="${side + 7}" cy="24" r="3" class="pstar"/><rect x="${W - 12}" y="20" width="5" height="7" class="pflag"/>
      ${lines}<rect x="${side}" y="${Hh - 32}" width="${canvasW}" height="1" class="psep"/>${btns}</svg><div class="fine">Live preview</div>`;
  }
  function lum(hex) { const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4))); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; }
  function contrastCheck() {
    const el = $("#contrast"); if (!el) return;
    const low = $$("[data-color]").filter((i) => (1.05) / (lum(i.value) + 0.05) < 3).map((i) => RL[i.dataset.color]);
    el.textContent = low.length ? `Low contrast on white: ${low.join(", ")} (aim for darker shades).` : "Contrast OK.";
  }

  // ---------------------------------------------------------------- about & welcome
  function pAbout() {
    const sc = Object.assign({}, SHORTCUT_DEFAULTS, D.cfg.shortcuts || {});
    const v = setView(`<h1>Help &amp; About</h1><p><b>Exam Block Reviewer</b> ${esc(D.init.version)} — an exam-style study environment for Anki, licensed under the GNU AGPL-3.0. Not affiliated with or endorsed by any exam board, question bank, deck author or resource company.</p>
<section><h2>Getting started</h2><ol><li>Tools → <b>Exam Block mode</b> (⌘⇧U / Ctrl+Shift+U), then study any deck as usual.</li><li>Rate with Anki's normal keys; blocks roll over automatically.</li><li>Open this window from Tools → Exam Block Study Analytics, or the toolbar's Analytics link.</li><li>Create Topic groups from your own tags to see where you struggle.</li></ol>
<button class="btn ghost" id="tour">Show the welcome tour again</button></section>
<section><h2>Keyboard</h2><table class="tbl"><tbody><tr><td>Show answer / rate / undo</td><td>Anki's own keys (Space, 1–4, U)</td></tr>${Object.entries(SHORTCUT_ACTIONS).map(([k, l]) => `<tr><td>${l}</td><td>Alt+${esc(sc[k])}</td></tr>`).join("")}<tr><td>Toolbar / sidebar focus</td><td>F6 / Shift+F6</td></tr></tbody></table></section>
<section><h2>Troubleshooting</h2><ul><li><b>Layout looks wrong or a panel is missing</b>: turn Exam Block mode off and on (Tools menu). Turning it off restores Anki's normal reviewer immediately.</li><li><b>Analytics look empty</b>: check the Range and Deck filters at the top. Analytics read Anki's own review log.</li><li><b>Topics show odd groupings</b>: groups use each note's current tags. Edit the group to include or exclude tags.</li><li><b>Something else</b>: disable the add-on in Tools → Add-ons to confirm it's the cause, then report it (below).</li></ul></section>
<section><h2>Help &amp; feedback</h2><p>Questions or problems: email <b>examblockreview@gmail.com</b>. Bug reports and feature ideas are also welcome on GitHub. Please include your Anki version and what you were doing, but never card content or collection files.</p>
<button class="btn ghost" id="mail">Email support ↗</button> <button class="btn ghost" id="issues">Open GitHub Issues ↗</button></section>
<section><h2>Free &amp; open source</h2><p>Exam Block Reviewer is free software under the GNU Affero General Public License v3.0 or later. Every feature is free: no ads, paywalls, subscriptions or accounts. The complete source code is on GitHub; you may use, study, modify and share it under that license.</p></section>
<section><h2>Privacy</h2><p>No telemetry, accounts or network calls. Your data stays on this computer (see Settings → Data, backup &amp; reset).</p></section>
<section><h2>Support this project</h2><p>Exam Block Reviewer is completely free and open source. If it helps you study, you can optionally support its continued development.</p><button class="btn ghost bmc" id="bmc">☕ Buy Me a Coffee ↗</button></section>
<p class="fine">Icons: some glyphs from Bootstrap Icons (MIT). Optional bundled reference ranges: CC BY-SA 4.0, off by default.</p>
<p class="fine credit">Created by Timothy Reiad.</p>`);
    $("#tour", v).onclick = () => nav("welcome");
    $("#mail", v).onclick = () => call("link", { which: "email" });
    $("#issues", v).onclick = () => call("link", { which: "issues" });
    $("#bmc", v).onclick = () => call("link", { which: "support" });
  }
  function pWelcome() {
    const v = setView(`<div class="welcome"><h1>Welcome to Exam Block Reviewer</h1><p>Everything works with no setup. Here is a one-minute tour — skip it any time.</p>
<div class="tour"><div><b>1 · Exam Block mode</b><p>Tools → Exam Block mode turns your normal reviews into an exam-style block layout. Anki still does all grading and scheduling.</p></div>
<div><b>2 · Focus your way</b><p>In the reviewer, Settings → Hide progress removes counts, timers and totals in one click. Settings → Study mode switches between Standard, Exam and Focus.</p></div>
<div><b>3 · Topics &amp; weaknesses</b><p>Pick any of your tags — a whole tag family or a single subtopic — and see Again/Hard/Good/Easy breakdowns for everything beneath it.</p></div>
<div><b>4 · Learn from mistakes</b><p>Mistake Review and the Notebook let you revisit missed cards read-only and keep your own explanations.</p></div></div>
<h2>Pick a starting style (optional)</h2><div class="presets">${Object.entries(D.init.builtin_presets).map(([k, p]) => `<div class="pcard"><b>${esc(p.name)}</b><span>${esc(p.desc)}</span><button class="btn" data-apply="${k}">Use this</button></div>`).join("")}</div>
<div class="row"><button class="btn" id="w-done">Get started</button><button class="btn ghost" id="w-skip">Skip</button></div></div>`);
    const done = async () => { await call("onboarded"); D.init.onboarded = true; nav("overview"); };
    $("#w-done", v).onclick = done; $("#w-skip", v).onclick = done;
    v.addEventListener("click", async (e) => { const b = e.target.closest("[data-apply]"); if (b) { const r = await call("preset_apply", { id: b.dataset.apply }); D.cfg = r.cfg; toast(`${D.init.builtin_presets[b.dataset.apply].name} applied`); } });
  }

  // ---------------------------------------------------------------- boot
  async function boot(keepPage) {
    D.init = await call("init");
    D.cfg = D.init.cfg;
    if (!keepPage) {
      shell();
      const want = ($("#app") && $("#app").dataset.page) || document.body.dataset.page || "overview";
      if (D.init.has_session && want === "report") D.range = "session";
      nav(!D.init.onboarded && want === "overview" ? "welcome" : want);
    } else render();
  }
  window.Dash._D = D;
  const start = () => { const p = $("#app") ? $("#app").dataset.page : "overview"; document.body.dataset.page = p; boot(false); };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
