# Nikon COOLPIX S6300: independent static Research Pass 1

## Status and scope

**OBSERVED FACT:** The scoped offline static Research Pass 1 is complete. It examined existing BOOT and APP Ghidra programs for a candidate update artifact. The analyzed payload was locally available, measured at 22,151,360 bytes, and its SHA-256 was independently recomputed as `D0AC92E8D1EB6FBAAFD918D244BE96F4B59515B83F001A7B1F92A0BCE93A3BFD`.

**UNKNOWN:** The candidate's official origin, extraction chain, firmware version, and association with an S6300 have not been independently established. The contributor-reported Nikon source page was unreachable when checked on 2026-12-06. These findings therefore describe the analyzed candidate artifacts and are not confirmed camera behavior.

**OBSERVED FACT:** The analysis used existing Ghidra programs `elf_00000200_complete.bin` (BOOT) and `elf_001026C0.bin` (APP), with read-only, no-analysis headless runs. No firmware, extracted ELF, Ghidra database, analysis state, or physical camera was modified or accessed. The original issue #29 contributor record is preserved separately and unchanged.

This report distinguishes **OBSERVED FACT**, **SUPPORTED INTERPRETATION**, **HYPOTHESIS**, and **UNKNOWN**. For repository model evidence, candidate-only findings are labeled **STRONGLY SUPPORTED HYPOTHESIS** because the artifact's model provenance is not confirmed. See [firmware provenance and hash record](../firmware.md) and [candidate checksum](../checksums/S6300-candidate-payload-hash.txt).

## Update-file path and callback

**OBSERVED FACT (candidate BOOT):** `DownloadCard` seeks to opened-file offset `0x00100000`, reads a `0x40`-byte base header, and conditionally reads a `0x80`-byte extension when header `+0x3E` is `0x55AA`. The first post-wrapper burn-stream byte is therefore at opened-file offset `0x001000C0` on this path. This is not established as firmware-payload, NAND-image, or section-data start.

**OBSERVED FACT (candidate):** Header `+0x04=0x20000` supplies the transfer size; `+0x08=3` selects `BurnNand` and the NAND non-sequential-read driver; `+0x3C=0` selects the callback's mode-zero path. The conditional MD5 path is inactive for this candidate configuration. This does not establish that no other integrity or authenticity checks exist.

**OBSERVED FACT (candidate BOOT):** The callback table's slot 0 points to `0x80019C68`; slot 1 points to `0x80019FDC`. `BurnNand` has four static slot-0 call instructions (`0x80012F9C`, `0x80013BDC`, `0x80013F80`, `0x80014BF0`) and six static slot-1 call instructions. These instruction counts are not runtime invocation counts.

At each slot-0 call, `a0` is loaded from `psBurn+0x1250` (the request size, candidate `0x20000`) and `a1` is the working destination buffer at `sp+0x570`. MIPS delay slots supply some of these arguments: for example, `0x80012F9C` loads `a1` in its delay slot at `0x80012FA0`; `0x80013BDC` loads `a0` in its delay slot at `0x80013BE0` and receives the buffer from the preceding branch-delay load. `a2` and `a3` are not established as callback data arguments. `BurnNand` treats a zero return in `v0` as failure and a nonzero return as success.

**OBSERVED FACT:** The separate slot-1 leaf at `0x80019FDC` returns `1` and performs no file operation. In callback mode zero, the verification buffer is only read for comparison; it is not copied into the caller's destination.

**OBSERVED FACT (callback entry and frame):** No Function object was created at `0x80019C68`. The routine saves entry `a0` (requested size `N`) in `s7`, entry `a1` (destination `D`) in `s5`, allocates temporary buffer `T` into `s2`, and uses `s1` for the primary request length. The frame is `0x50` bytes; saved registers include `s0`-`s8` and `ra`. Stack locals `sp+0x18` and `sp+0x1C` hold primary and temporary returned counts. Retry state is initialized to one, allowing at most two attempts.

**OBSERVED FACT (control flow):** The primary read block `0x80019D08..0x80019D34` sends a nonzero read status to failure block `0x80019F00`. Mode selection is at `0x80019D38..0x80019D44`. Nonzero mode processes the hash result at `0x80019D48..0x80019D7C`; a matching result reaches success block `0x80019F48`, while a mismatch rewinds and retries or exhausts. Mode zero rewinds at `0x80019E08..0x80019E1C`, rereads at `0x80019E20..0x80019E34`, then compares counts and bytes at `0x80019E38..0x80019E78`. Matching contents reach success block `0x80019FB8`; count mismatch reaches failure block `0x80019F6C`; byte mismatch seeks back and retries or exhausts. Read/seek errors use failure blocks `0x80019F24`, `0x80019F90`, `0x80019E9C`, or `0x80019EC4`. Retry exhaustion converges on `0x80019DA8..0x80019E04` and returns zero. The success blocks return one through the shared epilogue.

The callback's file operations are:

| Instruction | Target and arguments | Effect and following condition |
|---|---|---|
| `0x80019D28` | `_fx_file_read` at `0x800631A8`; `a0=H` (file-handle global), `a1=D`, `a2=N` in mode zero or `(N+0x10) mod 2^32` in nonzero mode, `a3=&A`. | Normal read reports actual count `A` and advances by it. `0x80019D30` sends nonzero status to failure; zero status branches by mode. |
| `0x80019D88` | `_fx_file_relative_seek` at `0x80062194`; `a0=H`, `a2=A`, `a3=0`, fifth argument `3`. | Hash-mismatch retry rewind. Nonzero status at `0x80019D90` fails; zero status proceeds to retry/exhaustion. |
| `0x80019E10` | Same relative-seek target; `a0=H`, `a2=A`, `a3=0`, fifth argument `3`. | Mode-zero rewind before verification read. Nonzero status at `0x80019E18` fails; zero status proceeds. |
| `0x80019E28` | `_fx_file_read` at `0x800631A8`; `a0=H`, `a1=T`, `a2=N`, `a3=&B` (loaded in the delay slot). | Rereads into temporary memory. Nonzero status at `0x80019E30` fails; otherwise counts are compared at `0x80019E38`. |
| `0x80019E8C` | `_fx_file_relative_seek` at `0x80062194`; `a0=H`, `a2=B`, `a3=0`, fifth argument `3`. | Equal-count byte-mismatch rewind. Zero status at `0x80019E94` retries or exhausts; nonzero status fails. |

For each relative seek, mode 3 makes the callee subtract the unsigned magnitude (`A` or `B`) from the current file position, saturating the requested target at zero. The passed magnitude is not itself a signed negative displacement. The callback has no direct `_fx_file_seek` or `_fx_file_tell` call; `_fx_file_relative_seek` tail-calls `_fx_file_seek` after computing the target. `_fx_file_read` can also reposition internally on a cached path.

**SUPPORTED INTERPRETATION (mode zero):** Let `P0` be the opened-file position on callback entry and `N` the requested size. On an ordinary successful attempt, the primary read returns `A` bytes, the callback rewinds by `A`, and the temporary read returns `B` bytes. Success requires `A=B` and equal contents. The final position is `P0+A`, not necessarily `P0+N`; success does not require an exact `N`-byte count. The temporary buffer is compared with the caller's buffer and is not copied over it. A mismatch can cause one retry; a second mismatch returns failure.

**OBSERVED FACT:** The callback returns `1` on its ordinary success paths and `0` on ordinary read, seek, count/content verification, or retry-exhaustion failures. The count-mismatch path fails without an additional rewind. Error-path cursor position is UNKNOWN when an underlying read or seek fails.

**OBSERVED FACT (nonzero callback mode):** The primary request is `(N+0x10) mod 2^32`. The code computes a hash over `A-0x10` bytes and compares the following 16 bytes with the computed digest. A matching result returns success with the cursor advanced by the actual primary count `A`; a mismatch rewinds by `A` and can retry once. The instructions do not establish a safe hash-path result when `A<0x10`, an exact `A=N+0x10` check, or destination capacity for the larger request. This is not the candidate's mode-zero path.

**SUPPORTED INTERPRETATION (candidate first call):** If the first primary and verification reads both return all `0x20000` bytes, agree, and use the normal non-cached file path, callback call 1 starts at `0x001000C0` and ends at `0x001200C0`. A subsequent full-size successful call, if reached without an intervening file-position change, starts at `0x001200C0` and ends at `0x001400C0`. Generally, `P(k+1)=P(k)+R(k)`, where `R(k)` is the actual successful read count.

**UNKNOWN:** The actual runtime number of callback calls, counts, and subsequent positions are not known. `0x80013BDC` is gated by recovery-state logic; `0x80014BF0` is on a recovery-side path; `0x80013F80` is a conditional ordinary section-loop call and may repeat. Runtime media state and data-driven control flow prevent a finite read count from being inferred from static call instructions. The callback report also identifies cached-read, allocation, and exceptional-I/O caveats; the formula above assumes stable state and successful normal-path positioning.

**OBSERVED FACT (candidate BOOT):** The candidate's first stream buffer is treated by `BurnNand` as metadata on initial paths. It is unsafe to call offset `0x001000C0` raw firmware payload or infer that subsequent blocks have a fixed data role.

**SUPPORTED INTERPRETATION (candidate-dependent):** The first buffer's word at `+0x14` is `2`, so the initial sign test takes the non-recovery branch if the opened file maps to the candidate bytes and the read covers that word. Subsequent continuation still depends on runtime media/header checks and section-map results.

## Runtime media and section-map boundary

**OBSERVED FACT (candidate BOOT):** The old media header used by `BurnNand` comes from `FcuMediaInfoGetHeader` and NAND/media operations, not from another copy in the update file. The section-map path compares candidate buffer words `+0x218`, `+0x21C`, and `+0x220` against corresponding runtime-header fields. `BurnGetSectionsMap` constructs seven working records of `0x24` bytes each and uses runtime media/header geometry; parts of the candidate buffer are overwritten or populated from the old header before later processing.

**UNKNOWN:** The installed camera's NAND ID, old header, geometry, section-map contents, comparison outcomes, and actual writes are not established by the candidate file. The matching values in the update stream do not identify the old device header.

## Diagnostic and reboot findings

**OBSERVED FACT (candidate BOOT):** The USB and UART flash-burst routes reach burn logic and can reach power/reboot handling. They are not established as read-only NAND-query routes.

**OBSERVED FACT (candidate APP):** A five-entry debug table is conditionally registered. Its `mfc0` handler queries CP0 registers, not arbitrary memory or NAND. The `crash` entry is explicitly destructive. Registration during ordinary operation, physical UART exposure, and external output are UNKNOWN.

**OBSERVED FACT (candidate BOOT):** The analyzed reboot path proceeds through `DoReboot` and `RebootEx` to `mips_jump_rom`, which transfers control to ROM address `0xBFC00620`. `DmaCfgShadowRead` reads or returns cached state associated with `0xBFC09DFC`.

**UNKNOWN:** ROM behavior after `0xBFC00620`, the source of the eventual boot/source state, a normal APP-to-BOOT menu handoff, and a physically accessible, demonstrably read-only acquisition path were not established. No physical test is justified by these static findings.

## Header-field boundaries

**OBSERVED FACT (candidate):** Header `+0x00` is `0x01420000`; `+0x44` is `0x00000400`. BOOT `BurnGetHandle` copies `+0x40`, not `+0x44`, to `psBurn+0x12F4`; candidate `+0x40` is zero.

**UNKNOWN:** No traced consumer establishes the meaning of `+0x00` or `+0x44`, or the semantic meaning of `psBurn+0x12F4`. The numeric equality between `+0x00` and candidate bytes remaining after `0x001000C0`, or between `+0x44` and a stream-buffer word, is not proof of data flow.

## Remaining work and preserved artifacts

The candidate updater, payload, extracted ELFs, Ghidra project state, scripts, and raw headless logs are excluded from Git. The local research workspace retains the source reports, scripts, logs, and their hash manifests; this project-authored synthesis does not reproduce raw disassembly or logs. The candidate payload's hash, size, reported source, and provenance qualification are recorded in the model's checksum and firmware files.

**SUPPORTED INTERPRETATION:** The highest-value next target is provenance-qualified evidence for the candidate artifact and the source of the BOOT state consumed after the ROM handoff. If no such evidence is available, the ROM boundary, normal menu-to-burn handoff, camera-specific runtime media state, and physical diagnostic reachability remain explicit UNKNOWNs.

The existing issue #29 history already includes the Research Pass 1 completion update; this report does not duplicate that comment.
