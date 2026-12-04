/* Exam Block Reviewer — reviewer front-end.
 * Copyright (C) 2026 Exam Block Reviewer contributors. SPDX-License-Identifier: AGPL-3.0-or-later
 * Loaded only into the Reviewer webview, and only while Exam Block mode is enabled.
 * Everything here is runtime DOM; nothing is written back to notes or cards.
 * Icons: some glyphs from Bootstrap Icons (MIT, see THIRD_PARTY_NOTICES.md); prev/next/end/flask/flag glyphs are original.
 */
(function () {
  "use strict";
  if (window.ExamBlock) return;
  const H = document.documentElement;
  H.classList.add("ebr-on");

  // ------------------------------------------------------------------ icons
  const P = {
    left: '<circle cx="8" cy="8" r="7.1" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M9.7 4.3 6 8l3.7 3.7" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    right: '<circle cx="8" cy="8" r="7.1" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M6.3 4.3 10 8l-3.7 3.7" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    flask: '<path d="M5.25 0.6h5.5a.6.6 0 0 1 0 1.2h-.55v4.05l4.27 7.36A1.85 1.85 0 0 1 12.87 16H3.13a1.85 1.85 0 0 1-1.6-2.79L5.8 5.85V1.8h-.55a.6.6 0 0 1 0-1.2m1.75 1.2v4.38L5.05 9.55h5.9L9 6.18V1.8z"/>',
    pencil: '<path d="M12.854.146a.5.5 0 0 0-.707 0L10.5 1.793 14.207 5.5l1.647-1.646a.5.5 0 0 0 0-.708zm.646 6.061L9.793 2.5 3.293 9H3.5a.5.5 0 0 1 .5.5v.5h.5a.5.5 0 0 1 .5.5v.5h.5a.5.5 0 0 1 .5.5v.5h.5a.5.5 0 0 1 .5.5v.207zm-7.468 7.468A.5.5 0 0 1 6 13.5V13h-.5a.5.5 0 0 1-.5-.5V12h-.5a.5.5 0 0 1-.5-.5V11h-.5a.5.5 0 0 1-.5-.5V10h-.5a.5.5 0 0 1-.175-.032l-.179.178a.5.5 0 0 0-.11.168l-2 5a.5.5 0 0 0 .65.65l5-2a.5.5 0 0 0 .168-.11z"/>',
    calc: '<path d="M2 2a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2zm2 .5v2a.5.5 0 0 0 .5.5h7a.5.5 0 0 0 .5-.5v-2a.5.5 0 0 0-.5-.5h-7a.5.5 0 0 0-.5.5m0 4v1a.5.5 0 0 0 .5.5h1a.5.5 0 0 0 .5-.5v-1a.5.5 0 0 0-.5-.5h-1a.5.5 0 0 0-.5.5M4.5 9a.5.5 0 0 0-.5.5v1a.5.5 0 0 0 .5.5h1a.5.5 0 0 0 .5-.5v-1a.5.5 0 0 0-.5-.5zM4 12.5v1a.5.5 0 0 0 .5.5h1a.5.5 0 0 0 .5-.5v-1a.5.5 0 0 0-.5-.5h-1a.5.5 0 0 0-.5.5M7.5 6a.5.5 0 0 0-.5.5v1a.5.5 0 0 0 .5.5h1a.5.5 0 0 0 .5-.5v-1a.5.5 0 0 0-.5-.5zM7 9.5v1a.5.5 0 0 0 .5.5h1a.5.5 0 0 0 .5-.5v-1a.5.5 0 0 0-.5-.5h-1a.5.5 0 0 0-.5.5m.5 2.5a.5.5 0 0 0-.5.5v1a.5.5 0 0 0 .5.5h1a.5.5 0 0 0 .5-.5v-1a.5.5 0 0 0-.5-.5zM10 6.5v1a.5.5 0 0 0 .5.5h1a.5.5 0 0 0 .5-.5v-1a.5.5 0 0 0-.5-.5h-1a.5.5 0 0 0-.5.5m.5 2.5a.5.5 0 0 0-.5.5v4a.5.5 0 0 0 .5.5h1a.5.5 0 0 0 .5-.5v-4a.5.5 0 0 0-.5-.5z"/>',
    gear: '<path d="M9.405 1.05c-.413-1.4-2.397-1.4-2.81 0l-.1.34a1.464 1.464 0 0 1-2.105.872l-.31-.17c-1.283-.698-2.686.705-1.987 1.987l.169.311c.446.82.023 1.841-.872 2.105l-.34.1c-1.4.413-1.4 2.397 0 2.81l.34.1a1.464 1.464 0 0 1 .872 2.105l-.17.31c-.698 1.283.705 2.686 1.987 1.987l.311-.169a1.464 1.464 0 0 1 2.105.872l.1.34c.413 1.4 2.397 1.4 2.81 0l.1-.34a1.464 1.464 0 0 1 2.105-.872l.31.17c1.283.698 2.686-.705 1.987-1.987l-.169-.311a1.464 1.464 0 0 1 .872-2.105l.34-.1c1.4-.413 1.4-2.397 0-2.81l-.34-.1a1.464 1.464 0 0 1-.872-2.105l.17-.31c.698-1.283-.705-2.686-1.987-1.987l-.311.169a1.464 1.464 0 0 1-2.105-.872zM8 10.93a2.929 2.929 0 1 1 0-5.86 2.929 2.929 0 0 1 0 5.858z"/>',
    caret: '<path d="M7.247 11.14 2.451 5.658C1.885 5.013 2.345 4 3.204 4h9.592a1 1 0 0 1 .753 1.659l-4.796 5.48a1 1 0 0 1-1.506 0z"/>',
    lock: '<path d="M8 1a2 2 0 0 1 2 2v4H6V3a2 2 0 0 1 2-2m3 6V3a3 3 0 0 0-6 0v4a2 2 0 0 0-2 2v5a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2"/>',
    flag: '<path d="M14.778.085A.5.5 0 0 1 15 .5V8a.5.5 0 0 1-.314.464L14.5 8l.186.464-.003.001-.006.003-.023.009a12 12 0 0 1-.397.15c-.264.095-.631.223-1.047.35-.816.252-1.879.523-2.71.523-.847 0-1.548-.28-2.158-.525l-.028-.01C7.68 8.71 7.14 8.5 6.5 8.5c-.7 0-1.638.23-2.437.477A20 20 0 0 0 3 9.342V15.5a.5.5 0 0 1-1 0V.5a.5.5 0 0 1 1 0v.282c.226-.079.496-.17.79-.26C4.606.272 5.67 0 6.5 0c.84 0 1.524.277 2.121.519l.043.018C9.286.788 9.828 1 10.5 1c.7 0 1.638-.23 2.437-.477a20 20 0 0 0 1.349-.476l.019-.007.004-.002h.001"/>',
    dot: '<circle cx="8" cy="8" r="6"/>',
    star: '<path d="M3.612 15.443c-.386.198-.824-.149-.746-.592l.83-4.73L.173 6.765c-.329-.314-.158-.888.283-.95l4.898-.696L7.538.792c.197-.39.73-.39.927 0l2.184 4.327 4.898.696c.441.062.612.636.282.95l-3.522 3.356.83 4.73c.078.443-.36.79-.746.592L8 13.187l-4.389 2.256z"/>',
    eye: '<path d="M16 8s-3-5.5-8-5.5S0 8 0 8s3 5.5 8 5.5S16 8 16 8M1.173 8a13 13 0 0 1 1.66-2.043C4.12 4.668 5.88 3.5 8 3.5s3.879 1.168 5.168 2.457A13 13 0 0 1 14.828 8q-.086.13-.195.288c-.335.48-.83 1.12-1.465 1.755C11.879 11.332 10.119 12.5 8 12.5s-3.879-1.168-5.168-2.457A13 13 0 0 1 1.172 8z"/><path d="M8 5.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5M4.5 8a3.5 3.5 0 1 1 7 0 3.5 3.5 0 0 1-7 0"/>',
    chev: '<path d="M11.354 1.646a.5.5 0 0 1 0 .708L5.707 8l5.647 5.646a.5.5 0 0 1-.708.708l-6-6a.5.5 0 0 1 0-.708l6-6a.5.5 0 0 1 .708 0"/>',
    x: '<path d="M2.146 2.854a.5.5 0 1 1 .708-.708L8 7.293l5.146-5.147a.5.5 0 0 1 .708.708L8.707 8l5.147 5.146a.5.5 0 0 1-.708.708L8 8.707l-5.146 5.147a.5.5 0 0 1-.708-.708L7.293 8z"/>',
    sticky: '<path d="M2.5 1A1.5 1.5 0 0 0 1 2.5v11A1.5 1.5 0 0 0 2.5 15h6.086a1.5 1.5 0 0 0 1.06-.44l4.915-4.914A1.5 1.5 0 0 0 15 8.586V2.5A1.5 1.5 0 0 0 13.5 1zm6 8.5a1 1 0 0 1 1-1h4.396a.25.25 0 0 1 .177.427l-5.146 5.146a.25.25 0 0 1-.427-.177z"/>',
  };
  const svg = (k, cls, extra) => `<svg viewBox="0 0 16 16"${cls ? ` class="${cls}"` : ""}${extra || ""} aria-hidden="true">${P[k]}</svg>`;
  const END_ICON = '<svg viewBox="0 0 22 22" aria-hidden="true"><rect x="2.5" y="2.5" width="17" height="17" rx="4" fill="#e5484d"/><rect x="8" y="8" width="6" height="6" rx="1.2" fill="#ffffff"/></svg>';
  const MARK_FLAG = '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="#ff0000" stroke="#000" stroke-width=".55" d="M3 1.2h1.1v.6c.9-.4 2-.7 3-.7 1.6 0 2.6.9 4.1.9.9 0 2-.3 2.9-.7v7.3c-.9.5-2 .8-3 .8-1.5 0-2.6-.9-4.1-.9-.7 0-1.4.1-1.9.4v6.6H3z"/></svg>';

  // ------------------------------------------------------------------ state
  const S = {
    st: null,          // last state pushed from Python
    readonly: null,    // index of the previous item being viewed (read-only) or null
    cfg: {},
    timer: { mode: "untimed", blockEnd: 0, dayEnd: 0, paused: false, blockLeft: 0, dayLeft: 0 },
    lockStart: 0,
    gid: 0,
  };
  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));
  const send = (cmd, arg) => { try { pycmd("ebr:" + cmd + (arg === undefined ? "" : ":" + JSON.stringify(arg))); } catch (e) { console.log("exam block: send failed", e); } };
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // ------------------------------------------------------------------ build chrome
  function build() {
    if ($("#ebr-canvas")) return;
    const qa = document.getElementById("qa");
    const body = document.body;

    const side = document.createElement("nav");
    side.id = "ebr-sidebar";
    side.setAttribute("aria-label", "Cards in this block");
    side.innerHTML = `<div id="ebr-qs-headrow"><h2 id="ebr-qs-head">Cards</h2><button id="ebr-sb-toggle" title="Collapse sidebar" aria-label="Collapse sidebar" aria-expanded="true">${svg("chev")}</button></div><ul id="ebr-qs-list"></ul><div id="ebr-qs-key">Key</div>` +
      '<div id="ebr-sb-legend" aria-label="Rating colours"><div><i class="again"></i>A Again</div><div><i class="hard"></i>H Hard</div>' +
      '<div><i class="good"></i>G Good</div><div><i class="easy"></i>E Easy</div><div><i class="none"></i>Not yet</div></div>';

    const top = document.createElement("header");
    top.id = "ebr-top";
    top.setAttribute("role", "toolbar"); top.setAttribute("aria-label", "Exam toolbar");
    top.innerHTML =
      '<div id="ebr-info" class="ebr-infobox" title="Session overview"><div id="ebr-item">Card 1 of 20</div><div id="ebr-block">Block 1</div></div>' +
      '<div id="ebr-counts"></div><div id="ebr-prog"></div>' +
      `<button class="ebr-mini" id="ebr-reveal" title="Reveal hidden progress for a few seconds" aria-label="Reveal hidden progress">${svg("eye")}</button>` +
      '<div id="ebr-nav">' +
      `<button class="ebr-tb ebr-circle" id="ebr-prev" title="Previous" disabled><span class="ebr-ic">${svg("left")}</span><span class="ebr-lbl">Previous</span></button>` +
      '<div id="ebr-pos">1 / 20</div>' +
      `<button class="ebr-tb ebr-circle" id="ebr-next" title="Next"><span class="ebr-ic">${svg("right")}</span><span class="ebr-lbl">Next</span></button>` +
      "</div>" +
      '<div id="ebr-tools">' +
      `<button class="ebr-tb ebr-square" id="ebr-labbtn" title="Reference ranges"><span class="ebr-ic">${svg("flask")}</span><span class="ebr-lbl">Labs</span></button>` +
      `<button class="ebr-tb ebr-square" id="ebr-notesbtn" title="Notes"><span class="ebr-ic">${svg("pencil")}</span><span class="ebr-lbl">Notes</span></button>` +
      `<button class="ebr-tb ebr-square" id="ebr-calcbtn" title="Calculator"><span class="ebr-ic">${svg("calc")}</span><span class="ebr-lbl">Calculator</span></button>` +
      `<button class="ebr-tb ebr-square ebr-wide" id="ebr-setbtn" title="Settings"><span class="ebr-ic">${svg("gear")}${svg("caret", "ebr-caret")}</span><span class="ebr-lbl">Settings</span></button>` +
      "</div>";

    const bottom = document.createElement("footer");
    bottom.id = "ebr-bottom";
    bottom.setAttribute("role", "toolbar"); bottom.setAttribute("aria-label", "Session controls");
    bottom.innerHTML =
      '<div id="ebr-clock" class="ebr-infobox" title="Timers are display-only and never grade cards"><div id="ebr-bt">Block timer: untimed</div><div id="ebr-dt">Session timer: untimed</div><div id="ebr-ct"></div></div>' +
      `<button class="ebr-tb" id="ebr-lockbtn" title="Pause"><span class="ebr-ic">${svg("lock")}</span><span class="ebr-lbl">Pause</span></button>` +
      `<button class="ebr-tb" id="ebr-endbtn" title="End session"><span class="ebr-ic">${END_ICON}</span><span class="ebr-lbl">End</span></button>`;

    const canvas = document.createElement("main");
    canvas.id = "ebr-canvas";
    canvas.innerHTML =
      `<div id="ebr-scroll"><div id="ebr-markrow"><input type="checkbox" id="ebr-markcb"><label for="ebr-markcb" style="display:flex;align-items:center;cursor:default">${MARK_FLAG}Flag for review</label>` +
      `<input type="checkbox" id="ebr-bmcb"><label for="ebr-bmcb" id="ebr-bmlabel" title="Bookmarks are kept between sessions (Study Analytics → Mistake Review)">${svg("star", "ebr-star")}Bookmark</label>` +
      '<span id="ebr-conf" role="group" aria-label="Confidence before revealing (optional)">Confidence <button data-cf="1">Low</button><button data-cf="2">Medium</button><button data-cf="3">High</button></span></div>' +
      '<div id="ebr-ro-banner"></div>' +
      '<div id="ebr-content"></div>' +
      '<iframe id="ebr-ro-frame" title="Previous item (read-only)"></iframe></div>' +
      '<div id="ebr-response"></div>';

    // Lab values panel
    const lab = document.createElement("aside");
    lab.id = "ebr-lab";
    lab.setAttribute("role", "complementary"); lab.setAttribute("aria-label", "Reference ranges");
    lab.innerHTML =
      `<div class="ebr-lab-head"><button class="ebr-x" id="ebr-lab-x" title="Close">${svg("x")}</button>` +
      '<input id="ebr-lab-search" type="text" placeholder="Search" autocomplete="off" spellcheck="false">' +
      '<label id="ebr-lab-si"><input type="checkbox" id="ebr-lab-sicb"> Show SI units</label>' +
      '<div id="ebr-lab-actions"><button class="ebr-gbtn ebr-small" id="ebr-lab-import">Import CSV…</button>' +
      '<button class="ebr-gbtn ebr-small" id="ebr-lab-clear">Clear</button>' +
      '<a href="#" id="ebr-lab-official" title="Opens nbme.org in your browser">Official NBME laboratory values ↗</a></div>' +
      '<div id="ebr-lab-tabs"></div></div><div id="ebr-lab-body"></div><div id="ebr-lab-source"></div>';

    // Notes
    const notes = document.createElement("div");
    notes.id = "ebr-notes";
    notes.setAttribute("role", "dialog"); notes.setAttribute("aria-label", "Notes");
    notes.className = "ebr-float";
    notes.innerHTML =
      `<div class="ebr-fhead"><span id="ebr-ntabs" role="tablist"><button role="tab" id="ebr-nt-card" aria-selected="true">Card note</button><button role="tab" id="ebr-nt-scratch" aria-selected="false">Scratchpad</button></span><button class="ebr-x" id="ebr-notes-x" title="Close">${svg("x")}</button></div>` +
      '<textarea id="ebr-notes-ta" spellcheck="false" aria-label="Notes"></textarea>' +
      '<textarea id="ebr-scratch-ta" spellcheck="false" aria-label="Scratchpad" placeholder="Scratchpad for equations and mechanisms (kept on this computer)"></textarea>' +
      '<div class="ebr-nbtns"><button class="ebr-gbtn" id="ebr-notes-save">Save and Close</button><button class="ebr-gbtn" id="ebr-notes-del">Delete Note</button></div>';

    // Calculator
    const calc = document.createElement("div");
    calc.id = "ebr-calc";
    calc.setAttribute("role", "dialog"); calc.setAttribute("aria-label", "Calculator");
    calc.className = "ebr-float";
    const keys = [
      ["x²", "op"], ["ln", "op"], ["log", "op"], ["%", "op"],
      ["M+", "m"], ["MR", "m"], ["MC", "m"], ["C", "c"],
      ["±", "op"], ["√", "op"], ["1/x", "op"], ["÷", "op"],
      ["7"], ["8"], ["9"], ["x", "op"],
      ["4"], ["5"], ["6"], ["-", "op"],
      ["1"], ["2"], ["3"], ["+", "op"],
      ["0"], ["."], ["=", "eq wide2"],
    ];
    calc.innerHTML =
      `<div class="ebr-fhead"><span id="ebr-calc-mem"></span><button class="ebr-gbtn ebr-small" id="ebr-units-btn" aria-pressed="false" title="Unit conversions">Units</button><button class="ebr-x" id="ebr-calc-x" title="Close">${svg("x")}</button></div>` +
      '<div id="ebr-units" hidden><select id="ebr-u-kind" aria-label="Conversion">' + UNITS.map((u, i) => `<option value="${i}">${esc(u[0])}</option>`).join("") + "</select>" +
      '<div class="ebr-u-row"><input id="ebr-u-in" type="text" inputmode="decimal" aria-label="Value"><span id="ebr-u-from"></span></div>' +
      '<div class="ebr-u-row"><button class="ebr-gbtn ebr-small" id="ebr-u-swap" title="Swap direction">⇅</button><b id="ebr-u-out">–</b><span id="ebr-u-to"></span></div>' +
      '<div class="ebr-u-note">Standard conversion factors; check local lab conventions.</div></div>' +
      '<div id="ebr-calc-hist" aria-label="Recent results"></div><div id="ebr-calc-disp" aria-live="polite">0</div><div id="ebr-calc-keys">' +
      keys.map(([k, c]) => `<button aria-label="${esc(k)}" class="${c || ""}" data-k="${esc(k)}">${esc(k)}</button>`).join("") +
      "</div>";

    // Settings menu
    const menu = document.createElement("div");
    menu.id = "ebr-menu";
    menu.setAttribute("role", "menu"); menu.setAttribute("aria-label", "Settings");

    const subs = document.createElement("div");
    subs.id = "ebr-submenus";

    const modalBg = document.createElement("div");
    modalBg.id = "ebr-modal-bg";
    modalBg.innerHTML = '<div id="ebr-modal" role="dialog" aria-modal="true" aria-labelledby="ebr-modal-title"></div>';

    const lock = document.createElement("div");
    lock.id = "ebr-lock";
    lock.setAttribute("role", "dialog"); lock.setAttribute("aria-modal", "true"); lock.setAttribute("aria-label", "Paused");
    lock.innerHTML =
      `${svg("lock", "big")}<div class="ebr-lockpanel"><div class="ebr-lockhead">Paused</div>` +
      '<div class="ebr-lockbody">Your review is paused. The current card, its answer timer and its scheduling are unchanged.' +
      '<div class="ebr-locktime" id="ebr-locktime">Paused 0:00</div><button class="ebr-dbtn blue" id="ebr-unlock">Unlock</button></div></div>';

    const pop = document.createElement("div");
    pop.id = "ebr-pop";
    const toast = document.createElement("div");
    toast.id = "ebr-toast";
    toast.setAttribute("role", "status"); toast.setAttribute("aria-live", "polite");
    const keypop = document.createElement("div");
    keypop.id = "ebr-keypop";
    keypop.innerHTML =
      `<div><span class="ebr-legend-dot"></span>Not yet rated</div>` +
      `<div><span class="ebr-legend-dot done"></span>Rated</div>` +
      `<div>${svg("flag", "", ' style="fill:#ff0000"')}Marked</div>` +
      `<div>${svg("sticky")}Has a note</div>` +
      '<div style="margin-top:4px;color:#555">Click a rated item to review it read-only.</div>';

    const iv = document.createElement("div");
    iv.id = "ebr-iv";
    iv.setAttribute("role", "dialog"); iv.setAttribute("aria-modal", "true"); iv.setAttribute("aria-label", "Image viewer");
    iv.innerHTML = '<div id="ebr-iv-stage"><img id="ebr-iv-img" alt=""></div><div id="ebr-iv-bar">' +
      '<button data-iv="prev" title="Previous image" aria-label="Previous image">‹</button><span id="ebr-iv-n"></span><button data-iv="next" title="Next image" aria-label="Next image">›</button>' +
      '<button data-iv="out" title="Zoom out (−)" aria-label="Zoom out">−</button><button data-iv="fit" title="Fit (0)">Fit</button><button data-iv="in" title="Zoom in (+)" aria-label="Zoom in">+</button>' +
      '<button data-iv="rot" title="Rotate (R)" aria-label="Rotate">⟳</button><label>Brightness <input type="range" id="ebr-iv-b" min="40" max="200" value="100"></label>' +
      '<label>Contrast <input type="range" id="ebr-iv-c" min="40" max="250" value="100"></label><button data-iv="reset">Reset</button><button data-iv="close" title="Close (Esc)">Close</button></div>';
    [side, top, bottom, lab, notes, calc, menu, subs, modalBg, lock, pop, toast, keypop, iv].forEach((el) => el.classList.add("ebr-ui"));
    body.appendChild(side);
    body.appendChild(top);
    body.appendChild(canvas);
    body.appendChild(bottom);
    body.appendChild(lab);
    body.appendChild(notes);
    body.appendChild(calc);
    body.appendChild(menu);
    body.appendChild(subs);
    body.appendChild(modalBg);
    body.appendChild(lock);
    body.appendChild(pop);
    body.appendChild(toast);
    body.appendChild(keypop);
    body.appendChild(iv);
    if (qa) $("#ebr-content").appendChild(qa);
    // Anki's own marked star / flag: keep the native elements, just place them in the card area.
    const scroller = $("#ebr-scroll");
    ["_mark", "_flag"].forEach((id) => { const el = document.getElementById(id); if (el) scroller.insertBefore(el, scroller.firstChild); });
    ["#ebr-markrow", "#ebr-ro-banner", "#ebr-response"].forEach((q) => $(q).classList.add("ebr-ui"));

    wire();
    buildLabTabs();
    renderLab();
    buildMenu();
    setInterval(tick, 1000);
    guardEditableFields(document);
    attachAnnotator(document, () => document.getElementById("qa"));
  }

  // ------------------------------------------------------------------ events
  function wire() {
    $("#ebr-prev").addEventListener("click", goPrev);
    $("#ebr-next").addEventListener("click", goNext);
    $("#ebr-markcb").addEventListener("change", (e) => {
      const idx = S.readonly != null ? S.readonly : S.st ? S.st.idx : 0;
      send("mark", { idx: idx, on: e.target.checked });
      const li = document.querySelectorAll("#ebr-qs-list li")[idx];
      if (li) li.classList.toggle("ebr-marked", e.target.checked);
      if (S.st && S.st.items[idx]) S.st.items[idx].m = e.target.checked ? 1 : 0;
    });
    $("#ebr-qs-list").addEventListener("click", (e) => {
      const li = e.target.closest("li");
      if (!li) return;
      const i = +li.dataset.i;
      gotoItem(i);
    });
    $("#ebr-qs-key").addEventListener("click", (e) => {
      const kp = $("#ebr-keypop");
      const open = kp.style.display === "block";
      kp.style.top = Math.max(40, e.clientY - 20) + "px";
      kp.style.display = open ? "none" : "block";
      e.stopPropagation();
    });
    $("#ebr-bmcb").addEventListener("change", (e) => {
      const idx = curIdx();
      send("bookmark", { idx: idx, on: e.target.checked });
      if (S.st && S.st.items[idx]) S.st.items[idx].b = e.target.checked ? 1 : 0;
      renderSidebar();
    });
    $("#ebr-conf").addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return; setConf(+b.dataset.cf); b.blur();
    });
    $("#ebr-reveal").addEventListener("click", revealProgress);
    $("#ebr-sb-toggle").addEventListener("click", () => setCfg("sidebar_collapsed", !S.cfg.sidebar_collapsed));
    $("#ebr-nt-card").addEventListener("click", () => noteTab("card"));
    $("#ebr-nt-scratch").addEventListener("click", () => noteTab("scratch"));
    let scT;
    $("#ebr-scratch-ta").addEventListener("input", (e) => { clearTimeout(scT); const v = e.target.value; scT = setTimeout(() => send("scratch", { text: v }), 600); });
    ["keydown", "pointerdown", "wheel"].forEach((ev) => document.addEventListener(ev, () => { lastInput = Date.now(); }, true));
    document.addEventListener("dblclick", (e) => {
      const img = e.target.closest && e.target.closest("#qa img, #ebr-content img");
      if (!img || S.cfg.image_viewer === false || img.closest("#image-occlusion-container, .image-occlusion, [data-io]")) return;
      e.preventDefault(); openImage(img);
    });
    $("#ebr-iv").addEventListener("click", (e) => { const b = e.target.closest("[data-iv]"); if (b) ivAct(b.dataset.iv); else if (e.target.id === "ebr-iv" || e.target.id === "ebr-iv-stage") ivAct("close"); });
    ["#ebr-iv-b", "#ebr-iv-c"].forEach((q) => $(q).addEventListener("input", ivDraw));
    ivWire();
    $("#ebr-labbtn").addEventListener("click", () => toggleLab());
    $("#ebr-lab-x").addEventListener("click", () => toggleLab(false));
    $("#ebr-lab-search").addEventListener("input", renderLab);
    $("#ebr-lab-body").addEventListener("click", labClick);
    $("#ebr-lab-sicb").addEventListener("change", renderLab);
    $("#ebr-lab-import").addEventListener("click", () => send("labs_import"));
    $("#ebr-lab-clear").addEventListener("click", () => send("labs_clear"));
    $("#ebr-lab-official").addEventListener("click", (e) => { e.preventDefault(); send("link", { which: "official_labs" }); });
    $("#ebr-notesbtn").addEventListener("click", () => toggleNotes());
    $("#ebr-notes-x").addEventListener("click", () => toggleNotes(false));
    $("#ebr-notes-save").addEventListener("click", () => {
      const idx = curIdx();
      send("note", { idx: idx, text: $("#ebr-notes-ta").value });
      setNoteLocal(idx, $("#ebr-notes-ta").value);
      toggleNotes(false);
    });
    $("#ebr-notes-del").addEventListener("click", () => {
      const idx = curIdx();
      $("#ebr-notes-ta").value = "";
      send("note", { idx: idx, text: "" });
      setNoteLocal(idx, "");
      toggleNotes(false);
    });
    $("#ebr-calcbtn").addEventListener("click", () => toggleFloat("#ebr-calc"));
    $("#ebr-units-btn").addEventListener("click", (e) => { const p = $("#ebr-units"); p.hidden = !p.hidden; e.target.setAttribute("aria-pressed", String(!p.hidden)); if (!p.hidden) { unitsCalc(); $("#ebr-u-in").focus(); } });
    $("#ebr-u-kind").addEventListener("change", unitsCalc);
    $("#ebr-u-in").addEventListener("input", unitsCalc);
    $("#ebr-u-swap").addEventListener("click", () => { U.rev = !U.rev; unitsCalc(); });
    $("#ebr-calc-x").addEventListener("click", () => toggleFloat("#ebr-calc", false));
    $("#ebr-calc-keys").addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (b) { calcKey(b.dataset.k); b.blur(); }
    });
    $("#ebr-setbtn").addEventListener("click", (e) => { e.stopPropagation(); toggleMenu(); });
    $("#ebr-lockbtn").addEventListener("click", lockNow);
    $("#ebr-unlock").addEventListener("click", unlockNow);
    $("#ebr-endbtn").addEventListener("click", confirmEnd);
    $("#ebr-info").addEventListener("click", showOverview);
    makeDraggable($("#ebr-notes"));
    makeDraggable($("#ebr-calc"));
    document.addEventListener("mousedown", (e) => {
      if (!e.target.closest("#ebr-menu, #ebr-submenus, #ebr-setbtn")) closeMenu();
      if (!e.target.closest("#ebr-pop")) closePop();
      if (!e.target.closest("#ebr-keypop, #ebr-qs-key")) $("#ebr-keypop").style.display = "none";
    }, true);
    document.addEventListener("keydown", onKey);
    document.addEventListener("focusin", () => setTimeout(reportFocus, 0));
    document.addEventListener("pointerdown", () => { kbdNav = false; setTimeout(reportFocus, 0); }, true);
    document.addEventListener("focusout", () => setTimeout(reportFocus, 0));
    setInterval(reportFocus, 300); // catches focused controls that were hidden/removed (no blur event)
    window.addEventListener("resize", sizeFrame);
    // Exam controls must never keep keyboard focus, or Space would re-press them instead of
    // reaching Anki's Show Answer shortcut.
    document.addEventListener("mousedown", (e) => {
      if (e.target.closest(".ebr-tb, .ebr-proceed, #ebr-qs-list, #ebr-calc-keys, .ebr-mi, #ebr-markrow, #ebr-qs-key, #ebr-lab-tabs")) e.preventDefault();
    });
  }

  function makeDraggable(win) {
    const head = win.querySelector(".ebr-fhead");
    head.addEventListener("mousedown", (e) => {
      if (e.target.closest("button")) return;
      const r = win.getBoundingClientRect();
      const dx = e.clientX - r.left, dy = e.clientY - r.top;
      const move = (ev) => {
        win.style.left = Math.max(0, Math.min(window.innerWidth - r.width, ev.clientX - dx)) + "px";
        win.style.top = Math.max(0, Math.min(window.innerHeight - 40, ev.clientY - dy)) + "px";
        win.style.right = "auto"; win.style.bottom = "auto";
      };
      const up = () => { document.removeEventListener("mousemove", move); document.removeEventListener("mouseup", up); };
      document.addEventListener("mousemove", move);
      document.addEventListener("mouseup", up);
      e.preventDefault();
    });
  }

  // ------------------------------------------------------------------ state rendering
  function update(st) {
    build();
    S.stAt = performance.now();
    if (st.side === "question" && (!S.st || S.st.side !== "question" || S.st.idx !== st.idx)) { S.qStart = performance.now(); S.aStart = 0; }
    if (st.side === "answer" && !S.aStart) S.aStart = performance.now();
    if (typeof st.scratch === "string" && document.activeElement !== $("#ebr-scratch-ta")) $("#ebr-scratch-ta").value = st.scratch;
    S.st = st;
    applyCfg(st.cfg || {});
    if (st.side === "question" || st.newItem) {
      S.readonly = null;
      H.classList.remove("ebr-readonly");
    }
    renderTop();
    renderSidebar();
    renderResponse();
    setTimer(st.timer);
    // keep Notes window bound to the item being viewed
    if ($("#ebr-notes").classList.contains("open")) loadNote();
  }

  function applyCfg(c) {
    S.cfg = c;
    H.style.setProperty("--u-q-size", Math.round(16 * (c.text_scale || 100) / 100) + "px");
    if (S.night == null) S.night = H.classList.contains("night-mode") || document.body.classList.contains("nightMode");
    const dark = isDark(c);
    H.classList.toggle("ebr-dark", dark);
    H.classList.toggle("ebr-hide-strike", c.show_strikeout === false);
    H.classList.toggle("ebr-pin", c.pin_rating_buttons !== false);
    H.classList.toggle("ebr-hide-template-timer", c.hide_template_timer !== false);
    ["classic", "dots", "numbers", "rows"].forEach((m) => H.classList.toggle("ebr-sb-" + m, (c.sidebar_mode || "classic") === m));
    if (c.question_max_width && c.question_max_width > 0) {
      H.classList.remove("ebr-nomax");
      H.style.setProperty("--u-q-max", c.question_max_width + "px");
    } else H.classList.add("ebr-nomax");
    if (c.force_light_card_theme !== false && !dark) {
      H.classList.remove("night-mode");
      document.body.classList.remove("nightMode", "night_mode");
    }
    // Focus & Progress Visibility: presentation only; hidden values are still received and computed.
    VIS.forEach(([k, cls]) => H.classList.toggle("ebr-hide-" + cls, c[k] === false));
    H.classList.toggle("ebr-anyhidden", VIS.some(([k]) => c[k] === false));
    H.classList.toggle("ebr-cardtimer", !!c.show_card_timer);
    // Card layout & readability (only the add-on's own containers; card templates are untouched)
    ["original", "left", "center", "right", "full"].forEach((p) => H.classList.toggle("ebr-pos-" + p, (c.card_position || "original") === p));
    ["left", "template", "center"].forEach((a) => H.classList.toggle("ebr-ta-" + a, (c.text_align || "left") === a));
    H.classList.toggle("ebr-center-rate", !!c.center_rating_buttons);
    H.style.setProperty("--ebr-pad-x", Math.max(0, Math.min(200, +c.card_padding || 30)) + "px");
    const resp = $("#ebr-response"), scr = $("#ebr-scroll");
    if (resp && scr) {   // pinned: footer below the scrolling card; not pinned: flows after the card
      if (c.pin_rating_buttons !== false && resp.parentElement !== $("#ebr-canvas")) $("#ebr-canvas").appendChild(resp);
      if (c.pin_rating_buttons === false && resp.parentElement !== scr) scr.appendChild(resp);
    }
    H.classList.toggle("ebr-hide-nmark", c.show_native_mark === false);
    H.classList.toggle("ebr-hide-nflag", c.show_native_flag === false);
    H.classList.toggle("ebr-sb-native", !!c.sidebar_native_indicators);
    const pal = c.rating_palette === "custom" ? Object.assign({}, PALETTES.standard, c.rating_colors || {}) : (PALETTES[c.rating_palette] || PALETTES.standard);
    ["again", "hard", "good", "easy"].forEach((k) => {
      H.style.setProperty("--r-" + k, pal[k]);
      H.style.setProperty("--r-" + k + "-fg", textOn(pal[k])); // readable label on a colour-coded button
    });
    H.classList.toggle("ebr-rate-colored", !!c.color_rating_buttons);
    if (+c.sidebar_width && +c.sidebar_width !== 105) H.style.setProperty("--u-side", Math.max(70, Math.min(260, +c.sidebar_width)) + "px");
    else H.style.removeProperty("--u-side");
    H.classList.toggle("ebr-sb-compact", !!c.sidebar_compact);
    H.classList.toggle("ebr-sb-collapsed", !!c.sidebar_collapsed);
    if (/^#[0-9a-fA-F]{6}$/.test(c.accent_color || "")) H.style.setProperty("--u-navy", c.accent_color); else H.style.removeProperty("--u-navy");
    if (c.sidebar_collapsed) H.style.setProperty("--u-side", "24px");
    H.classList.toggle("ebr-reduce-motion", !!c.reduced_motion);
    H.classList.toggle("ebr-no-labs", c.show_labs_button === false);
    H.classList.toggle("ebr-no-notesbtn", c.show_notes_button === false);
    H.classList.toggle("ebr-no-calc", c.show_calc_button === false);
    H.classList.toggle("ebr-conf-on", !!c.confidence_prompt);
    const t = $("#ebr-sb-toggle");
    if (t) { t.setAttribute("aria-expanded", c.sidebar_collapsed ? "false" : "true"); t.title = t.ariaLabel = c.sidebar_collapsed ? "Expand sidebar" : "Collapse sidebar"; }
    SC = Object.assign({}, SC_DEFAULT, c.shortcuts || {});
    armAutoPause();
  }
  const FLAG_NAMES = ["", "red", "orange", "green", "blue", "pink", "turquoise", "purple"];
  const FLAG_FALLBACK = ["", "#e25252", "#f5a623", "#54c414", "#3d7bf5", "#f477c5", "#18c7c7", "#9a58e6"];
  const VIS = [["show_remaining_counts", "counts"], ["show_block_total", "blocktotal"], ["show_block_number", "blocknum"], ["show_card_position", "pos"],
    ["show_sidebar_numbers", "sbnum"], ["show_block_timer", "btimer"], ["show_session_timer", "stimer"], ["show_eta", "eta"],
    ["show_goal_progress", "goal"], ["show_intervals", "ivl"]];
  // Black or white, whichever contrasts more with the given #rrggbb background (WCAG relative luminance).
  function textOn(hex) {
    const ch = (i) => { const v = parseInt(String(hex).slice(i, i + 2), 16) / 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    const L = 0.2126 * ch(1) + 0.7152 * ch(3) + 0.0722 * ch(5);
    return (L + 0.05) / 0.05 > 1.05 / (L + 0.05) ? "#000" : "#fff";
  }
  const PALETTES = {
    standard: { again: "#b42318", hard: "#8a5a00", good: "#1e6b3a", easy: "#1f5aa6" },
    colorblind: { again: "#a63d00", hard: "#7a5d00", good: "#00694a", easy: "#004f8c" },
  };
  const SC_DEFAULT = { labs: "L", notes: "N", calc: "C", settings: "S", pause: "P", end: "E", flag: "F", bookmark: "B", highlight: "H", strike: "X", reveal: "R", image: "I", prev: "[", next: "]", sidebar: "K", conf1: "1", conf2: "2", conf3: "3" };
  let SC = Object.assign({}, SC_DEFAULT);
  function revealProgress() {
    H.classList.add("ebr-reveal");
    clearTimeout(S.revealT);
    S.revealT = setTimeout(() => H.classList.remove("ebr-reveal"), 6000);
  }
  // optional auto-pause after inactivity (never reveals or rates)
  let lastInput = Date.now();
  function armAutoPause() {
    clearInterval(S.brT);
    const bm = +S.cfg.break_minutes || 0;
    if (bm) {
      // gentle, non-blocking reminder based on active (unpaused) study time; never pauses or rates
      S.brT = setInterval(() => {
        const st = S.st; if (!st || H.classList.contains("ebr-locked")) return;
        const active = (st.active_ms || 0) + (performance.now() - (S.stAt || performance.now()));
        const due = Math.floor(active / (bm * 60000));
        if (due > (S.breaksShown || 0)) { S.breaksShown = due; toastMsg(`${bm * due} minutes of focused study. Consider a short break (Pause keeps everything as it is).`); }
      }, 15000);
    }
    clearInterval(S.apT);
    const m = +S.cfg.auto_pause_minutes || 0;
    if (!m) return;
    S.apT = setInterval(() => { if (!H.classList.contains("ebr-locked") && Date.now() - lastInput > m * 60000) { lockNow(); toastMsg("Paused after inactivity"); } }, 5000);
  }

  function curIdx() { return S.readonly != null ? S.readonly : (S.st ? S.st.idx : 0); }

  function renderTop() {
    const st = S.st;
    const view = curIdx();
    $("#ebr-item").textContent = `Card ${view + 1} of ${st.n}`;
    const nb = Math.max(st.block, st.blocks);
    $("#ebr-block").innerHTML = `<span class="ebr-v-blocknum">Block ${st.block}</span><span class="ebr-v-blocktotal"><span class="ebr-of"> of </span>${nb}<span class="ebr-bw"> block${nb === 1 ? "" : "s"}</span></span>`;
    const pr = [];
    if (st.eta_ms != null && st.pace_ms) {
      const mins = Math.round(st.eta_ms / 60000);
      pr.push(`<span class="ebr-v-eta" title="Estimate from your recent pace (${Math.round(st.pace_ms / 100) / 10} s per card). Learning cards may come back, so treat this as approximate.">≈ ${mins >= 60 ? Math.floor(mins / 60) + " h " + (mins % 60) + " m" : mins + " min"} left</span>`);
    }
    pr.push(`<span class="ebr-v-goal" title="Reviews today${st.goal ? " / daily goal (set in Study Analytics → Planner)" : ""}">Today ${st.today}${st.goal ? " / " + st.goal : ""}</span>`);
    $("#ebr-prog").innerHTML = pr.join("");
    const cur = st.items[view] || {};
    $("#ebr-bmcb").checked = !!cur.b;
    $$("#ebr-conf button").forEach((b) => b.setAttribute("aria-pressed", String(+b.dataset.cf === cur.cf)));
    $("#ebr-conf").classList.toggle("ebr-ro", S.readonly != null || st.side !== "question");
    $("#ebr-pos").textContent = `${view + 1} / ${st.n}`;
    $("#ebr-prev").disabled = view <= 0;
    const ck = $("#ebr-counts");
    if (st.counts) {
      const c = st.counts;
      const f = (v, cls, i) => `<span class="${cls}">${c.idx === i ? "<u>" + v + "</u>" : v}</span>`;
      ck.innerHTML = `${f(c.n, "n", 0)} + ${f(c.l, "l", 1)} + ${f(c.r, "r", 2)}`;
      ck.title = "New + Learning + Review remaining today";
    } else ck.innerHTML = "";
    const cb = $("#ebr-markcb");
    cb.checked = !!(st.items[view] && st.items[view].m);
    $("#ebr-notesbtn").classList.toggle("ebr-active", !!(st.items[view] && st.items[view].nt));
  }

  function renderSidebar() {
    const st = S.st;
    const view = curIdx();
    const ul = $("#ebr-qs-list");
    const ae = document.activeElement;
    const keepFocus = ae && ae.closest && ae.closest("#ebr-qs-list") ? +ae.dataset.i : null;
    let html = "";
    for (let i = 0; i < st.n; i++) {
      const it = st.items[i] || { s: "todo" };
      const cls = [];
      if (i === view) cls.push("ebr-cur");
      if (it.s !== "done") cls.push("ebr-unans");
      if (it.s === "todo") cls.push("ebr-future");
      if (it.m) cls.push("ebr-marked");
      if (it.nt) cls.push("ebr-hasnote");
      const RT = ["", "again", "hard", "good", "easy"];
      if (it.s === "done" && RT[it.e]) cls.push("ebr-r-" + RT[it.e]);
      const title = it.s === "done" ? `Card ${i + 1}: rated ${it.r || ""} (click to review read-only)` : it.s === "cur" ? `Card ${i + 1}: current` : `Card ${i + 1}: not yet seen`;
      html += `<li data-i="${i}" tabindex="0" role="button" aria-label="${esc(title)}${it.m ? ", flagged for review" : ""}${it.nt ? ", has note" : ""}${it.b ? ", bookmarked" : ""}${it.nm ? ", marked in Anki" : ""}${it.nf ? ", Anki flag " + FLAG_NAMES[it.nf] : ""}"${i === view ? ' aria-current="true"' : ""} class="${cls.join(" ")}" title="${esc(title)}"><span class="ebr-dot">${svg("dot")}</span><span class="ebr-num">${i + 1}<span class="ebr-rl" aria-hidden="true">${it.s === "done" ? ({ 1: "A", 2: "H", 3: "G", 4: "E" }[it.e] || "") : ""}</span></span><span class="ebr-flag">${svg("flag")}</span><span class="ebr-noteic">${svg("sticky")}</span>${it.b ? `<span class="ebr-bm" title="Bookmarked">${svg("star")}</span>` : ""}<span class="ebr-nat">${it.nm ? '<i class="ebr-nm" title="Marked in Anki">★</i>' : ""}${it.nf ? `<i class="ebr-nf" style="color:var(--flag-${it.nf}, ${FLAG_FALLBACK[it.nf]})" title="Anki flag: ${FLAG_NAMES[it.nf]}">⚑</i>` : ""}</span></li>`;
    }
    ul.innerHTML = html;
    if (keepFocus != null && ul.children[keepFocus]) ul.children[keepFocus].focus();
    const cur = ul.children[view];
    if (cur) {
      const sb = $("#ebr-sidebar");
      const r = cur.getBoundingClientRect();
      if (r.bottom > sb.clientHeight - 30 || r.top < 40) cur.scrollIntoView({ block: "center" });
    }
  }

  function renderResponse() {
    const st = S.st;
    const box = $("#ebr-response");
    if (st.side === "question") {
      box.innerHTML = '<button class="ebr-proceed" id="ebr-showans" title="Show Answer (Space)">Show Answer</button>';
      $("#ebr-showans").addEventListener("click", () => pycmd("ans"));
    } else {
      const showIvl = S.cfg.show_intervals !== false;
      box.innerHTML = '<div id="ebr-ratebox">' + (st.buttons || []).map((b) =>
        `<div class="ebr-rate${b.def ? " ebr-default" : ""}"><button class="ebr-proceed" data-ease="${b.ease}" title="${esc(b.label)} (${esc(b.key)})">${esc(b.label)}</button>` +
        (showIvl ? `<span class="ebr-ivl">${esc(b.ivl || "")}</span>` : "") + "</div>").join("") + "</div>";
      box.querySelectorAll("button[data-ease]").forEach((b) => b.addEventListener("click", () => pycmd("ease" + b.dataset.ease)));
    }
  }

  // ------------------------------------------------------------------ keyboard access
  // Anki owns Space/Enter/1-4 at the Qt level; while focus is on an exam control Python routes
  // Enter/Space to activateFocused() and digits to the calculator (never to grading).
  const CTRL_SEL = "button, [role=button], [role=menuitem], a[href], input[type=checkbox]";
  let lastFocus = "";
  let kbdNav = false; // only genuine keyboard navigation (F6/Tab/arrows/Alt shortcuts) routes Enter/Space/digits
  function focusKind() {
    if (!kbdNav) return "";
    const a = document.activeElement;
    if (a && a !== document.body && a.closest && a.closest(".ebr-ui") && a.matches(CTRL_SEL) && a.offsetParent !== null) return a.closest("#ebr-calc") ? "calc" : "control";
    return "";
  }
  function reportFocus() {
    const v = focusKind();
    if (v !== lastFocus) { lastFocus = v; send("focus", { on: v }); }
  }
  function activateFocused() {
    const a = document.activeElement;
    if (!a || a === document.body) return;
    if (a.matches("#ebr-qs-list li")) return gotoItem(+a.dataset.i);
    if (a.matches(".ebr-mi") && a.getAttribute("aria-haspopup")) { a.click(); focusFirst("#ebr-submenus .ebr-mi"); return; }
    a.click();
  }
  function focusFirst(sel) { const el = $(sel); if (el) el.focus(); }
  function menuNav(e) {
    const ae = document.activeElement;
    const inSub = !!(ae && ae.closest && ae.closest("#ebr-submenus"));
    const scope = inSub ? ae.closest(".ebr-submenu") : $("#ebr-menu");
    const items = Array.from(scope.querySelectorAll(".ebr-mi"));
    const i = items.indexOf(ae);
    if (e.key === "ArrowDown") items[(i + 1) % items.length].focus();
    else if (e.key === "ArrowUp") items[(i - 1 + items.length) % items.length].focus();
    else if (e.key === "ArrowRight" && !inSub && ae && ae.getAttribute("aria-haspopup")) { ae.click(); focusFirst("#ebr-submenus .ebr-mi"); }
    else if (e.key === "ArrowLeft" && inSub) { const parent = $("#ebr-menu .ebr-mi.hover"); closeSubs(); if (parent) parent.focus(); }
    else return;
    e.preventDefault();
  }
  function applyToSelection(cls) {
    const sel = getSelection();
    const qa = document.getElementById("qa");
    if (!sel || sel.isCollapsed || !sel.rangeCount || !qa || !qa.contains(sel.getRangeAt(0).commonAncestorContainer)) { toastMsg("Select text in the card first."); return; }
    if (isEditable(sel.anchorNode) || isEditable(sel.focusNode)) return;
    if (wrapRange(document, sel.getRangeAt(0), cls)) sel.removeAllRanges();
  }
  function onKey(e) {
    if (ivKey(e)) return;
    if (e.key === "Tab" || e.key === "F6" || /^Arrow/.test(e.key) || (e.altKey && !e.ctrlKey && !e.metaKey)) kbdNav = true;
    const t = e.target;
    const typing = !!(t && (t.isContentEditable || (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) && t.type !== "checkbox")));
    const modalOpen = $("#ebr-modal-bg").classList.contains("open");
    if (e.key === "F6") {
      e.preventDefault();
      if (e.shiftKey) { const li = $("#ebr-qs-list li.ebr-cur") || $("#ebr-qs-list li"); if (li) li.focus(); }
      else focusFirst("#ebr-nav .ebr-tb:not([disabled])");
      return;
    }
    if (e.key === "Escape") {
      const menuOpen = $("#ebr-menu").classList.contains("open");
      closeMenu(); closePop();
      if (modalOpen) closeModal();
      else if (menuOpen) $("#ebr-setbtn").focus();
      else if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
      return;
    }
    if (e.key === "Tab" && modalOpen) {
      const f = Array.from($("#ebr-modal").querySelectorAll("button"));
      if (f.length) { const i = f.indexOf(document.activeElement); e.preventDefault(); (e.shiftKey ? f[(i - 1 + f.length) % f.length] : f[(i + 1) % f.length]).focus(); }
      return;
    }
    if ($("#ebr-menu").classList.contains("open") && /^Arrow/.test(e.key)) { menuNav(e); return; }
    if (e.altKey && !e.ctrlKey && !e.metaKey && !typing) {
      const acts = {
        labs: () => toggleLab(), notes: () => toggleNotes(), calc: () => toggleFloat("#ebr-calc"),
        settings: () => { toggleMenu(); focusFirst("#ebr-menu .ebr-mi"); }, pause: lockNow, end: confirmEnd,
        flag: () => $("#ebr-markcb").click(), bookmark: () => $("#ebr-bmcb").click(), prev: goPrev, next: goNext,
        highlight: () => applyToSelection("ebr-hl"), strike: () => applyToSelection("ebr-so"), reveal: revealProgress,
        image: () => { const im = $("#qa img"); if (im) openImage(im); }, sidebar: () => setCfg("sidebar_collapsed", !S.cfg.sidebar_collapsed),
        conf1: () => setConf(1), conf2: () => setConf(2), conf3: () => setConf(3),
      };
      const kc = e.keyCode;
      const code = e.code || (kc >= 65 && kc <= 90 ? "Key" + String.fromCharCode(kc) : kc >= 48 && kc <= 57 ? "Digit" + (kc - 48) : kc === 219 ? "BracketLeft" : kc === 221 ? "BracketRight" : "");
      const ch = /^Key[A-Z]$/.test(code) ? code.slice(3) : /^Digit\d$/.test(code) ? code.slice(5) : code === "BracketLeft" ? "[" : code === "BracketRight" ? "]" : "";
      const name = Object.keys(SC).find((a) => SC[a] === ch && acts[a]);
      const f = name ? acts[name] : null;
      if (f) { e.preventDefault(); e.stopPropagation(); f(); }
    }
    // Keyboards and page-turner remotes send these keys. The page itself is locked (overflow: hidden),
    // so with nothing focused they scrolled nothing; route them to the card area instead.
    const scrollKey = { ArrowDown: 1, ArrowUp: 1, PageDown: 1, PageUp: 1, Home: 1, End: 1 }[e.key];
    if (scrollKey && !typing && !modalOpen && !e.altKey && !e.ctrlKey && !e.metaKey && !e.defaultPrevented &&
        (!t || t === document.body || t === document.documentElement)) {
      e.preventDefault();
      scrollCard(e.key);
    }
  }

  function scrollCard(k) {
    const s = $("#ebr-scroll");
    if (!s) return;
    const page = Math.max(40, s.clientHeight - 40);
    if (k === "Home") s.scrollTop = 0;
    else if (k === "End") s.scrollTop = s.scrollHeight;
    else s.scrollTop += { ArrowDown: 40, ArrowUp: -40, PageDown: page, PageUp: -page }[k];
  }

  // ------------------------------------------------------------------ navigation
  function gotoItem(i) {
    const st = S.st;
    if (!st || !st.items[i]) return;
    if (i === st.idx) return goLive();
    if (st.items[i].s === "done") send("view", { idx: i });
  }
  function goPrev() {
    const v = curIdx();
    if (v > 0) gotoItem(v - 1);
  }
  function goNext() {
    const st = S.st;
    if (!st) return;
    if (S.readonly != null) {
      if (S.readonly + 1 >= st.idx) return goLive();
      return gotoItem(S.readonly + 1);
    }
    if (st.side === "question") return pycmd("ans");
    const rb = $("#ebr-ratebox");
    if (rb) { rb.classList.remove("ebr-nudge"); void rb.offsetWidth; rb.classList.add("ebr-nudge"); }
    toastMsg("Select a rating to continue to the next item.");
  }
  function goLive() {
    if (S.readonly == null) return;
    S.readonly = null;
    H.classList.remove("ebr-readonly");
    send("live");
    renderTop();
    renderSidebar();
    if ($("#ebr-notes").classList.contains("open")) loadNote();
  }

  // Called from Python with the rendered answer side of a previously rated item.
  function showReadonly(idx, html, bodyclass, meta) {
    S.readonly = idx;
    H.classList.add("ebr-readonly");
    $("#ebr-ro-banner").textContent = `Card ${idx + 1} — already rated "${meta.rating}". Read-only review; ratings are disabled here. Press Next, Space, or click card ${S.st.idx + 1} to return to the current item.`;
    const f = $("#ebr-ro-frame");
    f.style.height = "200px";
    f.onload = () => {
      const w = f.contentWindow, d = f.contentDocument;
      try {
        if (typeof w._showAnswer === "function") w._showAnswer(html, bodyclass);
        else { d.getElementById("qa").innerHTML = html; d.body.className = bodyclass; }
      } catch (e) { d.getElementById("qa").innerHTML = html; }
      try { new w.ResizeObserver(() => w.requestAnimationFrame(sizeFrame)).observe(d.body); } catch (e) { /* ignore */ }
      setTimeout(sizeFrame, 50);
      setTimeout(sizeFrame, 400);
      guardEditableFields(d);
      attachAnnotator(d, () => d.getElementById("qa"));
    };
    f.srcdoc = frameDoc(bodyclass);
    $("#ebr-scroll").scrollTop = 0;
    renderTop();
    renderSidebar();
    if ($("#ebr-notes").classList.contains("open")) loadNote();
  }

  function frameDoc(bodyclass) {
    const parts = ['<meta charset="utf-8"><script>window.pycmd=window.bridgeCommand=function(){return false};</script>'];
    document.querySelectorAll("head link[rel=stylesheet], head style").forEach((n) => parts.push(n.outerHTML));
    document.querySelectorAll("script[src]").forEach((n) => {
      const src = n.getAttribute("src") || "";
      if (src.indexOf("/_addons/") === -1 && src.indexOf("qwebchannel") === -1) parts.push(`<script src="${esc(src)}"></script>`);
    });
    parts.push("<style>html,body{overflow:hidden!important;height:auto!important}body{margin:0!important}" +
      (H.classList.contains("ebr-nomax") ? "" : "#qa{max-width:var(--u-q-max,720px)}") + "</style>");
    const hc = Array.from(H.classList).filter((c) => /^ebr-(on|dark|hide-strike|hide-template-timer)$/.test(c)).join(" ");
    return `<!doctype html><html class="${hc}" style="${esc(H.getAttribute("style") || "")}"><head>${parts.join("")}</head><body class="${esc(bodyclass)}"><div id="qa"></div></body></html>`;
  }
  function sizeFrame() {
    const f = $("#ebr-ro-frame");
    if (!f || !H.classList.contains("ebr-readonly")) return;
    try {
      const want = Math.max(120, f.contentDocument.body.scrollHeight + 16);
      if (Math.abs(want - f.offsetHeight) > 4) f.style.height = want + "px";
    } catch (e) { /* ignore */ }
  }

  // ------------------------------------------------------------------ timers
  function setTimer(t) {
    if (!t) return;
    const now = performance.now();
    S.timer.mode = t.mode;
    S.timer.paused = !!t.paused;
    S.timer.blockLeft = t.block_ms;
    S.timer.dayLeft = t.day_ms;
    S.timer.blockEnd = now + t.block_ms;
    S.timer.dayEnd = now + t.day_ms;
    tick();
  }
  function fmt(ms, forceHours) {
    const neg = ms < 0;
    let s = Math.max(0, Math.round(ms / 1000));
    const h = Math.floor(s / 3600); s -= h * 3600;
    const m = Math.floor(s / 60); s -= m * 60;
    const p = (v) => String(v).padStart(2, "0");
    return (neg ? "-" : "") + ((h || forceHours) ? `${p(h)}:${p(m)}:${p(s)}` : `${p(m)}:${p(s)}`);
  }
  function tick() {
    const bt = $("#ebr-bt"), dt = $("#ebr-dt");
    if (!bt) return;
    if (H.classList.contains("ebr-locked")) {
      const el = Math.round((Date.now() - S.lockStart) / 1000);
      $("#ebr-locktime").textContent = `Paused ${Math.floor(el / 60)}:${String(el % 60).padStart(2, "0")}`;
    }
    const ct = $("#ebr-ct");
    if (ct && S.st && S.cfg.show_card_timer) {
      const q = S.qStart ? (S.aStart || performance.now()) - S.qStart : 0, a = S.aStart ? performance.now() - S.aStart : 0;
      ct.textContent = H.classList.contains("ebr-locked") ? ct.textContent : `This card: ${fmt(q)}${S.aStart ? " + answer " + fmt(a) : ""}`;
    }
    if (S.timer.mode !== "timed") {
      bt.textContent = "Block timer: off";
      dt.textContent = "Session timer: off";
      return;
    }
    const now = performance.now();
    const b = S.timer.paused ? S.timer.blockLeft : S.timer.blockEnd - now;
    const d = S.timer.paused ? S.timer.dayLeft : S.timer.dayEnd - now;
    bt.innerHTML = `Block timer: <span class="${b <= 0 ? "ebr-expired" : ""}">${fmt(Math.max(0, b))}</span>`;
    dt.innerHTML = `Session timer: <span class="${d <= 0 ? "ebr-expired" : ""}">${fmt(Math.max(0, d), true)}</span>`;
  }

  // ------------------------------------------------------------------ reference ranges (user-imported; nothing bundled)
  let labTab = null;
  let LABS = {};          // category -> [[test, conventional, si, indent], ...]
  let LAB_OFFICIAL = true;
  let LAB_BUNDLED = false;
  function setLabs(data) {
    LABS = {};
    (data && data.rows || []).forEach((r) => { (LABS[r[0]] = LABS[r[0]] || []).push([r[1], r[2], r[3], r[4]]); });
    LAB_OFFICIAL = !(data && data.official === false);
    LAB_FAV = new Set((data && data.favs) || []);
    LAB_RECENT = (data && data.recent) || [];
    const m = (data && data.meta) || {};
    LAB_BUNDLED = m.bundled_available === "1";
    $("#ebr-lab-source").textContent = (data && data.rows && data.rows.length && m.name)
      ? `Source: ${m.name}${m.version ? " " + m.version : ""}${m.license ? " · " + m.license : ""}${m.attribution ? " · " + m.attribution : ""}${m.disclaimer ? " — " + m.disclaimer : ""}` : "";
    const cats = Object.keys(LABS);
    if (!labTab || cats.indexOf(labTab) < 0) labTab = cats[0] || null;
    buildLabTabs();
    renderLab();
  }
  function buildLabTabs() {
    const tabs = $("#ebr-lab-tabs");
    const virt = Object.keys(LABS).length ? [...(LAB_FAV.size ? [FAV_TAB] : []), ...(LAB_RECENT.length ? [RECENT_TAB] : [])] : [];
    tabs.innerHTML = virt.concat(Object.keys(LABS)).map((k) => `<button data-t="${esc(k)}" class="${k === labTab ? "on" : ""}">${esc(k)}</button>`).join("");
    if (!tabs.dataset.wired) {
      tabs.dataset.wired = "1";
      tabs.addEventListener("click", (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        labTab = b.dataset.t;
        tabs.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
        $("#ebr-lab-search").value = "";
        renderLab();
      });
    }
    $("#ebr-lab-official").style.display = LAB_OFFICIAL ? "" : "none";
    $("#ebr-lab-clear").style.display = Object.keys(LABS).length ? "" : "none";
  }
  function renderLab() {
    const q = ($("#ebr-lab-search").value || "").trim().toLowerCase();
    const si = $("#ebr-lab-sicb").checked;
    const hi = (s) => {
      s = String(s || "");
      const e = esc(s);
      if (!q) return e;
      const i = s.toLowerCase().indexOf(q);
      if (i < 0) return e;
      return esc(s.slice(0, i)) + "<mark>" + esc(s.slice(i, i + q.length)) + "</mark>" + esc(s.slice(i + q.length));
    };
    if (!Object.keys(LABS).length) {
      $("#ebr-lab-body").innerHTML = '<div class="ebr-empty"><b>No reference ranges loaded.</b><br><br>' +
        "Use <b>Import CSV…</b> to load ranges from a source you are allowed to use (columns: category, test, conventional, si). They are stored only on this computer." +
        (LAB_BUNDLED ? '<br><br>A bundled set of 48 general adult ranges (CC BY-SA 4.0) is available but <b>has not been clinically reviewed</b>.<br><button class="ebr-gbtn ebr-small" id="ebr-lab-enable">Show bundled ranges (not clinically reviewed)</button>' : "") +
        (LAB_OFFICIAL ? "<br><br>For exam-specific ranges, open the official NBME laboratory values page." : "") + "</div>";
      const en = $("#ebr-lab-enable");
      if (en) en.addEventListener("click", () => { send("set", { key: "use_bundled_lab_data", value: true }); setTimeout(() => send("labs_get"), 150); });
      return;
    }
    const virtualRows = (names) => { const out = []; Object.keys(LABS).forEach((c) => LABS[c].forEach((r) => { if (r[0] && names.indexOf(r[0]) >= 0) out.push(r); })); return names.map((n) => out.find((r) => r[0] === n)).filter(Boolean); };
    const src = labTab === FAV_TAB ? { [FAV_TAB]: virtualRows(Array.from(LAB_FAV)) } : labTab === RECENT_TAB ? { [RECENT_TAB]: virtualRows(LAB_RECENT) } : LABS;
    const sections = q ? Object.keys(LABS) : [labTab];
    const rowsOf = (sec) => (q ? LABS[sec] : src[sec]) || [];
    let html = "";
    let shown = 0;
    sections.forEach((sec) => {
      const groups = [];
      rowsOf(sec).forEach((r) => { if (r[0] === "" && groups.length) groups[groups.length - 1].push(r); else groups.push([r]); });
      const keep = groups.filter((g) => !q || g.some((r) => (r[0] + " " + r[1] + " " + r[2]).toLowerCase().indexOf(q) >= 0));
      if (!keep.length) return;
      html += `<table><thead><tr><th>${esc(sec)}</th><th class="r">Conventional</th>${si ? '<th class="r">SI</th>' : ""}</tr></thead><tbody>`;
      keep.forEach((g) => g.forEach((r, j) => {
        shown++;
        const star = r[0] ? `<button class="ebr-labstar" data-fav="${esc(r[0])}" aria-pressed="${LAB_FAV.has(r[0])}" title="${LAB_FAV.has(r[0]) ? "Remove from" : "Add to"} favorites" aria-label="Favorite ${esc(r[0])}">${LAB_FAV.has(r[0]) ? "★" : "☆"}</button>` : "";
        html += `<tr class="${j > 0 ? "cont" : ""}${!r[1] && !r[2] ? " grp" : ""}" data-test="${esc(r[0])}"><td class="n${r[3] ? " i1" : ""}">${star}${hi(r[0])}</td><td class="v">${hi(r[1])}</td>${si ? `<td class="v">${hi(r[2])}</td>` : ""}</tr>`;
      }));
      html += "</tbody></table>";
    });
    if (!shown) html = '<div class="ebr-empty">No reference ranges match your search.</div>';
    $("#ebr-lab-body").innerHTML = html;
  }
  const FAV_TAB = "★ Favorites", RECENT_TAB = "Recent";
  let LAB_FAV = new Set(), LAB_RECENT = [];
  function labClick(e) {
    const b = e.target.closest(".ebr-labstar");
    if (b) {
      const t = b.dataset.fav, on = !LAB_FAV.has(t);
      if (on) LAB_FAV.add(t); else LAB_FAV.delete(t);
      send("labfav", { test: t, on: on });
      buildLabTabs(); renderLab(); return;
    }
    const tr = e.target.closest("tr[data-test]");
    if (tr && tr.dataset.test) {
      LAB_RECENT = [tr.dataset.test].concat(LAB_RECENT.filter((x) => x !== tr.dataset.test)).slice(0, 15);
      send("labrecent", { test: tr.dataset.test });
      if (!$("#ebr-lab-tabs").querySelector(`[data-t="${RECENT_TAB}"]`)) buildLabTabs();
    }
  }
  function toggleLab(force) {
    const open = force === undefined ? !H.classList.contains("ebr-lab-open") : force;
    H.classList.toggle("ebr-lab-open", open);
    if (!open && document.activeElement && document.activeElement.closest && document.activeElement.closest("#ebr-lab")) document.activeElement.blur();
    $("#ebr-labbtn").classList.toggle("ebr-active", open);
    if (open) { send("labs_get"); setTimeout(() => $("#ebr-lab-search").focus(), 0); }
  }

  // ------------------------------------------------------------------ notes
  function setNoteLocal(idx, text) {
    if (S.st && S.st.items[idx]) { S.st.items[idx].nt = text ? 1 : 0; S.st.notes = S.st.notes || {}; S.st.notes[idx] = text; }
    renderSidebar();
    renderTop();
  }
  function loadNote() {
    const idx = curIdx();
    $("#ebr-notes-ta").value = (S.st && S.st.notes && S.st.notes[idx]) || "";
  }
  function toggleNotes(force) {
    const w = $("#ebr-notes");
    const open = force === undefined ? !w.classList.contains("open") : force;
    if (open) loadNote();
    toggleFloat("#ebr-notes", open);
    if (open) setTimeout(() => $("#ebr-notes-ta").focus(), 0);
  }
  function toggleFloat(sel, force) {
    const w = $(sel);
    const open = force === undefined ? !w.classList.contains("open") : force;
    w.classList.toggle("open", open);
    if (!open && document.activeElement && w.contains(document.activeElement)) document.activeElement.blur();
    const btn = sel === "#ebr-calc" ? "#ebr-calcbtn" : null;
    if (btn) $(btn).classList.toggle("ebr-active", open);
  }

  // ------------------------------------------------------------------ unit conversions (standard factors)
  const UNITS = [
    ["Glucose", "mg/dL", "mmol/L", 0.0555], ["Creatinine", "mg/dL", "µmol/L", 88.4], ["BUN → urea", "mg/dL", "mmol/L", 0.357],
    ["Calcium", "mg/dL", "mmol/L", 0.25], ["Cholesterol", "mg/dL", "mmol/L", 0.0259], ["Triglycerides", "mg/dL", "mmol/L", 0.0113],
    ["Bilirubin", "mg/dL", "µmol/L", 17.1], ["Hemoglobin", "g/dL", "g/L", 10], ["Pressure", "mmHg", "kPa", 0.1333],
    ["Weight", "lb", "kg", 0.45359], ["Height", "in", "cm", 2.54], ["Temperature", "°F", "°C", "temp"],
  ];
  const U = { rev: false };
  function unitsCalc() {
    const u = UNITS[+$("#ebr-u-kind").value] || UNITS[0];
    const from = U.rev ? u[2] : u[1], to = U.rev ? u[1] : u[2];
    $("#ebr-u-from").textContent = from; $("#ebr-u-to").textContent = to;
    const v = parseFloat(String($("#ebr-u-in").value).replace(",", "."));
    let out = NaN;
    if (isFinite(v)) out = u[3] === "temp" ? (U.rev ? v * 9 / 5 + 32 : (v - 32) * 5 / 9) : (U.rev ? v / u[3] : v * u[3]);
    $("#ebr-u-out").textContent = isFinite(out) ? String(+out.toPrecision(4)) : "–";
  }

  // ------------------------------------------------------------------ calculator
  const C = { disp: "0", acc: null, op: null, fresh: true, mem: 0, hist: [] };
  function calcShow() {
    let d = C.disp;
    if (d.length > 14) { const n = parseFloat(d); d = isFinite(n) ? String(+n.toPrecision(10)) : "Error"; }
    $("#ebr-calc-disp").textContent = d;
    $("#ebr-calc-mem").textContent = C.mem ? "M" : "";
    $("#ebr-calc-hist").innerHTML = C.hist.map((h) => `<div>${esc(h)}</div>`).join("");
  }
  function calcApply(a, op, b) {
    switch (op) {
      case "+": return a + b;
      case "-": return a - b;
      case "x": return a * b;
      case "÷": return b === 0 ? NaN : a / b;
    }
    return b;
  }
  function numStr(n) { return isFinite(n) ? String(+n.toPrecision(12)) : "Error"; }
  function calcKey(k) {
    const cur = parseFloat(C.disp) || 0;
    if (/^[0-9]$/.test(k)) {
      if (C.fresh || C.disp === "0" || C.disp === "Error") { C.disp = k; C.fresh = false; } else if (C.disp.length < 16) C.disp += k;
    } else if (k === ".") {
      if (C.fresh || C.disp === "Error") { C.disp = "0."; C.fresh = false; } else if (C.disp.indexOf(".") < 0) C.disp += ".";
    } else if (k === "C") {
      C.disp = "0"; C.acc = null; C.op = null; C.fresh = true;
    } else if (k === "±") {
      if (C.disp !== "0" && C.disp !== "Error") C.disp = C.disp[0] === "-" ? C.disp.slice(1) : "-" + C.disp;
    } else if (k === "√") {
      C.disp = cur < 0 ? "Error" : numStr(Math.sqrt(cur)); C.fresh = true;
    } else if (k === "1/x") {
      C.disp = cur === 0 ? "Error" : numStr(1 / cur); C.fresh = true;
    } else if (k === "x²") {
      C.disp = numStr(cur * cur); C.fresh = true;
    } else if (k === "ln" || k === "log") {
      C.disp = cur <= 0 ? "Error" : numStr(k === "ln" ? Math.log(cur) : Math.log10(cur)); C.fresh = true;
    } else if (k === "%") {
      C.disp = numStr(C.op && C.acc != null ? (C.acc * cur) / 100 : cur / 100); C.fresh = false;
    } else if (["+", "-", "x", "÷"].indexOf(k) >= 0) {
      if (C.op && !C.fresh) C.disp = numStr(calcApply(C.acc, C.op, cur));
      C.acc = parseFloat(C.disp); C.op = k; C.fresh = true;
    } else if (k === "=") {
      if (C.op) {
        const expr = `${numStr(C.acc)} ${C.op} ${numStr(cur)}`;
        C.disp = numStr(calcApply(C.acc, C.op, cur)); C.op = null; C.acc = null; C.fresh = true;
        C.hist.unshift(`${expr} = ${C.disp}`); C.hist = C.hist.slice(0, 4);
      }
    } else if (k === "M+") { C.mem += cur; C.fresh = true; }
    else if (k === "MR") { C.disp = numStr(C.mem); C.fresh = true; }
    else if (k === "MC") { C.mem = 0; }
    calcShow();
  }

  function setConf(v) {
    if (!S.st || S.readonly != null || S.st.side !== "question") return;
    const idx = S.st.idx, it = S.st.items[idx];
    if (!it) return;
    it.cf = it.cf === v ? 0 : v;
    send("conf", { idx: idx, v: it.cf });
    renderTop();
  }
  function noteTab(which) {
    const sc = which === "scratch";
    $("#ebr-notes").classList.toggle("ebr-scratch", sc);
    $("#ebr-nt-card").setAttribute("aria-selected", String(!sc));
    $("#ebr-nt-scratch").setAttribute("aria-selected", String(sc));
    setTimeout(() => (sc ? $("#ebr-scratch-ta") : $("#ebr-notes-ta")).focus(), 0);
  }

  // ------------------------------------------------------------------ image viewer (view only; media files are never changed)
  const IV = { imgs: [], i: 0, z: 1, x: 0, y: 0, r: 0 };
  function openImage(img) {
    IV.imgs = $$("#qa img").filter((x) => !x.closest("#image-occlusion-container, .image-occlusion, [data-io]") && x.naturalWidth > 0);
    IV.i = Math.max(0, IV.imgs.indexOf(img));
    ivLoad();
    $("#ebr-iv").classList.add("open");
    S.ivReturn = document.activeElement;
    $('#ebr-iv [data-iv="close"]').focus();
    S.chromeFocusLock = true;
  }
  function ivLoad() {
    const img = IV.imgs[IV.i];
    if (!img) return;
    Object.assign(IV, { z: 1, x: 0, y: 0, r: 0 });
    $("#ebr-iv-b").value = 100; $("#ebr-iv-c").value = 100;
    $("#ebr-iv-img").src = img.currentSrc || img.src;
    $("#ebr-iv-img").alt = img.alt || "Card image";
    $("#ebr-iv-n").textContent = IV.imgs.length > 1 ? `${IV.i + 1} / ${IV.imgs.length}` : "";
    ivDraw();
  }
  function ivDraw() {
    const el = $("#ebr-iv-img");
    el.style.transform = `translate(${IV.x}px, ${IV.y}px) scale(${IV.z}) rotate(${IV.r}deg)`;
    el.style.filter = `brightness(${$("#ebr-iv-b").value}%) contrast(${$("#ebr-iv-c").value}%)`;
  }
  function ivAct(a) {
    if (a === "close") { $("#ebr-iv").classList.remove("open"); $("#ebr-iv-img").removeAttribute("src"); if (S.ivReturn && S.ivReturn.focus) S.ivReturn.focus(); else if (document.activeElement) document.activeElement.blur(); return; }
    if (a === "in") IV.z = Math.min(12, IV.z * 1.25);
    if (a === "out") IV.z = Math.max(0.2, IV.z / 1.25);
    if (a === "fit") Object.assign(IV, { z: 1, x: 0, y: 0 });
    if (a === "rot") IV.r = (IV.r + 90) % 360;
    if (a === "reset") { Object.assign(IV, { z: 1, x: 0, y: 0, r: 0 }); $("#ebr-iv-b").value = 100; $("#ebr-iv-c").value = 100; }
    if (a === "prev" || a === "next") { if (IV.imgs.length > 1) { IV.i = (IV.i + (a === "next" ? 1 : IV.imgs.length - 1)) % IV.imgs.length; ivLoad(); } return; }
    ivDraw();
  }
  function ivWire() {
    const st = $("#ebr-iv-stage");
    let drag = null;
    st.addEventListener("wheel", (e) => { e.preventDefault(); IV.z = Math.max(0.2, Math.min(12, IV.z * (e.deltaY < 0 ? 1.12 : 1 / 1.12))); ivDraw(); }, { passive: false });
    st.addEventListener("pointerdown", (e) => { if (e.target.id !== "ebr-iv-img") return; drag = { x: e.clientX - IV.x, y: e.clientY - IV.y }; st.setPointerCapture(e.pointerId); e.preventDefault(); });
    st.addEventListener("pointermove", (e) => { if (drag) { IV.x = e.clientX - drag.x; IV.y = e.clientY - drag.y; ivDraw(); } });
    st.addEventListener("pointerup", () => { drag = null; });
  }
  function ivKey(e) {
    if (!$("#ebr-iv").classList.contains("open")) return false;
    const k = e.key;
    const m = { Escape: "close", "+": "in", "=": "in", "-": "out", "0": "fit", r: "rot", R: "rot", ArrowLeft: "prev", ArrowRight: "next" }[k];
    if (m) { e.preventDefault(); e.stopPropagation(); ivAct(m); }
    return true;
  }

  // ------------------------------------------------------------------ settings menu
  // Everyday controls only. Everything else (individual progress items, sidebar details, block
  // size, widths, shortcuts, data) lives one level deeper in All Settings.
  const MODES = [["standard", "Standard"], ["exam", "Exam"], ["focus", "Focus"]];
  function menuModel() {
    const c = S.cfg;
    const chk = (on) => `<span class="ebr-check">${on ? "✓" : ""}</span>`;
    const mode = MODES.some(([v]) => v === c.study_preset) ? c.study_preset : "custom";
    const hidden = c.progress_preset === "onecard";
    return [
      { label: "Study mode", sub: [
        ...MODES.map(([v, l]) => ({ label: chk(mode === v) + l, act: () => { send("mode", v); toastMsg(l + " mode"); } })),
        ...(mode === "custom" ? [{ label: chk(true) + "Custom (your own settings)", act: () => send("dashboard", "settings") }] : []),
      ] },
      { label: hidden ? "Show progress" : "Hide progress", act: () => setCfg("progress_preset", hidden ? "full" : "onecard") },
      { label: "Appearance", sub: [
        ...[90, 100, 115, 125, 150, 200].map((v) => ({ label: chk((c.text_scale || 100) === v) + "Text " + v + "%", act: () => setCfg("text_scale", v) })),
        { sep: true },
        { label: chk((c.color_theme || "default") !== "dark") + "Light", act: () => setCfg("color_theme", "default") },
        { label: chk(c.color_theme === "dark") + "Dark", act: () => setCfg("color_theme", "dark") },
        { sep: true },
        ...[["center", "Card centered"], ["original", "Card on the left (original)"], ["full", "Card full width"]].map(([v, l]) => ({ label: chk((c.card_position || "original") === v) + l,
          act: () => applyLayout(v === "center" ? LAYOUT_PRESETS.comfortable : v === "original" ? LAYOUT_PRESETS.original : { card_position: "full" }) })),
        { sep: true },
        { label: "More appearance options…", act: () => send("dashboard", "settings") },
      ] },
      { label: "Timer", sub: [
        { label: chk(c.timer_mode !== "timed") + "No countdown", act: () => setCfg("timer_mode", "untimed") },
        { label: chk(c.timer_mode === "timed") + `Block countdown (${c.block_minutes || 30} min)`, act: () => setCfg("timer_mode", "timed") },
        { label: "Restart block timer", act: () => send("restart_timer") },
      ] },
      ...((c.reference_links || []).length ? [{ label: "Look up selected text", sub: c.reference_links.map((l, i) => ({ label: esc(l.name), act: () => openRef(i) })) }] : []),
      { label: "Full Screen", act: () => send("fullscreen") },
      { sep: true },
      { label: "Edit Card (E)", act: () => send("edit") },
      { label: "More Card Actions (M)", act: () => send("more") },
      { sep: true },
      { label: "Study Analytics…", act: () => send("dashboard", "overview") },
      { label: "All Settings…", act: () => send("dashboard", "settings") },
      { label: "Help & Keyboard Shortcuts", act: showHelp },
      { label: "Use normal Anki reviewer", act: () => send("exit") },
      { sep: true },
      { label: '<span class="ebr-coffee" aria-hidden="true">☕</span> Support this project', cls: "ebr-support-mi", act: showSupport },
    ];
  }
  // ------------------------------------------------------------------ support (only ever opened by an explicit click)
  function showSupport() {
    modal('<span class="ebr-coffee" aria-hidden="true">☕</span> Support Exam Block Reviewer',
      '<div class="ebr-support"><p>Exam Block Reviewer is completely free and open source. If it helps you study, you can optionally support its continued development.</p>' +
      "<p>Every feature stays free for everyone: no ads, paywalls, subscriptions or premium tier.</p>" +
      '<p class="ebr-fine">Opens buymeacoffee.com in your web browser. Nothing is sent from Anki.</p>' +
      '<button class="ebr-bmc" id="ebr-bmc-go">☕ Buy me a coffee</button></div>',
      [{ label: "Close", cls: "blue" }], { blue: true, left: true });
    const b = $("#ebr-bmc-go");
    if (b) { b.addEventListener("click", () => { send("link", { which: "support" }); closeModal(); }); b.focus(); }
  }
  function buildMenu() { /* built lazily on open so check marks are current */ }
  const LAYOUT_PRESETS = {
    original: { card_position: "original", question_max_width: 700, text_align: "left", card_padding: 30, center_rating_buttons: false },
    comfortable: { card_position: "center", question_max_width: 760, text_align: "left", card_padding: 30, center_rating_buttons: true },
  };
  function applyLayout(p) { Object.keys(p).forEach((k) => { S.cfg[k] = p[k]; send("set", { key: k, value: p[k] }); }); applyCfg(S.cfg); }
  const VIS_NAMES = { show_remaining_counts: "Remaining counts", show_block_total: "Total blocks", show_block_number: "Block number", show_card_position: "Card position",
    show_sidebar_numbers: "Sidebar numbers", show_block_timer: "Block timer", show_session_timer: "Session timer", show_eta: "Time remaining", show_goal_progress: "Daily goal", show_intervals: "Interval labels" };
  function openRef(i) {
    let q = "";
    try { q = String(window.getSelection() || "").trim(); } catch (e) { q = ""; }
    if (!q) { toastMsg("Select some text on the card first"); return; }
    send("link", { which: `ref:${i}:${q.slice(0, 200)}` });
  }
  function renderMenuInto(el, items, isSub) {
    el.innerHTML = "";
    items.forEach((it) => {
      if (it.sep) { const s = document.createElement("div"); s.className = "ebr-msep"; el.appendChild(s); return; }
      const d = document.createElement("div");
      d.className = "ebr-mi" + (it.cls ? " " + it.cls : "");
      d.tabIndex = 0;
      d.setAttribute("role", "menuitem");
      if (it.sub) d.setAttribute("aria-haspopup", "menu");
      d.innerHTML = it.label + (it.sub ? '<span class="ebr-sub"></span>' : "");
      if (it.sub) {
        d.addEventListener("mouseenter", () => openSub(d, it.sub));
        d.addEventListener("click", (e) => { e.stopPropagation(); openSub(d, it.sub); });
      } else {
        d.addEventListener("mouseenter", () => { if (!isSub) closeSubs(); });
        d.addEventListener("click", (e) => { e.stopPropagation(); closeMenu(); it.act(); });
      }
      el.appendChild(d);
    });
  }
  function openSub(anchor, items) {
    closeSubs();
    anchor.classList.add("hover");
    const sub = document.createElement("div");
    sub.className = "ebr-submenu open";
    sub.setAttribute("role", "menu");
    $("#ebr-submenus").appendChild(sub);
    renderMenuInto(sub, items, true);
    const r = anchor.getBoundingClientRect();
    const w = sub.offsetWidth;
    sub.style.top = r.top - 3 + "px";
    sub.style.left = (r.left - w + 2 > 0 ? r.left - w + 2 : r.right - 2) + "px";
  }
  function closeSubs() {
    $("#ebr-submenus").innerHTML = "";
    document.querySelectorAll("#ebr-menu .ebr-mi.hover").forEach((x) => x.classList.remove("hover"));
  }
  function toggleMenu() {
    const m = $("#ebr-menu");
    if (m.classList.contains("open")) return closeMenu();
    renderMenuInto(m, menuModel(), false);
    m.classList.add("open");
    $("#ebr-setbtn").classList.add("ebr-active");
  }
  function closeMenu() {
    const m = $("#ebr-menu");
    if (!m) return;
    m.classList.remove("open");
    closeSubs();
    $("#ebr-setbtn").classList.remove("ebr-active");
  }
  function setCfg(key, val) {
    S.cfg[key] = val;
    applyCfg(S.cfg);
    if (S.st) { S.st.cfg = S.cfg; renderResponse(); }
    send("set", { key: key, value: val });
  }

  // ------------------------------------------------------------------ dialogs
  function modal(headHtml, bodyHtml, buttons, opts) {
    const m = $("#ebr-modal");
    S.modalReturn = document.activeElement;
    m.innerHTML = `<div class="ebr-mhead${opts && opts.blue ? " blue" : ""}"><span id="ebr-modal-title">${headHtml}</span><button class="ebr-x" id="ebr-modal-x" title="Close">${svg("x")}</button></div>` +
      `<div class="ebr-mbody${opts && opts.left ? " left" : ""}">${bodyHtml}<div class="ebr-mbtns">${(buttons || []).map((b, i) => `<button class="ebr-dbtn ${b.cls}" data-i="${i}">${esc(b.label)}</button>`).join("")}</div></div>`;
    $("#ebr-modal-bg").classList.add("open");
    $("#ebr-modal-x").addEventListener("click", closeModal);
    m.querySelectorAll(".ebr-dbtn").forEach((b) => b.addEventListener("click", () => { const cb = buttons[+b.dataset.i].act; closeModal(); if (cb) cb(); }));
    const first = m.querySelector(".ebr-dbtn");
    if (first) first.focus();
  }
  function closeModal() {
    const bg = $("#ebr-modal-bg");
    if (!bg || !bg.classList.contains("open")) return;
    bg.classList.remove("open");
    const r = S.modalReturn; S.modalReturn = null;
    if (r && r.focus && document.contains(r)) r.focus(); else if (document.activeElement) document.activeElement.blur();
  }
  function confirmEnd() {
    const st = S.st || { items: [], idx: 0 };
    const done = st.items.filter((x) => x.s === "done").length;
    const rem = st.counts ? st.counts.n + st.counts.l + st.counts.r : null;
    modal("End this session?",
      `Cards rated in this block: ${done}${rem != null ? `<br>Cards still due in this session: ${rem}` : ""}` +
      "<br>Ending returns you to the deck overview. Nothing else is graded.",
      [{ label: "End session", cls: "blue", act: () => send("endblock") }, { label: "Keep reviewing", cls: "brown" }]);
  }
  function showOverview() {
    const st = S.st;
    if (!st) return;
    const done = st.items.filter((x) => x.s === "done").length;
    const marked = st.items.filter((x) => x.m).length;
    modal("Session Overview",
      `<table><tr><td>Block</td><td>${st.block} of ${Math.max(st.block, st.blocks)} (estimated)</td></tr>` +
      `<tr><td>Cards rated in this block</td><td>${done} of ${st.n}</td></tr>` +
      `<tr><td>Cards rated this session</td><td>${st.session_done || 0}</td></tr>` +
      `<tr><td>Marked in this block</td><td>${marked}</td></tr>` +
      (st.counts ? `<tr><td>Due now (new + learning + review)</td><td>${st.counts.n} + ${st.counts.l} + ${st.counts.r}</td></tr>` : "") +
      "</table>", [{ label: "Close", cls: "blue" }], { blue: true, left: true });
  }
  function showHelp() {
    modal("Exam Block — keys &amp; tools",
      "<table>" +
      "<tr><td><kbd>Space</kbd> / <kbd>Enter</kbd></td><td>Show answer; then rate with the default button (Anki behaviour)</td></tr>" +
      "<tr><td><kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> <kbd>4</kbd></td><td>Again / Hard / Good / Easy (your Anki answer keys)</td></tr>" +
      "<tr><td><kbd>E</kbd> · <kbd>M</kbd> · <kbd>U</kbd></td><td>Edit card · more actions · undo (unchanged)</td></tr>" +
      "<tr><td>Drag over text</td><td>Highlight in yellow (session only — never saved to the note)</td></tr>" +
      "<tr><td><kbd>⌥ Alt</kbd> + drag</td><td>Strike out text</td></tr>" +
      "<tr><td>Click a highlight</td><td>Remove highlight / strikeout</td></tr>" +
      "<tr><td>Previous / sidebar</td><td>Review an already-rated item read-only (it cannot be re-graded)</td></tr>" +
      "<tr><td>Next</td><td>Show answer on the current item; return from a read-only item</td></tr>" +
      "<tr><td>Flag / Notes</td><td>Session-only flags and notes per item</td></tr>" +
      "<tr><td>Pause</td><td>Pause; the card's answer timer is paused too</td></tr>" +
      "<tr><td>End</td><td>Return to the deck overview; nothing is graded</td></tr>" +
      "<tr><td>Settings</td><td>Study mode (Standard / Exam / Focus), Hide progress, Appearance; everything else is in All Settings</td></tr>" +
      `<tr><td><kbd>${esc(S.cfg.toggle_shortcut || "Ctrl+Shift+U")}</kbd></td><td>Toggle Exam Block mode (Tools menu)</td></tr>` +
      "</table>", [{ label: "Close", cls: "blue" }], { blue: true, left: true });
  }

  // ------------------------------------------------------------------ lock
  function lockNow() {
    closeMenu();
    S.lockStart = Date.now();
    H.classList.add("ebr-locked");
    send("lock");
    tick();
    setTimeout(() => $("#ebr-unlock").focus(), 0);
  }
  function unlockNow() {
    H.classList.remove("ebr-locked");
    send("unlock");
  }

  // ------------------------------------------------------------------ toast / popover
  let toastT = 0;
  function toastMsg(t) {
    const el = $("#ebr-toast");
    el.textContent = t;
    el.style.display = "block";
    clearTimeout(toastT);
    toastT = setTimeout(() => { el.style.display = "none"; }, 1800);
  }
  function closePop() { const p = $("#ebr-pop"); if (p) p.classList.remove("open"); }

  // ------------------------------------------------------------------ highlight & strikeout (DOM only)
  const EDITABLE_SEL = "[data-efdrcfield], [data-EFDRCfield], [contenteditable=''], [contenteditable='true'], [contenteditable='plaintext-only']";
  function isEditable(node) {
    const el = node.nodeType === 1 ? node : node.parentElement;
    return !!(el && (el.isContentEditable || el.closest("textarea, input")));
  }
  function stripAnnotations(root) {
    if (!root || !root.querySelectorAll) return;
    root.querySelectorAll("span.ebr-hl, span.ebr-so").forEach(unwrap);
  }
  function unwrap(span) {
    const p = span.parentNode;
    if (!p) return;
    while (span.firstChild) p.insertBefore(span.firstChild, span);
    p.removeChild(span);
    p.normalize();
  }
  // Never let a highlight reach an editable field: "Edit Field During Review" saves
  // innerHTML on blur, so annotations are stripped before any field can be edited.
  function guardEditableFields(doc) {
    const strip = (e) => {
      const t = e.target && e.target.nodeType === 1 ? e.target : null;
      if (!t) return;
      const f = t.closest(EDITABLE_SEL) || (t.isContentEditable ? t : null);
      if (f) stripAnnotations(f);
    };
    doc.addEventListener("focusin", strip, true);
    doc.addEventListener("beforeinput", strip, true);
    doc.addEventListener("mousedown", (e) => { if (e.ctrlKey || e.metaKey) strip(e); }, true);
    doc.addEventListener("keydown", (e) => {
      if (e.key === "Control" || e.key === "Meta") stripAnnotations(doc.getElementById("qa"));
    }, true);
  }
  function wrapRange(doc, range, cls) {
    let root = range.commonAncestorContainer;
    if (root.nodeType === 3) root = root.parentNode;
    const nodes = [];
    const w = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: (n) => (range.intersectsNode(n) && n.nodeValue.trim() ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP),
    });
    while (w.nextNode()) nodes.push(w.currentNode);
    const gid = "g" + ++S.gid;
    let count = 0;
    nodes.forEach((n) => {
      const pe = n.parentElement;
      if (!pe || isEditable(n) || pe.closest("script, style, button, textarea, select, svg, .ebr-ui")) return;
      const start = n === range.startContainer ? range.startOffset : 0;
      const end = n === range.endContainer ? range.endOffset : n.nodeValue.length;
      if (start >= end) return;
      if (end < n.nodeValue.length) n.splitText(end);
      const target = start > 0 ? n.splitText(start) : n;
      const span = doc.createElement("span");
      span.className = cls;
      span.dataset.ebrG = gid;
      target.parentNode.insertBefore(span, target);
      span.appendChild(target);
      count++;
    });
    return count;
  }
  function attachAnnotator(doc, getRoot) {
    doc.addEventListener("mouseup", (e) => {
      if (e.button !== 0 || S.cfg.highlight_on_select === false) return;
      const root = getRoot();
      const sel = doc.getSelection();
      if (!root || !sel || sel.isCollapsed || !sel.rangeCount) return;
      const range = sel.getRangeAt(0);
      if (!root.contains(range.commonAncestorContainer)) return;
      if (isEditable(range.startContainer) || isEditable(range.endContainer)) return;
      if (wrapRange(doc, range, e.altKey ? "ebr-so" : "ebr-hl")) sel.removeAllRanges();
    });
    doc.addEventListener("click", (e) => {
      const span = e.target.closest && e.target.closest("span.ebr-hl, span.ebr-so");
      if (!span) return;
      const sel = doc.getSelection();
      if (sel && !sel.isCollapsed) return;
      const p = $("#ebr-pop");
      const isHl = span.classList.contains("ebr-hl");
      p.innerHTML = `<div>${isHl ? "Remove Highlight" : "Remove Strikeout"}</div><div>Remove All Annotations</div>`;
      let x = e.clientX, y = e.clientY;
      if (doc !== document) {
        const fr = $("#ebr-ro-frame").getBoundingClientRect();
        x += fr.left; y += fr.top;
      }
      p.style.left = x + 4 + "px";
      p.style.top = y + 8 + "px";
      p.classList.add("open");
      const [one, all] = p.children;
      one.onclick = () => { doc.querySelectorAll(`span[data-ebr-g="${span.dataset.ebrG}"]`).forEach(unwrap); closePop(); };
      all.onclick = () => { stripAnnotations(getRoot()); closePop(); };
      e.stopPropagation();
    });
  }

  // ------------------------------------------------------------------ hook Anki's renderer
  function beforeRender() {
    lastFocus = "";
    kbdNav = false;
    const c = $("#ebr-scroll");
    if (c) c.scrollTop = 0;
    closePop();
  }
  function isDark(c) { return c.color_theme === "dark" || (c.color_theme === "system" && !!S.night); }
  function lightClass(bc) {
    if (S.cfg.force_light_card_theme === false || isDark(S.cfg)) return bc;
    return String(bc || "").split(/\s+/).filter((x) => x !== "nightMode" && x !== "night_mode").join(" ");
  }
  function report(kind, t0) {
    const ms = performance.now() - t0;
    window.__ebrLastRender = { kind: kind, ms: ms };
    if (S.cfg.debug_timing) send("timing", { kind: kind, ms: Math.round(ms * 10) / 10 });
  }
  // Carry highlights/strikeouts from the question side to the answer side: Anki re-renders the card
  // on reveal, so remember each annotation's text + occurrence index and re-apply where it still exists.
  function snapshotAnnotations() {
    const qa = document.getElementById("qa");
    if (!qa) return [];
    const full = qa.textContent;
    const out = [];
    const groups = {};
    qa.querySelectorAll("span.ebr-hl, span.ebr-so").forEach((sp) => { (groups[sp.dataset.ebrG] = groups[sp.dataset.ebrG] || []).push(sp); });
    Object.values(groups).forEach((spans) => {
      const text = spans.map((x) => x.textContent).join("");
      if (text.trim().length < 2) return;
      // occurrence index: how many times this text appears before the first span
      const r = document.createRange();
      r.setStart(qa, 0); r.setEndBefore(spans[0]);
      const before = r.toString();
      let n = 0, i = -1;
      while ((i = before.indexOf(text, i + 1)) !== -1) n++;
      if (full.indexOf(text) !== -1) out.push({ text: text, n: n, cls: spans[0].classList.contains("ebr-so") ? "ebr-so" : "ebr-hl" });
    });
    return out;
  }
  function restoreAnnotations(list) {
    const qa = document.getElementById("qa");
    if (!qa || !list.length) return;
    list.forEach((a) => {
      const walker = document.createTreeWalker(qa, NodeFilter.SHOW_TEXT, { acceptNode: (t) => (t.parentElement && t.parentElement.closest("script,style") ? 2 : 1) });
      const nodes = []; let acc = ""; let t;
      while ((t = walker.nextNode())) { nodes.push([t, acc.length]); acc += t.nodeValue; }
      let idx = -1;
      for (let k = 0; k <= a.n; k++) { idx = acc.indexOf(a.text, idx + 1); if (idx === -1) return; }
      const end = idx + a.text.length;
      const loc = (pos, isEnd) => {
        for (let j = nodes.length - 1; j >= 0; j--) { const [node, off] = nodes[j]; if (pos > off || (!isEnd && pos === off)) return [node, pos - off]; }
        return [nodes[0][0], 0];
      };
      const [sn, so] = loc(idx, false), [en, eo] = loc(end, true);
      const range = document.createRange();
      try { range.setStart(sn, so); range.setEnd(en, eo); } catch (e) { return; }
      if (!isEditable(sn) && !isEditable(en)) wrapRange(document, range, a.cls);
    });
  }

  // Native flag/mark changes (shortcuts, menus, undo) update the sidebar immediately.
  ["_drawFlag", "_drawMark"].forEach((fn) => {
    const orig = window[fn];
    if (typeof orig !== "function") return;
    window[fn] = function (v) {
      orig.apply(this, arguments);
      try {
        const st = S.st;
        if (st && st.items && st.items[st.idx] && S.readonly == null) {
          st.items[st.idx][fn === "_drawFlag" ? "nf" : "nm"] = fn === "_drawFlag" ? (+v || 0) : (v ? 1 : 0);
          renderSidebar();
        }
      } catch (e) { /* never break Anki's own indicator */ }
    };
  });

  const origQ = window._showQuestion;
  const origA = window._showAnswer;
  if (typeof origQ === "function") {
    window._showQuestion = function (q, a, bodyclass) {
      const t0 = performance.now();
      build();
      beforeRender();
      origQ(q, a, lightClass(bodyclass));
      window._queueAction(() => { applyCfg(S.cfg); report("question", t0); });
    };
  }
  if (typeof origA === "function") {
    window._showAnswer = function (a, bodyclass) {
      const t0 = performance.now();
      const keep = snapshotAnnotations();
      origA(a, bodyclass ? lightClass(bodyclass) : bodyclass);
      window._queueAction(() => { applyCfg(S.cfg); restoreAnnotations(keep); report("answer", t0); });
    };
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", build);
  else build();

  window.ExamBlock = {
    update: update,
    setLabs: setLabs,
    calcKey: (k) => { calcKey(String(k)); },
    activateFocused: activateFocused,
    focusKind: focusKind,
    showReadonly: showReadonly,
    goLive: goLive,
    lockFromPython: lockNow,
    setNight: (n) => { S.night = !!n; if (S.cfg) applyCfg(S.cfg); }, // Anki's appearance changed (#3)
    toast: toastMsg,
    reveal: revealProgress,
    support: showSupport,
    openImage: () => { const im = $("#qa img"); if (im) openImage(im); },
    _state: S,
  };
})();
