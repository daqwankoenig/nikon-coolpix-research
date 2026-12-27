#!/usr/bin/env python3
"""Catalog-specification layer tool (standard library only).

Commands:
  init      Create missing skeleton records for canonical models in the registry.
            Never overwrites an existing record.
  generate  Rebuild Markdown pages and the index from the JSON records.
  validate  Check schema, registry identity, provenance, and protected paths.
  check     Fail if generated output differs from what `generate` would write.

No network access is performed. Specification values are entered only after a
person or source-specific parser has retrieved a Nikon-controlled page; this tool
never invents values. Risk note: it only writes under docs/catalog/specifications/.
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "docs" / "catalog" / "specifications"
DATA = SPEC / "data"
PAGES = SPEC / "pages"
REGISTRY = ROOT / "docs" / "standards" / "model-registry.md"
SCHEMA = SPEC / "schema.json"
PROGRESS = SPEC / "progress.json"

NIKON_DOMAINS = (
    "imaging.nikon.com", "downloadcenter.nikonimglib.com", "nikonimglib.com", "nikonusa.com",
    "nij.nikon.com", "nikon.com", "nikonimgsupport.com", "nikon.co.jp",
)
STATUSES = ("unprocessed", "partial", "complete", "blocked")
RETRIEVAL = ("retrieved", "redirected", "inaccessible")
PROTECTED = ("models/p500/", "models/p510/", "models/p520/", "models/s6300/")
FORBIDDEN_SUFFIXES = (".pdf", ".zip", ".exe", ".dmg", ".bin", ".jpg", ".jpeg", ".png", ".html", ".htm", ".mht")
UNKNOWN = "UNKNOWN"


def load_schema():
    s = json.loads(SCHEMA.read_text(encoding="utf-8"))
    keys = [f["key"] for g in s["groups"] for f in g["fields"]]
    return s, keys


def parse_registry():
    """Return list of dicts for every registry row; fails clearly on layout change."""
    lines = REGISTRY.read_text(encoding="utf-8-sig").split("\n")
    header = next((l for l in lines if l.startswith("| Exact Nikon product identity")), None)
    if header is None:
        raise SystemExit("registry header row not found; layout changed")
    cols = [c.strip() for c in header.strip().strip("|").split(" | ")]
    expected = ["Exact Nikon product identity", "Project identifier", "Canonical COOLPIX model", "Relationship"]
    if cols[:4] != expected:
        raise SystemExit(f"registry columns changed: {cols[:4]}")
    rows = []
    for l in lines:
        if not l.startswith("| COOLPIX"):
            continue
        p = [c.strip() for c in l.strip().strip("|").split(" | ")]
        if len(p) != len(cols):
            raise SystemExit(f"registry row has {len(p)} cells, expected {len(cols)}: {p[0]}")
        rows.append(dict(zip(cols, p)))
    return rows


def registry_view(rows):
    canon, variants, alts = {}, {}, {}
    for r in rows:
        rel = r["Relationship"]
        ident, cm = r["Exact Nikon product identity"], r["Canonical COOLPIX model"]
        entry = {"identity": ident, "project_id": r["Project identifier"], "registry_note": r["Documented variant distinction or unresolved note"]}
        if rel == "Canonical product identity":
            if ident != cm:
                raise SystemExit(f"canonical row mismatch: {ident}")
            canon[ident] = r
        elif rel.startswith("Variant of "):
            variants.setdefault(cm, []).append(entry)
        elif rel.startswith("Alternate historical identity of "):
            alts.setdefault(cm, []).append(entry)
        else:
            raise SystemExit(f"unknown relationship '{rel}' for {ident}")
    return canon, variants, alts


def research_ref(r):
    return r["Model folder"].split("](")[1].rstrip(")").replace("../../", "") if r["Research record exists"] == "Yes" else None


def build_skeleton(r, variants, alts):
    ident = r["Exact Nikon product identity"]
    return {
        "schema_version": 1,
        "project_id": r["Project identifier"],
        "canonical_model": ident,
        "status": "unprocessed",
        "block_reason": None,
        "registry_family": r["Family"],
        "variants": sorted(variants.get(ident, []), key=lambda e: e["identity"]),
        "alternate_historical_identities": sorted(alts.get(ident, []), key=lambda e: e["identity"]),
        "research_record": research_ref(r),
        "fields": {},
        "sources": [],
        "conflicts": [],
        "notes": [],
    }


def dump(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def cmd_init():
    rows = parse_registry()
    canon, variants, alts = registry_view(rows)
    DATA.mkdir(parents=True, exist_ok=True)
    created = 0
    for ident, r in sorted(canon.items(), key=lambda kv: kv[1]["Project identifier"]):
        path = DATA / f"{r['Project identifier']}.json"
        if path.exists():
            continue
        path.write_text(dump(build_skeleton(r, variants, alts)), encoding="utf-8", newline="\n")
        created += 1
    print(f"created {created} skeleton records; {len(canon)} canonical models in registry")
    return 0


def entries(rec, key):
    v = rec["fields"].get(key)
    return [] if v is None else (v if isinstance(v, list) else [v])


def render_value(v):
    if isinstance(v, list):
        return "; ".join(str(x) for x in v)
    return str(v)


def render_record(rec, schema):
    L = [f"# {rec['canonical_model']} official specification baseline", ""]
    L += [
        "> Generated from `docs/catalog/specifications/data/" + rec["project_id"] + ".json`. Do not edit by hand.",
        "> Official Nikon manufacturer specifications only. This is a catalog record: it is not a research record, "
        "implies no research commitment or firmware acquisition, and does not establish any capability or unlock feasibility.",
        "> UNKNOWN means Nikon evidence has not yet established a value. It does not mean the feature is unsupported.",
        "",
        f"- Status: **{rec['status']}**",
    ]
    if rec.get("block_reason"):
        L.append(f"- Block reason: {rec['block_reason']}")
    L.append(f"- Project identifier: `{rec['project_id']}`")
    L.append(f"- Registry family: {rec['registry_family']}")
    L.append("- Catalog identity: [docs/standards/model-registry.md](../../../standards/model-registry.md)")
    rr = rec.get("research_record")
    L.append(f"- Research record: [{rr}](../../../../{rr}) (authoritative for research; not duplicated here)" if rr else "- Research record: none (catalog only, D-12)")
    L += ["", "## Variants and alternate historical identities", ""]
    if not rec["variants"] and not rec["alternate_historical_identities"]:
        L.append("None cataloged.")
    for e in rec["variants"]:
        L.append(f"- Approved variant `{e['identity']}`: {e['registry_note']}. Specification differences are recorded only where Nikon evidence below supports them.")
    for e in rec["alternate_historical_identities"]:
        L.append(f"- Alternate historical identity `{e['identity']}`: {e['registry_note']}. No separate specification record.")
    for g in schema["groups"]:
        L += ["", f"## {g['title']}", "", "| Field | Value | Scope | Unit | Sources | Note |", "|---|---|---|---|---|---|"]
        for f in g["fields"]:
            es = entries(rec, f["key"])
            if not es:
                L.append(f"| {f['label']} | {UNKNOWN} | | | | |")
            for e in es:
                L.append("| {} | {} | {} | {} | {} | {} |".format(
                    f["label"], render_value(e["value"]).replace("|", "\\|"), e.get("scope", "all"), e.get("unit", ""),
                    ", ".join(e.get("sources", [])), (e.get("note") or "").replace("|", "\\|")))
    L += ["", "## Sources", ""]
    if not rec["sources"]:
        L.append("No Nikon source has been retrieved for this record.")
    else:
        L += ["| ID | Family | Title | URL | Checked | Retrieval | Section | Fields |", "|---|---|---|---|---|---|---|---|"]
        for s in rec["sources"]:
            L.append(f"| {s['id']} | {s['family']} | {s['title']} | <{s['url']}> | {s['date_checked']} | {s['retrieval']} | {s.get('section', '')} | {', '.join(s.get('fields', []))} |")
    L += ["", "## Conflicts", ""]
    L += [f"- {c}" for c in rec["conflicts"]] or ["None recorded."]
    L += ["", "## Notes", ""]
    L += [f"- {n}" for n in rec["notes"]] or ["None."]
    return "\n".join(L) + "\n"


def load_records():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(DATA.glob("*.json"))}


def render_index(recs, schema, keys):
    counts = {s: sum(1 for r in recs.values() if r["status"] == s) for s in STATUSES}
    populated = sum(1 for r in recs.values() for k in keys if entries(r, k))
    L = ["# Official specification baseline index", "",
         "> Generated by `common/tools/catalog_specs.py generate`. Do not edit by hand.", "",
         "Official Nikon specifications for canonical COOLPIX models. See [README.md](README.md) for architecture and rules.", "",
         "| Metric | Count |", "|---|---:|", f"| Canonical models with a record | {len(recs)} |"]
    L += [f"| Status: {s} | {n} |" for s, n in counts.items()]
    L += [f"| Schema fields per record | {len(keys)} |", f"| Populated field entries (all records) | {populated} |", "",
          "| Project ID | Canonical model | Status | Populated fields | Variants | Alternate identities | Record |", "|---|---|---|---:|---:|---:|---|"]
    for pid, r in sorted(recs.items()):
        n = sum(1 for k in keys if entries(r, k))
        L.append(f"| {pid} | {r['canonical_model']} | {r['status']} | {n} | {len(r['variants'])} | {len(r['alternate_historical_identities'])} | [page](pages/{pid}.md) |")
    return "\n".join(L) + "\n"


def expected_outputs():
    schema, keys = load_schema()
    recs = load_records()
    out = {PAGES / f"{pid}.md": render_record(r, schema) for pid, r in recs.items()}
    out[SPEC / "INDEX.md"] = render_index(recs, schema, keys)
    return out


def cmd_generate():
    PAGES.mkdir(parents=True, exist_ok=True)
    out = expected_outputs()
    for p in PAGES.glob("*.md"):
        if p not in out:
            p.unlink()
    for p, text in out.items():
        p.write_text(text, encoding="utf-8", newline="\n")
    print(f"generated {len(out)} files")
    return 0


def cmd_check():
    out = expected_outputs()
    bad = [str(p.relative_to(ROOT)) for p, t in out.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
    extra = [str(p.relative_to(ROOT)) for p in PAGES.glob("*.md") if p not in out]
    for b in bad + extra:
        print("STALE/EXTRA:", b)
    print("generated output is up to date" if not (bad or extra) else "generated output is stale")
    return 1 if (bad or extra) else 0


def nikon_host(url):
    u = urlparse(url)
    h = (u.hostname or "").lower()
    return u.scheme == "https" and any(h == d or h.endswith("." + d) for d in NIKON_DOMAINS)


def git_names(args):
    try:
        res = subprocess.run(["git", "-C", str(ROOT)] + args, capture_output=True, text=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    return [x for x in res.stdout.split("\n") if x]


def cmd_validate(base="origin/main"):
    schema, keys = load_schema()
    keyset = set(keys)
    errors = []
    rows = parse_registry()
    canon, variants, alts = registry_view(rows)
    recs = load_records()
    by_pid = {r["Project identifier"]: ident for ident, r in canon.items()}
    if set(recs) != set(by_pid):
        errors.append(f"record set differs from registry canonical set: missing={sorted(set(by_pid) - set(recs))} extra={sorted(set(recs) - set(by_pid))}")
    for pid, rec in recs.items():
        e = lambda m: errors.append(f"{pid}: {m}")
        if pid not in by_pid:
            continue
        ident = by_pid[pid]
        r = canon[ident]
        if rec.get("project_id") != pid or rec.get("canonical_model") != ident:
            e("identity does not match registry")
        if rec.get("registry_family") != r["Family"]:
            e("registry_family differs from registry")
        if rec["variants"] != sorted(variants.get(ident, []), key=lambda x: x["identity"]):
            e("variants differ from registry")
        if rec["alternate_historical_identities"] != sorted(alts.get(ident, []), key=lambda x: x["identity"]):
            e("alternate identities differ from registry")
        if rec.get("research_record") != research_ref(r):
            e("research_record differs from registry")
        if rec["status"] not in STATUSES:
            e(f"bad status {rec['status']}")
        if rec["status"] == "blocked" and not rec.get("block_reason"):
            e("blocked record needs block_reason")
        sids = {}
        for s in rec["sources"]:
            for req in ("id", "url", "family", "title", "date_checked", "retrieval"):
                if not s.get(req):
                    e(f"source missing {req}")
            if s.get("id") in sids:
                e(f"duplicate source id {s.get('id')}")
            sids[s.get("id")] = s
            if not nikon_host(s.get("url", "")):
                e(f"source {s.get('id')} is not an https Nikon-controlled URL")
            if re.fullmatch(r"https://[^/]+/?", s.get("url", "")):
                e(f"source {s.get('id')} is a bare homepage, not specific provenance")
            if not re.fullmatch(r"\d{4}-\d\d-\d\d", s.get("date_checked", "")):
                e(f"source {s.get('id')} date_checked must be YYYY-MM-DD")
            if s.get("retrieval") not in RETRIEVAL:
                e(f"source {s.get('id')} bad retrieval value")
            if s.get("retrieval") == "inaccessible" and s.get("fields"):
                e(f"source {s.get('id')} is inaccessible but claims fields")
            for f in s.get("fields", []):
                if f not in keyset:
                    e(f"source {s.get('id')} cites unknown field {f}")
        for k in rec["fields"]:
            if k not in keyset:
                e(f"unknown field key {k}")
        for k in keys:
            seen = {}
            for en in entries(rec, k):
                if "value" not in en:
                    e(f"{k}: entry has no value")
                    continue
                if en["value"] != UNKNOWN:
                    if not en.get("sources"):
                        e(f"{k}: populated value without sources")
                    for sid in en.get("sources", []):
                        s = sids.get(sid)
                        if s is None:
                            e(f"{k}: unknown source {sid}")
                        elif s["retrieval"] == "inaccessible":
                            e(f"{k}: cites inaccessible source {sid}")
                        elif k not in s.get("fields", []):
                            e(f"{k}: source {sid} does not list this field")
                else:
                    if not en.get("note"):
                        e(f"{k}: explicit UNKNOWN needs a note")
                scope = en.get("scope", "all")  # "all", a region, or an approved variant identity
                prev = seen.get(scope)
                if prev is not None and prev != en["value"] and not any(k in c for c in rec["conflicts"]):
                    e(f"{k}: conflicting values for scope '{scope}' not reported in conflicts")
                seen[scope] = en["value"]
        if rec["status"] == "complete":
            missing = [k for k in keys if not entries(rec, k)]
            if missing:
                e(f"complete record lacks explicit entries for {len(missing)} fields")
        if rec["status"] in ("partial", "complete") and not rec["sources"]:
            e("partial/complete record has no sources")
        if rec["status"] == "unprocessed" and (rec["fields"] or rec["sources"]):
            e("unprocessed record must not hold data")
    # Progress manifest
    if PROGRESS.exists():
        pg = json.loads(PROGRESS.read_text(encoding="utf-8"))
        for b in pg["batches"]:
            for pid in b["models"]:
                if pid not in recs:
                    errors.append(f"progress.json batch {b['id']} references unknown record {pid}")
    else:
        errors.append("progress.json missing")
    # Generated output freshness
    for p, t in expected_outputs().items():
        if not p.exists() or p.read_text(encoding="utf-8") != t:
            errors.append(f"stale generated file {p.relative_to(ROOT)}")
    # Protected research and prohibited assets
    changed = git_names(["diff", "--name-only", f"{base}...HEAD"])
    status = git_names(["status", "--porcelain"])
    if changed is None:
        print("WARNING: git diff against base unavailable; protected-path check skipped")
    else:
        names = set(changed) | {x[3:] for x in (status or [])}
        for n in sorted(names):
            if n.startswith(PROTECTED):
                errors.append(f"protected research path changed: {n}")
            if n.startswith("firmware/") or n.lower().endswith(FORBIDDEN_SUFFIXES):
                if n != "docs/assets/nikon-coolpix-reverse-engineering.jpg":
                    errors.append(f"possible proprietary asset in change set: {n}")
    for er in errors:
        print("ERROR:", er)
    print(f"validated {len(recs)} records; {len(errors)} error(s)")
    return 1 if errors else 0


def main(argv):
    cmds = {"init": cmd_init, "generate": cmd_generate, "validate": cmd_validate, "check": cmd_check}
    if len(argv) < 2 or argv[1] not in cmds:
        print(__doc__)
        return 2
    return cmds[argv[1]]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
