#!/usr/bin/env python3
"""Catalog-specification layer tool (Python standard library only).

Commands:
  import <package.json> [--dry-run] [--report FILE]
            Validate a JSON evidence package and merge it into the catalog
            specification records. Never overwrites a differing verified value.
  generate  Rebuild canonical record JSON, Markdown pages, INDEX.md and progress.json.
  validate  Check schema, registry identity, provenance, typed values, progress
            consistency, generated output, protected paths and prohibited assets.
  check     Fail if generated output differs from what `generate` would write.
  template <project-id|canonical model>
            Print an empty evidence-package skeleton (it fails import on purpose:
            values are null until a person fills them from a Nikon source).

Exit codes: 0 success, 1 invalid input or validation failure, 2 usage error,
3 import stopped by one or more evidence conflicts.

No network access is performed and no Nikon content is downloaded. Values are
accepted only from an evidence package prepared by a person or research process.
Domain checks prove a URL is Nikon-controlled, not that the page was inspected, and
the importer never marks evidence as independently verified.

Risk note: writes only under docs/catalog/specifications/ (via temp files and
os.replace). It never touches models/, firmware/, or any camera.
"""
import argparse
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

NIKON_DOMAINS = (
    "nikon.com",
    "nikon.co.jp",
    "nikonusa.com",
    "nikonimglib.com",
    "nikonimgsupport.com",
)
PROTECTED = ("models/p500/", "models/p510/", "models/p520/", "models/s6300/")
FORBIDDEN_SUFFIXES = (".pdf", ".zip", ".exe", ".dmg", ".bin", ".jpg", ".jpeg", ".png", ".html", ".htm", ".mht")
ALLOWED_ASSET = "docs/assets/nikon-coolpix-reverse-engineering.jpg"
UNKNOWN = "UNKNOWN"
UNSPECIFIED = "UNSPECIFIED"
RECORD_SCHEMA_VERSION = 3
BATCH_STATUSES = ("not_started", "in_progress", "blocked", "done")
DEC_RE = re.compile(r"(0|[1-9]\d*)(\.\d+)?")
DATE_RE = re.compile(r"\d{4}-\d\d-\d\d")
REGION_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ,.()/&'+-]{0,79}")
PACKAGE_ID_RE = re.compile(r"[A-Za-z0-9._-]{1,64}")
ITEM_KEYS = {"measurement_conditions", "cross_check_sources", "canonical_model", "product_identity", "field", "value", "unit", "region", "variant", "source", "evidence_status", "note"}
SOURCE_KEYS = {"url", "title", "source_type", "date_verified", "locator"}
PACKAGE_KEYS = {"package_version", "package_id", "evidence"}

ROOT = SPEC = DATA = PAGES = REGISTRY = SCHEMA = PROGRESS = None


def configure(root):
    """Point the tool at a repository root (used by tests with temp fixtures)."""
    global ROOT, SPEC, DATA, PAGES, REGISTRY, SCHEMA, PROGRESS
    ROOT = Path(root)
    SPEC = ROOT / "docs" / "catalog" / "specifications"
    DATA, PAGES = SPEC / "data", SPEC / "pages"
    REGISTRY = ROOT / "docs" / "standards" / "model-registry.md"
    SCHEMA, PROGRESS = SPEC / "schema.json", SPEC / "progress.json"


configure(Path(__file__).resolve().parents[2])


# ---------------------------------------------------------------- registry

def parse_registry():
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


class Maps:
    """Registry-derived identity lookups (the registry is the only identity authority)."""

    def __init__(self):
        self.canon, self.variants, self.alts = registry_view(parse_registry())
        self.by_pid = {r["Project identifier"]: i for i, r in self.canon.items()}
        self.variant_of = {v["identity"]: c for c, vs in self.variants.items() for v in vs}
        self.alt_of = {a["identity"]: c for c, al in self.alts.items() for a in al}


def research_ref(r):
    return r["Model folder"].split("](")[1].rstrip(")").replace("../../", "") if r["Research record exists"] == "Yes" else None


def build_skeleton(maps, ident):
    r = maps.canon[ident]
    return {
        "schema_version": RECORD_SCHEMA_VERSION,
        "project_id": r["Project identifier"],
        "canonical_model": ident,
        "status": "partial",
        "registry_family": r["Family"],
        "variants": sorted(maps.variants.get(ident, []), key=lambda e: e["identity"]),
        "alternate_historical_identities": sorted(maps.alts.get(ident, []), key=lambda e: e["identity"]),
        "research_record": research_ref(r),
        "sources": [],
        "facts": [],
    }


# ------------------------------------------------------------------ schema

def load_schema():
    s = json.loads(SCHEMA.read_text(encoding="utf-8"))
    keys = [f["key"] for g in s["groups"] for f in g["fields"]]
    return s, keys


def schema_problems(s, keys):
    errs = []
    types = s.get("field_types", {})
    if set(types) != set(keys):
        errs.append(f"schema field_types keys differ from groups: {sorted(set(types) ^ set(keys))}")
    for k, spec in types.items():
        t = spec.get("type")
        if t not in ("text", "decimal", "range", "pixel_count", "date", "support", "url"):
            errs.append(f"schema field {k} has unknown type {t!r}")
        if (t in ("decimal", "range", "pixel_count")) != bool(spec.get("units")):
            errs.append(f"schema field {k}: units required exactly for decimal/range/pixel_count types")
    if sorted(s.get("source_types", {})) != ["official_announcement", "official_manual", "official_spec"]:
        errs.append("schema source_types must be exactly official_spec, official_manual, official_announcement")
    if set(s.get("evidence_statuses", {})) & set(s.get("reserved_evidence_statuses", {})):
        errs.append("evidence status listed as both accepted and reserved")
    return errs


# --------------------------------------------------------- value validation

def norm_decimal(v):
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise ValueError("must be a number or numeric string")
    s = repr(v) if isinstance(v, float) else str(v)
    if not DEC_RE.fullmatch(s):
        raise ValueError(f"malformed decimal {v!r}")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if Decimal(s) <= 0:
        raise ValueError("must be greater than zero")
    return s


def norm_range(v):
    if isinstance(v, dict):
        if set(v) != {"min", "max"}:
            raise ValueError("range must be a number or an object with exactly 'min' and 'max'")
        lo, hi = norm_decimal(v["min"]), norm_decimal(v["max"])
    else:
        lo = hi = norm_decimal(v)
    if Decimal(lo) > Decimal(hi):
        raise ValueError("range minimum exceeds maximum")
    return {"max": hi, "min": lo}


def clean_text(v, what="value", limit=500):
    if not isinstance(v, str):
        raise ValueError(f"{what} must be a string")
    s = v.strip()
    if not s:
        raise ValueError(f"{what} must not be empty")
    if len(s) > limit or any(ord(c) < 32 or ord(c) == 127 for c in s):
        raise ValueError(f"{what} must be single-line text of at most {limit} characters")
    return s


def url_problem(url):
    if not isinstance(url, str) or not url or any(c.isspace() or c == "\\" for c in url):
        return "URL must be a non-empty string without whitespace or backslashes"
    try:
        u = urlparse(url)
        port = u.port
    except ValueError:
        return "malformed URL"
    if u.scheme != "https":
        return "URL must use HTTPS"
    if u.username is not None or u.password is not None:
        return "URL must not contain credentials"
    if port not in (None, 443):
        return "URL must not use a non-default port"
    h = (u.hostname or "").lower()
    if not h.isascii() or not any(h == d or h.endswith("." + d) for d in NIKON_DOMAINS):
        return f"host '{h}' is not a Nikon-controlled domain"
    if u.path in ("", "/") and not u.query:
        return "bare homepage URL does not identify the supporting source"
    return None


def normalize_value(spec, value, unit, note):
    """Return (value, unit) in canonical stored form or raise ValueError."""
    if value is None:
        raise ValueError("value is required (null is an unfilled template placeholder)")
    if isinstance(value, str) and value == UNKNOWN:
        if unit is not None:
            raise ValueError("UNKNOWN must not carry a unit")
        if not note:
            raise ValueError("explicit UNKNOWN requires an explanatory note")
        return UNKNOWN, None
    t = spec["type"]
    if t == "pixel_count":
        if unit not in spec["units"]:
            raise ValueError(f"unit {unit!r} not allowed; expected one of {spec['units']}")
        if unit == "MP":
            return norm_decimal(value), unit
        if unit == "pixels":
            if isinstance(value, bool) or not (isinstance(value, int) or (isinstance(value, str) and value.isascii() and value.isdecimal())):
                raise ValueError("exact pixel count must be a positive integer")
            pixels = int(value)
            if pixels <= 0:
                raise ValueError("exact pixel count must be greater than zero")
            return str(pixels), unit
        raise ValueError("pixel_count unit must be 'MP' or 'pixels'")
    if t in ("decimal", "range"):
        if unit not in spec["units"]:
            raise ValueError(f"unit {unit!r} not allowed; expected one of {spec['units']}")
        return (norm_decimal(value) if t == "decimal" else norm_range(value)), unit
    if unit is not None:
        raise ValueError(f"field type '{t}' takes no unit (keep Nikon's units inside the text value)")
    if t == "date":
        if not isinstance(value, str) or not DATE_RE.fullmatch(value):
            raise ValueError("date must be an ISO calendar date YYYY-MM-DD")
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ValueError(f"invalid calendar date {value!r}")
        return value, None
    if t == "support":
        if value not in ("supported", "not_supported"):
            raise ValueError("support value must be 'supported', 'not_supported', or UNKNOWN")
        if value == "not_supported" and not note:
            raise ValueError("not_supported requires a note quoting the Nikon statement; absence is never inferred")
        return value, None
    s = clean_text(value)
    if s.lower() == "unknown":
        raise ValueError("use the exact token UNKNOWN for unknown values")
    if t == "url":
        p = url_problem(s)
        if p:
            raise ValueError(p)
    return s, None


def check_region(region):
    if region == UNSPECIFIED:
        return None
    if not isinstance(region, str) or not REGION_RE.fullmatch(region):
        return "region must be UNSPECIFIED or Nikon's own region label (letters, digits, spaces, basic punctuation)"
    return None


def check_applicability(maps, canonical, product_identity, variant):
    if product_identity == canonical:
        return None if variant == UNSPECIFIED else "variant must be UNSPECIFIED when product_identity is the canonical model"
    if maps.variant_of.get(product_identity) != canonical:
        return f"product_identity '{product_identity}' is not the canonical model or an approved variant of it"
    return None if variant == product_identity else "variant must equal product_identity for an approved variant"


def normalize_source(src, schema, today=None):
    """Return (source_dict_with_id, errors)."""
    errs = []
    if not isinstance(src, dict):
        return None, ["source must be an object"]
    if set(src) != SOURCE_KEYS:
        return None, [f"source keys must be exactly {sorted(SOURCE_KEYS)}; got {sorted(src)}"]
    url = src["url"]
    p = url_problem(url)
    if p:
        errs.append(f"source url: {p}")
    try:
        title = clean_text(src["title"], "source title", 300)
    except ValueError as e:
        errs.append(str(e))
        title = None
    if src["source_type"] not in schema["source_types"]:
        errs.append(f"source_type must be one of {sorted(schema['source_types'])}")
    dv = src["date_verified"]
    if not isinstance(dv, str) or not DATE_RE.fullmatch(dv):
        errs.append("date_verified must be an ISO calendar date YYYY-MM-DD")
    else:
        try:
            if date.fromisoformat(dv) > (today or date.today()):
                errs.append("date_verified is in the future")
        except ValueError:
            errs.append(f"date_verified {dv!r} is not a valid calendar date")
    loc = src["locator"]
    if loc is None or loc == "":
        errs.append("locator is required: give a section/page/table or the exact token UNKNOWN")
    else:
        try:
            loc = clean_text(loc, "locator", 200)
        except ValueError as e:
            errs.append(str(e))
    if errs:
        return None, errs
    out = {"date_verified": dv, "locator": loc, "source_type": src["source_type"], "title": title, "url": url}
    out["id"] = source_id(out)
    return out, []


def source_id(s):
    raw = json.dumps([s["url"], s["title"], s["source_type"], s["date_verified"], s["locator"]], ensure_ascii=False)
    return "src-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def source_url_identity(url):
    if url_problem(url):
        return None
    parsed = urlparse(url)
    return (
        parsed.scheme.lower(),
        (parsed.hostname or "").lower(),
        parsed.path or "/",
        parsed.query,
    )


def fact_key(f):
    return (f["product_identity"], f["field"], f["region"], f["variant"], f.get("measurement_conditions", UNSPECIFIED))


# --------------------------------------------------------- package parsing

def validate_package(pkg, maps, schema, today=None):
    """Return (items, errors). items hold normalized evidence; errors are strings."""
    errs = []
    if not isinstance(pkg, dict):
        return [], ["package must be a JSON object"]
    if set(pkg) != PACKAGE_KEYS:
        return [], [f"package keys must be exactly {sorted(PACKAGE_KEYS)}; got {sorted(pkg)}"]
    if pkg["package_version"] != 1 or isinstance(pkg["package_version"], bool):
        errs.append("package_version must be 1")
    if not isinstance(pkg["package_id"], str) or not PACKAGE_ID_RE.fullmatch(pkg["package_id"]):
        errs.append("package_id must match [A-Za-z0-9._-]{1,64}")
    ev = pkg["evidence"]
    if not isinstance(ev, list) or not ev:
        return [], errs + ["evidence must be a non-empty list"]
    items = []
    for i, it in enumerate(ev):
        e = lambda m: errs.append(f"evidence[{i}]: {m}")
        if not isinstance(it, dict):
            e("must be an object")
            continue
        missing = (ITEM_KEYS - {"note", "cross_check_sources", "measurement_conditions"}) - set(it)
        extra = set(it) - ITEM_KEYS
        if missing or extra:
            e(f"missing keys {sorted(missing)}; unsupported keys {sorted(extra)}")
            continue
        ok = True
        cm, pi = it["canonical_model"], it["product_identity"]
        if not isinstance(cm, str) or cm not in maps.canon:
            ok = False
            if cm in maps.alt_of:
                e(f"canonical_model '{cm}' is an alternate historical identity; use '{maps.alt_of[cm]}'")
            elif cm in maps.variant_of:
                e(f"canonical_model '{cm}' is an approved variant; use canonical '{maps.variant_of[cm]}' with product_identity '{cm}'")
            else:
                e(f"canonical_model {cm!r} is not a canonical catalog identity")
        if ok:
            if not isinstance(pi, str) or pi in maps.alt_of:
                ok = False
                e(f"product_identity {pi!r} is an alternate historical identity or not a string; it cannot carry evidence")
            else:
                p = check_applicability(maps, cm, pi, it["variant"])
                if p:
                    ok = False
                    e(p)
        p = check_region(it["region"])
        if p:
            ok = False
            e(p)
        field = it["field"]
        if not isinstance(field, str) or field not in schema["field_types"]:
            ok = False
            e(f"unsupported field key {field!r}")
        status = it["evidence_status"]
        if status in schema.get("reserved_evidence_statuses", {}):
            ok = False
            e(f"evidence_status '{status}' is reserved and cannot be set by import")
        elif status not in schema["evidence_statuses"]:
            ok = False
            e(f"evidence_status must be one of {sorted(schema['evidence_statuses'])}")
        conditions = it.get("measurement_conditions", UNSPECIFIED)
        if conditions != UNSPECIFIED:
            try:
                if clean_text(conditions, "measurement_conditions", 500) != conditions:
                    raise ValueError("measurement_conditions must not have surrounding whitespace")
            except ValueError as ex:
                ok = False
                e(str(ex))
        note = it.get("note")
        if note is not None:
            try:
                note = clean_text(note, "note")
            except ValueError as ex:
                ok = False
                e(str(ex))
        src, serrs = normalize_source(it["source"], schema, today)
        for m in serrs:
            ok = False
            e(m)
        cross_sources = []
        raw_cross = it.get("cross_check_sources", [])

        if not isinstance(raw_cross, list):
            ok = False
            e("cross_check_sources must be a list")
        else:
            seen_cross = set()

            for j, candidate in enumerate(raw_cross):
                normalized, problems = normalize_source(
                    candidate, schema, today
                )

                for problem in problems:
                    ok = False
                    e(f"cross_check_sources[{j}]: {problem}")

                if normalized is not None:
                    url_identity = source_url_identity(normalized["url"])

                    if (
                        src is not None
                        and url_identity == source_url_identity(src["url"])
                    ):
                        ok = False
                        e("cross-check source has the same URL as the primary source")

                    if url_identity in seen_cross:
                        ok = False
                        e("duplicate cross-check source")

                    seen_cross.add(url_identity)
                    cross_sources.append(normalized)

        if status == "cross_checked" and not cross_sources:
            ok = False
            e("cross_checked requires supporting Nikon sources")

        if status == "source_reported" and cross_sources:
            ok = False
            e("source_reported must not claim cross-check sources")

        value = unit = None
        if ok:
            try:
                value, unit = normalize_value(schema["field_types"][field], it["value"], it["unit"], note)
            except ValueError as ex:
                ok = False
                e(f"{field}: {ex}")
        if ok:
            items.append({"canonical_model": cm, "product_identity": pi, "field": field, "region": it["region"],
                          "variant": it["variant"], "value": value, "unit": unit, "note": note,
                          "measurement_conditions": conditions,
                          "evidence_status": status, "source": src,
                          "cross_check_sources": cross_sources})
    return (items if not errs else []), errs


# ------------------------------------------------------------------- merge

def same_value(a, b):
    return a["value"] == b["value"] and a["unit"] == b["unit"]


def src_ref(s, status=None):
    d = {"date_verified": s["date_verified"], "id": s["id"], "locator": s["locator"],
         "source_type": s["source_type"], "title": s["title"], "url": s["url"]}
    if status:
        d["evidence_status"] = status
    return d


def merge_model(rec, items):
    """Merge items into a copy of rec. Returns (new_rec_or_None, report). None on any conflict."""
    rec = copy.deepcopy(rec)
    sources = {s["id"]: s for s in rec["sources"]}
    rep = {"added": 0, "duplicates": 0, "corroborations": 0, "unknown_ignored": 0, "unknown_superseded": 0, "conflicts": []}
    index = {fact_key(f): f for f in rec["facts"]}
    for it in sorted(items, key=lambda x: (x["field"], x["product_identity"], x["region"], x["variant"], x["measurement_conditions"],
                                           json.dumps(x["value"], sort_keys=True), x["source"]["id"], x["evidence_status"])):
        k = fact_key(it)
        ex = index.get(k)
        incoming_unknown = it["value"] == UNKNOWN
        attribution = {"evidence_status": it["evidence_status"], "source": it["source"]["id"]}
        if it["evidence_status"] == "cross_checked":
            attribution["cross_check_sources"] = sorted(
                s["id"] for s in it["cross_check_sources"]
            )

        new_fact = {"attributions": [attribution], "field": it["field"], "note": it["note"], "product_identity": it["product_identity"],
                    "region": it["region"], "unit": it["unit"], "value": it["value"], "variant": it["variant"],
                    "measurement_conditions": it["measurement_conditions"]}
        if ex is None:
            sources[it["source"]["id"]] = it["source"]
            for supporting in it["cross_check_sources"]:
                sources[supporting["id"]] = supporting
            rec["facts"].append(new_fact)
            index[k] = new_fact
            rep["added"] += 1
            continue
        ex_unknown = ex["value"] == UNKNOWN
        if ex_unknown == incoming_unknown and (incoming_unknown or same_value(ex, it)):
            if any(a == attribution for a in ex["attributions"]):
                rep["duplicates"] += 1
            else:
                sources[it["source"]["id"]] = it["source"]
                for supporting in it["cross_check_sources"]:
                    sources[supporting["id"]] = supporting
                ex["attributions"].append(attribution)
                rep["corroborations"] += 1
        elif incoming_unknown:
            rep["unknown_ignored"] += 1
        elif ex_unknown:
            sources[it["source"]["id"]] = it["source"]
            for supporting in it["cross_check_sources"]:
                sources[supporting["id"]] = supporting
            ex.clear()
            ex.update(new_fact)
            rep["unknown_superseded"] += 1
        else:
            rep["conflicts"].append({
                "canonical_model": it["canonical_model"], "product_identity": it["product_identity"], "field": it["field"],
                "region": it["region"], "variant": it["variant"],
                "measurement_conditions": it["measurement_conditions"],
                "existing": {"note": ex["note"], "unit": ex["unit"], "value": ex["value"],
                             "sources": [src_ref(sources[a["source"]], a["evidence_status"]) for a in ex["attributions"]]},
                "incoming": {"note": it["note"], "unit": it["unit"], "value": it["value"], "sources": [src_ref(it["source"], it["evidence_status"])]},
            })
    if rep["conflicts"]:
        return None, rep
    used = {
        sid
        for f in rec["facts"]
        for a in f["attributions"]
        for sid in [a["source"]] + a.get("cross_check_sources", [])
    }
    rec["sources"] = [s for sid, s in sources.items() if sid in used]
    return rec, rep


def canonicalize(rec, keys):
    rec = copy.deepcopy(rec)
    order = {k: i for i, k in enumerate(keys)}
    for f in rec["facts"]:
        for attribution in f["attributions"]:
            if "cross_check_sources" in attribution:
                attribution["cross_check_sources"].sort()
        f["attributions"].sort(key=lambda a: a["source"])
    rec["facts"].sort(key=lambda f: (order.get(f["field"], 10**6), f["product_identity"], f["region"], f["variant"], f["measurement_conditions"]))
    rec["sources"].sort(key=lambda s: (s["url"], s["source_type"], s["date_verified"], s["locator"], s["title"]))
    return rec


def populated_fields(rec):
    return {f["field"] for f in rec["facts"] if f["value"] != UNKNOWN}


def record_status(rec, keys):
    return "complete" if populated_fields(rec) >= set(keys) else "partial"


def finalize(rec, keys):
    rec = canonicalize(rec, keys)
    rec["status"] = record_status(rec, keys)
    return rec


# ------------------------------------------------------- record validation

def validate_record(rec, maps, schema, keys):
    errors = []
    if not isinstance(rec, dict):
        return ["record is not an object"]
    pid = rec.get("project_id")
    e = lambda m: errors.append(f"{pid}: {m}")
    ident = maps.by_pid.get(pid)
    if ident is None:
        return [f"{pid}: not a canonical project identifier"]
    skel = build_skeleton(maps, ident)
    if set(rec) != set(skel):
        e(f"record keys must be exactly {sorted(skel)}")
        return errors
    for k in ("schema_version", "project_id", "canonical_model", "registry_family", "variants", "alternate_historical_identities", "research_record"):
        if rec[k] != skel[k]:
            e(f"{k} differs from the registry")
    sources = {}
    for s in rec["sources"]:
        if not isinstance(s, dict) or set(s) != SOURCE_KEYS | {"id"}:
            e("source entry has wrong keys")
            continue
        norm, serrs = normalize_source({k: s[k] for k in SOURCE_KEYS}, schema)
        for m in serrs:
            e(f"source {s.get('id')}: {m}")
        if norm is not None and norm != s:
            e(f"source {s.get('id')} is not in canonical form or its id does not match its content")
        if s.get("id") in sources:
            e(f"duplicate source id {s.get('id')}")
        sources[s.get("id")] = s
    seen, used = set(), set()
    fact_keys = {"attributions", "field", "note", "product_identity", "region", "unit", "value", "variant", "measurement_conditions"}
    for f in rec["facts"]:
        if not isinstance(f, dict) or set(f) != fact_keys:
            e("fact entry has wrong keys")
            continue
        if f["field"] not in schema["field_types"]:
            e(f"unsupported field key {f['field']!r}")
            continue
        if f["product_identity"] in maps.alt_of:
            e(f"{f['field']}: evidence attached to alternate historical identity {f['product_identity']}")
        p = check_applicability(maps, rec["canonical_model"], f["product_identity"], f["variant"]) or check_region(f["region"])
        if p:
            e(f"{f['field']}: {p}")
        try:
            v, u = normalize_value(schema["field_types"][f["field"]], f["value"], f["unit"], f["note"])
            if (v, u) != (f["value"], f["unit"]):
                e(f"{f['field']}: value/unit not in canonical form")
        except ValueError as ex:
            e(f"{f['field']}: {ex}")
        conditions = f["measurement_conditions"]
        if conditions != UNSPECIFIED:
            try:
                if clean_text(conditions, "measurement_conditions", 500) != conditions:
                    e(f"{f['field']}: measurement conditions not canonical")
            except ValueError as ex:
                e(f"{f['field']}: {ex}")
        k = fact_key(f)
        if k in seen:
            e(f"duplicate fact for {k}")
        seen.add(k)
        if not f["attributions"]:
            e(f"{f['field']}: fact has no source attribution")
        sids = set()
        for a in f["attributions"]:
            if not isinstance(a, dict) or not (
                {"evidence_status", "source"} <= set(a)
                and set(a) <= {"evidence_status", "source", "cross_check_sources"}
            ):
                e(f"{f['field']}: bad attribution")
                continue
            if a["source"] not in sources:
                e(f"{f['field']}: unknown source {a['source']}")
            attribution_key = (
                a["source"],
                a["evidence_status"],
                tuple(sorted(
                    sid for sid in a.get("cross_check_sources", [])
                    if isinstance(sid, str)
                ))
                if isinstance(a.get("cross_check_sources", []), list)
                else ()
            )

            if attribution_key in sids:
                e(f"{f['field']}: repeated identical attribution {a['source']}")

            sids.add(attribution_key)
            used.add(a["source"])
            if a["evidence_status"] not in schema["evidence_statuses"]:
                e(f"{f['field']}: invalid evidence_status {a['evidence_status']!r}")

            supporting = a.get("cross_check_sources", [])

            if a["evidence_status"] == "cross_checked":
                if not isinstance(supporting, list) or not supporting:
                    e(f"{f['field']}: cross_checked requires supporting sources")

            if a["evidence_status"] == "source_reported" and supporting:
                e(f"{f['field']}: source_reported has cross-check sources")

            if isinstance(supporting, list):
                if len(supporting) != len(set(
                    x for x in supporting if isinstance(x, str)
                )):
                    e(f"{f['field']}: duplicate cross-check references")

                for sid in supporting:
                    if not isinstance(sid, str):
                        e(f"{f['field']}: cross-check source must be a string")
                    elif sid not in sources:
                        e(f"{f['field']}: unknown cross-check source {sid}")
                    elif (
                        sid == a["source"]
                        or (
                            a["source"] in sources
                            and source_url_identity(sources[sid]["url"])
                            is not None
                            and source_url_identity(sources[sid]["url"])
                            == source_url_identity(sources[a["source"]]["url"])
                        )
                    ):
                        e(f"{f['field']}: cross-check duplicates primary source")
                    else:
                        used.add(sid)
    for sid in sorted(set(sources) - used):
        e(f"source {sid} is not referenced by any fact")
    if not populated_fields(rec):
        e("evidence-backed record must contain at least one populated (non-UNKNOWN) fact")
    elif rec["status"] != record_status(rec, keys):
        e(f"status must be {record_status(rec, keys)}")
    if not errors and dump(rec) != dump(finalize(rec, keys)):
        e("record is not in canonical order")
    return errors


# ----------------------------------------------------------- IO / outputs

def dump(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def load_records():
    if not DATA.exists():
        return {}
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(DATA.glob("*.json"))}


def esc(s):
    return str(s).replace("|", "\\|")


def render_value(f):
    v = f["value"]
    if isinstance(v, dict):
        v = v["min"] if v["min"] == v["max"] else f"{v['min']} to {v['max']}"
    return esc(v)


def render_record(rec, schema):
    srcs = {s["id"]: s for s in rec["sources"]}
    L = [f"# {rec['canonical_model']} official specification evidence", "",
         "> Generated from `docs/catalog/specifications/data/" + rec["project_id"] + ".json`. Do not edit by hand.",
         "> Official Nikon manufacturer evidence only. This is a catalog record, not a research record: it implies no research commitment, "
         "firmware acquisition or ownership, and establishes no capability or unlock feasibility.",
         "> Only listed facts are recorded. Fields without a row have no imported evidence; that is not a negative finding. "
         "`source_reported` means transcribed from the cited Nikon source and not independently verified here.",
         "", f"- Status: **{rec['status']}** (a `partial` record does not claim a completed baseline)",
         f"- Project identifier: `{rec['project_id']}`", f"- Registry family: {rec['registry_family']}",
         "- Catalog identity: [docs/standards/model-registry.md](../../../standards/model-registry.md)"]
    rr = rec.get("research_record")
    L.append(f"- Research record: [{rr}](../../../../{rr}) (authoritative for research; not duplicated here)" if rr else "- Research record: none (catalog only, D-12)")
    L += ["", "## Variants and alternate historical identities", ""]
    if not rec["variants"] and not rec["alternate_historical_identities"]:
        L.append("None cataloged.")
    for v in rec["variants"]:
        L.append(f"- Approved variant `{v['identity']}`: {v['registry_note']}. Differences appear only where a fact below names this variant.")
    for a in rec["alternate_historical_identities"]:
        L.append(f"- Alternate historical identity `{a['identity']}`: {a['registry_note']}. Carries no evidence of its own.")
    for g in schema["groups"]:
        rows = [(f, x) for f in g["fields"] for x in rec["facts"] if x["field"] == f["key"]]
        if not rows:
            continue
        L += ["", f"## {g['title']}", "", "| Field | Value | Unit | Product identity | Region | Variant | Measurement conditions | Evidence status | Sources | Note |", "|---|---|---|---|---|---|---|---|---|---|"]
        for f, x in rows:
            L.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                esc(f["label"]), render_value(x), x["unit"] or "", esc(x["product_identity"]), esc(x["region"]), esc(x["variant"]),
                esc(x["measurement_conditions"]),
                ", ".join(sorted({a["evidence_status"] for a in x["attributions"]})), ", ".join(
                    a["source"] + (
                        " (cross-checked against: " +
                        ", ".join(a["cross_check_sources"]) + ")"
                        if a.get("cross_check_sources") else ""
                    )
                    for a in x["attributions"]
                ), esc(x["note"] or "")))
    L += ["", "## Sources", "", "| ID | Type | Title | URL | Verified | Locator |", "|---|---|---|---|---|---|"]
    for s in rec["sources"]:
        L.append(f"| {s['id']} | {s['source_type']} | {esc(s['title'])} | <{s['url']}> | {s['date_verified']} | {esc(s['locator'])} |")
    return "\n".join(L) + "\n"


def render_index(maps, recs, keys):
    n = len(maps.canon)
    L = ["# Official specification evidence index", "",
         "> Generated by `common/tools/catalog_specs.py generate`. Do not edit by hand.", "",
         "Official Nikon specification evidence for canonical COOLPIX models. See [README.md](README.md) for architecture and rules. "
         "A model without a record has had no evidence imported; the catalog itself is the registry, not this index. No model has a completed baseline unless its status says `complete`.", "",
         "| Metric | Count |", "|---|---:|", f"| Canonical COOLPIX models in the registry | {n} |",
         f"| Models with imported evidence | {len(recs)} |", f"| Models with no evidence imported | {n - len(recs)} |",
         f"| Records with status partial | {sum(1 for r in recs.values() if r['status'] == 'partial')} |",
         f"| Records with status complete | {sum(1 for r in recs.values() if r['status'] == 'complete')} |",
         f"| Schema fields | {len(keys)} |", ""]
    if recs:
        L += ["| Project ID | Canonical model | Status | Populated fields | Record |", "|---|---|---|---:|---|"]
        for pid, r in sorted(recs.items()):
            L.append(f"| {pid} | {r['canonical_model']} | {r['status']} | {len(populated_fields(r))} | [page](pages/{pid}.md) |")
    else:
        L.append("No evidence has been imported yet.")
    return "\n".join(L) + "\n"


def build_progress(maps, recs, keys, old, imports=None):
    pg = copy.deepcopy(old) if old else {"batches": []}
    pg["manifest_version"] = 2
    pg["records"] = {pid: {"populated_fields": len(populated_fields(r)), "status": r["status"],
                           "unknown_entries": sum(1 for f in r["facts"] if f["value"] == UNKNOWN)} for pid, r in sorted(recs.items())}
    n = len(maps.canon)
    pg["summary"] = {"canonical_models": n, "complete": sum(1 for r in recs.values() if r["status"] == "complete"),
                     "no_evidence_imported": n - len(recs), "partial": sum(1 for r in recs.values() if r["status"] == "partial"),
                     "with_evidence_records": len(recs)}
    pg["imports"] = sorted(imports if imports is not None else pg.get("imports", []), key=lambda i: (i["package_id"], i["package_sha256"]))
    return pg


def load_progress():
    return json.loads(PROGRESS.read_text(encoding="utf-8")) if PROGRESS.exists() else None


def expected_outputs(maps, schema, keys, recs, imports=None):
    out = {DATA / f"{pid}.json": dump(r) for pid, r in recs.items()}
    out.update({PAGES / f"{pid}.md": render_record(r, schema) for pid, r in recs.items()})
    out[SPEC / "INDEX.md"] = render_index(maps, recs, keys)
    out[PROGRESS] = dump(build_progress(maps, recs, keys, load_progress(), imports))
    return out


def stale_files():
    return [p for p in PAGES.glob("*.md") if p.stem not in {q.stem for q in DATA.glob("*.json")}] if PAGES.exists() else []


def atomic_write(files):
    """Write every file via a temp file in its own directory, then os.replace each."""
    temps = []
    try:
        for path, text in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".part")
            temps.append((tmp, path))
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        for tmp, path in temps:
            os.replace(tmp, path)
        temps = []
    finally:
        for tmp, _ in temps:
            if os.path.exists(tmp):
                os.unlink(tmp)


def differing(files):
    return {p: t for p, t in files.items() if not p.exists() or p.read_text(encoding="utf-8") != t}


# ----------------------------------------------------------------- commands

def cmd_generate():
    maps, (schema, keys), recs = Maps(), load_schema(), load_records()
    out = expected_outputs(maps, schema, keys, {pid: finalize(r, keys) for pid, r in recs.items()})
    atomic_write(differing(out))
    for p in stale_files():
        p.unlink()
    print(f"generated {len(out)} files for {len(recs)} evidence record(s)")
    return 0


def cmd_check():
    maps, (schema, keys), recs = Maps(), load_schema(), load_records()
    out = expected_outputs(maps, schema, keys, {pid: finalize(r, keys) for pid, r in recs.items()})
    bad = [str(p.relative_to(ROOT)) for p in differing(out)] + [str(p.relative_to(ROOT)) for p in stale_files()]
    for b in bad:
        print("STALE/EXTRA:", b)
    print("generated output is stale" if bad else "generated output is up to date")
    return 1 if bad else 0


def git_lines(args):
    try:
        res = subprocess.run(["git", "-C", str(ROOT)] + args, capture_output=True, text=True)
    except (FileNotFoundError, OSError) as ex:
        raise RuntimeError(f"git unavailable: {ex}")
    if res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {res.stderr.strip()}")
    return [x for x in res.stdout.split("\n") if x]


def protection_problems(base="origin/main"):
    """Errors for protected research edits and proprietary assets. Fails (never skips) if git or the base ref is unavailable."""
    try:
        git_lines(["rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"])
        changed = git_lines(["diff", "--name-only", f"{base}...HEAD"])
        added = git_lines(["diff", "--name-only", "--diff-filter=d", f"{base}...HEAD"])
        status = git_lines(["status", "--porcelain", "--untracked-files=all"])
    except RuntimeError as ex:
        return [f"protected-path check could not run (failing closed): {ex}"]
    paths = set(changed)
    for l in status:
        paths.update(x.strip() for x in l[3:].split(" -> "))
    errs = []
    for n in sorted(paths):
        if n.startswith(PROTECTED):
            errs.append(f"protected research path changed: {n}")
    for n in sorted(set(added) | {x for x in paths if (ROOT / x).exists()}):
        if (n.startswith("firmware/") or n.lower().endswith(FORBIDDEN_SUFFIXES)) and n != ALLOWED_ASSET:
            errs.append(f"possible proprietary asset in change set: {n}")
    return errs


def cmd_validate(base="origin/main", skip_git=False):
    maps, errors = Maps(), []
    schema, keys = load_schema()
    errors += schema_problems(schema, keys)
    recs = load_records()
    if DATA.exists():
        for p in DATA.iterdir():
            if p.suffix != ".json" or p.stem not in maps.by_pid:
                errors.append(f"unexpected file in data/: {p.name}")
    for pid, rec in recs.items():
        errors += validate_record(rec, maps, schema, keys)
        if (DATA / f"{pid}.json").read_text(encoding="utf-8") != dump(rec):
            errors.append(f"{pid}: data file is not canonical JSON (run generate)")
    pg = load_progress()
    if pg is None:
        errors.append("progress.json missing")
    else:
        ref = build_progress(maps, recs, keys, pg)
        for k in ("records", "summary"):
            if pg.get(k) != ref[k]:
                errors.append(f"progress.json '{k}' is inconsistent with data records (run generate)")
        for b in pg.get("batches", []):
            if b.get("status") not in BATCH_STATUSES:
                errors.append(f"progress batch {b.get('id')}: bad status {b.get('status')!r}")
            for pid in b.get("models", []):
                if pid not in maps.by_pid:
                    errors.append(f"progress batch {b.get('id')} references non-canonical project id {pid}")
        for i in pg.get("imports", []):
            for pid in i.get("models", []):
                if pid not in recs:
                    errors.append(f"progress import {i.get('package_id')} lists model without a record: {pid}")
    out = expected_outputs(maps, schema, keys, recs, pg.get("imports") if pg else None)
    errors += [f"stale generated file {p.relative_to(ROOT)}" for p in differing(out)]
    errors += [f"stale generated file {p.relative_to(ROOT)}" for p in stale_files()]
    models_dir = ROOT / "models"
    if models_dir.exists():
        research = {r["Project identifier"] for r in maps.canon.values() if r["Research record exists"] == "Yes"}
        for d in sorted(models_dir.iterdir()):
            if d.is_dir() and d.name not in research:
                errors.append(f"D-12: models/{d.name}/ exists without a registry research record")
    if not skip_git:
        errors += protection_problems(base)
    for er in errors:
        print("ERROR:", er)
    print(f"validated {len(recs)} evidence record(s); {len(errors)} error(s)")
    return 1 if errors else 0


def cmd_template(model):
    maps, (schema, keys) = Maps(), load_schema()
    ident = maps.by_pid.get(model.lower()) or (model if model in maps.canon else None)
    if ident is None:
        print(f"ERROR: '{model}' is not a canonical project id or canonical model", file=sys.stderr)
        return 1
    pkg = {"package_version": 1, "package_id": f"template-{maps.canon[ident]['Project identifier']}", "evidence": [
        {"canonical_model": ident, "product_identity": ident, "field": k, "value": None,
         "unit": (schema["field_types"][k].get("units") or [None])[0], "region": UNSPECIFIED, "variant": UNSPECIFIED,
         "measurement_conditions": UNSPECIFIED,
         "source": {"url": None, "title": None, "source_type": None, "date_verified": None, "locator": None},
         "evidence_status": None, "note": None} for k in keys]}
    sys.stdout.write(dump(pkg))
    return 0


def cmd_import(path, dry_run=False, report_path=None):
    maps, (schema, keys) = Maps(), load_schema()
    report = {"dry_run": dry_run, "errors": [], "models": [], "package": Path(path).name, "package_sha256": None, "result": "rejected"}

    def finish(code):
        text = dump(report)
        sys.stdout.write(text)
        if report_path:
            Path(report_path).write_text(text, encoding="utf-8", newline="\n")
        return code

    try:
        raw = Path(path).read_bytes()
        pkg = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as ex:
        report["errors"].append(f"cannot read package: {ex}")
        return finish(1)
    canon_pkg = dict(pkg, evidence=sorted(pkg["evidence"], key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False))) if isinstance(pkg, dict) and isinstance(pkg.get("evidence"), list) else pkg
    report["package_sha256"] = hashlib.sha256(json.dumps(canon_pkg, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
    items, errs = validate_package(pkg, maps, schema)
    if errs:
        report["errors"] = errs
        return finish(1)
    existing = load_records()
    by_model = {}
    for it in items:
        by_model.setdefault(maps.canon[it["canonical_model"]]["Project identifier"], []).append(it)
    new_recs, stopped, written, any_conflict = dict(existing), [], [], False
    for pid in sorted(by_model):
        ident = maps.by_pid[pid]
        merged, rep = merge_model(existing.get(pid) or build_skeleton(maps, ident), by_model[pid])
        entry = {"added": rep["added"], "canonical_model": ident, "conflicts": rep["conflicts"], "corroborations": rep["corroborations"],
                 "duplicates": rep["duplicates"], "project_id": pid, "unknown_ignored": rep["unknown_ignored"], "unknown_superseded": rep["unknown_superseded"]}
        if merged is None:
            entry["result"] = "stopped_conflict"
            stopped.append(pid)
            any_conflict = True
        elif pid not in existing and not populated_fields(merged):
            entry["result"] = "skipped_only_unknown"
        else:
            merged = finalize(merged, keys)
            problems = validate_record(merged, maps, schema, keys)
            if problems:
                report["errors"] += problems
                return finish(1)
            entry["result"] = "unchanged" if existing.get(pid) == merged else "written"
            new_recs[pid] = merged
            written.append(pid)
        report["models"].append(entry)
    pg = load_progress() or {"batches": []}
    imports = [i for i in pg.get("imports", []) if i["package_sha256"] != report["package_sha256"]]
    imports.append({"models": sorted(written), "package_id": pkg["package_id"], "package_sha256": report["package_sha256"], "stopped_models": sorted(stopped)})
    out = expected_outputs(maps, schema, keys, new_recs, imports)
    changes = differing(out)
    report["result"] = "stopped_conflict" if any_conflict else ("no_change" if not changes else "imported")
    report["files_changed"] = sorted(str(p.relative_to(ROOT)) for p in changes)
    if not dry_run:
        atomic_write(changes)
    return finish(3 if any_conflict else 0)


def main(argv):
    ap = argparse.ArgumentParser(prog="catalog_specs.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    imp = sub.add_parser("import")
    imp.add_argument("package")
    imp.add_argument("--dry-run", action="store_true")
    imp.add_argument("--report")
    sub.add_parser("generate")
    sub.add_parser("check")
    val = sub.add_parser("validate")
    val.add_argument("--base", default="origin/main")
    tpl = sub.add_parser("template")
    tpl.add_argument("model")
    try:
        a = ap.parse_args(argv[1:])
    except SystemExit as ex:
        return 2 if ex.code else 0
    if a.cmd == "import":
        return cmd_import(a.package, a.dry_run, a.report)
    if a.cmd == "generate":
        return cmd_generate()
    if a.cmd == "check":
        return cmd_check()
    if a.cmd == "validate":
        return cmd_validate(a.base)
    return cmd_template(a.model)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
