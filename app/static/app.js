/* Lineage Explorer front end: plain JS + SVG, no external libraries. */
(() => {
  "use strict";

  const S = {
    lang: "en", data: null, people: {}, selected: null, path: new Set(),
    view: { x: 0, y: 0, k: 1 }, bounds: null, mapMode: "born", activeQuery: null,
  };
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const SVGNS = "http://www.w3.org/2000/svg";

  function esc(v) {
    return String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function el(tag, attrs = {}, parent) {
    const n = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (parent) parent.appendChild(n);
    return n;
  }
  const lbl = o => (o ? (S.lang === "ar" && o.ar ? o.ar : o.en) : "");
  const isAr = () => S.lang === "ar";
  const nameOf = id => (S.people[id] ? lbl(S.people[id].label) : id);
  const firstOf = id => {
    const p = S.people[id];
    if (!p) return id;
    return isAr() ? (p.label.ar || p.first).split(" ")[0] : p.first;
  };
  const genderOf = id => (S.people[id] ? S.people[id].gender : "X");

  // ---------------------------------------------------------------- API
  async function api(path, opts = {}) {
    const init = { headers: { "Content-Type": "application/json" }, ...opts };
    if (init.body && typeof init.body !== "string") init.body = JSON.stringify(init.body);
    const r = await fetch(path, init);
    const j = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
    if (!r.ok) throw new Error(j.error || `HTTP ${r.status}`);
    return j;
  }
  function busy(on, text) {
    $("#busy").hidden = !on;
    $("#busy-text").textContent = text || "HermiT is reasoning…";
    const st = $("#status");
    if (on) { st.className = "status busy"; st.textContent = "Reasoning…"; }
  }
  let toastTimer;
  function toast(msg, bad = false) {
    const t = $("#toast");
    t.textContent = msg; t.className = "toast" + (bad ? " bad" : ""); t.hidden = false;
    clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.hidden = true), 3800);
  }
  async function guarded(fn, text) {
    busy(true, text);
    try { return await fn(); }
    catch (e) { toast(e.message, true); return null; }
    finally { busy(false); renderStatus(); }
  }

  // ---------------------------------------------------------- state
  function setState(d) {
    S.data = d;
    S.people = Object.fromEntries(d.tree.people.map(p => [p.id, p]));
    renderStatus(); renderStats(); renderTree(); fillSelects(); renderEditLog();
    renderMap(); renderTimeline();
    if (S.selected && !S.people[S.selected]) closeDrawer();
  }
  function renderStatus() {
    if (!S.data) return;
    const st = S.data.stats;
    $("#status").className = "status ok";
    $("#status").textContent = `Consistent · HermiT ${st.reasoning_seconds}s` + (st.edits ? ` · ${st.edits} edit${st.edits > 1 ? "s" : ""}` : "");
  }
  function renderStats() {
    const s = S.data.stats;
    const items = [
      [s.people, "People"], [s.generations, "Generations"], [s.couples, "Couples"], [s.living, "Living"],
      [s.deceased, "Deceased"], [s.classes, "Classes"], [s.properties, "Properties"], [s.rules, "SWRL rules"],
      [s.asserted, "Asserted triples"], [s.inferred, "Inferred facts", "inf"], [s.reasoning_seconds + " s", "HermiT time"],
    ];
    $("#stats").innerHTML = items.map(([v, k, c]) => `<div class="stat ${c || ""}"><b>${esc(v)}</b><span>${esc(k)}</span></div>`).join("");
  }

  // ---------------------------------------------------------- tree layout
  const W = 142, H = 60, CG = 30, HG = 22, LH = 132, TOP = 46;

  function layout(people) {
    const by = Object.fromEntries(people.map(p => [p.id, p]));
    const hasParents = p => !!((p.father && by[p.father]) || (p.mother && by[p.mother]));
    const anchor = {};
    for (const p of people) anchor[p.id] = hasParents(p);
    for (const p of people) {
      if (anchor[p.id]) continue;
      const sp = p.spouses.filter(s => by[s]);
      if (sp.some(s => hasParents(by[s]))) continue;               // attached to a blood spouse
      const partner = sp.find(s => !hasParents(by[s]));
      if (partner && anchor[partner]) continue;                    // the partner already anchors the couple
      if (partner && p.gender === "F" && by[partner].gender === "M") { anchor[partner] = true; continue; }
      anchor[p.id] = true;
    }
    const units = {};
    for (const p of people) {
      if (!anchor[p.id]) continue;
      const spouse = p.spouses.find(s => by[s] && !anchor[s]) || null;
      units[p.id] = { id: p.id, spouse, children: [] };
    }
    const placed = new Set();
    for (const u of Object.values(units)) {
      const parents = new Set([u.id, u.spouse].filter(Boolean));
      u.children = people.filter(c => anchor[c.id] && (parents.has(c.father) || parents.has(c.mother)))
        .sort((a, b) => (a.born || 0) - (b.born || 0)).map(c => c.id);
    }
    // a child reachable from two units belongs to the first one only
    const owner = {};
    for (const u of Object.values(units)) for (const c of u.children) if (!owner[c]) owner[c] = u.id;
    for (const u of Object.values(units)) u.children = u.children.filter(c => owner[c] === u.id);

    const measure = u => {
      const own = u.spouse ? 2 * W + CG : W;
      const kids = u.children.map(c => measure(units[c]));
      const kw = kids.reduce((a, b) => a + b, 0) + Math.max(0, kids.length - 1) * HG;
      u.kw = kw; u.w = Math.max(own, kw);
      return u.w;
    };
    const pos = {};
    const genOf = id => by[id].generation;
    const place = (u, x0, depth) => {
      placed.add(u.id);
      const cx = x0 + u.w / 2, y = TOP + depth * LH;
      u.cx = cx; u.y = y;
      if (u.spouse) {
        let left = u.id, right = u.spouse;
        if (by[left].gender === "F" && by[right].gender === "M") [left, right] = [right, left];
        pos[left] = { x: cx - (W + CG) / 2, y }; pos[right] = { x: cx + (W + CG) / 2, y };
      } else pos[u.id] = { x: cx, y };
      let x = x0 + (u.w - u.kw) / 2;
      for (const c of u.children) { place(units[c], x, depth + 1); x += units[c].w + HG; }
    };
    const roots = Object.values(units).filter(u => !hasParents(by[u.id]))
      .sort((a, b) => (b.children.length - a.children.length) || ((by[a.id].born || 0) - (by[b.id].born || 0)));
    let x = 0;
    for (const r of roots) {
      measure(r);
      const g = genOf(r.id) || (by[r.spouse] && genOf(r.spouse)) || 1;
      place(r, x, Math.max(0, g - 1));
      x += r.w + 70;
    }
    return { units, pos, by };
  }

  const BADGE_ORDER = ["GreatGrandparent", "Grandparent", "Widowed", "Orphan", "Uncle", "Aunt", "Cousin"];
  function badgeText(badges) {
    let b = BADGE_ORDER.filter(x => badges.includes(x));
    if (b.includes("GreatGrandparent")) b = b.filter(x => x !== "Grandparent");
    b = b.map(x => (x === "GreatGrandparent" ? "Great-grandparent" : x));
    let text = b.slice(0, 2).join(" · ");
    if (text.length > 26) text = b[0] + (b.length > 1 ? ` +${b.length - 1}` : "");
    else if (b.length > 2) text += ` +${b.length - 2}`;
    return text;
  }

  function renderTree() {
    const svg = $("#tree");
    svg.innerHTML = "";
    const people = S.data.tree.people;
    const { units, pos, by } = layout(people);
    const vals = Object.values(pos);
    const minX = Math.min(...vals.map(p => p.x)) - W / 2 - 90, maxX = Math.max(...vals.map(p => p.x)) + W / 2 + 30;
    const maxY = Math.max(...vals.map(p => p.y)) + H + 30;
    S.bounds = { x: minX, y: 0, w: maxX - minX, h: maxY };
    const root = el("g", { id: "tree-root" }, svg);

    // generation bands
    const gens = [...new Set(vals.map(p => p.y))].sort((a, b) => a - b);
    gens.forEach((y, i) => {
      if (i % 2 === 0) el("rect", { class: "gen-band", x: minX - 2000, y: y - 22, width: maxX - minX + 4000, height: LH }, root);
      const t = el("text", { class: "gen-label", x: minX + 8, y: y + H / 2 + 4 }, root);
      t.textContent = isAr() ? `الجيل ${i + 1}` : `Gen ${i + 1}`;
    });

    const linkG = el("g", {}, root), nodeG = el("g", {}, root);
    const linkFor = {};
    // parent → children connectors
    for (const u of Object.values(units)) {
      if (!u.children.length || u.cx === undefined) continue;
      const top = u.y + H / 2, midY = u.y + H + (LH - H) / 2 - 4;
      const sx = u.cx;
      const xs = u.children.map(c => pos[c].x);
      const d = [`M${sx},${u.spouse ? top : u.y + H}V${midY}`, `M${Math.min(...xs, sx)},${midY}H${Math.max(...xs, sx)}`]
        .concat(xs.map(cx => `M${cx},${midY}V${pos[u.children[xs.indexOf(cx)]].y}`)).join("");
      const path = el("path", { class: "link", d }, linkG);
      for (const c of u.children) linkFor[c] = path;
    }
    // marriages
    const done = new Set();
    for (const p of people) {
      for (const s of p.spouses) {
        const key = [p.id, s].sort().join("|");
        if (done.has(key) || !pos[s] || !pos[p.id]) continue;
        done.add(key);
        const a = pos[p.id], b = pos[s];
        const adjacent = Math.abs(a.y - b.y) < 1 && Math.abs(Math.abs(a.x - b.x) - (W + CG)) < 1;
        if (adjacent) {
          const y = a.y + H / 2, x1 = Math.min(a.x, b.x) + W / 2, x2 = Math.max(a.x, b.x) - W / 2;
          el("path", { class: "link marriage", d: `M${x1},${y}H${x2}` }, linkG);
          el("circle", { class: "ring", cx: (x1 + x2) / 2, cy: y, r: 6 }, linkG);
        } else {
          const y1 = a.y + H, y2 = b.y + H, dip = Math.max(y1, y2) + 34;
          el("path", { class: "link marriage far", d: `M${a.x},${y1}C${a.x},${dip} ${b.x},${dip} ${b.x},${y2}` }, linkG);
        }
      }
    }
    // nodes
    for (const p of people) {
      const at = pos[p.id];
      if (!at) continue;
      const cls = ["node", p.gender || "X", p.died ? "dead" : "", p.added ? "added" : "",
        S.selected === p.id ? "sel" : "", S.path.has(p.id) ? "path" : "", S.path.size && !S.path.has(p.id) ? "dim" : ""];
      const g = el("g", { class: cls.join(" "), transform: `translate(${at.x - W / 2},${at.y})`, "data-id": p.id, tabindex: 0 }, nodeG);
      el("rect", { class: "box", width: W, height: H, rx: 10 }, g);
      const name = el("text", { class: "name" + (isAr() ? " arabic" : ""), x: W / 2, y: 22, "text-anchor": "middle" }, g);
      name.textContent = isAr() ? (p.label.ar || p.label.en) : p.label.en;
      const yrs = el("text", { class: "years", x: W / 2, y: 38, "text-anchor": "middle" }, g);
      yrs.textContent = p.died ? `${p.born ?? "?"} – ${p.died} †` : `b. ${p.born ?? "?"}`;
      if (p.badges.length) {
        const b = el("text", { class: "badge", x: W / 2, y: 52, "text-anchor": "middle" }, g);
        b.textContent = badgeText(p.badges);
      }
      const title = el("title", {}, g);
      title.textContent = `${p.label.en} — ${p.label.ar || ""}\nClick for the person card`;
      g.addEventListener("click", e => { e.stopPropagation(); openCard(p.id); });
      g.addEventListener("keydown", e => { if (e.key === "Enter") openCard(p.id); });
    }
    if (S.path.size) for (const [c, path] of Object.entries(linkFor)) if (!S.path.has(c)) path.classList.add("dim");
    $("#clear-path").hidden = !S.path.size;
    applyView(true);
  }

  // pan & zoom
  function fit() {
    const svg = $("#tree"), b = S.bounds;
    if (!b) return;
    const r = svg.getBoundingClientRect();
    if (!r.width) return;
    const k = Math.min(r.width / b.w, r.height / b.h, 1.25);
    S.view = { k, x: (r.width - b.w * k) / 2 - b.x * k, y: Math.max(8, (r.height - b.h * k) / 2) };
    applyView();
  }
  function applyView(keep) {
    const g = $("#tree-root");
    if (!g) return;
    if (keep && !S.viewSet) { S.viewSet = true; requestAnimationFrame(fit); return; }
    g.setAttribute("transform", `translate(${S.view.x},${S.view.y}) scale(${S.view.k})`);
  }
  function zoomAt(f, cx, cy) {
    const v = S.view, k = Math.min(3, Math.max(0.25, v.k * f));
    v.x = cx - (cx - v.x) * (k / v.k); v.y = cy - (cy - v.y) * (k / v.k); v.k = k;
    applyView();
  }
  function initPanZoom() {
    const svg = $("#tree");
    let drag = null;
    svg.addEventListener("mousedown", e => { drag = { x: e.clientX, y: e.clientY, vx: S.view.x, vy: S.view.y }; svg.classList.add("dragging"); });
    window.addEventListener("mousemove", e => {
      if (!drag) return;
      S.view.x = drag.vx + e.clientX - drag.x; S.view.y = drag.vy + e.clientY - drag.y; applyView();
    });
    window.addEventListener("mouseup", () => { drag = null; svg.classList.remove("dragging"); });
    svg.addEventListener("wheel", e => {
      e.preventDefault();
      const r = svg.getBoundingClientRect();
      zoomAt(e.deltaY < 0 ? 1.1 : 1 / 1.1, e.clientX - r.left, e.clientY - r.top);
    }, { passive: false });
    const mid = () => { const r = svg.getBoundingClientRect(); return [r.width / 2, r.height / 2]; };
    $("#zoom-in").onclick = () => zoomAt(1.2, ...mid());
    $("#zoom-out").onclick = () => zoomAt(1 / 1.2, ...mid());
    $("#zoom-fit").onclick = fit;
    $("#clear-path").onclick = () => { S.path = new Set(); renderTree(); };
    window.addEventListener("resize", () => { if ($("#tab-tree").classList.contains("on")) fit(); });
  }
  function highlight(ids) {
    S.path = new Set(ids);
    showTab("tree");
    renderTree();
  }

  // ---------------------------------------------------------- person card
  function closeDrawer() {
    $("#drawer").classList.remove("open"); $("#drawer").setAttribute("aria-hidden", "true");
    S.selected = null; renderTree();
  }
  async function openCard(id) {
    let c;
    try { c = await api(`/api/person/${encodeURIComponent(id)}`); }
    catch (e) { toast(e.message, true); return; }
    S.selected = id;
    renderTree();
    S.card = c;
    renderCard();
    $("#drawer").classList.add("open"); $("#drawer").setAttribute("aria-hidden", "false");
  }
  function renderCard() {
    const c = S.card;
    if (!c) return;
    const initials = c.label.en.split(" ").map(w => w[0]).slice(0, 2).join("");
    const types = c.types.filter(t => t.name !== "Person" || !t.inferred);
    const typeHtml = c.types.map(t => t.inferred
      ? `<span class="pill inferred click" data-why-type="${esc(t.name)}" title="Inferred by HermiT – click for why">✦ ${esc(lbl(t.label))} <small>why?</small></span>`
      : `<span class="pill asserted" title="Asserted">${esc(lbl(t.label))}</span>`).join("");
    void types;
    const data = c.data.filter(d => !["firstName", "lastName", "arabicName"].includes(d.prop))
      .map(d => `<tr><td>${esc(d.label)}</td><td>${esc(d.value)}</td></tr>`).join("");
    const groups = c.groups.map(g => `<div class="sec"><h4>${esc(g.title)}</h4>` + g.relations.map(r => {
      const isPerson = !!S.people[r.target];
      const who = isPerson ? `<span class="who ${r.target_gender || ""}" data-open="${esc(r.target)}">${esc(lbl(r.target_label))}</span>`
        : `<span>${esc(lbl(r.target_label))}</span>`;
      return `<div class="rel ${r.inferred ? "inferred" : "asserted"}">
        <div><div class="prop">${esc(isAr() && r.label.ar !== r.label.en ? r.label.ar : r.prop)}</div>${who}
        ${r.inferred ? `<div class="tagline">inferred by HermiT</div>` : ""}</div>
        ${r.inferred && isPerson ? `<button class="why" data-why="${esc(r.prop)}|${esc(r.target)}">Why?</button>` : (r.inferred ? "" : `<span class="pill asserted">asserted</span>`)}
      </div>`;
    }).join("") + `</div>`).join("");
    $("#card").innerHTML = `
      <div class="p-head"><div class="avatar ${c.gender}">${esc(initials)}</div>
        <div><h2>${esc(c.label.en)}</h2><div class="ar">${esc(c.label.ar)}</div></div></div>
      <div class="key"><span class="pill asserted">asserted · ${c.counts.asserted}</span>
        <span class="pill inferred">✦ inferred by HermiT · ${c.counts.inferred}</span></div>
      <div class="sec"><h4>Classes</h4><div class="types">${typeHtml}</div></div>
      <div class="sec"><h4>Data values</h4><table class="kv">${data}</table></div>
      ${groups}`;
    $$("[data-open]", $("#card")).forEach(n => n.onclick = () => openCard(n.dataset.open));
    $$("[data-why]", $("#card")).forEach(n => n.onclick = () => { const [p, o] = n.dataset.why.split("|"); showWhy(c.id, p, o); });
    $$("[data-why-type]", $("#card")).forEach(n => n.onclick = () => showWhy(c.id, "rdf:type", n.dataset.whyType));
  }

  // ---------------------------------------------------------- why
  function pillFor(id) {
    const g = S.people[id] ? genderOf(id) : "X";
    return `<span class="node-pill ${g}">${esc(S.people[id] ? firstOf(id) : id)}</span>`;
  }
  async function showWhy(s, p, o) {
    let w;
    try { w = await api(`/api/why?s=${encodeURIComponent(s)}&p=${encodeURIComponent(p)}&o=${encodeURIComponent(o)}`); }
    catch (e) { toast(e.message, true); return; }
    const isType = p === "rdf:type";
    let chain = "";
    if (!isType && w.steps.length) {
      const rel = w.steps.filter(st => st.relation !== "rdf:type");
      chain = `<div class="chain">${pillFor(s)}` + rel.map(st =>
        `<span class="arrow">${esc(st.relation)}<b>→</b></span>${pillFor(st.to)}`).join("") +
        `<span class="result">⇒ ${esc(p)}</span></div>`;
    }
    const steps = w.steps.map(st => `<li><code>${esc(st.asserted_parts.map(x => S.people[x] ? firstOf(x) : x).join(" "))}</code>` +
      (st.note ? `<span class="note">${esc(st.note)}</span>` : "") + `</li>`).join("");
    const target = isType ? `<span class="p">a</span> ${esc(o)}` : `<span class="p">${esc(p)}</span> ${esc(firstOf(o))}`;
    const pathIds = [s, ...w.steps.map(st => st.to), ...w.steps.map(st => st.from)].filter(x => S.people[x]);
    $("#modal-body").innerHTML = `
      <div class="muted small">WHY DID HERMIT INFER THIS?</div>
      <div class="why-fact">${esc(firstOf(s))} ${target}</div>
      <div class="rule">${esc(w.rule)}</div>
      ${chain}
      <h3>Asserted facts used</h3>
      ${steps ? `<ol class="steps">${steps}</ol>` : `<p class="muted">${esc(w.chain || "")}</p>`}
      <div class="conclusion">⇒ ${esc(firstOf(s))} ${isType ? "is classified as " + esc(o) : esc(p) + " " + esc(firstOf(o))} — inferred by HermiT, not stated in the file.</div>
      <div class="row"><span class="muted small">The chain is a shortest path over the asserted graph that matches the property's definition.</span>
      <button class="btn small ghost" id="why-tree">Show on tree</button></div>`;
    $("#modal").hidden = false;
    $("#why-tree").onclick = () => { $("#modal").hidden = true; highlight(pathIds); };
  }

  // ---------------------------------------------------------- relationship
  const REL_EXAMPLES = [["Mahmoud_ElMasry", "Adam_ElMasry"], ["Ziad_Ibrahim", "Adam_ElMasry"], ["Sara_ElMasry", "Adam_ElMasry"],
    ["Hana_Abdelrahman", "Omar_ElMasry"], ["Laila_Mostafa", "Aisha_Farouk"], ["Khaled_Abdelrahman", "Omar_ElMasry"],
    ["Karim_ElMasry", "Ziad_Ibrahim"], ["Adam_ElMasry", "Mahmoud_ElMasry"]];

  async function findRelationship() {
    const a = $("#rel-a").value, b = $("#rel-b").value;
    let r;
    try { r = await api(`/api/relationship?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`); }
    catch (e) { toast(e.message, true); return; }
    const sentence = esc(r.sentence)
      .replace(esc(S.people[a].first), `<span class="${genderOf(a)}">${esc(S.people[a].first)}</span>`);
    const hermit = r.hermit.length
      ? r.hermit.map(p => `<span class="pill inferred">✦ ${esc(S.people[a].first)} ${esc(p)} ${esc(S.people[b].first)}</span>`).join(" ")
      : `<span class="muted">No named kinship property links them directly (the sentence is composed from the chain).</span>`;
    $("#rel-out").innerHTML = `<div class="card pad answer">
      <div class="sentence">${sentence}</div>
      <h3>Connecting chain</h3>
      <div class="path">${r.path.map(id => `<span class="node-pill ${genderOf(id)}">${esc(nameOf(id))}</span>`).join('<span class="sep">—</span>')}</div>
      <h3>What HermiT inferred between them</h3><div class="chips">${hermit}</div>
      <div class="row"><span></span><button class="btn small ghost" id="rel-tree">Show on tree</button></div></div>`;
    $("#rel-tree").onclick = () => highlight(r.path);
  }

  // ---------------------------------------------------------- queries
  async function loadQueries() {
    S.queries = await api("/api/queries");
    const demo = S.queries.filter(q => q.demo !== null && q.demo !== undefined).sort((a, b) => a.demo - b.demo);
    $("#q-demo").innerHTML = demo.map(q => `<div class="qbtn" data-q="${esc(q.id)}" role="button" tabindex="0">
      <span>${esc(q.short)}${q.param === "year" ? ` <input type="number" id="q-year" value="1980" min="1900" max="2030" aria-label="Year">` : ""}</span>
      <small class="tag ${q.lang === "DL" ? "dl" : "sparql"}">${q.lang}</small></div>`).join("");
    const groups = {};
    for (const q of S.queries) (groups[q.group] = groups[q.group] || []).push(q);
    $("#q-all").innerHTML = Object.entries(groups).map(([g, qs]) => `<h4>${esc(g)}</h4>` + qs.map(q =>
      `<button class="qbtn" data-q="${esc(q.id)}"><span>${esc(q.title)}</span><small class="tag ${q.lang === "DL" ? "dl" : "sparql"}">${q.lang}</small></button>`).join("")).join("");
    $$("[data-q]").forEach(n => n.addEventListener("click", e => {
      if (e.target.tagName === "INPUT") return;
      runQuery(n.dataset.q);
    }));
    const yi = $("#q-year");
    if (yi) yi.addEventListener("keydown", e => { if (e.key === "Enter") runQuery("sparql:02-born-before-1980.rq"); });
    const ex = ["Grandparent", "Orphan", "hasChild min 2 Person", "Female and bornIn some (locatedIn value Egypt)",
      "Person and hasFirstCousin some (bornIn value London)", "Male and not (hasChild some Person)"];
    $("#dl-examples").innerHTML = ex.map(x => `<button class="chip" data-dl="${esc(x)}">${esc(x)}</button>`).join("");
    $$("[data-dl]").forEach(n => n.onclick = () => { $("#dl-text").value = n.dataset.dl; runDL(); });
  }
  function resultTable(r) {
    const cell = v => S.people[v] ? `<td class="link-cell" data-open="${esc(v)}">${esc(nameOf(v))}</td>`
      : (v === "inferred by HermiT" ? `<td><span class="pill inferred">✦ inferred by HermiT</span></td>`
        : v === "asserted" ? `<td><span class="pill asserted">asserted</span></td>` : `<td>${esc(v)}</td>`);
    return `<table class="results"><thead><tr>${r.vars.map(v => `<th>${esc(v)}</th>`).join("")}</tr></thead>
      <tbody>${r.rows.map(row => `<tr>${row.map(cell).join("")}</tr>`).join("") || `<tr><td colspan="${r.vars.length}" class="muted">No results</td></tr>`}</tbody></table>`;
  }
  function showResult(r, title) {
    const exp = Array.isArray(r.expected) ? r.expected.length : r.expected;
    const check = exp === undefined || exp === null ? "" :
      (r.count === exp ? `<span class="tag ok">✓ matches expected ${exp}</span>` : `<span class="tag">expected ${exp} in the original ontology</span>`);
    const kind = r.lang === "DL" ? `<span class="tag dl">DL · HermiT</span>` : `<span class="tag sparql">SPARQL</span> <span class="tag reasoned">reasoned graph</span>`;
    const extra = r.lang === "SPARQL" && r.asserted_count !== null && r.asserted_count !== undefined
      ? ` · ${r.asserted_count} on the asserted triples alone` : (r.inferred !== undefined ? ` · ${r.inferred} inferred` : "");
    $("#q-out").innerHTML = `<div class="q-head"><h2>${esc(title || r.title || "Result")}</h2>${kind}${check}</div>
      <pre class="qtext">${esc(r.text.trim())}</pre>
      <div class="count"><b>${r.count}</b> result${r.count === 1 ? "" : "s"}${extra}${r.seconds ? ` · ${r.seconds}s` : ""}</div>
      ${resultTable(r)}`;
    $$("[data-open]", $("#q-out")).forEach(n => n.onclick = () => openCard(n.dataset.open));
  }
  async function runQuery(id) {
    $$(".qbtn").forEach(n => n.classList.toggle("on", n.dataset.q === id));
    const q = S.queries.find(x => x.id === id);
    const yi = $("#q-year");
    const qs = q.param === "year" && yi ? `?year=${encodeURIComponent(yi.value || 1980)}` : "";
    try {
      const r = await api(`/api/query/${encodeURIComponent(id)}${qs}`);
      showResult(r, q.short || q.title);
    } catch (e) { toast(e.message, true); }
  }
  async function runDL() {
    const expr = $("#dl-text").value.trim();
    const r = await guarded(() => api("/api/dl", { method: "POST", body: { expr } }), "HermiT is classifying your expression…");
    if (r) { showResult(r, "DL query"); $("#q-out").scrollIntoView({ behavior: "smooth", block: "start" }); }
  }
  async function runSparql() {
    try {
      const r = await api("/api/sparql", { method: "POST", body: { query: $("#sparql-text").value } });
      showResult(r, "SPARQL query");
      $("#q-out").scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (e) { toast(e.message, true); }
  }

  // ---------------------------------------------------------- edits
  function fillSelects() {
    const o = S.data.options;
    const opt = (p, sel) => `<option value="${esc(p.id)}" ${sel ? "selected" : ""}>${esc(lbl(p.label))}${p.born ? ` (${p.born})` : ""}</option>`;
    const keep = id => ($(id) ? $(id).value : "");
    const a = keep("#rel-a") || "Ziad_Ibrahim", b = keep("#rel-b") || "Adam_ElMasry";
    $("#rel-a").innerHTML = o.people.map(p => opt(p, p.id === a)).join("");
    $("#rel-b").innerHTML = o.people.map(p => opt(p, p.id === b)).join("");
    const f = keep("#f-father"), m = keep("#f-mother"), pl = keep("#f-place") || "Cairo";
    $("#f-father").innerHTML = `<option value="">— none —</option>` + o.people.filter(p => p.gender === "M").map(p => opt(p, p.id === f)).join("");
    $("#f-mother").innerHTML = `<option value="">— none —</option>` + o.people.filter(p => p.gender === "F").map(p => opt(p, p.id === m)).join("");
    $("#f-place").innerHTML = `<option value="">— unknown —</option>` + o.places.map(p => opt(p, p.id === pl)).join("");
    const s = keep("#as-s") || "Karim_ElMasry", ob = keep("#as-o") || "Salma_Ibrahim", pr = keep("#as-p") || "marriedTo";
    $("#as-s").innerHTML = o.people.map(p => opt(p, p.id === s)).join("");
    $("#as-o").innerHTML = o.people.map(p => opt(p, p.id === ob)).join("");
    $("#as-p").innerHTML = o.assertable.map(p => `<option ${p === pr ? "selected" : ""}>${p}</option>`).join("");
    $("#breaks").innerHTML = o.breaks.map(b => `<button class="breakbtn" data-break="${esc(b.key)}"><span>${esc(b.label)}</span><code>${esc(b.fact)}</code></button>`).join("");
    $$("[data-break]").forEach(n => n.onclick = () => doBreak(n.dataset.break));
    const ex = REL_EXAMPLES.filter(([x, y]) => S.people[x] && S.people[y]);
    $("#rel-examples").innerHTML = `<span class="muted small">Try:</span>` + ex.map(([x, y]) =>
      `<button class="chip" data-a="${x}" data-b="${y}">${esc(firstOf(x))} → ${esc(firstOf(y))}</button>`).join("");
    $$("[data-a]").forEach(n => n.onclick = () => { $("#rel-a").value = n.dataset.a; $("#rel-b").value = n.dataset.b; findRelationship(); });
  }
  function renderEditLog() {
    const e = S.data.edits;
    $("#edit-log").innerHTML = e.length ? e.map(x => `<li>${esc(x.description)}</li>`).join("") : `<li class="muted">No edits – the original ontology.</li>`;
  }
  function factLine(f) {
    return `<div>${esc(S.people[f[0]] ? firstOf(f[0]) : f[0])} <b>${esc(f[1])}</b> ${esc(S.people[f[2]] ? firstOf(f[2]) : f[2])}</div>`;
  }
  async function addPerson(ev) {
    ev.preventDefault();
    const fd = Object.fromEntries(new FormData($("#add-form")).entries());
    const r = await guarded(() => api("/api/person", { method: "POST", body: fd }), "Adding the person and re-reasoning with HermiT…");
    if (!r) return;
    setState(r.state);
    if (!r.ok) {
      $("#add-out").innerHTML = `<div class="banner bad"><h3>✖ Inconsistent – rejected, change undone</h3><div>${esc(r.reason)}</div></div>`;
      return;
    }
    const types = r.new_types.filter(t => t[0] === r.subject).map(t => `<span class="pill inferred">✦ ${esc(t[2])}</span>`).join(" ");
    const others = r.new_types.filter(t => t[0] !== r.subject);
    $("#add-out").innerHTML = `<div class="banner ok"><h3>✔ Consistent – ${esc(nameOf(r.subject))} added</h3>
      <div>HermiT re-reasoned in ${r.seconds}s and inferred <b>${r.new_facts.length}</b> new facts.</div>
      <h3 style="margin-top:8px">Classified as</h3><div class="chips">${types || '<span class="muted">no new classes</span>'}</div>
      ${others.length ? `<h3 style="margin-top:8px">Others re-classified</h3><div class="facts">${others.map(t => `<div>${esc(firstOf(t[0]))} is now <b>${esc(t[2])}</b></div>`).join("")}</div>` : ""}
      <h3 style="margin-top:8px">New inferred facts</h3><div class="facts">${r.new_facts.map(factLine).join("")}</div>
      <div class="row"><span></span><button class="btn small" id="open-new">Open ${esc(firstOf(r.subject))}'s card</button></div></div>`;
    $("#open-new").onclick = () => openCard(r.subject);
    $("#add-out").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  function showBreak(r) {
    if (r.ok) {
      $("#break-out").innerHTML = `<div class="banner ok"><h3>✔ Consistent – fact kept</h3><div>${esc(r.description)}. HermiT inferred ${r.new_facts.length} new facts.</div>
        <div class="facts">${r.new_facts.slice(0, 60).map(factLine).join("")}</div></div>`;
    } else {
      $("#break-out").innerHTML = `<div class="banner bad"><h3>✖ Inconsistent – rejected, change undone</h3>
        <div><b>${esc(r.description)}</b></div><div style="margin-top:6px">${esc(r.reason)}</div></div>`;
    }
    $("#break-out").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  async function doBreak(key) {
    const r = await guarded(() => api(`/api/break/${key}`, { method: "POST" }), "Asking HermiT…");
    if (r) { setState(r.state); showBreak(r); }
  }
  async function doAssert() {
    const body = { s: $("#as-s").value, p: $("#as-p").value, o: $("#as-o").value };
    const r = await guarded(() => api("/api/assert", { method: "POST", body }), "Asking HermiT…");
    if (r) { setState(r.state); showBreak(r); }
  }
  async function doReset() {
    const r = await guarded(() => api("/api/reset", { method: "POST" }), "Resetting to the original ontology…");
    if (r) {
      S.path = new Set();
      setState(r.state); $("#add-out").innerHTML = ""; $("#break-out").innerHTML = "";
      toast("Reset: back to the original ontology (nothing was ever written to disk).");
    }
  }

  // ---------------------------------------------------------- map
  function renderMap() {
    const svg = $("#map"), G = window.LINEAGE_GEO;
    if (!svg || !G) return;
    svg.innerHTML = "";
    const places = S.data.places.places.filter(p => p.kind === "City");
    const panels = [
      { id: "eg", title: isAr() ? "مصر" : "Egypt", x: 10, y: 10, w: 250, h: 450, lon: [24.3, 37.2], lat: [21.3, 32.4] },
      { id: "delta", title: isAr() ? "الدلتا والقاهرة" : "Nile Delta & Cairo", x: 270, y: 10, w: 400, h: 450, lon: [29.55, 32.0], lat: [29.75, 31.75] },
      { id: "uk", title: isAr() ? "المملكة المتحدة" : "United Kingdom", x: 680, y: 10, w: 210, h: 450, lon: [-11, 2.6], lat: [49.6, 59] },
    ];
    const defs = el("defs", {}, svg);
    for (const P of panels) {
      // equirectangular with cos(lat) correction, fitted into the panel
      const midLat = (P.lat[0] + P.lat[1]) / 2, c = Math.cos(midLat * Math.PI / 180);
      const sx = P.w / ((P.lon[1] - P.lon[0]) * c), sy = P.h / (P.lat[1] - P.lat[0]), s = Math.min(sx, sy);
      const ox = P.x + (P.w - (P.lon[1] - P.lon[0]) * c * s) / 2, oy = P.y + (P.h - (P.lat[1] - P.lat[0]) * s) / 2;
      P.proj = ([lon, lat]) => [ox + (lon - P.lon[0]) * c * s, oy + (P.lat[1] - lat) * s];
      const clip = el("clipPath", { id: `clip-${P.id}` }, defs);
      el("rect", { x: P.x, y: P.y, width: P.w, height: P.h, rx: 8 }, clip);
      const g = el("g", { "clip-path": `url(#clip-${P.id})` }, svg);
      el("rect", { class: "sea", x: P.x, y: P.y, width: P.w, height: P.h }, g);
      const poly = (pts, cls) => el("path", { class: cls, d: "M" + pts.map(P.proj).map(p => p.join(",")).join("L") + "Z" }, g);
      const line = (pts, cls) => el("path", { class: cls, d: "M" + pts.map(P.proj).map(p => p.join(",")).join("L") }, g);
      if (P.id === "uk") { poly(G.europe, "land other"); poly(G.ireland, "land other"); poly(G.britain, "land"); }
      else { G.neighbours.forEach(n => poly(n, "land other")); poly(G.egypt, "land"); line(G.nile, "nile"); line(G.rosetta, "nile"); line(G.damietta, "nile"); }
      el("rect", { class: "panel-frame", x: P.x, y: P.y, width: P.w, height: P.h, rx: 8 }, svg);
      const t = el("text", { class: "panel-title", x: P.x + 10, y: P.y + 20 }, svg);
      t.textContent = P.title;
    }
    // where the zoomed delta sits on the Egypt panel
    const eg = panels[0], a = eg.proj([29.55, 31.75]), b = eg.proj([32.0, 29.75]);
    el("rect", { class: "zoom-box", x: a[0], y: a[1], width: b[0] - a[0], height: b[1] - a[1] }, svg);

    const key = S.mapMode;
    const panelFor = p => (p.lon < 10 ? panels[2] : panels[1]);
    // Cairo and Giza are 4 km apart: draw them side by side with leader lines to the true spot
    const NUDGE = { Giza: [-30, 16], Cairo: [24, -10] };
    for (const p of [...places].sort((a, b) => b[key].length - a[key].length)) {
      const n = p[key].length;
      const P = panelFor(p), [tx, ty] = P.proj([p.lon, p.lat]);
      const [nx, ny] = NUDGE[p.id] || [0, 0];
      const x = tx + nx, y = ty + ny;
      if (nx || ny) { el("line", { x1: tx, y1: ty, x2: x, y2: y, stroke: "#334155", "stroke-width": 1 }, svg); el("circle", { cx: tx, cy: ty, r: 2.5, fill: "#334155" }, svg); }
      const g = el("g", { class: "city" + (S.mapCity === p.id ? " on" : "") }, svg);
      const r = n ? 8 + 6 * Math.sqrt(n) : 5;
      el("circle", { cx: x, cy: y, r, "fill-opacity": n ? 0.8 : 0.3 }, g);
      if (n) { const tn = el("text", { class: "n", x, y: y + 4, "text-anchor": "middle" }, g); tn.textContent = n; }
      const off = { Giza: [-r - 6, 4, "end"], Cairo: [r + 6, 4, "start"], Tanta: [r + 6, -2, "start"], Alexandria: [0, -r - 8, "middle"], Mansoura: [r + 6, 4, "start"], London: [0, -r - 8, "middle"] }[p.id] || [r + 6, 4, "start"];
      const t = el("text", { x: x + off[0], y: y + off[1], "text-anchor": off[2] }, g);
      t.textContent = lbl(p.label);
      const tt = el("title", {}, g);
      tt.textContent = `${p.label.en}: ${n} ${key === "born" ? "born here" : "living here"} (lat ${p.lat}, lon ${p.lon})`;
      g.addEventListener("click", () => { S.mapCity = p.id; renderMap(); mapInfo(p); });
      // small dot on the Egypt overview
      if (P === panels[1]) { const [ex, ey] = panels[0].proj([p.lon, p.lat]); el("circle", { cx: ex, cy: ey, r: 2.5, fill: "#0d9488" }, svg); }
    }
    const sel = places.find(p => p.id === S.mapCity);
    if (sel) mapInfo(sel);
  }
  function mapInfo(p) {
    const key = S.mapMode;
    const ppl = p[key];
    $("#map-info").innerHTML = `<b>${esc(lbl(p.label))}</b> (${p.lat}, ${p.lon}) — ${ppl.length} ${key === "born" ? "born here" : "living here"}: ` +
      (ppl.map(id => `<a href="#" data-open="${esc(id)}">${esc(nameOf(id))}</a>`).join(", ") || "nobody");
    $$("[data-open]", $("#map-info")).forEach(n => n.onclick = e => { e.preventDefault(); openCard(n.dataset.open); });
  }

  // ---------------------------------------------------------- timeline
  function renderTimeline() {
    const svg = $("#timeline");
    if (!svg) return;
    svg.innerHTML = "";
    const people = [...S.data.tree.people].sort((a, b) => (a.born || 0) - (b.born || 0));
    const events = S.data.timeline.events;
    const y0 = 1920, y1 = 2030, left = 170, right = 20, rowH = 22, top = 30;
    const width = Math.max(svg.parentElement.clientWidth - 40, 700);
    const height = top + people.length * rowH + 20;
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("height", height);
    const X = d => left + (d - y0) / (y1 - y0) * (width - left - right);
    const yearOf = s => { const [y, m, d] = s.split("-").map(Number); return y + ((m - 1) * 30.4 + d) / 365; };
    const ax = el("g", { class: "tl-axis" }, svg);
    for (let y = y0; y <= y1; y += 10) {
      el("line", { x1: X(y), x2: X(y), y1: top - 8, y2: height - 14 }, ax);
      const t = el("text", { x: X(y), y: top - 12, "text-anchor": "middle" }, ax); t.textContent = y;
    }
    const now = 2026.96;
    people.forEach((p, i) => {
      const y = top + i * rowH;
      const g = el("g", { class: "tl-row" }, svg);
      const t = el("text", { x: left - 10, y: y + 14, "text-anchor": "end" }, g);
      t.textContent = lbl(p.label);
      t.addEventListener("click", () => openCard(p.id));
      const ev = events.filter(e => e.people.includes(p.id));
      const birth = ev.find(e => e.kind === "birth"), death = ev.find(e => e.kind === "death");
      if (!birth) return;
      const bx = X(yearOf(birth.date)), dx = death ? X(yearOf(death.date)) : X(now);
      const bar = el("rect", { class: `tl-life ${p.gender}`, x: bx, y: y + 5, width: Math.max(2, dx - bx), height: 12, rx: 6 }, g);
      el("title", {}, bar).textContent = `${p.label.en}: ${birth.date}${death ? " – " + death.date : " – living"}`;
      el("circle", { class: "tl-birth", cx: bx, cy: y + 11, r: 4.5 }, g);
      if (death) el("circle", { class: "tl-death", cx: dx, cy: y + 11, r: 4.5 }, g);
      for (const m of ev.filter(e => e.kind === "marriage")) {
        const mx = X(yearOf(m.date));
        const d = el("rect", { class: "tl-marriage", x: mx - 4, y: y + 7, width: 8, height: 8, transform: `rotate(45 ${mx} ${y + 11})` }, g);
        const other = m.people.find(x => x !== p.id);
        el("title", {}, d).textContent = `Married ${nameOf(other)} on ${m.date}`;
      }
    });
  }

  // ---------------------------------------------------------- tabs & wiring
  function showTab(name) {
    $$(".tab").forEach(t => t.classList.toggle("on", t.dataset.tab === name));
    $$(".panel").forEach(p => p.classList.toggle("on", p.id === `tab-${name}`));
    if (name === "tree") requestAnimationFrame(() => { if (!S.fitted) { fit(); S.fitted = true; } });
    if (name === "map") renderTimeline();
  }
  function setLang(lang) {
    S.lang = lang;
    $("#lang-en").classList.toggle("on", lang === "en");
    $("#lang-ar").classList.toggle("on", lang === "ar");
    renderTree(); fillSelects(); renderMap(); renderTimeline();
    if (S.card && $("#drawer").classList.contains("open")) renderCard();
  }

  function wire() {
    $$(".tab").forEach(t => t.onclick = () => showTab(t.dataset.tab));
    $("#lang-en").onclick = () => setLang("en");
    $("#lang-ar").onclick = () => setLang("ar");
    $("#reset").onclick = doReset;
    $("#drawer-close").onclick = closeDrawer;
    $("#modal-close").onclick = () => ($("#modal").hidden = true);
    $("#modal").addEventListener("click", e => { if (e.target.id === "modal") $("#modal").hidden = true; });
    document.addEventListener("keydown", e => {
      if (e.key !== "Escape") return;
      if (!$("#modal").hidden) $("#modal").hidden = true; else if ($("#drawer").classList.contains("open")) closeDrawer();
    });
    $("#rel-go").onclick = findRelationship;
    $("#rel-swap").onclick = () => { const a = $("#rel-a").value; $("#rel-a").value = $("#rel-b").value; $("#rel-b").value = a; findRelationship(); };
    $("#dl-go").onclick = runDL;
    $("#sparql-go").onclick = runSparql;
    $("#add-form").addEventListener("submit", addPerson);
    $("#fill-example").onclick = () => {
      const f = $("#add-form");
      f.first.value = "Samir"; f.last.value = "El-Masry"; f.arabic.value = "سمير المصري";
      f.querySelector('input[name=gender][value=M]').checked = true;
      f.born.value = "1965-04-02"; f.died.value = ""; f.bornIn.value = "Tanta";
      f.father.value = "Mahmoud_ElMasry"; f.mother.value = "Fatma_Hassan";
    };
    $("#as-go").onclick = doAssert;
    $$("[data-map]").forEach(b => b.onclick = () => {
      S.mapMode = b.dataset.map;
      $$("[data-map]").forEach(x => x.classList.toggle("on", x === b));
      renderMap();
    });
    initPanZoom();
  }

  async function start() {
    wire();
    try {
      const d = await api("/api/bootstrap");
      setState(d);
      await loadQueries();
      S.fitted = false; showTab("tree");
    } catch (e) {
      $("#status").textContent = "Server not reachable";
      toast("Could not reach the Lineage Explorer server: " + e.message, true);
    }
  }
  start();
})();
