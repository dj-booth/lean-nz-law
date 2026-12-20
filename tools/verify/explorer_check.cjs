// Run unmodified local scripts with a parsed DOM. No browser or network needed.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const dom = process.argv[3] || "linkedom";
const {parseHTML} = require(dom);
const read = name => fs.readFileSync(path.join(process.argv[2], name), "utf8");
const load = name => read("data/" + name + ".jsonl").trimEnd().split("\n").map(s => JSON.parse(s));
const findings = load("findings"), unverified = load("unverified-external-refs");
const all = findings.concat(unverified);
const summary = JSON.parse(read("data/summary.json"));
const results = {node: process.version, linkedom: require(dom + "/package.json").version,
  categories: {}, searches: {}, evidence: {}, facets: 0, pages: 0, rows: 0, links: 0,
  examples: 0, runtime_errors: 0};

function page(name) {
  const {window} = parseHTML(read(name));
  const document = window.document;
  const byId = id => document.getElementById(id);
  // LinkeDOM does not implement the select value setter or layout.
  for (const el of document.querySelectorAll("select")) {
    Object.defineProperty(el, "value", {
      get() { return (this.querySelector("option[selected]") || this.querySelector("option"))?.value || ""; },
      set(value) {
        for (const opt of this.options) opt.toggleAttribute("selected", opt.value === value);
      }
    });
  }
  byId("explorer").scrollIntoView = () => {};
  const location = {hash: "", pathname: name, search: ""};
  const history = {replaceState(a,b,s) { location.hash = s.startsWith("#") ? s : ""; }};
  let tick = null;
  const context = vm.createContext({window, document, history, location,
    setTimeout(callback) { tick = callback; return 1; }, clearTimeout() { tick = null; }});
  const files = Array.from(document.querySelectorAll("script"), el => el.getAttribute("src"));
  assert.deepEqual(files, ["data/explorer-data.js", "assets/explorer.js"]);
  for (const file of files) vm.runInContext(read(file), context, {filename: file});
  const fire = (el, type) => el.dispatchEvent(new window.Event(type, {bubbles: true, cancelable: true}));
  function input(field, value) {
    const el = byId("f-" + field);
    el.value = value;
    assert.equal(el.value, value, "unknown option " + field);
    fire(el, field === "q" ? "input" : "change");
    if (field === "q") { assert.ok(tick); tick(); tick = null; }
  }
  function hash(value) { location.hash = value; fire(window, "hashchange"); }
  function check(rows, number=1, size=50, census=false) {
    const start = (number-1)*size, end = Math.min(start+size, rows.length);
    const fmt = n => n.toLocaleString("en-NZ");
    const status = rows.length ? "Rows " + fmt(start+1) + "–" + fmt(end) + " of " + fmt(rows.length)
                               : "No rows match these filters";
    assert.ok(byId("status").textContent.startsWith(status + " · "), "incorrect count for " + location.hash);
    assert.equal(!!byId("download-view").disabled, !rows.length);
    const visible = document.querySelectorAll("#rows tbody tr");
    assert.equal(visible.length, end-start);
    const pager = byId("pager");
    if (rows.length > size) {
      assert.equal(pager.querySelector("[aria-current]").textContent, String(number));
      const buttons = pager.querySelectorAll("button");
      assert.equal(buttons[0].hasAttribute("disabled"), number === 1);
      assert.equal(buttons[buttons.length-1].hasAttribute("disabled"), end === rows.length);
    } else assert.equal(pager.textContent, "");
    for (let i = 0; i < visible.length; i++) {
      const row = rows[start+i], tr = visible[i];
      assert.equal(tr.querySelector(".inst-title").textContent, row.instrument_title);
      assert.equal(tr.querySelector(".badge").textContent.toLowerCase(), row.evidence);
      assert.equal(tr.querySelector(".ids")?.textContent || "", row.target);
      assert.equal(tr.querySelector(".quote")?.textContent || "", row.text ? "“" + row.text + "”" : "");
      const links = [...tr.querySelectorAll("a")];
      assert.deepEqual(links.map(a => a.getAttribute("href")), [row.link, row.target_link].filter(Boolean));
      for (const anchor of links) {
        const url = new URL(anchor.getAttribute("href"));
        assert.equal(url.origin, "https://www.legislation.govt.nz");
        assert.equal(anchor.getAttribute("rel"), "noopener noreferrer");
        assert.equal(anchor.getAttribute("target"), "_blank");
      }
      if (census) results.links += links.length;
    }
    if (census) { results.pages++; results.rows += visible.length; }
  }
  function click(label) {
    const button = [...byId("pager").querySelectorAll("button")].find(b => b.textContent === label);
    assert.ok(button && !button.hasAttribute("disabled"));
    fire(button, "click");
  }
  return {check, input, hash, click, reset: () => fire(byId("f-reset"), "click"), location, byId};
}

const app = page("explorer.html");
app.check(findings);
app.click("Next");
app.check(findings, 2);
app.click("Previous");
app.check(findings);
app.input("size","25");
app.click("3");
app.check(findings, 3, 25);
app.input("size","100");
for (const cat of summary.categories) {
  app.input("cat",cat.code);
  const rows = all.filter(r => r.category === cat.code);
  results.categories[cat.code] = rows.length;
  for (let p = 1; p <= Math.ceil(rows.length / 100); p++) {
    if (p > 1) app.click("Next");
    app.check(rows, p, 100, true);
  }
  for (const facet of new Set(rows.map(r => r.facet))) {
    app.input("facet", facet);
    app.check(rows.filter(r => r.facet === facet), 1, 100);
    results.facets++;
  }
}
assert.equal(results.rows, all.length);
app.reset();
for (const label of ["mechanical", "proved"]) {
  app.input("ev", label);
  const rows = findings.filter(r => r.evidence === label);
  app.check(rows);
  results.evidence[label] = rows.length;
}
app.input("cat","dangling");
app.input("ev","mechanical");
const empty = findings.filter(r => r.category === "dangling" && r.evidence === "mechanical");
app.check(empty);
assert.equal(empty.length,1);
app.input("cat","unverified");
app.input("ev","proved");
app.check([]);
app.reset();
const fold = text => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const terms = findings.map(r => fold([r.instrument_title, r.citation, r.work_id, r.instrument_id,
  r.site_label, r.anchor, r.text, r.target, r.reason, r.detail, r.facet, r.target_title].join("\n")));
for (const q of ["Takeovers Code", "2001/397", "DLM106477", "LMS1572385", "Māori", "maori",
                  "statement of reasons", "Income TAX 2007", "no-match-9999999999"]) {
  app.input("q",q);
  const words = fold(q).split(/\s+/);
  const rows = findings.filter((r,i) => words.every(w => terms[i].includes(w)));
  assert.equal(rows.length === 0, q.startsWith("no-match"));
  app.check(rows);
  assert.ok(app.location.hash.includes("q=" + encodeURIComponent(q)));
  results.searches[q] = rows.length;
}
app.reset();
// Compare every compact source root with the download, then exercise each missing ID.
const packed = JSON.parse(read("data/explorer-data.js").split("window.NZLAW_DATA = ")[1].trim().slice(0,-1));
const roots = new Map(packed.instruments.map(r => [r[1], r[0]]));
results.root_search_differences = [];
for (const id of new Set(findings.filter(r => roots.get(r.work_id) !== r.instrument_id)
                                 .map(r => r.instrument_id))) {
  app.input("q", id);
  const expected = findings.filter((r,i) => terms[i].includes(fold(id)));
  const seen = [...app.byId("rows").querySelectorAll("tbody tr")].map(
    tr => tr.querySelector("a").getAttribute("href"));
  const missing = expected.filter(r => !seen.includes(r.link)).map(r => [r.category, r.report_row]);
  app.check(expected.filter(r => seen.includes(r.link)));
  results.root_search_differences.push({id, expected: expected.length, observed: seen.length, missing});
}
app.reset();
app.input("type","sl");
app.input("from","2000");
app.input("to","2005");
app.input("site","live");
const filtered = findings.filter(r => r.instrument_type === "Secondary legislation" && r.year >= 2000 &&
                                     r.year <= 2005 && r.site_status === "live");
app.check(filtered);
results.secondary_live_2000_2005 = filtered.length;
const collator = new Intl.Collator("en-NZ",{sensitivity:"base",numeric:true});
for (const sort of ["title","new","old"]) {
  app.input("sort",sort);
  const sign = sort === "new" ? -1 : sort === "old" ? 1 : 0;
  app.check(filtered.slice().sort((x,y) => sign*(x.year-y.year) ||
    collator.compare(x.instrument_title,y.instrument_title) || x.work_id.localeCompare(y.work_id)));
}
app.hash("#cat=dangling&size=25&page=99999");
app.check(findings.filter(r => r.category === "dangling"),14,25);
app.hash("#cat=invalid&ev=bad&q=%ZZ&size=7");
app.check(findings);
for (const ex of summary.examples) {
  const matches = findings.filter(r => r.category === ex.category && r.report_row === ex.report_row);
  assert.equal(matches.length, 1);
  app.hash("#cat=" + ex.category + "&n=" + ex.report_row);
  app.check(matches);
  results.examples++;
}
const fixed = page("amendment-chains.html");
const chains = findings.filter(r => r.category === "chain");
fixed.check(chains);
fixed.hash("#cat=dangling&page=2");
fixed.check(chains,2);
fixed.input("ev","proved");
fixed.check([]);
fixed.reset();
fixed.check(chains);
results.fixed_chain = chains.length;
console.log(JSON.stringify(results,null,2));
