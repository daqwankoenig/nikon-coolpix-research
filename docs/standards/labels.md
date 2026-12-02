# Label standards

The GitHub labels page is the live list of labels. This file holds the rules for using them.

## Label groups

| Group | Labels | Rule |
|---|---|---|
| Model | p500, p510, p520, ... | One per camera folder in models/. Lowercase model name. Created when a model joins (model intake). |
| Adopted goal | CAP-001, CAP-002, CAP-003 | Only for capabilities adopted as goals. Name = catalog ID. Created when a goal is adopted, never for other catalog rows. |
| Area | hardware, firmware, ptp | Which part of the research the issue covers. |
| Type | finding, question, standards, documentation, bug, new-model, new-goal, new-capability | What kind of issue or pull request it is. |
| Status | needs-evidence, blocked, duplicate, invalid, wontfix | Where it stands. |
| Community | good first issue, help wanted, accessibility | Helps outside contributors. |

## Rules

1. Every research issue gets at least one model label and one type label.
2. A finding about one model only gets that model's label. Use more than one model label only when the issue compares models; it never makes one model's finding true for another.
3. Capabilities that are not adopted goals do not get labels. Put the CAP-### ID in the issue title instead, for example "CAP-012 Toggle long exposure (P520)".
4. Use needs-evidence when a claim has no source, or its label is above what its source supports.
5. Only the project owner adds, renames or removes labels. Every such change is recorded in decisions.md.
6. Renaming a label is preferred over deleting it, so tagged issues keep their history.
