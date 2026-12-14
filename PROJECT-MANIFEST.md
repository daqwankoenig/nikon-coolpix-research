# Nikon COOLPIX Research Project Manifest

**Repository:** `nikon-coolpix-research` (public)
**Original inventory date:** 2026-11-20 (pre-migration, P510 only)
**Layout updated:** 2026-11-26 (multi-model layout)
**Purpose:** Preserve project-authored research, first-party captures, source, and integrity records for the Nikon COOLPIX models under study, while excluding third-party material that should not be republished.

Old file paths used before the 2026-11-26 layout change are mapped to their current locations in [docs/history/PATH-MAP.md](docs/history/PATH-MAP.md). The pre-restructure layout is preserved in the Git tag `p510-standalone-final`.

## Repository layout

| Location | Contents |
|---|---|
| `models/p500/` | P500 analysis, Ghidra text logs, checksums, and scripts. Used as reference-model evidence. Stock specifications in [specifications.md](models/p500/specifications.md). |
| `models/p510/` | P510 analysis (Phases 3-5), first-party captures, checksums, and scripts. Stock specifications in [specifications.md](models/p510/specifications.md). |
| `models/p520/` | P520 analysis and checksums. Stock specifications in [specifications.md](models/p520/specifications.md). |
| `models/s6300/` | S6300 intake and attributed contributor-history records; Research Pass 1, bounded Pass 2A, defensive checkpoint, concise evidence register, and coordinate reference. Static/documentary research is paused pending new evidence; execution-based Research Pass 2, D-31, and issue #29 remain open. |
| `comparisons/` | Cross-model comparison reports (P500/P520). |
| `common/` | Shared tool notes and automation, including the reproducible Download Center and Product History COOLPIX catalog generator; shared checksums (NX Studio); and shared reference-media analysis. |
| `docs/history/` | Historical records: privacy audit, migration hash manifest, path map. |
| `docs/standards/` | Shared research standards: [decisions](docs/standards/decisions.md), [capability vocabulary](docs/standards/capability-vocabulary.md), [goals](docs/standards/goals.md), [steps](docs/standards/steps.md), [model registry](docs/standards/model-registry.md), [model intake](docs/standards/model-intake.md), [milestones](docs/standards/milestones.md), [labels](docs/standards/labels.md), and [model research order](docs/standards/model-research-order.md). |
| `docs/assets/` | Project artwork (owner-created). |
| `docs/external-reviews.md` | Log of outside projects reviewed (D-42). |
| `firmware/` | **Local only, never committed.** Layout: `original/<MODEL>/`, `reference/<MODEL>/`, `extracted/<MODEL>/`, `modified/<MODEL>/`. |

## Models in this repository

| Model | Role | Summary of what is held |
|---|---|---|
| P500 | Reference model | Firmware container, section, payload, and Ghidra analysis notes; text logs from Ghidra runs; P500 reference hashes; `P500Phase5BTrace.java`. P500 findings are reference evidence only. |
| P510 | Primary research target | Phase 3-5 reports, known-facts and status records, PTP `GetDeviceInfo` capture and client source, board and component research, hashes. No authentic P510 firmware has been acquired. |
| P520 | Research target | Initial and payload analysis of the P520 updater; P520 reference hashes. Compared against P500 in `comparisons/`. |
| S6300 | Research target | Intake records, attributed issue #29 history, Research Pass 1, Pass 2A, defensive checkpoint, and candidate-payload checksum/provenance record. Candidate provenance remains partial; current static/documentary research is paused pending new evidence; D-31 remains open; no firmware binary is included. |

**Evidence rule:** findings are model-scoped. A conclusion about one model is only a hypothesis for another model until it is independently verified.

## Inventory summary

The pre-migration workspace inventory (2026-11-20) found **334 files**. Categories overlap where an artifact has multiple roles. Paths below use the current layout.

| Category | Inventory and preservation decision |
|---|---|
| Project documentation | Phase 1-5 reports, P510 known-facts/status reports, P500/P520 analysis notes, PTP/firmware research, tool records, `README.md`, and project rules. Intended for Git. |
| Source code | `models/p510/scripts/P510PTPGetDeviceInfo.c`, `models/p500/scripts/P500Phase5BTrace.java`, and `models/p510/scripts/Validate-P510PTPGetDeviceInfo.ps1`. Intended for Git; hardware access remains separately gated. |
| Scripts | The PowerShell validator and Java analysis script are project scripts under each model's `scripts/` folder. No third-party source tree is vendored. |
| P510 captured data | The 293-byte `models/p510/analysis/P510-GetDeviceInfo.raw.bin`, decoded DeviceInfo, and related transport/stdout/stderr records. First-party research capture; intended for Git. The raw PTP payload includes the camera's device serial field. The serial is a hardware identifier, not an authentication credential, and the project owner has decided to publish it knowingly. |
| Hash/manifest files | Eight existing records: `models/p500/checksums/` (2), `models/p510/checksums/` (4), `models/p520/checksums/` (1), and `common/checksums/` (1), plus the migration hash file in `docs/history/`. Existing hash values are preserved verbatim; new hash records do not rewrite historical manifests. Intended for Git. |
| Reference firmware | 11 P500/P520 updater and extracted firmware files. Reference-only and proprietary; excluded from Git. Keep local copies unchanged and preserve existing hashes/provenance. |
| Third-party source | No third-party source-code checkout or vendored library was found. Third-party code/tooling evaluations are project-authored notes (`common/tools/`); external source snapshots are not included. |
| Downloaded research images | 51 JPG research images: iFixit P510/P500 guide photographs and one seller-provided P510 board image. Excluded because reuse/redistribution rights are not established or are license-restricted. Existing image manifests and source records are retained. |
| Ghidra artifacts | 12 project database files and 99 runtime/cache/state files. Excluded as machine-specific generated state. The separate text logs in `models/p500/analysis/ghidra-logs/` and the analysis reports remain available for research context. |
| Temporary/generated files | 68 `.tmp` files, two compiled PTP executables in `build/`, extracted NX Studio PE content, and other local cache/build artifacts. Excluded; not deleted. |
| Secrets/sensitive data | The enhanced privacy audit (see `docs/history/GITHUB-PRIVACY-AUDIT.md`) replaced local WSL account-name and Windows profile-path username occurrences with `<LOCAL_USER>`. No password, token, API key, private-key block, authorization header, cookie/session credential, private email address, or Windows credential command was found in the repository-bound files at the time of the audit. The raw DeviceInfo serial is a device identifier, not an authentication credential; the raw capture is retained as first-party data. |
| Other | Empty `backups/`, `docs/`, and `tools/` directories at inventory time; root `.gitignore`; `README.md`; `.github/copilot-instructions.md`; ignored `build/` outputs. |

The audit scanned text files for credential patterns without printing matched values. The named WSL/USB setup reports were included. The audit did not treat project guidance mentioning passwords or credentials as evidence of a stored secret. Because files moved after the audit, the audit should be re-run against the new layout.

## Research areas to preserve

### P510

#### Phase 3 - PTP and physical capture

Phase 3 documents the USB identity/interface, PTP capability research, bounded client design/validation, and the single successful standard `GetDeviceInfo (0x1001)` exchange. The raw capture is 293 bytes, returned `PTP_OK (0x2001)`, transaction ID 1, and is accompanied by decoded and transport records. Only the documented operation was sent; unknown advertised values remain unresolved. Start with [P510-known-facts.md](models/p510/analysis/P510-known-facts.md), [Phase 3C DeviceInfo analysis](models/p510/analysis/P510-Phase3C6-DeviceInfo-analysis.md), and the [physical capture report](models/p510/analysis/P510-Phase3C5B-physical-GetDeviceInfo.md).

The raw capture is preserved unchanged and includes the camera's device serial field, which the project owner has accepted as public. Its SHA-256 is recorded in the existing research record and in `docs/history/GITHUB-MIGRATION-MANIFEST.sha256`.

#### Phase 4 - Firmware acquisition and board documentation

Phase 4 records public firmware/archive searches, Nikon-page evidence, board-image research, and acquisition blockers. No authentic P510 firmware is available; `firmware/original/P510/` remains empty. Public firmware and board-documentation paths are exhausted for now. Read [P510-Phase4-final-status.md](models/p510/analysis/P510-Phase4-final-status.md) and the related Phase 4 reports in `models/p510/analysis/`.

#### Phase 5 - Enhancement feasibility

- **RAW:** P500-only evidence supports a possible RAW/NRW-related path; P510 feasibility remains unknown.
- **Focus peaking:** reference evidence is insufficient; P510 feasibility remains unknown.
- **Clean HDMI:** reference evidence is insufficient; playback-only behavior is unestablished; P510 feasibility remains unknown.

Read [P510-Phase5-final-status.md](models/p510/analysis/P510-Phase5-final-status.md) and [P510-enhancement-research-checkpoint.md](models/p510/analysis/P510-enhancement-research-checkpoint.md). P500/P520 conclusions are never P510 facts without independent evidence.

### P500 (reference model)

P500 work covers firmware container and section mapping, payload analysis, string-reference analysis, and Ghidra ARM import/validation and limited/expanded analysis. Text logs from those runs are kept in `models/p500/analysis/ghidra-logs/`; Ghidra project databases and caches are ignored. Start with `models/p500/analysis/P500-initial-analysis.md` and `models/p500/analysis/P500-section-map.md`.

### P520

P520 work to date covers the initial updater analysis and the extracted payload analysis. Start with `models/p520/analysis/P520-initial-analysis.md` and `models/p520/analysis/P520-payload-analysis.md`.

### S6300

S6300 is a research target. The project-authored [Research Pass 1 report](models/s6300/analysis/S6300-research-pass-1.md) records independently reproduced offline static findings about a candidate artifact, with model-provenance qualifications. The bounded [Research Pass 2A report](models/s6300/analysis/S6300-research-pass-2a.md) adds official Nikon page metadata and consolidates evidence boundaries. The [defensive research checkpoint](models/s6300/analysis/S6300-defensive-research-checkpoint.md) records that static/documentary work is paused pending new evidence; the original execution-heavy Pass 2B was not performed, and execution-based Research Pass 2 and D-31 remain open. The [evidence register](models/s6300/analysis/S6300-evidence-register.md) and [coordinate-system reference](models/s6300/analysis/S6300-coordinate-systems.md) provide concise public summaries. Issue #29 remains open and its contributor history is unchanged. The candidate payload's local size and SHA-256 were independently reproduced, but exact extraction chain and authenticity remain unverified (partial provenance). Nikon's page confirms the model, v1.0 -> v1.1 path, updater names, and `firmware.bin`; regional coverage and a Nikon-published payload digest remain unknown. Capability goals remain Not started, and no demonstrably read-only physical access path is established.

### Cross-model comparison

`comparisons/P500-P520-comparison.md` and `comparisons/P500-P520-payload-comparison.md` compare the P500 and P520 updaters and payloads.

### Source, validation, hashes, and manifests

- Project source and scripts are under each model's `scripts/` folder.
- Existing SHA-256 records are under each model's `checksums/` folder (and `common/checksums/`); do not change recorded values as part of migration.
- `docs/history/GITHUB-MIGRATION-MANIFEST.sha256` records the hashes of the intended repository-bound files **at the first commit, in the old layout**. Its paths are historical; see [PATH-MAP.md](docs/history/PATH-MAP.md). It excludes itself because a file cannot contain its own stable hash.
- Two locally compiled PTP executables are in ignored `build/`; they are reproducible outputs, not source-of-truth artifacts.
- Ghidra project/runtime state is ignored; project-authored analysis notes, scripts, and text evidence remain.

## Excluded third-party artifacts

Excluded files remain on the researcher's local workstation and are never committed. Existing project hash manifests and source-image reports are authoritative for earlier per-file records; the S6300 candidate details below come from its model checksum record. A recorded hash identifies bytes, not authenticity.

### P500

| Artifact | Size | Recorded SHA-256 | Source/provenance and decision |
|---|---:|---|---|
| `firmware/reference/P500/F-P500-V11W.exe` | 4,892,776 bytes | `CA83DDCCD4B3E4CEBAA5C72BD65959F70C1138E3E6E2A273E14DF142C31C99CD` | Nikon P500 updater reference sample; direct download URL is not preserved in the local record. Excluded; see `models/p500/checksums/P500-reference-hashes.txt`. |
| P500 extracted payload and sections | 14,614,648-byte payload; 7 section files | Payload SHA-256 `80A297C8B4B77731EB2B3B5DC23D905D557A0052049402364B11A1F7849779B4`; section hashes in manifest | Derived from proprietary P500 updater; all firmware binaries excluded. See `models/p500/checksums/P500-section-hashes.txt`. |

### P510

| Artifact | Size | Recorded SHA-256 | Source/provenance and decision |
|---|---:|---|---|
| `reference-media/original/Nikon Coolpix P510.iso` | 464,158,720 bytes | `0C9D5D047FD29789BA51698FFDF9BAED94FA11522806636C0C621D0A690AA6E9` | Nikon P510 documentation disc; local source URL is not recorded. Excluded as a copyrighted disc image. See `models/p510/checksums/P510-reference-media-hashes.txt`. |
| `reference-media/original/P510_EN.pdf` | 16,879,484 bytes | `0CF36A5602EE572C8AB258E7AE33A45F9AFB5A1B046AE1022DF7C21089AC61A2` | Nikon user/reference manual supplied locally; direct source URL is not recorded. Excluded. See `models/p510/checksums/P510-reference-media-hashes.txt`. |
| iFixit P510/P500 board-guide photographs | 50 JPG files | Per-image hashes in `models/p510/checksums/P510-Phase4D-research-image-hashes.txt` | P510 guide: [iFixit Nikon Coolpix P510 Motherboard Replacement](https://www.ifixit.com/Guide/Nikon+Coolpix+P510+Motherboard+Replacement/40287); P500 reference guide: [iFixit Nikon COOLPIX P500 Front Case Replacement](https://www.ifixit.com/Guide/Nikon+COOLPIX+P500+Front+Case+Replacement/37637). P510 guide content is marked CC BY-NC-SA 3.0; excluded rather than republished. Image URLs, dimensions, and descriptions are in `models/p510/analysis/P510-Phase4D-source-images.md`. |
| Seller-provided P510 board photograph | 1 JPG; 1024x768 | `13395DB7D23BE42F4BC05720932A18AAAD642B1F0BD102D085BA497FF213BA5A` | eBay item [115640102604](https://www.ebay.com/itm/115640102604); original image URL and provenance are in `models/p510/analysis/P510-Phase4E-new-source-images.md`. No reuse license was established; excluded. |
| Archived Nikon/Wayback HTML page captures | 6 HTML files | Per-file hashes in `models/p510/checksums/P510-Phase4B-web-capture-hashes.txt` | Official page: [Nikon P510 Download Center](https://downloadcenter.nikonimglib.com/en/products/55/COOLPIX_P510.html); historical snapshots and dates are recorded in Phase 4B notes. Raw page bodies excluded; notes and hashes retained. |

### P520

| Artifact | Size | Recorded SHA-256 | Source/provenance and decision |
|---|---:|---|---|
| `firmware/reference/P520/F-P520-V11W.exe` | 74,551,288 bytes | `CFDE64DD155C6DFA6FF6BD74AD807D7A3F615938DCA2190D72A075C8519E6DB2` | Nikon P520 updater reference sample; direct download URL is not preserved in the local record. Excluded; see `models/p520/checksums/P520-reference-hashes.txt`. |
| P520 extracted payload | 81,264,928 bytes | `631A4C6AB34E3BE5C7EE1153AD1A7D93986DA2853C79F572B63A3E23129B979C` | Derived from proprietary P520 updater; excluded. See `models/p520/checksums/P520-reference-hashes.txt` and `models/p520/analysis/P520-initial-analysis.md`. |

### S6300

| Artifact | Size | Recorded SHA-256 | Source/provenance and decision |
|---|---:|---|---|
| `F-S6300-V11W.exe` (updater) | 8,508,536 bytes (local; matches official page metadata) | UNKNOWN | Official Nikon [download page](https://downloadcenter.nikonimglib.com/en/download/fw/77.html), checked 2026-12-06. Local extraction/binding not replayed; excluded. |
| `F-S6300-V11M.dmg` (updater) | 10,270,787 bytes (local; matches indexed official metadata) | UNKNOWN | Official Nikon [download page](https://downloadcenter.nikonimglib.com/en/download/fw/77.html), checked 2026-12-06. Local extraction/binding not replayed; excluded. |
| `S6300Update/firmware/firmware.bin` (candidate payload) | 22,151,360 bytes (independently observed) | `D0AC92E8D1EB6FBAAFD918D244BE96F4B59515B83F001A7B1F92A0BCE93A3BFD` | Candidate available in the private analysis workspace; official page confirms model/update/payload naming, but exact extraction chain and authenticity remain unverified. Hash independently recomputed. Candidate firmware; excluded from Git. See `models/s6300/checksums/S6300-candidate-payload-hash.txt`. |

### Shared (all models)

| Artifact | Size | Recorded SHA-256 | Source/provenance and decision |
|---|---:|---|---|
| NX Studio installer | 263,118,416 bytes | `3E50B4CD3CE0CBD467F2E59D864DCF6A34C1A4CE28DD381348D4BA29B55D0075` | Nikon-published installer `S-NXSTDO-011100WF-ALLIN-ALL___.exe`; exact retrieval URL is not in the local record. Excluded, not executed; see `common/checksums/NX-Studio-installer-hashes.txt`. |
| NX Studio PE-section/stream extraction | 21 extracted entries; largest opaque stream 261,273,768 bytes | No separate complete extraction hash manifest | Derived proprietary installer content; excluded (any folder named `NX-Studio/extracted/` is ignored by Git). Source installer identity/hash and extraction scope are documented in the NX Studio analysis notes (`common/reference-media/NX-Studio-static-analysis.md` and `models/p510/analysis/NX-Studio-P510-findings.md`). |

Source URLs absent from local provenance records are explicitly marked as not recorded; no URLs are guessed. Existing notes and hashes are retained so locally held files can be verified without committing them.

## Large-file review

The full local inventory contained:

- **7 files larger than 10 MB**
- **5 files larger than 50 MB**
- **3 files larger than 100 MB**

All files above 10 MB are third-party installers/media or P500/P520 firmware and are excluded by `.gitignore`. No Git LFS configuration is warranted for the planned repository contents. Do not enable Git LFS automatically.

Largest excluded items:

| Local artifact | Model | Approx. size | Git decision |
|---|---|---:|---|
| Nikon P510 ISO | P510 | 442.66 MiB | Exclude |
| NX Studio installer | Shared | 250.93 MiB | Exclude |
| Extracted NX Studio opaque stream | Shared | 249.17 MiB | Exclude |
| P520 extracted firmware payload | P520 | 77.50 MiB | Exclude |
| P520 updater installer | P520 | 71.10 MiB | Exclude |
| P510 manual PDF | P510 | 16.10 MiB | Exclude |
| P500 extracted firmware payload | P500 | 13.94 MiB | Exclude |

## Git boundary

The Git contents are project-authored research, source/scripts, existing hash records, selected first-party P510 capture data, and minimal repository metadata. `.gitignore` excludes firmware binaries (everything under `firmware/`), proprietary/downloaded manuals and installers, third-party images and archived HTML bodies, build outputs, Ghidra databases/cache, temporary files, and credential material. These rules apply to every model, so adding a new camera needs no `.gitignore` change.

The repository is **public** and published under the name `nikon-coolpix-research`. Nikon firmware, installers, manuals, and third-party photographs are never committed; only hashes, notes, and source records are kept.
