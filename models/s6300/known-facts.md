# Nikon COOLPIX S6300 known facts

The following are independently reproduced static observations about the analyzed candidate BOOT/APP artifacts. Because the artifact's official provenance and association with an S6300 are not independently established, they are recorded as **STRONGLY SUPPORTED HYPOTHESIS**, not CONFIRMED S6300. Contributor-reported claims remain separately attributed in [the issue #29 analysis record](analysis/S6300-issue-29-contributor-report.md). The full scope and qualifications are in [Research Pass 1](analysis/S6300-research-pass-1.md).

| Fact | Label | Source (file in this folder, or URL) | Date |
|---|---|---|---|
| In the analyzed candidate BOOT artifact, `DownloadCard` seeks to opened-file offset `0x00100000`, reads a `0x40`-byte base header and conditionally reads a `0x80`-byte extension when `+0x3E` is `0x55AA`; the first post-wrapper burn-stream byte is at `0x001000C0`. | STRONGLY SUPPORTED HYPOTHESIS | [Research Pass 1](analysis/S6300-research-pass-1.md) | 2026-12-06 |
| For the analyzed candidate, header `+0x04=0x20000`, `+0x08=3`, and `+0x3C=0` select the documented transfer size, `BurnNand` path, and mode-zero Card callback path. The inactive conditional MD5 path does not establish absence of other integrity checks. | STRONGLY SUPPORTED HYPOTHESIS | [Research Pass 1](analysis/S6300-research-pass-1.md) | 2026-12-06 |
| The candidate Card data callback returns `1` on its ordinary successful paths and `0` on ordinary failure paths. In mode zero it rereads into temporary memory and requires equal returned counts and matching bytes; cursor advancement is by actual successful read count, not necessarily the requested size. | STRONGLY SUPPORTED HYPOTHESIS | [Research Pass 1](analysis/S6300-research-pass-1.md) | 2026-12-06 |
| Candidate `BurnNand` obtains the old media header through runtime media/NAND operations and compares candidate metadata against it; the available artifact does not establish camera-specific old-header contents, geometry, or final section map. | STRONGLY SUPPORTED HYPOTHESIS | [Research Pass 1](analysis/S6300-research-pass-1.md) | 2026-12-06 |
| Candidate USB/UART flash-burst paths reach burn and reboot logic. The APP artifact contains a conditionally registered debug monitor, including a CP0-register query, but its normal-mode reachability and physical interface are unknown. | STRONGLY SUPPORTED HYPOTHESIS | [Research Pass 1](analysis/S6300-research-pass-1.md) | 2026-12-06 |

## Facts transferred from other models

None.

## Official-source facts added by Research Pass 2A

| Fact | Label | Source | Date |
|---|---|---|---|
| Nikon maintains an official COOLPIX S6300 firmware page describing the v1.0 -> v1.1 update and the Firmware version/card installation route. | CONFIRMED S6300 | [Nikon Download Center](https://downloadcenter.nikonimglib.com/en/download/fw/77.html) | 2026-12-06 |
| The official page identifies `F-S6300-V11W.exe`, `F-S6300-V11M.dmg`, and the contained payload name `firmware.bin`. | CONFIRMED S6300 | [Nikon Download Center](https://downloadcenter.nikonimglib.com/en/download/fw/77.html) | 2026-12-06 |

These official-source facts do not authenticate the locally analyzed payload. Nikon does not publish its payload digest on the page, and the local extraction chain was not replayed in Research Pass 2A.

For the current evidence-driven pause, unresolved questions, and research restart conditions, see the [defensive research checkpoint](analysis/S6300-defensive-research-checkpoint.md) and [evidence register](analysis/S6300-evidence-register.md). These summaries do not upgrade candidate-scoped findings to confirmed camera behavior.
