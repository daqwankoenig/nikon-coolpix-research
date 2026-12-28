"""Tests for common/tools/catalog_specs.py.

All data here is SYNTHETIC TEST DATA in temporary fixtures. Values are not Nikon
specifications. Run: python3 -m unittest discover -s common/tools/tests -v
"""
import contextlib
import copy
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
import catalog_specs as cs  # noqa: E402

URL = "https://www.nikon.com/synthetic-test/page-1"
P510, AW100, AW100S, E100, C100 = "COOLPIX P510", "COOLPIX AW100", "COOLPIX AW100s", "COOLPIX E100", "COOLPIX 100"


def source(**kw):
    s = {"url": URL, "title": "Synthetic test page", "source_type": "official_spec", "date_verified": "2020-01-02", "locator": "Table 1"}
    s.update(kw)
    return s


def item(**kw):
    i = {"canonical_model": P510, "product_identity": P510, "field": "effective_megapixels", "value": "1.23", "unit": "MP",
         "region": cs.UNSPECIFIED, "variant": cs.UNSPECIFIED, "source": source(), "evidence_status": "source_reported"}
    i.update(kw)
    return i


def package(*items, pid="synthetic-1"):
    return {"package_version": 1, "package_id": pid, "evidence": list(items) or [item()]}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="catspec-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for rel in ("docs/standards/model-registry.md", "docs/catalog/specifications/schema.json", "docs/catalog/specifications/progress.json"):
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / rel, dst)
        cs.configure(self.tmp)
        self.addCleanup(cs.configure, REPO)
        self.maps = cs.Maps()
        self.schema, self.keys = cs.load_schema()

    def run_import(self, pkg, *, raw=None, dry=False, name="pkg.json"):
        p = self.tmp / name
        p.write_text(raw if raw is not None else json.dumps(pkg), encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cs.cmd_import(str(p), dry)
        return code, json.loads(buf.getvalue())

    def errors_for(self, **kw):
        _, errs = cs.validate_package(package(item(**kw)), self.maps, self.schema)
        return errs

    def tree(self):
        return {str(p.relative_to(self.tmp)): p.read_bytes() for p in sorted((self.tmp / "docs/catalog/specifications").rglob("*")) if p.is_file()}

    @staticmethod
    def records_tree(tree):
        return {k: v for k, v in tree.items() if "/data/" in k or "/pages/" in k}

    def record(self, pid="p510"):
        return json.loads((cs.DATA / f"{pid}.json").read_text(encoding="utf-8"))


class PackageValidation(Base):
    def test_cross_checked_requires_supporting_source(self):
        evidence = item(evidence_status="cross_checked")
        _, errors = cs.validate_package(
            package(evidence),
            self.maps,
            self.schema
        )

        self.assertTrue(
            any(
                "cross_checked requires supporting Nikon sources" in error
                for error in errors
            ),
            errors
        )

    def test_cross_check_rejects_primary_url_with_different_metadata(self):
        primary = source()
        supporting = source(
            title="Different synthetic title",
            locator="Table 2"
        )
        evidence = item(
            source=primary,
            evidence_status="cross_checked",
            cross_check_sources=[supporting]
        )
        self.assertNotEqual(cs.source_id(primary), cs.source_id(supporting))

        _, errors = cs.validate_package(
            package(evidence),
            self.maps,
            self.schema
        )

        self.assertTrue(
            any("same URL as the primary source" in error for error in errors),
            errors
        )

    def test_cross_check_rejects_duplicate_supporting_urls(self):
        first_supporting = source(
            url="https://www.nikon.com/synthetic-test/supporting",
            title="First synthetic supporting source",
            locator="Table 2"
        )
        second_supporting = source(
            url="https://www.nikon.com/synthetic-test/supporting",
            title="Second synthetic supporting source",
            locator="Table 3"
        )
        evidence = item(
            source=source(
                url="https://www.nikon.com/synthetic-test/primary"
            ),
            evidence_status="cross_checked",
            cross_check_sources=[first_supporting, second_supporting]
        )
        self.assertNotEqual(
            cs.source_id(first_supporting),
            cs.source_id(second_supporting)
        )

        _, errors = cs.validate_package(
            package(evidence),
            self.maps,
            self.schema
        )

        self.assertTrue(
            any("duplicate cross-check source" in error for error in errors),
            errors
        )

    def test_valid_package(self):
        items, errs = cs.validate_package(package(), self.maps, self.schema)
        self.assertEqual(errs, [])
        self.assertEqual(items[0]["value"], "1.23")

    def test_invalid_json(self):
        code, rep = self.run_import(None, raw="{not json")
        self.assertEqual(code, 1)
        self.assertIn("cannot read package", rep["errors"][0])

    def test_missing_required_fields(self):
        i = item()
        del i["region"]
        _, errs = cs.validate_package(package(i), self.maps, self.schema)
        self.assertTrue(any("missing keys ['region']" in e for e in errs))
        _, errs = cs.validate_package({"package_version": 1}, self.maps, self.schema)
        self.assertTrue(errs)

    def test_invalid_canonical_identity(self):
        self.assertTrue(any("not a canonical catalog identity" in e for e in self.errors_for(canonical_model="COOLPIX Nope", product_identity="COOLPIX Nope")))

    def test_invalid_product_identity(self):
        self.assertTrue(any("not the canonical model or an approved variant" in e for e in self.errors_for(product_identity="COOLPIX P520")))

    def test_unsupported_variant(self):
        self.assertTrue(any("variant must be UNSPECIFIED" in e for e in self.errors_for(variant=AW100S)))
        self.assertTrue(any("not the canonical model or an approved variant" in e for e in self.errors_for(product_identity=AW100S, variant=AW100S)))
        self.assertTrue(any("variant must equal product_identity" in e for e in self.errors_for(canonical_model=AW100, product_identity=AW100S, variant=cs.UNSPECIFIED)))

    def test_alternate_identity_misuse(self):
        self.assertTrue(any("alternate historical identity" in e for e in self.errors_for(canonical_model=E100, product_identity=E100)))
        self.assertTrue(any("alternate historical identity" in e for e in self.errors_for(canonical_model=C100, product_identity=E100)))

    def test_variant_as_canonical_rejected(self):
        self.assertTrue(any("approved variant" in e for e in self.errors_for(canonical_model=AW100S, product_identity=AW100S, variant=AW100S)))

    def test_non_nikon_domain(self):
        self.assertTrue(any("not a Nikon-controlled domain" in e for e in self.errors_for(source=source(url="https://en.wikipedia.org/wiki/Nikon_Coolpix_P510"))))


    def test_unverified_nikon_image_domain_rejected(self):
        """Reject unverified Nikon-like provenance domains."""
        errors = self.errors_for(
            source=source(
                url="https://nikon-image.com/products/test"
            )
        )
        self.assertTrue(
            any("not a Nikon-controlled domain" in error for error in errors)
        )

    def test_lookalike_domains(self):
        for u in ("https://nikon.com.evil.example/a/b", "https://evilnikon.com/a/b", "https://www.nikon.com@evil.example/a/b",
                  "https://nikon-com.example/a/b", "https://www.nikon.com:8443/a/b", "https://wwｗ.nikon.com/a/b"):
            self.assertTrue(self.errors_for(source=source(url=u)), u)

    def test_legitimate_subdomain_accepted(self):
        for u in ("https://imaging.nikon.com/lineup/x/", "https://downloadcenter.nikonimglib.com/en/products/55/COOLPIX_P510.html"):
            self.assertEqual(self.errors_for(source=source(url=u)), [], u)

    def test_http_url(self):
        self.assertTrue(any("HTTPS" in e for e in self.errors_for(source=source(url="http://www.nikon.com/a/b"))))

    def test_bare_homepage(self):
        for u in ("https://www.nikon.com/", "https://imaging.nikon.com"):
            self.assertTrue(any("bare homepage" in e for e in self.errors_for(source=source(url=u))), u)

    def test_missing_source_title(self):
        s = source()
        del s["title"]
        self.assertTrue(self.errors_for(source=s))
        self.assertTrue(any("empty" in e for e in self.errors_for(source=source(title="  "))))

    def test_invalid_verification_date(self):
        for d in ("2020-13-01", "20200102", "2020-1-2", "2999-01-01", None):
            self.assertTrue(self.errors_for(source=source(date_verified=d)), d)

    def test_invalid_source_type(self):
        self.assertTrue(any("source_type" in e for e in self.errors_for(source=source(source_type="blog"))))
        self.assertEqual(sorted(self.schema["source_types"]), ["official_announcement", "official_manual", "official_spec"])
        for t in self.schema["source_types"]:
            self.assertEqual(self.errors_for(source=source(source_type=t)), [])

    def test_evidence_status(self):
        i = item()
        del i["evidence_status"]
        _, errs = cs.validate_package(package(i), self.maps, self.schema)
        self.assertTrue(errs)
        self.assertTrue(any("evidence_status must be one of" in e for e in self.errors_for(evidence_status="verified")))
        self.assertTrue(any("reserved" in e for e in self.errors_for(evidence_status="owner_approved")))

    def test_locator_required_but_unknown_allowed(self):
        self.assertTrue(any("locator is required" in e for e in self.errors_for(source=source(locator=""))))
        s = source()
        del s["locator"]
        self.assertTrue(self.errors_for(source=s))
        self.assertEqual(self.errors_for(source=source(locator=cs.UNKNOWN)), [])

    def test_typed_values(self):
        for v in ("abc", "-1", "0", "1e3", True, None, [1], "1,5", "01.5"):
            self.assertTrue(self.errors_for(value=v), v)
        self.assertTrue(any("not allowed" in e for e in self.errors_for(unit="g")))
        self.assertTrue(self.errors_for(unit=None))
        self.assertTrue(self.errors_for(field="announcement_date", value="1.23", unit=None))
        self.assertEqual(self.errors_for(field="announcement_date", value="2020-02-29", unit=None), [])
        self.assertTrue(self.errors_for(field="announcement_date", value="2021-02-29", unit=None))
        self.assertTrue(self.errors_for(field="sensor_type", value="text", unit="mm"))

    def test_ranges(self):
        ok = dict(field="focal_length_actual", unit="mm")
        self.assertEqual(self.errors_for(value={"min": "4.3", "max": "180"}, **ok), [])
        self.assertTrue(any("exceeds" in e for e in self.errors_for(value={"min": "200", "max": "10"}, **ok)))
        self.assertTrue(self.errors_for(value={"min": "1"}, **ok))
        self.assertTrue(self.errors_for(value={"min": "x", "max": "2"}, **ok))
        self.assertTrue(self.errors_for(value={"min": "1", "max": "2"}, field="focal_length_actual", unit="x"))

    def test_unsupported_field_key(self):
        self.assertTrue(any("unsupported field key" in e for e in self.errors_for(field="clean_hdmi")))

    def test_distinct_fields_keep_distinct_units(self):
        self.assertTrue(self.errors_for(field="weight_body", value="500", unit="mm"))
        self.assertEqual(self.errors_for(field="weight_body", value="500", unit="g"), [])
        self.assertEqual(self.errors_for(field="optical_zoom_ratio", value="42", unit="x"), [])

    def test_unknown_handling(self):
        self.assertEqual(self.errors_for(value=cs.UNKNOWN, unit=None, note="Nikon page does not state it"), [])
        self.assertTrue(any("requires an explanatory note" in e for e in self.errors_for(value=cs.UNKNOWN, unit=None)))
        self.assertTrue(self.errors_for(value=cs.UNKNOWN, unit="MP", note="x"))
        self.assertTrue(self.errors_for(field="sensor_type", value="unknown", unit=None))

    def test_not_supported_needs_note_and_support_vocabulary(self):
        self.assertTrue(any("not_supported requires a note" in e for e in self.errors_for(field="gps", value="not_supported", unit=None)))
        self.assertEqual(self.errors_for(field="gps", value="not_supported", unit=None, note="Quoted Nikon statement"), [])
        self.assertTrue(self.errors_for(field="gps", value="yes", unit=None))

    def test_region_vocabulary(self):
        self.assertEqual(self.errors_for(region="Region label as Nikon prints it"), [])
        self.assertTrue(self.errors_for(region=""))
        self.assertTrue(self.errors_for(region="a\nb"))
        self.assertTrue(self.errors_for(region=None))

    def test_template_fails_import(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(cs.cmd_template("p510"), 0)
        _, errs = cs.validate_package(json.loads(buf.getvalue()), self.maps, self.schema)
        self.assertTrue(errs)

    def test_invalid_evidence_rejects_whole_package_without_writes(self):
        before = self.tree()
        code, rep = self.run_import(package(item(), item(field="weight_body", value="x", unit="g")))
        self.assertEqual(code, 1)
        self.assertEqual(rep["result"], "rejected")
        self.assertEqual(before, self.tree())


class ImportBehavior(Base):
    def test_import_writes_record_pages_progress_and_validates(self):
        code, rep = self.run_import(package())
        self.assertEqual((code, rep["result"]), (0, "imported"))
        rec = self.record()
        self.assertEqual(rec["status"], "partial")
        self.assertEqual(rec["facts"][0]["value"], "1.23")
        self.assertEqual(rec["research_record"], "models/p510/")
        self.assertTrue((cs.PAGES / "p510.md").exists())
        pg = json.loads(cs.PROGRESS.read_text())
        self.assertEqual(pg["records"]["p510"]["populated_fields"], 1)
        self.assertEqual(pg["summary"]["with_evidence_records"], 1)
        self.assertEqual(pg["summary"]["canonical_models"], len(self.maps.canon))
        self.assertEqual(cs.validate_record(rec, self.maps, self.schema, self.keys), [])
        self.assertEqual(cs.cmd_check(), 0)

    def test_no_research_directory_created_for_catalog_only_model(self):
        code, _ = self.run_import(package(item(canonical_model="COOLPIX P5100", product_identity="COOLPIX P5100")))
        self.assertEqual(code, 0)
        self.assertFalse((self.tmp / "models").exists())
        self.assertIsNone(self.record("p5100")["research_record"])

    def test_dry_run_writes_nothing(self):
        before = self.tree()
        code, rep = self.run_import(package(), dry=True)
        self.assertEqual((code, rep["result"]), (0, "imported"))
        self.assertEqual(before, self.tree())

    def test_cross_check_sources_survive_import(self):
        supporting = source(
            url="https://www.nikon.com/synthetic-test/supporting",
            title="Synthetic supporting source",
            locator="Table 2"
        )

        evidence = item(
            evidence_status="cross_checked",
            cross_check_sources=[supporting]
        )

        code, report = self.run_import(package(evidence))

        self.assertEqual(code, 0, report)

        record = self.record()
        fact = record["facts"][0]
        attribution = fact["attributions"][0]

        self.assertEqual(
            attribution["evidence_status"],
            "cross_checked"
        )

        self.assertEqual(
            len(attribution["cross_check_sources"]),
            1
        )

        self.assertEqual(len(record["sources"]), 2)

        self.assertEqual(
            cs.validate_record(
                record, self.maps, self.schema, self.keys
            ),
            []
        )

        page = (cs.PAGES / "p510.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("cross-checked against:", page)

    def test_validate_record_reports_malformed_cross_check_sources(self):
        code, report = self.run_import(package())
        self.assertEqual((code, report["result"]), (0, "imported"))

        record = self.record()
        record["facts"][0]["attributions"][0]["cross_check_sources"] = [
            "synthetic-source-id",
            7
        ]

        errors = cs.validate_record(
            record, self.maps, self.schema, self.keys
        )

        self.assertTrue(
            any("cross-check source must be a string" in error for error in errors),
            errors
        )

    def test_same_primary_source_preserves_new_cross_check(self):
        self.run_import(package(item()))

        supporting = source(
            url="https://www.nikon.com/synthetic-test/additional",
            title="Additional synthetic source",
            locator="Table 3"
        )

        evidence = item(
            evidence_status="cross_checked",
            cross_check_sources=[supporting]
        )

        code, report = self.run_import(
            package(evidence, pid="synthetic-crosscheck-upgrade")
        )

        self.assertEqual(code, 0, report)

        record = self.record()
        fact = record["facts"][0]

        self.assertEqual(len(record["sources"]), 2)

        statuses = {
            attribution["evidence_status"]
            for attribution in fact["attributions"]
        }

        self.assertIn("source_reported", statuses)
        self.assertIn("cross_checked", statuses)

        self.assertTrue(
            any(
                attribution.get("cross_check_sources")
                for attribution in fact["attributions"]
            )
        )

    def test_repeated_cross_check_import_is_idempotent(self):
        self.run_import(package(item()))

        supporting = source(
            url="https://www.nikon.com/synthetic-test/repeated",
            title="Repeated synthetic supporting source",
            locator="Table 4"
        )

        evidence = item(
            evidence_status="cross_checked",
            cross_check_sources=[supporting]
        )

        pkg = package(
            evidence,
            pid="synthetic-crosscheck-repeat"
        )

        code, report = self.run_import(pkg)
        self.assertEqual(code, 0, report)

        first = self.tree()

        code, report = self.run_import(pkg)

        self.assertEqual(code, 0, report)
        self.assertEqual(report["result"], "no_change")
        self.assertEqual(first, self.tree())

        record = self.record()
        self.assertEqual(len(record["sources"]), 2)
        self.assertEqual(
            len(record["facts"][0]["attributions"]),
            2
        )

    def test_measurement_conditions_preserved(self):
        code, report = self.run_import(package(item(measurement_conditions="Synthetic condition A")))
        self.assertEqual(code, 0, report)
        rec = self.record()
        self.assertEqual(rec["facts"][0]["measurement_conditions"], "Synthetic condition A")
        self.assertEqual(cs.validate_record(rec, self.maps, self.schema, self.keys), [])
        self.assertIn("Synthetic condition A", (cs.PAGES / "p510.md").read_text(encoding="utf-8"))

    def test_distinct_measurement_conditions(self):
        a = item(value="1.23", measurement_conditions="Synthetic condition A")
        b = item(value="2.34", measurement_conditions="Synthetic condition B")
        code, report = self.run_import(package(a, b))
        self.assertEqual(code, 0, report)
        self.assertEqual(len(self.record()["facts"]), 2)

    def test_matching_measurement_conditions_conflict(self):
        a = item(value="1.23", measurement_conditions="Synthetic condition A")
        b = item(value="9.99", measurement_conditions="Synthetic condition A")
        self.assertEqual(self.run_import(package(a))[0], 0)
        code, report = self.run_import(package(b, pid="synthetic-condition-conflict"))
        self.assertEqual(code, 3, report)
        self.assertEqual(report["models"][0]["conflicts"][0]["measurement_conditions"], "Synthetic condition A")
        self.assertEqual(self.record()["facts"][0]["value"], "1.23")

    def test_duplicate_is_idempotent(self):
        self.run_import(package())
        first = self.tree()
        code, rep = self.run_import(package())
        self.assertEqual((code, rep["result"]), (0, "no_change"))
        self.assertEqual(rep["models"][0]["duplicates"], 1)
        self.assertEqual(first, self.tree())
        self.assertEqual(len(self.record()["facts"]), 1)

    def test_same_value_new_source_is_corroboration_not_duplicate(self):
        self.run_import(package())
        s2 = source(url="https://www.nikon.com/synthetic-test/page-2", source_type="official_manual", locator=cs.UNKNOWN)
        code, rep = self.run_import(package(item(source=s2), pid="synthetic-2"))
        self.assertEqual(code, 0)
        self.assertEqual(rep["models"][0]["corroborations"], 1)
        rec = self.record()
        self.assertEqual(len(rec["facts"]), 1)
        self.assertEqual(len(rec["facts"][0]["attributions"]), 2)
        self.assertEqual(len(rec["sources"]), 2)

    def test_numeric_normalization_makes_equal_values_duplicates(self):
        self.run_import(package())
        code, rep = self.run_import(package(item(value=1.230)))
        self.assertEqual((code, rep["models"][0]["duplicates"]), (0, 1))

    def test_conflict_preserves_existing_and_reports_both_sources(self):
        self.run_import(package())
        before = self.tree()
        s2 = source(url="https://www.nikon.com/synthetic-test/page-2", title="Other synthetic page")
        code, rep = self.run_import(package(item(value="9.99", source=s2), pid="synthetic-2"))
        self.assertEqual(code, 3)
        self.assertEqual(rep["result"], "stopped_conflict")
        c = rep["models"][0]["conflicts"][0]
        self.assertEqual((c["existing"]["value"], c["incoming"]["value"], c["field"]), ("1.23", "9.99", "effective_megapixels"))
        self.assertEqual(c["existing"]["sources"][0]["url"], URL)
        self.assertEqual(c["incoming"]["sources"][0]["url"], s2["url"])
        self.assertEqual(self.record()["facts"][0]["value"], "1.23")
        self.assertEqual(self.records_tree(before), self.records_tree(self.tree()))

    def test_conflict_does_not_use_source_type_to_choose(self):
        self.run_import(package(item(source=source(source_type="official_announcement"))))
        code, _ = self.run_import(package(item(value="2.00", source=source(url="https://www.nikon.com/synthetic-test/m", source_type="official_manual"))))
        self.assertEqual(code, 3)
        self.assertEqual(self.record()["facts"][0]["value"], "1.23")

    def test_conflict_stops_affected_model_but_writes_unrelated_model(self):
        self.run_import(package())
        other = item(canonical_model="COOLPIX P5100", product_identity="COOLPIX P5100", value="3.21")
        code, rep = self.run_import(package(item(value="9.99"), other, pid="synthetic-3"))
        self.assertEqual(code, 3)
        results = {m["project_id"]: m["result"] for m in rep["models"]}
        self.assertEqual(results, {"p510": "stopped_conflict", "p5100": "written"})
        self.assertEqual(self.record()["facts"][0]["value"], "1.23")
        self.assertEqual(self.record("p5100")["facts"][0]["value"], "3.21")
        self.assertEqual(cs.cmd_check(), 0)

    def test_conflict_within_one_package(self):
        before = self.tree()
        code, rep = self.run_import(package(item(value="1.23"), item(value="4.56", source=source(url="https://www.nikon.com/synthetic-test/b"))))
        self.assertEqual(code, 3)
        self.assertFalse((cs.DATA / "p510.json").exists())
        self.assertEqual(self.records_tree(before), self.records_tree(self.tree()))

    def test_conflict_detection_ignores_note_text(self):
        self.run_import(package(item(note="effective_megapixels disagreement noted elsewhere")))
        code, _ = self.run_import(package(item(value="7.00")))
        self.assertEqual(code, 3)

    def test_regional_differences_are_separate_facts(self):
        code, _ = self.run_import(package(item(region="Synthetic Region A"), item(value="2.34", region="Synthetic Region B"), item(value="5.55")))
        self.assertEqual(code, 0)
        self.assertEqual(len(self.record()["facts"]), 3)

    def test_variant_differences_are_separate_facts_and_not_inherited(self):
        a = item(canonical_model=AW100, product_identity=AW100)
        b = item(canonical_model=AW100, product_identity=AW100S, variant=AW100S, value="2.34")
        code, _ = self.run_import(package(a, b))
        self.assertEqual(code, 0)
        facts = self.record("aw100")["facts"]
        self.assertEqual(sorted((f["variant"], f["value"]) for f in facts), [(AW100S, "2.34"), (cs.UNSPECIFIED, "1.23")])
        self.assertEqual(cs.validate_record(self.record("aw100"), self.maps, self.schema, self.keys), [])

    def test_unknown_only_does_not_create_record(self):
        code, rep = self.run_import(package(item(value=cs.UNKNOWN, unit=None, note="Not stated on the cited page")))
        self.assertEqual(code, 0)
        self.assertEqual(rep["models"][0]["result"], "skipped_only_unknown")
        self.assertFalse((cs.DATA / "p510.json").exists())

    def test_unknown_not_counted_and_never_overwrites_or_negates(self):
        self.run_import(package(item(), item(field="sensor_type", value=cs.UNKNOWN, unit=None, note="Page silent")))
        rec = self.record()
        self.assertEqual(len(rec["facts"]), 2)
        self.assertEqual(json.loads(cs.PROGRESS.read_text())["records"]["p510"], {"populated_fields": 1, "status": "partial", "unknown_entries": 1})
        code, rep = self.run_import(package(item(value=cs.UNKNOWN, unit=None, note="Different note")))
        self.assertEqual((code, rep["models"][0]["unknown_ignored"]), (0, 1))
        self.assertEqual(self.record()["facts"][0]["value"], "1.23")

    def test_unknown_can_be_superseded_by_sourced_fact(self):
        self.run_import(package(item(), item(field="sensor_type", value=cs.UNKNOWN, unit=None, note="Page silent")))
        code, rep = self.run_import(package(item(field="sensor_type", value="Synthetic sensor", unit=None, source=source(url="https://www.nikon.com/synthetic-test/c"))))
        self.assertEqual((code, rep["models"][0]["unknown_superseded"]), (0, 1))
        self.assertEqual(cs.validate_record(self.record(), self.maps, self.schema, self.keys), [])

    def test_non_destructive_existing_facts_survive_unrelated_import(self):
        self.run_import(package())
        self.run_import(package(item(field="weight_body", value="555", unit="g"), pid="synthetic-2"))
        values = {f["field"]: f["value"] for f in self.record()["facts"]}
        self.assertEqual(values, {"effective_megapixels": "1.23", "weight_body": "555"})

    def test_deterministic_output_regardless_of_item_order(self):
        items = [item(), item(field="weight_body", value="555", unit="g"), item(field="sensor_type", value="Synthetic", unit=None, source=source(url="https://www.nikon.com/synthetic-test/z"))]
        self.run_import(package(*items))
        first = self.tree()
        shutil.rmtree(self.tmp / "docs/catalog/specifications/data")
        shutil.rmtree(self.tmp / "docs/catalog/specifications/pages")
        shutil.copy(REPO / "docs/catalog/specifications/progress.json", cs.PROGRESS)
        self.run_import(package(*reversed(items)))
        self.assertEqual(first, self.tree())

    def test_generate_twice_changes_nothing(self):
        self.run_import(package())
        self.assertEqual(cs.cmd_generate(), 0)
        once = self.tree()
        self.assertEqual(cs.cmd_generate(), 0)
        self.assertEqual(once, self.tree())
        generated = [b for k, b in once.items() if "/data/" in k or "/pages/" in k or k.endswith("INDEX.md")]
        self.assertTrue(generated and all(b.endswith(b"\n") and b"\r" not in b for b in generated))

    def test_no_temp_files_left_behind(self):
        self.run_import(package())
        self.assertEqual([p for p in cs.SPEC.rglob("*") if p.name.startswith(".tmp-")], [])

    def test_stale_pages_removed_by_generate(self):
        self.run_import(package())
        (cs.PAGES / "p999.md").write_text("stale")
        self.assertEqual(cs.cmd_check(), 1)
        cs.cmd_generate()
        self.assertFalse((cs.PAGES / "p999.md").exists())


class ValidatorBehavior(Base):
    def validate(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cs.cmd_validate(skip_git=True)
        return code, buf.getvalue()

    def test_empty_catalog_is_valid_and_complete_in_registry(self):
        self.assertEqual(cs.cmd_generate(), 0)
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertGreater(len(self.maps.canon), 200)
        self.assertIn("Models with no evidence imported", (cs.SPEC / "INDEX.md").read_text())

    def test_progress_consistency_detected(self):
        self.run_import(package())
        pg = json.loads(cs.PROGRESS.read_text())
        pg["records"]["p510"]["populated_fields"] = 9
        cs.PROGRESS.write_text(json.dumps(pg))
        code, out = self.validate()
        self.assertEqual(code, 1)
        self.assertIn("inconsistent", out)

    def test_progress_batch_must_reference_canonical_ids(self):
        pg = json.loads(cs.PROGRESS.read_text())
        pg["batches"][0]["models"].append("nonexistent")
        cs.PROGRESS.write_text(json.dumps(pg))
        self.assertIn("non-canonical project id", self.validate()[1])

    def test_validator_rejects_tampered_records(self):
        self.run_import(package())
        base = self.record()
        cases = {
            "non-nikon url": lambda r: r["sources"][0].update(url="https://example.com/spec/page"),
            "missing title": lambda r: r["sources"][0].pop("title"),
            "bad unit": lambda r: r["facts"][0].update(unit="g"),
            "bad value": lambda r: r["facts"][0].update(value="abc"),
            "bad evidence status": lambda r: r["facts"][0]["attributions"][0].update(evidence_status="verified"),
            "unknown field": lambda r: r["facts"][0].update(field="bogus"),
            "alternate identity": lambda r: r["facts"][0].update(product_identity=E100),
            "variant mismatch": lambda r: r["facts"][0].update(variant=AW100S),
            "identity changed": lambda r: r.update(canonical_model="COOLPIX P520"),
            "no populated facts": lambda r: r["facts"][0].update(value=cs.UNKNOWN, unit=None, note="x"),
            "dangling source": lambda r: r["facts"][0]["attributions"][0].update(source="src-missing"),
        }
        for name, mutate in cases.items():
            rec = copy.deepcopy(base)
            mutate(rec)
            self.assertTrue(cs.validate_record(rec, self.maps, self.schema, self.keys), name)

    def test_noncanonical_data_file_detected(self):
        self.run_import(package())
        p = cs.DATA / "p510.json"
        p.write_text(json.dumps(json.loads(p.read_text())))
        self.assertEqual(self.validate()[0], 1)

    def test_d12_research_directory_for_catalog_only_model_detected(self):
        (self.tmp / "models" / "p5100").mkdir(parents=True)
        self.assertIn("D-12", self.validate()[1])


class ProtectedPaths(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="catspec-git-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        cs.configure(self.tmp)
        self.addCleanup(cs.configure, REPO)
        self.git("init", "-q", "-b", "main")
        (self.tmp / "models/p510").mkdir(parents=True)
        (self.tmp / "models/p510/notes.md").write_text("original\n")
        self.git("add", "-A")
        self.git("-c", "commit.gpgsign=false", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "base")
        self.git("branch", "base")

    def git(self, *a):
        subprocess.run(["git", "-C", str(self.tmp)] + list(a), check=True, capture_output=True)

    def test_clean_tree_passes(self):
        self.assertEqual(cs.protection_problems("base"), [])

    def test_uncommitted_protected_edit_detected(self):
        (self.tmp / "models/p510/notes.md").write_text("changed\n")
        self.assertTrue(any("protected research path changed" in e for e in cs.protection_problems("base")))

    def test_committed_protected_edit_detected(self):
        (self.tmp / "models/p510/notes.md").write_text("changed\n")
        self.git("add", "-A")
        self.git("-c", "commit.gpgsign=false", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "edit")
        self.assertTrue(any("models/p510/notes.md" in e for e in cs.protection_problems("base")))

    def test_untracked_protected_file_detected(self):
        (self.tmp / "models/p510/new.md").write_text("x")
        self.assertTrue(cs.protection_problems("base"))

    def test_proprietary_asset_detected(self):
        (self.tmp / "manual.pdf").write_text("x")
        self.assertTrue(any("proprietary asset" in e for e in cs.protection_problems("base")))

    def test_missing_base_ref_fails_closed(self):
        errs = cs.protection_problems("origin/does-not-exist")
        self.assertTrue(errs and "failing closed" in errs[0])

    def test_non_repository_fails_closed(self):
        other = Path(tempfile.mkdtemp(prefix="catspec-nogit-"))
        self.addCleanup(shutil.rmtree, other, True)
        cs.configure(other)
        errs = cs.protection_problems("base")
        self.assertTrue(errs and "failing closed" in errs[0])

class PixelCountValidation(unittest.TestCase):
    """Validate total sensor pixel counts using synthetic test data."""

    def setUp(self):
        self.spec = {
            "type": "pixel_count",
            "units": ["MP", "pixels"],
        }

    def test_decimal_megapixels(self):
        result = cs.normalize_value(self.spec, "16.2", "MP", None)
        self.assertEqual(result, ("16.2", "MP"))

    def test_exact_integer_pixels(self):
        result = cs.normalize_value(
            self.spec, 16000000, "pixels", None
        )
        self.assertEqual(result, ("16000000", "pixels"))

    def test_integer_pixel_string(self):
        result = cs.normalize_value(
            self.spec, "16000000", "pixels", None
        )
        self.assertEqual(result, ("16000000", "pixels"))

    def test_fractional_pixels_rejected(self):
        with self.assertRaises(ValueError):
            cs.normalize_value(
                self.spec, "16000000.5", "pixels", None
            )

    def test_zero_pixels_rejected(self):
        with self.assertRaises(ValueError):
            cs.normalize_value(self.spec, 0, "pixels", None)

    def test_negative_pixels_rejected(self):
        with self.assertRaises(ValueError):
            cs.normalize_value(self.spec, -100, "pixels", None)

    def test_boolean_pixels_rejected(self):
        with self.assertRaises(ValueError):
            cs.normalize_value(self.spec, True, "pixels", None)

    def test_invalid_unit_rejected(self):
        with self.assertRaises(ValueError):
            cs.normalize_value(
                self.spec, 16.2, "megapixels", None
            )


if __name__ == "__main__":
    unittest.main()
