# Official specification baseline (catalog layer)

A separate, catalog-only layer holding official Nikon specification evidence for canonical COOLPIX models in [`docs/standards/model-registry.md`](../../standards/model-registry.md).

This layer preserves D-12: catalog-only cameras do not automatically receive `models/<model>/` research directories.

Catalog specification records do not imply:

- Active research.
- Firmware acquisition.
- Reverse engineering.
- Capability investigation.
- Research ownership.
- New model intake.

Authoritative research records (`models/*/specifications.md` and related files) are never duplicated or modified by this layer.

Any apparent conflict between official Nikon specifications and existing research records must be reported for review, not silently resolved.

## Layout

| Path | Purpose |
|---|---|
| `schema.json` | Specification field groups, stable keys, value types, units, and evidence classifications. |
| `data/<project-id>.json` | Evidence-backed canonical specification record, created only when populated evidence exists. |
| `pages/<project-id>.md` | Generated Markdown for each evidence-backed record. Do not edit manually. |
| `INDEX.md` | Generated specification index and coverage counts. Do not edit manually. |
| `progress.json` | Batch planning, retrieval history, derived coverage statistics, and import history. |
| `../../../common/tools/catalog_specs.py` | Specification import, generation, validation, checking, and template tooling. |
| `../../../common/tools/tests/` | Automated tests using temporary fixtures and synthetic evidence. |

The authoritative catalog is the model registry, not this specification directory.

A canonical model without a `data/` record remains part of the catalog. It simply has no imported specification evidence.

Records are not pre-created for every canonical model.

Partial evidence-backed records are permitted.

A specification record is considered complete only when all 68 defined specification fields are populated according to the current schema.

Completeness describes field coverage, not independent verification of every manufacturer claim.

The tooling uses Python's standard library and introduces no additional Python package dependencies.

The existing model registry remains the authoritative source for catalog identities.

## Rules

### Official Nikon evidence

Specification values must originate from Nikon-controlled sources.

Accepted source URLs must satisfy the tool's configured provenance-domain restrictions.

Requirements include:

- HTTPS.
- Approved Nikon hostnames or permitted subdomains.
- No deceptive lookalike domains.
- No embedded credentials.
- No unsupported ports.
- No bare homepage URLs used as detailed specification citations.

Third-party websites, search snippets, forums, retailer listings, reviews, and AI-generated answers cannot establish confirmed Nikon specifications.

Passing domain validation does not prove that a particular Nikon page was inspected.

The importer validates submitted evidence metadata but cannot independently establish the authenticity of every factual claim.

### Unknown information

Unestablished specification values must use:

`UNKNOWN`

Requirements:

- UNKNOWN requires an explanatory note.
- UNKNOWN does not mean unsupported.
- UNKNOWN does not establish feature absence.
- UNKNOWN does not count as a populated specification.
- UNKNOWN alone cannot create an evidence-backed record.

Use `not_supported` only when affirmative Nikon evidence establishes that a feature is unavailable for the applicable product.

Omission from a Nikon specification page or manual does not establish non-support.

A `not_supported` value requires a concise factual explanation and appropriate Nikon source attribution.

Substantial copyrighted quotations are not required.

### Catalog identities

Preserve the distinction among:

- Exact Nikon product identity.
- Canonical COOLPIX model.
- Alternate historical identity.
- Approved canonical/variant relationship.

Alternate historical identities do not receive separate specification records.

Approved variants remain associated with their canonical records.

Variant-specific specifications must be supported by applicable Nikon evidence.

Do not automatically apply canonical specifications to every variant.

The importer must not create new catalog identities.

### Regional applicability

Regional specifications must preserve Nikon's documented applicability.

Use:

- `UNSPECIFIED`, or
- An explicitly established Nikon market or regional designation.

Requirements:

- Preserve Nikon's original regional designation.
- Do not invent regional identifiers.
- Do not automatically equate similar regional names.
- Do not apply regional specifications globally.
- Do not infer hardware differences from regional naming alone.

`UNSPECIFIED` does not mean worldwide.

A comprehensive normalized region vocabulary has not been adopted.

### Important specification distinctions

Keep the following separate:

- Effective megapixels and total sensor pixels.
- Actual focal length and 35mm-equivalent focal length.
- Optical zoom and digital zoom.
- Maximum still-image resolution and maximum video resolution.
- Body weight and weight including battery or memory card.
- Announcement date and release date.
- Official manufacturer-supported RAW and hypothetical RAW unlocking.
- HDMI output and clean HDMI output.
- Manual focus and focus peaking.

Official stock specifications do not establish undocumented camera capabilities or firmware modification feasibility.

### Proprietary materials

Store source URLs and concise factual metadata only.

Do not commit:

- Nikon manuals or PDFs.
- Firmware files.
- Firmware updater packages.
- Nikon product photographs.
- Archived Nikon HTML captures.
- Proprietary Nikon binaries.
- Substantial copied Nikon-authored descriptive text.

## Evidence package (JSON, version 1)

Evidence packages are prepared by Research Chat and validated by the development tooling.

Research Chat is responsible for official Nikon source discovery, verification, extraction, and attribution.

Dev Chat is responsible for schema validation, importing, deterministic generation, testing, and repository integration coordination.

### Package structure

The top-level JSON object contains exactly:

| Key | Requirement |
|---|---|
| `package_version` | Must equal `1`. |
| `package_id` | Unique package identifier matching `[A-Za-z0-9._-]{1,64}`. |
| `evidence` | Non-empty list of specification evidence entries. |

### Evidence entry fields

| Key | Requirement |
|---|---|
| `canonical_model` | Existing canonical COOLPIX identity from the authoritative registry. |
| `product_identity` | Exact Nikon product identity, matching the canonical model or an approved variant. |
| `field` | One of the 68 specification keys in `schema.json`. |
| `value` | Field-specific typed value or `UNKNOWN`. |
| `unit` | Required for applicable numeric fields; otherwise `null`. |
| `region` | `UNSPECIFIED` or an established Nikon regional designation. |
| `variant` | `UNSPECIFIED` for canonical identity or the applicable approved variant identity. |
| `measurement_conditions` | Optional. Source-supported conditions or `UNSPECIFIED`. |
| `source` | Primary Nikon source metadata. |
| `cross_check_sources` | Optional list of additional Nikon sources used for documented cross-checking. |
| `evidence_status` | Approved evidence workflow status. |
| `note` | Optional generally; required for `UNKNOWN` and `not_supported`. |

### Source metadata

Each source object requires:

| Key | Requirement |
|---|---|
| `url` | Exact Nikon source URL using HTTPS. |
| `title` | Nikon source title or product-page title. |
| `source_type` | Approved Nikon source-type classification. |
| `date_verified` | Valid ISO calendar date, not in the future. |
| `locator` | Source section, page, table, or `UNKNOWN` when no stable locator exists. |

Do not invent source locators.

A source URL must identify the supporting material rather than merely the Nikon homepage.

### Source-type classification

Approved source types:

- `official_spec`
- `official_manual`
- `official_announcement`

These identify the type of Nikon publication.

Source type does not automatically establish factual correctness or resolve conflicting evidence.

### Evidence-status classification

Approved workflow statuses:

**`source_reported`**

A specification recorded from an identified Nikon-controlled source with sufficient provenance.

This does not mean the project independently verified the claim.

**`cross_checked`**

A specification compared against additional relevant Nikon evidence that supports the recorded value.

Requirements:

- Identify the primary Nikon source.
- Record supporting Nikon sources in `cross_check_sources`.
- Preserve the source references.
- Do not automatically assign cross_checked because multiple URLs exist.
- Do not assume multiple Nikon pages represent independent evidence streams.
- Do not interpret cross_checked as owner approval.

The importer validates the submitted cross-check references but cannot independently verify that the comparison was performed.

**`owner_approved`**

Reserved and inactive.

The importer must reject this status until Product/Spec establishes an approved authorization workflow.

Evidence workflow statuses remain separate from the project's research-evidence classifications.

### Value types and units

The schema defines field-specific validation.

Supported value types include:

| Type | Representation |
|---|---|
| `decimal` | Positive decimal value with an approved unit. |
| `range` | Positive number or object containing `min` and `max`, with an approved unit. |
| `pixel_count` | Decimal megapixels or exact positive integer pixels. |
| `date` | ISO calendar date (`YYYY-MM-DD`). |
| `support` | `supported`, `not_supported`, or `UNKNOWN`. |
| `url` | Valid approved Nikon HTTPS URL. |
| `text` | Single-line text, maximum 500 characters. |

For `pixel_count`:

- Use `MP` when Nikon reports megapixels.
- Use `pixels` when Nikon reports an exact integer pixel count.
- Preserve the original reported unit.
- Preserve reported precision.
- Do not convert rounded megapixel values into supposedly exact pixel counts.
- Do not substitute effective pixels for total pixels.

The importer rejects `null` factual values.

Generated templates intentionally contain unfilled values and cannot be imported until completed.

## Measurement conditions

Evidence package version 1 optionally accepts:

`measurement_conditions`

When omitted, the importer normalizes the value to:

`UNSPECIFIED`

This does not imply universal applicability.

### Requirements

- Measurement conditions must be supported by the cited Nikon source.
- Preserve Nikon's documented testing conditions.
- Do not invent measurement conditions.
- Use concise, source-supported text.
- Do not automatically equate different condition descriptions.
- Do not assume different descriptions establish physically different testing conditions.
- Preserve ambiguity for research review.

The importer validates the structure of measurement-condition values but cannot independently confirm that the cited Nikon source establishes those conditions.

### Conflict handling

Measurement conditions participate in specification fact identity.

Facts with different recorded measurement conditions are preserved separately.

Facts with matching measurement conditions and contradictory populated values are reported as conflicts.

`UNSPECIFIED` does not mean that a value applies to every possible measurement condition.

The importer does not independently determine whether differently described conditions are scientifically equivalent.

Stored specification records use schema version 3.

Evidence packages remain version 1.

Synthetic example:

```json
{
  "measurement_conditions": "Synthetic test condition A"
}
```

This is synthetic test data, not a Nikon specification.

## Synthetic evidence-package example

The following example demonstrates the package structure.

**All values and source references are synthetic test data. They are not verified Nikon specifications.**

```json
{
  "package_version": 1,
  "package_id": "synthetic-example",
  "evidence": [
    {
      "canonical_model": "COOLPIX P510",
      "product_identity": "COOLPIX P510",
      "field": "effective_megapixels",
      "value": "0.1",
      "unit": "MP",
      "region": "UNSPECIFIED",
      "variant": "UNSPECIFIED",
      "measurement_conditions": "UNSPECIFIED",
      "source": {
        "url": "https://www.nikon.com/synthetic/test-page",
        "title": "Synthetic test page",
        "source_type": "official_spec",
        "date_verified": "2025-01-01",
        "locator": "UNKNOWN"
      },
      "evidence_status": "source_reported"
    }
  ]
}
```

The example is intended to demonstrate structural validation only.

The importer does not retrieve the example URL or establish that the example represents an actual Nikon publication.

## Commands

Run commands from the repository root.

```powershell
python common/tools/catalog_specs.py template "COOLPIX P510"
```

Print an empty evidence-package template.

```powershell
python common/tools/catalog_specs.py import pkg.json --dry-run
```

Validate an evidence package and report the expected import behavior without writing specification records.

```powershell
python common/tools/catalog_specs.py import pkg.json --report out.json
```

Validate and import evidence, producing a structured report.

```powershell
python common/tools/catalog_specs.py generate
```

Regenerate specification pages, the index, and derived progress information.

```powershell
python common/tools/catalog_specs.py validate
```

Validate schema compatibility, identities, evidence records, provenance metadata, progress consistency, generated output, protected paths, and prohibited assets.

```powershell
python common/tools/catalog_specs.py check
```

Verify that generated output matches the expected deterministic output.

```powershell
python -m unittest discover -s common/tools/tests
```

Run the automated test suite.

## Import, duplicates, and conflicts

Invalid package structure or invalid evidence entries cause the entire package to be rejected.

The importer returns exit code `1` for validation failures.

Valid packages merge into canonical-model specification records.

Facts are identified using:

- Product identity.
- Specification field.
- Region.
- Variant.
- Measurement conditions.

### Duplicate evidence

Identical repeated evidence is treated as a duplicate.

Repeated imports must not create duplicate facts or source attributions.

### Additional source attribution

The same value supported by additional Nikon evidence may receive additional source attribution.

Adding a source does not automatically change an evidence status to `cross_checked`.

A documented cross-check must preserve the supporting source references.

### Conflicting evidence

Different populated values for matching fact identities produce structured conflicts.

Requirements:

- Preserve existing evidence.
- Do not silently overwrite verified values.
- Report conflicting values and their sources.
- Preserve applicable measurement conditions.
- Do not automatically resolve conflicts by source type or evidence status.

The current importer isolates conflicts at the canonical-model level.

When a model has an unresolved conflict:

- The affected model's import is stopped.
- Existing evidence for that model is preserved.
- Unrelated validated models may still be imported.
- The importer returns exit code `3`.

A partially successful import must not be reported as fully successful.

### UNKNOWN handling

Incoming UNKNOWN values never replace populated evidence.

A populated, properly sourced value may supersede an existing UNKNOWN entry.

UNKNOWN does not establish feature absence.

### Deterministic output

Generated JSON and Markdown use deterministic ordering and consistent formatting.

Files are written using temporary files and `os.replace`.

Individual file replacement is atomic where supported by the filesystem.

Multi-file imports are not transactional as a single operation.

The importer produces structured JSON reports describing the import results.

## Progress tracking

`progress.json` maintains:

- Manual batch definitions.
- Retrieval attempts and blockers.
- Derived specification-record coverage.
- Import history.

The tooling generates and validates the derived `records` and `summary` information.

The progress manifest does not independently establish that Nikon sources were successfully retrieved.

## B1 evidence workflow

Batch B1 remains the immediate documentation priority:

- COOLPIX P500
- COOLPIX P510
- COOLPIX P520
- COOLPIX S6300

Research Chat prepares structured evidence packages from verified Nikon-controlled sources.

The development workflow is:

1. Receive the evidence package.
2. Validate the package structure and provenance metadata.
3. Run a dry-run import.
4. Review the import report.
5. Resolve blocking evidence or identity issues through the appropriate department.
6. Import authorized evidence.
7. Generate specification documentation.
8. Run validation and automated tests.
9. Review repository changes.
10. Commit validated changes through the approved Git workflow.

This workflow does not itself authorize bulk ingestion or integration into `main`.

Existing research records remain protected:

- `models/p500/`
- `models/p510/`
- `models/p520/`
- `models/s6300/`

Catalog specifications must not overwrite these records or change adopted capability conclusions.

## Known limitations

- The importer validates source metadata but cannot independently verify that a Nikon page was inspected or that its factual content supports a submitted value.
- Regional applicability uses `UNSPECIFIED` or an explicitly established Nikon market/region designation. No comprehensive normalized regional vocabulary is currently adopted.
- Approved evidence statusesked`. `owner_approved` remains reserved and inactive.
- `nikon-image.com` remains unverified as a Nikon-controlled domain and is excluded from accepted provenance until ownership or control is established.
- An approved Nikon domain does not establish that every page on that domain was inspected.
- Different measurement-condition descriptions may represent equivalent real-world conditions. The importer preserves the distinction without independently resolving equivalence.
- Multi-file imports are not transactional as a single operation.
- The existing cloud Agent environment could not retrieve Nikon-controlled specification pages during the initial source-acquisition attempts.
- No official Nikon specification facts have been imported into the baseline as of the current development checkpoint.

## Integration status

The catalog-specification infrastructure is under development in PR #37.

Infrastructure validation does not establish completion of the Nikon specifications baseline.

No bulk Nikon specification ingestion is authorized at this checkpoint.

PR #37 must not be merged until Product/Spec explicitly approves integration.

No firmware reverse engineering, capability investigation, physical-camera activity, firmware modification, flashing, or new research intake is authorized by this specification-documentation workstream.