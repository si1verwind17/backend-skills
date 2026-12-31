// design-review page behaviour: tabs, hash routing, links between ids, the outline of the open tab, the view of only
// what changed, diagrams fitted to the column with a full-size viewer, wide tables scrolled on their own. Inline it
// verbatim at the end of <body>.
// Contract: tabs are <a class="tab" data-tab="KEY" href="#KEY">; panels are <section class="panel" data-tab="KEY">
// with no id; <body data-gate="KEY"> names the gate tab; every defined id is an element with id="ID" inside its panel;
// diagrams are <figure class="diagram"> holding one <svg>; a panel changed since its approval has data-changes="COUNT"
// and data-since="DATE", and each changed part in it the class "part".
(function () {
  document.documentElement.classList.add("js");
  var slice = function (list) { return Array.prototype.slice.call(list); };
  var tabs = slice(document.querySelectorAll(".tab[data-tab]"));
  var panels = slice(document.querySelectorAll(".panel[data-tab]"));
  var gate = document.body.getAttribute("data-gate") || (panels[0] && panels[0].getAttribute("data-tab"));
  var rail = document.querySelector("nav.tabs");
  var current = null;
  function panelOf(key) {
    for (var i = 0; i < panels.length; i++) if (panels[i].getAttribute("data-tab") === key) return panels[i];
    return null;
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }

  // An element's text without what the marks add to it.
  function ownText(e) {
    var copy = e.cloneNode(true);
    slice(copy.querySelectorAll(".mark, .cut, .more")).forEach(function (x) { x.remove(); });
    return copy.textContent.replace(/\s+/g, " ").trim();
  }

  // Outline: the open tab's headings under the step rail; h4s show only under the h3 being read.
  var toc = el("div", "toc"), tocLinks = [], spy = null, headIds = 0;
  if (rail) rail.appendChild(toc);
  function buildToc(panel) {
    toc.innerHTML = "";
    tocLinks = [];
    if (spy) spy.disconnect();
    var heads = slice(panel.querySelectorAll(".owed > h2, .doc h2, .doc h3, .doc h4")).filter(function (h) {
      return h.getClientRects().length;
    });
    if (heads.length < 2) return;
    toc.appendChild(el("p", "toc-title", "On this page"));
    var list = el("ul"), parent = null, key = panel.getAttribute("data-tab");
    heads.forEach(function (h, i) {
      if (!h.id) h.id = "s-" + key + "-" + (++headIds);
      var level = h.tagName === "H4" ? 3 : h.tagName === "H3" ? 2 : 1;
      var li = el("li", "l" + level), a = el("a", null, ownText(h));
      a.href = "#" + h.id;
      li.appendChild(a);
      list.appendChild(li);
      if (level === 2) parent = li;
      if (level === 1) parent = null;
      li.tocParent = level === 3 ? parent : null;
      if (level === 3 && parent) parent.classList.add("has-sub");
      a.tocHead = h;
      tocLinks.push(a);
    });
    toc.appendChild(list);
    if (!("IntersectionObserver" in window)) return;
    spy = new IntersectionObserver(markReading, { rootMargin: "0px 0px -70% 0px" });
    heads.forEach(function (h) { spy.observe(h); });
    markReading();
  }
  // The heading being read is the last one whose top has passed the upper third of the viewport.
  function markReading() {
    var at = null, limit = window.innerHeight * 0.3;
    tocLinks.forEach(function (a) { if (a.tocHead.getBoundingClientRect().top <= limit) at = a; });
    if (!at) at = tocLinks[0];
    var li = at && at.parentNode, open = li && (li.tocParent || (li.classList.contains("has-sub") ? li : null));
    tocLinks.forEach(function (a) {
      var item = a.parentNode;
      if (a === at) a.setAttribute("aria-current", "location"); else a.removeAttribute("aria-current");
      item.classList.toggle("open", item === open || item.tocParent === open);
    });
  }

  // Only what changed: the changed parts under their headings, the rest behind gaps that open on a click.
  var BLOCKS = "P UL OL TABLE PRE FIGURE BLOCKQUOTE DIV DETAILS".split(" ");
  function isHeading(e) { return /^H[1-6]$/.test(e.tagName); }
  function isCaption(e) {
    return e && e.tagName === "P" && e.children.length === 1 && e.firstElementChild.tagName === "STRONG" &&
      e.textContent.trim() === e.firstElementChild.textContent.trim();
  }
  function keptIn(doc) {
    var kept = new Set();
    slice(doc.querySelectorAll(".part")).forEach(function (part) {
      var top = part;
      for (var e = part; e !== doc; e = e.parentElement) { kept.add(e); top = e; }
      if (isCaption(top.previousElementSibling)) kept.add(top.previousElementSibling);
      var level = isHeading(top) ? +top.tagName[1] : 7;
      for (var h = top.previousElementSibling; h && level > 2; h = h.previousElementSibling) {
        if (isHeading(h) && +h.tagName[1] < level) { kept.add(h); level = +h.tagName[1]; }
      }
    });
    return kept;
  }
  function gapFor(run, holder) {
    var row = holder.tagName === "TBODY", item = holder.tagName === "UL" || holder.tagName === "OL";
    var units = "tbody tr, li, p, h2, h3, h4, figure, pre";
    var n = row || item ? run.length : run.reduce(function (sum, e) {
      return sum + (e.matches(units) ? 1 : e.querySelectorAll(units).length || 1);
    }, 0);
    var button = el("button", null, n + " unchanged " + (row ? "row" : item ? "item" : "part") + (n === 1 ? "" : "s") + " · show");
    button.type = "button";
    var gap = el(row ? "tr" : item ? "li" : "div", "gap"), cell = gap;
    if (row) {
      cell = el("td");
      cell.colSpan = run[0].children.length;
      gap.appendChild(cell);
    }
    cell.appendChild(button);
    run.forEach(function (e) { e.setAttribute("data-hide", ""); e.reviewGap = gap; });
    gap.reviewRun = run;
    button.addEventListener("click", function () { openGap(gap); relay(); });
    holder.insertBefore(gap, run[0]);
  }
  function openGap(gap) {
    gap.reviewRun.forEach(function (e) { e.removeAttribute("data-hide"); });
    gap.setAttribute("data-hide", "");
  }
  // Everything opened by hand or by a link closes again.
  function foldAgain(panel) {
    slice(panel.querySelectorAll(".gap[data-hide]")).forEach(function (gap) {
      gap.removeAttribute("data-hide");
      gap.reviewRun.forEach(function (e) { e.setAttribute("data-hide", ""); });
    });
    slice(panel.querySelectorAll(".more[data-hide]")).forEach(function (more) {
      more.removeAttribute("data-hide");
      more.nextElementSibling.classList.add("folds");
    });
  }
  function hideIn(holder, children, kept) {
    var run = [];
    function close() { if (run.length) gapFor(run, holder); run = []; }
    children.forEach(function (e) { if (kept.has(e)) close(); else run.push(e); });
    close();
  }
  function hideUnchanged(doc) {
    var kept = keptIn(doc);
    if (!kept.size) return;
    hideIn(doc, slice(doc.children), kept);
    kept.forEach(function (e) {
      if (e.closest(".code-diff, table.removed, .part.removed")) return;
      if (e.tagName === "TBODY" || e.tagName === "UL" || e.tagName === "OL") hideIn(e, slice(e.children), kept);
      if (e.tagName !== "LI") return;
      // an item's own text stays; the blocks under it go when nothing in them changed
      var blocks = slice(e.children).filter(function (c) { return BLOCKS.indexOf(c.tagName) >= 0; });
      if (blocks.length && blocks[0].tagName === "P" && !e.classList.contains("gap")) blocks.shift();
      blocks.forEach(function (c) { if (!kept.has(c)) gapFor([c], e); });
    });
  }
  function foldSentences(panel) {
    slice(panel.querySelectorAll(".rest")).forEach(function (rest) {
      var n = rest.textContent.trim().split(/\s+/).length;
      if (n < 8) return;
      var more = el("button", "more", "… " + n + " words …");
      more.type = "button";
      more.title = "Show the unchanged text";
      more.addEventListener("click", function () { rest.classList.remove("folds"); more.setAttribute("data-hide", ""); });
      rest.classList.add("folds");
      rest.parentNode.insertBefore(more, rest);
    });
  }
  // Items due at later phases can be many: folded, so that they do not push the changes off the first screen.
  function foldLater(panel) {
    slice(panel.querySelectorAll(".owed > .later")).forEach(function (later) {
      var title = later.querySelector("h3"), box = el("details", "later-fold");
      if (!title) return;
      box.appendChild(el("summary", null, title.textContent + " · " + later.querySelectorAll("li").length));
      title.remove();
      slice(later.childNodes).forEach(function (n) { box.appendChild(n); });
      later.appendChild(box);
    });
  }
  function setView(panel, only) {
    panel.classList.toggle("only", only);
    slice(panel.querySelectorAll("details.same")).forEach(function (d) { d.open = !only; });
    slice(panel.querySelectorAll(".views button")).forEach(function (b, i) {
      b.setAttribute("aria-pressed", String(only === (i === 0)));
    });
  }
  function relay() {
    lay(panelOf(current));
    buildToc(panelOf(current));
  }
  function addBar(panel) {
    var count = +panel.getAttribute("data-changes"), doc = panel.querySelector(".doc");
    if (!count || !doc || panel.querySelector(".changes-bar")) return;
    slice(panel.querySelectorAll(".doc")).forEach(hideUnchanged);
    foldSentences(panel);
    foldLater(panel);
    var bar = el("div", "changes-bar"), sum = el("p", "sum"), views = el("div", "views"), steps = el("div", "steps");
    sum.appendChild(el("strong", null, count + (count === 1 ? " change" : " changes")));
    sum.appendChild(document.createTextNode(" since " + panel.getAttribute("data-since")));
    views.setAttribute("role", "group");
    views.setAttribute("aria-label", "What to show");
    [["Only changes", true], ["Everything", false]].forEach(function (v) {
      var b = el("button", null, v[0]);
      b.type = "button";
      b.addEventListener("click", function () { switchView(panel, v[1]); });
      views.appendChild(b);
    });
    var where = el("output", null, "– / " + count), parts = slice(panel.querySelectorAll(".part")), at = -1;
    function step(dir) {
      var line = bar.getBoundingClientRect().bottom, now = parts[at] && parts[at].getBoundingClientRect(), k;
      if (now && now.bottom > line && now.top < window.innerHeight) k = at + dir;
      else {
        var below = parts.findIndex(function (p) { return p.getBoundingClientRect().top >= line; });
        if (below < 0) below = parts.length;
        k = dir > 0 ? below : below - 1;
      }
      k = Math.max(0, Math.min(parts.length - 1, k));
      if (parts[at]) parts[at].classList.remove("at");
      at = k;
      parts[at].classList.add("at");
      parts[at].scrollIntoView({ block: "start" });
      where.textContent = (at + 1) + " / " + count;
    }
    [["‹", "Previous change", -1], ["›", "Next change", 1]].forEach(function (s, i) {
      var b = el("button", null, s[0]);
      b.type = "button";
      b.setAttribute("aria-label", s[1]);
      b.addEventListener("click", function () { step(s[2]); });
      if (i) steps.appendChild(where);
      steps.appendChild(b);
    });
    [sum, views, steps].forEach(function (x) { bar.appendChild(x); });
    panel.insertBefore(bar, doc);
    setView(panel, true);
  }
  // The part being read stays where it is when the rest comes back or goes.
  function switchView(panel, only) {
    var line = panel.querySelector(".changes-bar").getBoundingClientRect().bottom;
    var anchor = slice(panel.querySelectorAll(".part")).filter(function (p) {
      return p.getBoundingClientRect().bottom > line;
    })[0];
    var before = anchor && anchor.getBoundingClientRect().top;
    if (only) foldAgain(panel);
    setView(panel, only);
    relay();
    if (anchor && before < window.innerHeight) window.scrollBy(0, anchor.getBoundingClientRect().top - before);
  }
  window.addEventListener("beforeprint", function () {
    panels.forEach(function (p) {
      p.reviewOnly = p.classList.contains("only");
      if (p.reviewOnly) setView(p, false);
      slice(p.querySelectorAll("details:not([open])")).forEach(function (d) { d.open = d.reviewClosed = true; });
    });
  });
  window.addEventListener("afterprint", function () {
    panels.forEach(function (p) {
      slice(p.querySelectorAll("details")).forEach(function (d) { if (d.reviewClosed) d.open = d.reviewClosed = false; });
      if (p.reviewOnly) setView(p, true);
    });
  });
  slice(document.querySelectorAll(".change-file")).forEach(function (d) {
    d.addEventListener("toggle", function () { if (current) relay(); });
  });

  // Wide tables scroll inside their own box, so the others keep a sticky header row.
  function wrapWideTables(panel) {
    slice(panel.querySelectorAll(".doc table")).forEach(function (t) {
      if (t.parentNode.classList.contains("table-scroll") || t.scrollWidth <= t.parentNode.clientWidth + 1) return;
      var box = el("div", "table-scroll");
      t.parentNode.insertBefore(box, t);
      box.appendChild(t);
    });
  }

  // Diagrams fit the column; the bar says at what scale and opens the full-size viewer.
  function naturalSize(svg) {
    var vb = svg.viewBox && svg.viewBox.baseVal;
    if (vb && vb.width) return { w: vb.width, h: vb.height };
    return { w: parseFloat(svg.getAttribute("width")) || svg.getBoundingClientRect().width,
      h: parseFloat(svg.getAttribute("height")) || svg.getBoundingClientRect().height };
  }
  function diagramTitle(fig) {
    for (var e = (fig.closest(".part") || fig).previousElementSibling; e; e = e.previousElementSibling) {
      if (isHeading(e) || isCaption(e)) return ownText(e);
    }
    return "Diagram";
  }
  slice(document.querySelectorAll("figure.diagram")).forEach(function (fig) {
    var bar = el("div", "diagram-bar"), scale = el("span", "diagram-scale"), open = el("button", "diagram-open", "Open full size");
    open.type = "button";
    open.addEventListener("click", function () { openViewer(fig, open); });
    fig.addEventListener("click", function (ev) {
      if (fig.classList.contains("scaled") && ev.target.closest("svg")) openViewer(fig, open);
    });
    bar.appendChild(scale);
    bar.appendChild(open);
    fig.appendChild(bar);
  });
  function measureDiagrams(panel) {
    slice(panel.querySelectorAll("figure.diagram")).forEach(function (fig) {
      var svg = fig.querySelector(":scope > svg"), scale = fig.querySelector(".diagram-scale");
      if (!svg || !scale) return;
      var shown = svg.getBoundingClientRect().width, ratio = shown / naturalSize(svg).w;
      var scaled = shown > 0 && ratio < 0.98;
      fig.classList.toggle("scaled", scaled);
      scale.textContent = scaled ? "Shown at " + Math.round(ratio * 100) + "% · click to open full size" : "";
    });
  }

  var viewer = el("div", "viewer"), vTitle = el("p", "viewer-title"), vStage = el("div", "viewer-stage"), vPct = el("output", "viewer-pct");
  var vBar = el("div", "viewer-bar"), vFig = null, vSvg = null, vNext = null, vOpener = null, zoom = 1, size = null;
  viewer.hidden = true;
  viewer.setAttribute("role", "dialog");
  viewer.setAttribute("aria-modal", "true");
  vTitle.id = "viewer-title";
  viewer.setAttribute("aria-labelledby", vTitle.id);
  vStage.tabIndex = 0;
  vBar.appendChild(vTitle);
  [["out", "−", "Zoom out"], ["pct"], ["in", "+", "Zoom in"], ["fit", "Fit", "Fit to screen"], ["one", "1:1", "Actual size"],
    ["close", "Close ✕", "Close"]].forEach(function (b) {
    if (b[0] === "pct") { vBar.appendChild(vPct); return; }
    var btn = el("button", "viewer-" + b[0], b[1]);
    btn.type = "button";
    btn.setAttribute("aria-label", b[2]);
    btn.setAttribute("data-act", b[0]);
    vBar.appendChild(btn);
  });
  vBar.appendChild(el("span", "viewer-hint", "Drag to pan · Ctrl + wheel to zoom · Esc to close"));
  viewer.appendChild(vBar);
  viewer.appendChild(vStage);
  document.body.appendChild(viewer);

  function fitZoom() {
    return Math.min(1, (vStage.clientWidth - 48) / size.w, (vStage.clientHeight - 48) / size.h);
  }
  // Keeps the stage point (cx, cy) still while the scale changes.
  function setZoom(z, cx, cy) {
    z = Math.max(0.05, Math.min(4, z));
    if (cx === undefined) { cx = vStage.clientWidth / 2; cy = vStage.clientHeight / 2; }
    var px = (vStage.scrollLeft + cx) / zoom, py = (vStage.scrollTop + cy) / zoom;
    zoom = z;
    vSvg.style.width = size.w * z + "px";
    vSvg.style.height = size.h * z + "px";
    vStage.scrollLeft = px * z - cx;
    vStage.scrollTop = py * z - cy;
    vPct.textContent = Math.round(z * 100) + "%";
  }
  function openViewer(fig, opener) {
    var svg = fig.querySelector(":scope > svg");
    if (!svg || vSvg) return;
    vFig = fig; vSvg = svg; vNext = svg.nextSibling; vOpener = opener; size = naturalSize(svg);
    fig.style.minHeight = fig.offsetHeight + "px";
    vTitle.textContent = diagramTitle(fig);
    vStage.appendChild(svg);
    viewer.hidden = false;
    document.documentElement.classList.add("viewing");
    zoom = 1;
    setZoom(1, 0, 0);
    vStage.scrollLeft = 0;
    vStage.scrollTop = 0;
    vStage.focus();
  }
  function closeViewer() {
    if (!vSvg) return;
    vSvg.style.width = vSvg.style.height = "";
    vFig.insertBefore(vSvg, vNext);
    vFig.style.minHeight = "";
    viewer.hidden = true;
    document.documentElement.classList.remove("viewing");
    vSvg = null;
    if (vOpener) vOpener.focus();
  }
  vBar.addEventListener("click", function (ev) {
    var act = ev.target.getAttribute && ev.target.getAttribute("data-act");
    if (act === "close") closeViewer();
    else if (act === "in") setZoom(zoom * 1.25);
    else if (act === "out") setZoom(zoom / 1.25);
    else if (act === "fit") setZoom(fitZoom());
    else if (act === "one") setZoom(1);
  });
  viewer.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") closeViewer();
    else if (ev.key === "+" || ev.key === "=") setZoom(zoom * 1.25);
    else if (ev.key === "-") setZoom(zoom / 1.25);
    else if (ev.key === "0") setZoom(fitZoom());
    else if (ev.key === "1") setZoom(1);
    else if (ev.key === "Tab") {
      var stops = slice(viewer.querySelectorAll("button")).concat([vStage]);
      var i = stops.indexOf(document.activeElement), next = ev.shiftKey ? i - 1 : i + 1;
      stops[(next + stops.length) % stops.length].focus();
    } else return;
    ev.preventDefault();
  });
  vStage.addEventListener("wheel", function (ev) {
    if (!ev.ctrlKey && !ev.metaKey) return;
    ev.preventDefault();
    var r = vStage.getBoundingClientRect();
    setZoom(zoom * Math.exp(-ev.deltaY * 0.002), ev.clientX - r.left, ev.clientY - r.top);
  }, { passive: false });
  var drag = null;
  vStage.addEventListener("pointerdown", function (ev) {
    if (ev.button !== 0) return;
    drag = { x: ev.clientX, y: ev.clientY, l: vStage.scrollLeft, t: vStage.scrollTop };
    vStage.setPointerCapture(ev.pointerId);
    vStage.classList.add("dragging");
  });
  vStage.addEventListener("pointermove", function (ev) {
    if (!drag) return;
    vStage.scrollLeft = drag.l - (ev.clientX - drag.x);
    vStage.scrollTop = drag.t - (ev.clientY - drag.y);
  });
  function endDrag() { drag = null; vStage.classList.remove("dragging"); }
  vStage.addEventListener("pointerup", endDrag);
  vStage.addEventListener("pointercancel", endDrag);

  // Layout-dependent work runs when a panel is first visible, and again on resize.
  function lay(panel) {
    var bar = panel.querySelector(".changes-bar");
    if (bar) panel.style.setProperty("--bar", bar.offsetHeight + "px");
    wrapWideTables(panel);
    measureDiagrams(panel);
  }
  function show(key) {
    if (!panelOf(key)) key = gate;
    panels.forEach(function (p) { p.hidden = p.getAttribute("data-tab") !== key; });
    tabs.forEach(function (t) {
      if (t.getAttribute("data-tab") === key) t.setAttribute("aria-current", "page");
      else t.removeAttribute("aria-current");
    });
    var changed = key !== current;
    current = key;
    if (changed) {
      addBar(panelOf(key));
      lay(panelOf(key));
      buildToc(panelOf(key));
    }
    return changed;
  }
  // A new tab starts at its top: if the reader is scrolled past it, bring the panel's top into view.
  function toPanelTop() {
    var panel = panelOf(current);
    if (!panel) return;
    var top = panel.getBoundingClientRect().top + window.pageYOffset - 24;
    if (window.pageYOffset > top) window.scrollTo(0, top);
  }
  function route() {
    closeViewer();
    var hash = decodeURIComponent(location.hash.slice(1));
    if (!hash) { if (show(gate)) toPanelTop(); return; }
    if (panelOf(hash)) { if (show(hash)) toPanelTop(); return; }
    var target = document.getElementById(hash);
    var panel = target && target.closest(".panel[data-tab]");
    show(panel ? panel.getAttribute("data-tab") : gate);
    if (!target) return;
    for (var d = target.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;
    var opened = false;
    for (var e = target; e !== panel; e = e.parentElement) {
      if (e.hasAttribute("data-hide")) { openGap(e.reviewGap); opened = true; }
    }
    if (opened && panel.classList.contains("only")) relay();
    target.scrollIntoView({ block: "start" });
  }
  var resizing = null;
  window.addEventListener("resize", function () {
    clearTimeout(resizing);
    resizing = setTimeout(function () { if (panelOf(current)) lay(panelOf(current)); }, 150);
  });
  window.addEventListener("hashchange", route);
  route();
})();
