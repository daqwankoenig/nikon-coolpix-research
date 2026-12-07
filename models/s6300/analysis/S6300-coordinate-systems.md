# Nikon COOLPIX S6300 coordinate systems

Reverse-engineering notes can refer to several different coordinate systems. A numeric value is meaningful only with its coordinate system, program, and evidence-backed mapping.

| Coordinate system | Meaning | Boundary |
|---|---|---|
| Candidate container offset | Byte offset in the analyzed candidate file | Does not by itself identify an extracted module, runtime consumer, or device address. |
| Opened update-file offset | File position observed by the candidate update path | May include wrapper/header regions; not interchangeable with candidate-relative or stream-relative offsets without a documented mapping. |
| Burn-stream-relative offset | Position relative to a stream consumed by candidate burn logic | The stream is not automatically raw firmware payload or a NAND image. |
| ELF file offset | Byte position within one extracted ELF | Requires a supported extraction/container mapping before it can be related to the candidate file. |
| BOOT virtual address | Address in the analyzed BOOT program | Always label as BOOT; numeric equality with APP is not identity. |
| APP virtual address | Address in the analyzed APP program | Always label as APP; numeric equality with BOOT is not identity. |
| Runtime-structure offset | Offset within a structure/context in a particular runtime program path | A copy into a structure does not establish the field's semantic role. |
| NAND logical/media position | Position interpreted through device-specific media layout and geometry | Candidate file offsets do not establish physical or logical NAND positions. |
| ROM address | Address in the ROM address space | Existing firmware evidence reaches ROM entry `0xBFC00620`; ROM behavior after entry remains unknown. |

## Critical address-space rule

The BOOT and APP programs have overlapping virtual-address ranges. Equal numeric virtual addresses must never be treated as the same code or data unless the program provenance independently establishes that relationship. Label every address with its program.

Mappings recorded in the [Research Pass 1](S6300-research-pass-1.md) and [Research Pass 2A](S6300-research-pass-2a.md) reports are scoped to those analyses. No new offset mapping or patching procedure is provided here.
