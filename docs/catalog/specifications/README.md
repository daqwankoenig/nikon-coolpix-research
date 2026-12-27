# Official specification baseline (catalog layer)

A separate, catalog-only layer holding one official-Nikon-specification record per canonical COOLPIX model in [`docs/standards/model-registry.md`](../../standards/model-registry.md). It preserves D-12: no `models/<model>/` folders are created, and it implies no research commitment, firmware acquisition, or research ownership. Authoritative research records (`models/*/specifications.md` and others) are never duplicated or changed here; any apparent conflict is reported, not resolved.

## Layout

| Path | Purpose |
|---|---|
| `schema.json` | Field groups and stable keys (source of truth for the schema). |
| `data/<project-id>.json` | Evidence-backed record, created only by `import`. Absent until evidence exists. |
| `pages/<project-id>.md` | Generated Markdown for each record. Do not edit. |
| `INDEX.md` | Generated index and counts. Do not edit. |
| `progress.json` | Batch plan and retrieval log (manual), plus derived `records`/`summary` and an `imports` log. |
| `../../../common/tools/catalog_specs.py` | `import`, `generate`, `validate`, `check`, `template` (Python standard library only). |
| `../../../common/tools/tests/` | Unit tests (`python3 -m unittest discover -s common/tools/tests`), using temporary fixtures and synthetic data only. |

The catalog is the registry, not this folder. A canonical model with no `data/` file is still in the catalog; it simply has no imported evidence. Records are never pre-created, and no model is considered to have a completed baseline unless its record says `status: complete` (all 68 fields populated).

Python was chosen over the PowerShell registry generator because it needs no new dependency; the registry Markdown remains the identity source of truth.

## Rules

- Values come only from Nikon-controlled sources (HTTPS, exact host or bounded subdomain of `NIKON_DOMAINS` in the tool; lookalikes, credentials, odd ports and bare homepages are rejected). Third-party sites, snippets, and AI answers are never evidence. A domain match is not proof the page was inspected, and the importer never marks evidence as independently verified.
- Unestablished values are `UNKNOWN`, never `not_supported`. UNKNOWN needs an explanatory note, is not counted as a populated fact, and cannot by itself create a record.
- Regional and variant differences are separate facts, never merged or inferred. Unspecified region is not worldwide; unspecified variant is not every variant.
- Conflicting values are reported, never overwritten or auto-resolved by source type.
- Alternate historical identities and approved variants appear inside their canonical record only; they get no separate record. Alternate identities cannot be used as `product_identity`.
- Keep distinct: effective vs total pixels, actual vs 35mm-equivalent focal length, optical vs digital zoom, still vs video resolution, body vs operational weight, announcement vs release date, official RAW support vs hypothetical unlocking, HDMI output vs clean HDMI output, manual focus vs focus peaking.
- Store source URLs and concise facts only: no Nikon manuals, images, firmware, updaters, or archived page captures.

## Evidence package (JSON, version 1)

Top level (exactly): `package_version` (1), `package_id` (`[A-Za-z0-9._-]{1,64}`), `evidence` (non-empty list). Each evidence item has these required keys; `note` is optional:

| Key | Rule |
|---|---|
| `canonical_model` | A canonical COOLPIX model in the registry (not a variant or alternate identity). |
| `product_identity` | The exact Nikon product: the canonical model or one of its approved variants. |
| `field` | One of the 68 keys in `schema.json`. |
| `value` | Typed per `field_types` (below), or `UNKNOWN`. |
| `unit` | Required for `decimal` fields (allowed units per field); otherwise `null`. |
| `region` | `UNSPECIFIED` or Nikon's own region label, verbatim. No controlled vocabulary yet. |
| `variant` | `UNSPECIFIED` when `product_identity` is the canonical model; otherwise equal to `product_identity`. |
| `source` | `url` (Nikon HTTPS), `title`, `source_type`, `date_verified` (ISO date, not future), `locator` (text or `UNKNOWN`). |
| `evidence_status` | See below. |
| `note` | Required for `UNKNOWN` and for `not_supported`; carries uncertainty/conflict notes. |

Source types (kind of Nikon source, not authenticity): `official_spec`, `official_manual`, `official_announcement`.

Evidence statuses: `source_reported` (transcribed from the cited Nikon source, not independently verified) and `cross_checked` (submitter asserts a second Nikon source agrees). `owner_approved` is reserved and rejected by the importer.

Value types: `decimal` (positive, no exponent, with unit), `range` (number or `{"min","max"}`, min <= max), `date` (ISO calendar date), `support` (`supported` / `not_supported`), `url` (Nikon HTTPS), `text` (single line, <= 500 characters). `null` values are rejected, so `template` output fails import until filled.

Synthetic example (**test data only, not a Nikon specification**):

```json
{
  "package_version": 1,
  "package_id": "synthetic-example",
  "evidence": [{
    "canonical_model": "COOLPIX P510",
    "product_identity": "COOLPIX P510",
    "field": "effective_megapixels",
    "value": "0.1",
    "unit": "MP",
    "region": "UNSPECIFIED",
    "variant": "UNSPECIFIED",
    "source": {
      "url": "https://www.nikon.com/synthetic/test-page",
      "title": "Synthetic test page",
      "source_type": "official_spec",
      "date_verified": "2025-01-01",
      "locator": "UNKNOWN"
    },
    "evidence_status": "source_reported"
  }]
}
```

## Commands

```
python3 common/tools/catalog_specs.py template "COOLPIX P510" > pkg.json   # empty skeleton (fails import until filled)
python3 common/tools/catalog_specs.py import pkg.json --dry-run            # validate and report, write nothing
python3 common/tools/catalog_specs.py import pkg.json [--report out.json]  # validate and merge
python3 common/tools/catalog_specs.py generate   # rebuild pages, INDEX.md, progress.json
python3 common/tools/catalog_specs.py validate   # schema, identity, provenance, progress, protected paths, assets
python3 common/tools/catalog_specs.py check      # generated output is current
python3 -m unittest discover -s common/tools/tests
```

## Import, duplicates and conflicts

Any invalid item rejects the whole package (exit 1, no writes). Valid packages merge per canonical model, keyed by (product identity, field, region, variant):

- Identical repeated evidence is a duplicate and adds nothing.
- The same value from a different source adds a corroborating source attribution.
- A different populated value is a structured conflict: the existing value is kept, both sources are reported, that model's import stops, unrelated models are still written, and the exit code is 3.
- Incoming `UNKNOWN` never replaces a populated fact; a populated value supersedes an `UNKNOWN`.
- Output JSON is deterministic (sorted keys, canonical ordering, LF). Files are written via temp file and `os.replace`; multi-file writes are not transactional as a set. A JSON import report is printed.

## Progress tracking

`progress.json` keeps the manual `batches` (e.g. B1: P500, P510, P520, S6300) and retrieval log; `records`, `summary` and `imports` are derived by the tool and checked by `validate`.

## B1 evidence workflow

Research Chat prepares a package from Nikon sources, then: `import --dry-run`, review the report, `import`, `generate`, `validate`, `check`, commit. Records for P500/P510/P520/S6300 live here only; `models/*` research files are never touched.

## Known limitations

- Region identifiers have no controlled vocabulary; evidence-status vocabulary and `nikon-image.com` as a Nikon domain await Product/Spec confirmation.
- Import cannot verify that a source was actually read or that a locator is correct.
- Nikon hosts were unreachable from the cloud environment, so no specification data has been imported.
