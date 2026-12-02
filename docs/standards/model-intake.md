# Model intake checklist

1. Registry row complete (exact Nikon name, regional variants, family, official source links).
2. Model folder created from `templates/model/`.
   - `specifications.md` created from `templates/model/specifications.md`, all values UNKNOWN.
   - In every file copied from `templates/model/`, replace `<MODEL>` including its backticks with the model name, so it shows as plain text (for example, "# P520 firmware").
   - Where `<MODEL>` sits inside a longer code path, replace only the placeholder and keep the outer backticks (for example, `firmware/original/P520/`).
3. Every capability starts UNKNOWN; every step starts Not started.
4. Official sources recorded as links, with date checked and the firmware/region each covers. No Nikon files copied.
5. `known-facts.md` starts empty. Nothing carried over from another model.
6. A named owner and a reason (why this camera, who asked).
7. One-line status in `README.md`.
