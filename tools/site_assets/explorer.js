/* Structural checks of published text. Not legal advice. Not an official version.
   The explorer of the static site (tools/build_site.py): filters, search, pages
   and CSV export over window.NZLAW_DATA, which data/explorer-data.js sets.
   It makes no network request and stores nothing. Each row links to its
   provision, its target, its category's guide (a page of the site) and the code
   that made it (D.lean_source for a proved row, the category's source otherwise:
   files of the repository, whose addresses the data gives).

   A row is an array:
     0 category  1 evidence (0 proved, 1 mechanical)  2 instrument  3 where
     4 anchor id  5 site status*  6 text  7 target id  8 target instrument (-1: none)
     9 reason*  10 particulars  11 kind*  12 report row  13 target state*
     14 target link without a fragment (1: the corpus holds the target's work, which has no element with the id)
   (* an index into strings). An instrument is
     [root id, work id, title, citation, type (0 Act, 1 secondary), year, PCO page]. */
(function () {
  "use strict";

  var D = window.NZLAW_DATA;
  var root = document.getElementById("explorer");
  if (!D || !root) {
    return;
  }

  var S = D.strings, I = D.instruments, R = D.rows, C = D.categories;
  var EV = ["proved", "mechanical"], EV_NAMES = ["Proved", "Mechanical"], TYPE_CODES = ["act", "sl"];
  var KEYS = ["q", "cat", "facet", "ev", "type", "from", "to", "site", "sort", "size", "page", "n"];
  var SIZES = ["25", "50", "100"];
  var fixed = root.getAttribute("data-category") || "";
  var byCode = {};
  C.forEach(function (category, index) { byCode[category.code] = index; });
  var numbers = new Intl.NumberFormat("en-NZ");
  var collator = new Intl.Collator("en-NZ", { sensitivity: "base", numeric: true });

  function $(id) { return document.getElementById(id); }
  var f = {
    q: $("f-q"), cat: $("f-cat"), facet: $("f-facet"), ev: $("f-ev"), type: $("f-type"), from: $("f-from"),
    to: $("f-to"), site: $("f-site"), sort: $("f-sort"), size: $("f-size")
  };
  var facetLabel = $("f-facet-label"), tbody = root.querySelector("tbody"), status = $("status"), pager = $("pager");

  var DEFAULTS = { q: "", cat: fixed, facet: "", ev: "", type: "", from: "", to: "", site: "", sort: "", size: "50",
                   page: 1, n: "" };
  var state = copy(DEFAULTS);
  var current = [];

  function copy(object) {
    var out = {};
    KEYS.forEach(function (key) { out[key] = object[key]; });
    return out;
  }

  function fmt(value) { return numbers.format(value); }

  function esc(value) {
    return String(value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" }[ch];
    });
  }

  // Search ignores case and macrons: a plain o finds an o with a macron.
  function fold(value) {
    return String(value).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }

  // The instrument's PCO page, with the element's id as the fragment (none for the root).
  function link(inst, id) {
    if (!inst) { return ""; }
    return id && id !== inst[0] ? inst[6] + "#" + id : inst[6];
  }

  // A row's target link: the target instrument's page, with the target id as the
  // fragment unless the row says that work has no element with it.
  function targetLink(r, t) {
    return t && r[7] ? link(t, r[14] ? "" : r[7]) : "";
  }

  function extLink(url, html) {
    return "<a class=\"ext\" href=\"" + esc(url) + "\" target=\"_blank\" rel=\"noopener noreferrer\">" + html +
      "<span class=\"visually-hidden\"> (legislation.govt.nz, opens in a new tab)</span></a>";
  }

  // A file of the repository, at the address the data gives.
  function repoLink(url, html) {
    return "<a class=\"ext\" href=\"" + esc(url) + "\" target=\"_blank\" rel=\"noopener noreferrer\">" + html +
      "<span class=\"visually-hidden\"> (GitHub, opens in a new tab)</span></a>";
  }

  // How a row is checked: its category's guide, and the code that made it.
  function checkLinks(r, category) {
    return "<span class=\"cell-links\"><a href=\"" + esc(category.guide) + "\">How it is checked</a>" +
      repoLink(r[1] === 0 ? D.lean_source : category.source, "The code") + "</span>";
  }

  // ------------------------------------------------------------ search and order

  var hay = null;
  function haystack(k) {
    if (!hay) {
      hay = new Array(R.length);
      for (var j = 0; j < R.length; j++) {
        var r = R[j], a = I[r[2]], t = r[8] >= 0 ? I[r[8]] : null;
        hay[j] = fold([a[2], a[3], a[1], a[0], r[3], r[4], r[6], r[7], S[r[9]], r[10], S[r[11]],
                       t ? t[2] : "", t ? t[3] : ""].join(" \u0001 "));
      }
    }
    return hay[k];
  }

  var orders = {}, titleRank = null;
  function rank(instrument) {
    if (!titleRank) {
      var sorted = I.map(function (_, index) { return index; });
      sorted.sort(function (x, y) { return collator.compare(I[x][2], I[y][2]) || x - y; });
      titleRank = new Array(I.length);
      sorted.forEach(function (instrumentIndex, position) { titleRank[instrumentIndex] = position; });
    }
    return titleRank[instrument];
  }

  function order(sort) {
    if (!orders[sort]) {
      var index = R.map(function (_, k) { return k; });
      if (sort === "title") {
        index.sort(function (x, y) { return rank(R[x][2]) - rank(R[y][2]) || x - y; });
      } else if (sort === "new" || sort === "old") {
        var sign = sort === "new" ? -1 : 1;
        index.sort(function (x, y) {
          return sign * (I[R[x][2]][5] - I[R[y][2]][5]) || rank(R[x][2]) - rank(R[y][2]) || x - y;
        });
      }
      orders[sort] = index;
    }
    return orders[sort];
  }

  function filtered() {
    var terms = fold(state.q).split(/\s+/).filter(Boolean);
    var category = state.cat === "" ? -1 : (byCode[state.cat] === undefined ? -2 : byCode[state.cat]);
    var from = state.from === "" ? -Infinity : Number(state.from);
    var to = state.to === "" ? Infinity : Number(state.to);
    var n = state.n === "" ? -1 : Number(state.n);
    var out = [], index = order(state.sort);
    for (var p = 0; p < index.length; p++) {
      var k = index[p], r = R[k];
      if (category === -1 ? !C[r[0]].finding : r[0] !== category) { continue; }
      if (state.facet && S[r[11]] !== state.facet) { continue; }
      if (state.ev && EV[r[1]] !== state.ev) { continue; }
      var a = I[r[2]];
      if (state.type && TYPE_CODES[a[4]] !== state.type) { continue; }
      if (a[5] < from || a[5] > to) { continue; }
      if (state.site === "live" && S[r[5]] !== "live") { continue; }
      if (n >= 0 && r[12] !== n) { continue; }
      if (terms.length) {
        var text = haystack(k), all = true;
        for (var t = 0; t < terms.length && all; t++) { all = text.indexOf(terms[t]) >= 0; }
        if (!all) { continue; }
      }
      out.push(k);
    }
    return out;
  }

  // ------------------------------------------------------------ controls

  function fillCategories() {
    if (!f.cat) { return; }
    var total = 0, findings = "", others = "";
    C.forEach(function (category) {
      var option = "<option value=\"" + esc(category.code) + "\">" + esc(category.label) + " (" +
        fmt(category.rows) + ")</option>";
      if (category.finding) {
        total += category.rows;
        findings += option;
      } else {
        others += option;
      }
    });
    f.cat.innerHTML = "<option value=\"\">All findings (" + fmt(total) + ")</option><optgroup label=\"Findings\">" +
      findings + "</optgroup><optgroup label=\"Not findings\">" + others + "</optgroup>";
  }

  function categoryOf(code) {
    return code === "" || byCode[code] === undefined ? null : C[byCode[code]];
  }

  function fillFacets() {
    var category = categoryOf(state.cat);
    if (!category) {
      f.facet.innerHTML = "<option value=\"\">Choose a category first</option>";
      f.facet.disabled = true;
      facetLabel.textContent = "Kind";
      return;
    }
    var html = "<option value=\"\">All (" + fmt(category.rows) + ")</option>";
    category.facets.forEach(function (pair) {
      html += "<option value=\"" + esc(pair[0]) + "\">" + esc(pair[0]) + " (" + fmt(pair[1]) + ")</option>";
    });
    f.facet.innerHTML = html;
    f.facet.disabled = false;
    facetLabel.textContent = category.facet;
  }

  function readControls() {
    state.q = f.q.value.trim();
    if (f.cat) { state.cat = f.cat.value; }
    state.facet = f.facet.disabled ? "" : f.facet.value;
    state.ev = f.ev.value;
    state.type = f.type.value;
    state.from = f.from.value.trim();
    state.to = f.to.value.trim();
    state.site = f.site.value;
    state.sort = f.sort.value;
    state.size = f.size.value;
  }

  function writeControls() {
    f.q.value = state.q;
    if (f.cat) { f.cat.value = state.cat; }
    fillFacets();
    f.facet.value = state.facet;
    f.ev.value = state.ev;
    f.type.value = state.type;
    f.from.value = state.from;
    f.to.value = state.to;
    f.site.value = state.site;
    f.sort.value = state.sort;
    f.size.value = state.size;
  }

  // ------------------------------------------------------------ the address's fragment

  function hashOf(s) {
    var parts = [];
    KEYS.forEach(function (key) {
      if (key === "cat" && fixed) { return; }
      if (String(s[key]) !== String(DEFAULTS[key])) {
        parts.push(key + "=" + encodeURIComponent(s[key]));
      }
    });
    return parts.length ? "#" + parts.join("&") : "";
  }

  function fromHash() {
    var s = copy(DEFAULTS);
    location.hash.replace(/^#/, "").split("&").forEach(function (part) {
      if (!part) { return; }
      var eq = part.indexOf("=");
      try {
        var key = decodeURIComponent(eq < 0 ? part : part.slice(0, eq));
        var value = eq < 0 ? "" : decodeURIComponent(part.slice(eq + 1).replace(/\+/g, " "));
        if (KEYS.indexOf(key) >= 0) { s[key] = value; }
      } catch (error) {
        // A malformed part is ignored.
      }
    });
    if (fixed || categoryOf(s.cat) === null) { s.cat = fixed; }
    var category = categoryOf(s.cat);
    if (s.facet && !(category && category.facets.some(function (pair) { return pair[0] === s.facet; }))) {
      s.facet = "";
    }
    ["ev", "type", "site", "sort"].forEach(function (key) {
      var control = f[key], ok = false;
      for (var i = 0; i < control.options.length; i++) { ok = ok || control.options[i].value === s[key]; }
      if (!ok) { s[key] = ""; }
    });
    ["from", "to", "n"].forEach(function (key) { if (!/^\d{1,5}$/.test(s[key])) { s[key] = ""; } });
    if (SIZES.indexOf(String(s.size)) < 0) { s.size = DEFAULTS.size; }
    s.page = Math.max(1, parseInt(s.page, 10) || 1);
    return s;
  }

  function saveHash() {
    var hash = hashOf(state);
    if (hash === location.hash || (hash === "" && location.hash === "")) { return; }
    try {
      history.replaceState(null, "", hash || location.pathname + location.search);
    } catch (error) {
      // Some browsers refuse this for pages opened from disk; the filters still work.
    }
  }

  // ------------------------------------------------------------ rendering

  function rowHtml(k) {
    var r = R[k], a = I[r[2]], category = C[r[0]], t = r[8] >= 0 ? I[r[8]] : null;
    var where = extLink(link(a, r[4]), esc(r[3] || "The instrument"));
    var siteStatus = S[r[5]];
    if (siteStatus && siteStatus !== "live") {
      where += "<span class=\"cell-note\">Site marked " + esc(siteStatus) + "</span>";
    }
    var finding = "";
    if (!fixed && state.cat === "") {
      finding += "<span class=\"cell-main\">" + esc(category.short) + "</span>";
    }
    if (S[r[11]]) {
      finding += "<span class=\"" + (finding ? "cell-reason" : "cell-main") + "\">" + esc(S[r[11]]) + "</span>";
    }
    if (S[r[9]]) { finding += "<span class=\"cell-reason\">" + esc(S[r[9]]) + "</span>"; }
    if (r[10]) { finding += "<span class=\"cell-note\">" + esc(r[10]) + "</span>"; }
    var text = r[6] ? "<span class=\"quote\">\u201c" + esc(r[6]) + "\u201d</span>" : "<span class=\"empty\">\u2014</span>";
    var target = "<span class=\"empty\">\u2014</span>";
    if (r[7]) {
      var ids = "<span class=\"ids\">" + esc(r[7]) + "</span>";
      target = t ? extLink(targetLink(r, t), ids) : ids;
      if (t && r[8] !== r[2]) { target += "<span class=\"cell-note\">" + esc(t[2]) + "</span>"; }
      if (S[r[13]]) { target += "<span class=\"cell-note\">" + esc(S[r[13]]) + "</span>"; }
    }
    return "<tr><td data-label=\"Instrument\"><span class=\"inst-title\">" + esc(a[2]) + "</span>" +
      "<span class=\"inst-meta\">" + esc(a[3]) + " \u00b7 " + esc(D.types[a[4]]) + "</span></td>" +
      "<td data-label=\"Where\">" + where + "</td><td data-label=\"Finding\">" + (finding || "\u2014") + "</td>" +
      "<td data-label=\"Text\">" + text + "</td><td data-label=\"Target\">" + target + "</td>" +
      "<td data-label=\"Evidence\"><span class=\"badge badge-" + EV[r[1]] + "\">" + EV_NAMES[r[1]] +
      "</span>" + checkLinks(r, category) + "</td></tr>";
  }

  function pageList(page, pages) {
    var wanted = [1, pages, page - 2, page - 1, page, page + 1, page + 2].filter(function (value, index, all) {
      return value >= 1 && value <= pages && all.indexOf(value) === index;
    }).sort(function (x, y) { return x - y; });
    var out = [];
    wanted.forEach(function (value, index) {
      if (index && value - wanted[index - 1] > 1) { out.push(null); }
      out.push(value);
    });
    return out;
  }

  function pageButton(page, label, disabled, isCurrent) {
    return "<button type=\"button\" data-page=\"" + page + "\"" + (disabled ? " disabled" : "") +
      (isCurrent ? " aria-current=\"page\"" : "") +
      (label === String(page) ? " aria-label=\"Page " + page + "\"" : "") + ">" + label + "</button>";
  }

  function update() {
    current = filtered();
    var size = Number(state.size), pages = Math.max(1, Math.ceil(current.length / size));
    if (state.page > pages) { state.page = pages; }
    var start = (state.page - 1) * size, end = Math.min(current.length, start + size);
    tbody.innerHTML = current.slice(start, end).map(rowHtml).join("");
    var category = categoryOf(state.cat), what = category ? category.label : "All findings";
    var text = current.length ?
      "Rows " + fmt(start + 1) + "\u2013" + fmt(end) + " of " + fmt(current.length) + " \u00b7 " + what :
      "No rows match these filters \u00b7 " + what;
    status.textContent = text + (state.n !== "" ? " \u00b7 report row " + state.n + " only" : "");
    if (pages > 1) {
      var html = pageButton(state.page - 1, "Previous", state.page === 1);
      pageList(state.page, pages).forEach(function (value) {
        html += value === null ? "<span class=\"gap\" aria-hidden=\"true\">\u2026</span>" :
          pageButton(value, String(value), false, value === state.page);
      });
      pager.innerHTML = html + pageButton(state.page + 1, "Next", state.page === pages);
    } else {
      pager.innerHTML = "";
    }
    $("download-view").disabled = current.length === 0;
    saveHash();
  }

  // ------------------------------------------------------------ CSV of the rows the filters match

  var CSV_FIELDS = ["category", "evidence", "report_row", "instrument_title", "citation", "instrument_type", "year",
                    "work_id", "where", "site_status", "link", "text", "target", "target_title", "target_state",
                    "target_link", "kind", "reason", "detail"];

  function csvCell(value) {
    var text = value === undefined || value === null ? "" : String(value);
    return /[",\r\n]/.test(text) ? "\"" + text.replace(/"/g, "\"\"") + "\"" : text;
  }

  function downloadView() {
    var lines = [CSV_FIELDS.join(",")];
    current.forEach(function (k) {
      var r = R[k], a = I[r[2]], t = r[8] >= 0 ? I[r[8]] : null;
      lines.push([C[r[0]].code, EV[r[1]], r[12], a[2], a[3], D.types[a[4]], a[5], a[1], r[3], S[r[5]], link(a, r[4]),
                  r[6], r[7], t ? t[2] + " (" + t[3] + ")" : "", S[r[13]], targetLink(r, t), S[r[11]],
                  S[r[9]], r[10]].map(csvCell).join(","));
    });
    var blob = new Blob(["\ufeff" + lines.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" });
    var url = URL.createObjectURL(blob), anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "nzlaw-" + (state.cat || "findings") + "-view.csv";
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  // ------------------------------------------------------------ events

  var timer = null;
  function changed(event) {
    var categoryChanged = f.cat && event && event.target === f.cat;
    readControls();
    if (categoryChanged) {
      state.facet = "";
      fillFacets();
    }
    state.page = 1;
    state.n = "";
    update();
  }

  f.q.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(changed, 180);
  });
  [f.cat, f.facet, f.ev, f.type, f.from, f.to, f.site, f.sort, f.size].forEach(function (control) {
    if (control) { control.addEventListener("change", changed); }
  });
  $("filters").addEventListener("submit", function (event) {
    event.preventDefault();
    changed();
  });
  $("f-reset").addEventListener("click", function () {
    state = copy(DEFAULTS);
    writeControls();
    update();
  });
  $("download-view").addEventListener("click", downloadView);
  pager.addEventListener("click", function (event) {
    var button = event.target.closest("button[data-page]");
    if (!button || button.disabled) { return; }
    state.page = Number(button.getAttribute("data-page"));
    update();
    root.scrollIntoView({ block: "start" });
  });
  window.addEventListener("hashchange", function () {
    var next = fromHash();
    if (hashOf(next) === hashOf(state)) { return; }
    state = next;
    writeControls();
    update();
    if (fixed) { root.scrollIntoView({ block: "start" }); }
  });

  fillCategories();
  state = fromHash();
  writeControls();
  update();
}());
