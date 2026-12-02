# Research decisions

Decisions are recorded here. They are never deleted; superseded decisions remain in the log. Only Daqwan approves decisions.

| ID | Status | Date | Decision | Reason |
|---|---|---|---|---|
| D-01 | Active | 2026-11-26 | Purpose: find out whether locked features can be unlocked on specific COOLPIX models, and be a trusted public source on whether each is possible. | Two purposes: action and trustworthy evidence. |
| D-02 | Active | 2026-11-26 | End goal includes publishing unlock tooling. | Owner's choice. |
| D-03 | Active | 2026-11-26 | Rule against firmware modification/flashing removed. Remaining guardrails: evidence labels, risk warnings, nothing from Nikon in the repo, users supply their own firmware. | Owners decide what to do with their equipment. |
| D-04 | Active | 2026-11-26 | Physical-camera testing no longer needs written justification. | Daqwan's discretion. |
| D-05 | Active | 2026-11-26 | Audience is hobbyists and technical researchers: plain summary on top, detail beneath. | Tools reach owners; evidence must satisfy experts. |
| D-06 | Active | 2026-11-26 | The capability catalog is the master vocabulary, with permanent IDs. | Standardization and consistency. |
| D-07 | Active | 2026-11-26 | Goals are catalog capabilities that have been adopted. | Separates the full catalog from active work. |
| D-08 | Active | 2026-11-26 | Status fields: Built in? (Native / Partial / Not native / Unknown); Unlock (Not needed / Unknown / Not possible / Possible / Achieved); evidence label; evidence basis (Manual only / Observed on camera / Both). Absence from a manual caps the label at STRONGLY SUPPORTED HYPOTHESIS. One capability = one yes/no test. | Avoids overclaiming and the double meaning of "Confirmed". |
| D-09 | Active | 2026-11-26 | Scope: every COOLPIX model. Registry first, then the hybrid order. | Open-ended scope without pretending it is researched. |
| D-10 | Active | 2026-11-26 | One ID scheme, CAP-###. G-01 became CAP-001, G-02 became CAP-002, G-03 became CAP-003. IDs are permanent. | Consistency. |
| D-11 | Active | 2026-11-26 | Separate list of enabling steps, STEP-##. | Different status vocabulary from capabilities. |
| D-12 | Active | 2026-11-26 | New model: registry row at discovery; folder only when someone commits to research, after the intake checklist. | No empty folders. |
| D-13 | Active | 2026-11-26 | Cross-model findings are labeled HYPOTHESIS on the target model with a link; CONFIRMED only after testing there. | Protects the trusted-source goal. |
| D-14 | Active | 2026-11-26 | Decisions are logged in this file. Never deleted, only Superseded. Only Daqwan approves. | Paper trail. |
| D-15 | Active | 2026-11-26 | Contributors may submit owner observations and source fact-checks. Nothing is CONFIRMED without Daqwan's approval. | Open door, controlled quality. |
| D-16 | Active | 2026-11-26 | Rule against bypassing signatures/protections removed. Lawyer review before publishing tools is recommended, not required. | Consistent with D-03. |
| D-17 | Active | 2026-11-26 | Capability lifecycle (add, adopt, change, retire); Daqwan alone decides adoption. | Simple, single decision-maker. |
| D-18 | Active | 2026-11-26 | Contributors may submit their own photos/files of their own camera, with an ownership + MIT statement. Nothing from Nikon, nothing from anyone else. | Friendly to contributors, keeps third-party material out. |
| D-19 | Active | 2026-11-26 | Success: headline = capabilities Achieved; supporting = capabilities resolved (Achieved + Not possible) and % of registered models with a complete sourced matrix. | Serves both purposes of D-01. |
| D-20 | Active | 2026-11-26 | The per-action prior-approval rule for testing on physical cameras is removed. Testing is at Daqwan's discretion. The backup-before-modifying-firmware rule stays. | Consistent with D-03 and D-04; the backup rule protects the owner's own files. |
| D-21 | Active | 2026-11-26 | Measurement-type capabilities become unlock-only yes/no rows: CAP-013 "Continuous shooting speed beyond stock" and CAP-025 "Frame rates beyond stock". For these, "Built in?" is always "Not native"; stock values go in each model's specifications table. | Keeps one capability = one yes/no test (D-08); stock measurements are specifications, not capabilities. |
| D-22 | Active | 2026-12-02 | Each model's stock specifications (measured values such as burst speed and frame rates) live in models/<model>/specifications.md, created from a new templates/model/specifications.md. | Keeps specifications separate from findings and goals, gives every model the same layout, and gives D-21's stock values a home. |
| D-23 | Active | 2026-12-02 | Capability catalog finalized at 41 rows after a naming review against Nikon's own sources. Renames: CAP-012 "Toggle long exposure", CAP-013 "Continuous shooting speed beyond stock", CAP-025 "Video frame rates beyond stock" (this updates the CAP-025 name used in D-21). New: CAP-040 "Video aperture-priority". Only CAP-001 to CAP-003 are adopted goals. | Consistent, brand-neutral names (D-06, D-08); "Time" means different things across brands; Nikon's Movie manual mode offers aperture-priority separately from full manual. |
| D-24 | Active | 2026-12-02 | Geotagging is split into CAP-037 "Built-in geotagging" (camera's own GPS) and CAP-041 "Device-assisted geotagging" (location from a connected device). | The two routes can differ between models and would be unlocked differently (D-08). |
| D-25 | Active | 2026-12-02 | Success targets are milestones without dates. | Suits a project run in the owner's own time; no public missed deadlines. |
| D-26 | Active | 2026-12-02 | Milestones are defined in docs/standards/milestones.md (the official definition) and mirrored as GitHub Milestones with no due dates. | The repo file keeps definitions in the decision trail; GitHub shows live progress and lets issues be attached. |
| D-27 | Active | 2026-12-02 | Milestones M-01 to M-08 adopted. A capability matrix is complete when every row has a "Built in?" value, evidence label, evidence basis and source; UNKNOWN is allowed only with a note saying what evidence would answer it. | Gives the D-19 success measures concrete targets and keeps "complete" honest about gaps. |
