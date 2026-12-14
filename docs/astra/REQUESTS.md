# Requests for the pipeline owner

Structural checks of published text, not legal advice.

These proposals target e95e2bb. No patch has been applied to the core pipeline. The diffs below are independent of any subsequent changes on Claude's branch.

## Recover unlabelled sites and expose denominators

Please give host references outside numbered provisions a stable site. The base currently drops them from host resolution, including table and schedule citations (M2). Retain the existing site for labelled provisions. Exclude front matter consistently with the external census and use the enclosing structure, context and reference ID for other sites. The same patch corrects the inherited-status comment.

Please expose per-instrument reference totals and host/non-host splits in counts.json. The report.py diff is a minimal data contract for the independent verifier. A richer site and outcome breakdown can coexist with it. Keep synthetic and real reports distinguishable. Recompute fixture expectations after the resolver changes settle.

```diff
--- a/tools/nzlaw/parse_xml.py
+++ b/tools/nzlaw/parse_xml.py
@@ -104,2 +104,3 @@
     "cover": "cover",
+    "front": "front",
 }
@@ -248,3 +249,3 @@

-    A repealed or expired ancestor stays in force for the whole subtree.
+    Descendants inherit a repealed or expired ancestor's status.
     Otherwise the element's own value decides. ``expired`` is kept apart
@@ -485,3 +486,13 @@
         node = stack[-1] if stack else None
-        host = state.host and (node["host"] if node else False)
+        host = state.host and state.block == "operative" and (node is None or node["host"])
+        site = node["site"] if node else "frontmatter"
+        if host and node is None:
+            ancestor = parent_map().get(el)
+            while ancestor is not None and local(ancestor.tag) not in {
+                "entry", "table", "empowering-prov", "schedule.misc", "form",
+                "heading", "part", "subpart", "schedule", "body",
+            }:
+                ancestor = parents.get(ancestor)
+            kind = local(ancestor.tag) if ancestor is not None else "root"
+            site = f"{state.ctx}:{kind}:{el.get('id') or len(refs) + 1}"
         tag = local(el.tag)
@@ -498,3 +509,3 @@
                 "cited_act": cited_act(el, parent_map()) if tag in {"intref", "extref"} else None,
-                "site": node["site"] if node else "frontmatter",
+                "site": site,
                 "site_id": node["record"]["id"] if node and node["record"] else None,
--- a/tools/nzlaw/report.py
+++ b/tools/nzlaw/report.py
@@ -176,2 +176,14 @@
     md_path.write_text(render_markdown(report), encoding="utf-8")
+    per_act = {}
+    for instrument in instruments:
+        counts = {}
+        for ref in instrument["refs"]:
+            row = counts.setdefault(ref["kind"], {"total": 0, "host": 0, "nonhost": 0})
+            row["total"] += 1
+            row["host" if ref["host"] else "nonhost"] += 1
+        per_act[instrument["id"]] = {"by_element": counts}
+    payload = {"classification": report["classification"], "evidence": "mechanical", "per_act": per_act}
+    (out_dir / "counts.json").write_text(
+        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
+    )
     return json_path, md_path
```

The proposed source strings parsed as Python. I did not execute them against the pilot. The site fallback uses document order only when a reference lacks an ID.

## Existing shared backlog

[MUTATION.md](MUTATION.md) records the remaining title, term, invalid target and amendment cases. Claude's structural target changes and fixture refresh remain on the core branch. The standalone amendment and parity runs use original XML. Their presence does not make the integrated placeholders functional. No change to an owned Lean file, generator or golden fixture is required to run these independent tools.
