# Nikon COOLPIX S6300: Research Pass 2A — provenance and evidence-boundary synthesis

## Scope

Research Pass 2A is a bounded provenance and evidence-boundary synthesis following the completed static Research Pass 1. It is **not** the complete execution phase originally intended for Research Pass 2. The remaining execution work should be called Research Pass 2B.

This report covers the analyzed candidate artifact and preserves the project's distinction between official-source metadata, candidate-local observations, supported interpretations, and unknowns. No Nikon firmware, updater, extracted ELF, Ghidra database, raw log, or proprietary symbol data is included.

## Provenance improvement

The official Nikon page [COOLPIX S6300 Firmware](https://downloadcenter.nikonimglib.com/en/download/fw/77.html), checked on 2026-12-06, establishes:

- the official COOLPIX S6300 firmware page;
- a v1.0 -> v1.1 update path;
- Windows updater `F-S6300-V11W.exe`;
- Mac updater `F-S6300-V11M.dmg`;
- a `firmware.bin` payload;
- copying the `firmware` folder to a formatted card and selecting **Firmware version** in the camera menu.

The page does not publish the payload SHA-256. The local candidate is 22,151,360 bytes with SHA-256 `D0AC92E8D1EB6FBAAFD918D244BE96F4B59515B83F001A7B1F92A0BCE93A3BFD`; this digest was independently recomputed. The exact local extraction chain was not replayed in Pass 2A.

**Classification: PARTIAL PROVENANCE.** Official metadata strongly improves attribution, but it is not cryptographic authentication and does not independently bind the local payload to a Nikon download.

## APP -> BOOT boundary

Nikon publicly documents the Firmware version menu and card-based update route. BOOT `BurnMain` is established as the source-selection entry point. No direct APP menu -> `BurnMain` edge, complete menu/event/state chain, or APP producer of `0xBFC09DFC` was established.

**Classification: UNKNOWN.** The normal APP-to-BOOT handoff remains unresolved.

## ROM and boot-state boundary

The established firmware-side chain is:

```text
RebootEx -> mips_jump_rom -> ROM 0xBFC00620
```

`DmaCfgShadowRead` reads or returns cached state associated with `0xBFC09DFC`. No firmware-side boot-state producer was found. ROM behavior after `0xBFC00620` and the relationship to eventual source state remain unavailable.

**Classification: ROM BLOCKED.**

## Modified-image rejection synthesis

Candidate header `+0x3C=0` disables the known `DownloadCard` MD5 branch. This does not prove that all validation is absent. Static pre-write failure candidates include callback reread failures, media-header retrieval failure, old/new header compatibility checks, unsupported user-area mode, section-map failure, and runtime geometry/media-state conditions.

No single candidate is established as the explanation for the contributor-reported rejection of modified images. The conclusion is:

**MODIFIED-IMAGE REJECTION NOT STATICALLY RESOLVED.**

## Earliest statically identified write/readback candidate

The earliest statically identified write/readback candidate in the mapped path is `FUN_80012500` around BOOT `0x800142E8`. The path involves NAND operation 5 followed by operation 4/readback comparison. This is not a claim about the first physical NAND write; actual order and execution remain runtime-dependent.

## Header refinements

- `+0x00`: firmware printer name `MainAddr`; candidate value `0x01420000`; update-path semantics remain **UNKNOWN**.
- `+0x40`: copied to `psBurn+0x12F4`; candidate value `0`; a downstream consumer exists, but semantics remain **UNKNOWN**.
- `+0x44`: candidate value `0x400`; no proven consumer.
- `+0x3D8..+0x403`: no proven consumer in the searched scope; this area is not classified as a digest or signature.

## Section-map synthesis

`BurnGetSectionsMap` constructs seven `0x24`-byte working records. The map depends on runtime media/header data and geometry, including old/new compatibility checks. The exact per-camera map and semantic names of all records remain unresolved.

## Evidence status

### Established or improved

- Nikon official model/update metadata is now directly verified.
- The candidate's local size and digest are independently recorded.
- BOOT dispatch, the ROM boundary, pre-write failure candidates, header boundaries, and seven-record section-map structure are consolidated.

### Deliberately unresolved

- APP Firmware version menu -> BOOT `BurnMain` transition.
- Producer of the boot/source state.
- ROM behavior after `0xBFC00620`.
- Cause of modified-image rejection.
- Device-specific NAND header and geometry.
- Safe physical read-only diagnostic route.
- Operational meaning of `+0x00`, `+0x40`/`psBurn+0x12F4`, and `+0x44`.
- Opaque trailing header area.
- Complete Research Pass 2B execution.

## Safety and project status

Pass 2A does not authorize physical testing, SD-card testing, firmware modification, or flashing. The S6300 capability goals remain Not started. Issue #29 remains open; this report is a synthesis update, not a resolution of the issue's open technical questions.

**Pass 2A is complete. Complete Research Pass 2 remains open.**
