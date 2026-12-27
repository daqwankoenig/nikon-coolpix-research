# Official specification baseline (catalog layer)

A separate, catalog-only layer holding one official-Nikon-specification record per canonical COOLPIX model in [`docs/standards/model-registry.md`](../../standards/model-registry.md). It preserves D-12: no `models/<model>/` folders are created, and it implies no research commitment, firmware acquisition, or research ownership. Authoritative research records (`models/*/specifications.md` and others) are never duplicated or changed here; any apparent conflict is reported, not resolved.

## Layout

| Path | Purpose |
|---|---|
| `schema.json` | Field groups and stable keys (source of truth for the schema). |
| `data/<project-id>.json` | Hand/parser-maintained source record per canonical model. |
| `pages/<project-id>.md` | Generated Markdown for each record. Do not edit. |
| `INDEX.md` | Generated index and counts. Do not edit. |
| `progress.json` | Resumable batch manifest and retrieval-attempt log. |
| `../../../common/tools/catalog_specs.py` | `init`, `generate`, `validate`, `check` (Python standard library only). |

Python was chosen over the existing PowerShell registry generator because no new dependency is needed and it runs in CI-less environments; the registry Markdown remains the identity source of truth.

## Rules

- Values come only from Nikon-controlled sources (see `NIKON_DOMAINS` in the tool). Third-party sites, snippets, and AI answers are never evidence.
- Every populated value cites source IDs. Every source records exact URL, Nikon source family, title, `date_checked`, `retrieval` (`retrieved`, `redirected`, `inaccessible`), the fields it supports, and a section reference when available. Inaccessible sources support no fields. Two pages reproducing the same Nikon text are not independent corroboration.
- Unestablished values are `UNKNOWN` (the default for absent keys). UNKNOWN is not a negative finding.
- Regional or variant differences use separate entries with a `scope`; disagreeing values for one scope must be listed in `conflicts`, never silently resolved.
- E-prefixed historical names and approved variants appear inside their canonical record only; they get no separate specification record.
- Keep distinct: effective vs total pixels, actual vs 35mm-equivalent focal length, optical vs digital zoom, still vs video resolution, body vs operational weight, announcement vs release date, official RAW support vs hypothetical unlocking, HDMI output vs clean HDMI output, manual focus vs focus peaking.
- Store source URLs and concise facts only: no Nikon manuals, images, firmware, updaters, or archived page captures.

## Entry format

```json
"iso_range": {"value": "ISO 100-3200", "unit": "ISO", "scope": "all", "sources": ["S1"], "note": ""}
```

`fields[key]` may be one entry or a list of entries. A `complete` record must have an explicit entry (value or UNKNOWN with a note) for every schema field.

## Workflow

```
python3 common/tools/catalog_specs.py init       # create missing skeletons (never overwrites)
python3 common/tools/catalog_specs.py generate   # rebuild pages and index
python3 common/tools/catalog_specs.py validate   # schema, registry identity, provenance, protected paths
python3 common/tools/catalog_specs.py check      # generated output is current
```

## Current state

See [INDEX.md](INDEX.md). No specification values are populated yet: Nikon hosts were unreachable from the cloud environment on 2026-12-27 (see `progress.json`). Source-specific parsers should be added only after verifying them against retrieved Nikon pages.
