---
name: tutorial-step
description: Write or change a step of a build, wiring or test tutorial (hardware/assembly/*.yaml and the pages generated from it). Use before adding, rewriting or shortening any tutorial step, its pictures or its text.
---

# Writing a tutorial step

The rules are in `docs/dev/TUTORIALS.md`. Read it first; this file is only the working order.

1. Find the tutorial's data file in `hardware/assembly/` and its schema. Never edit generated files (`docs/src/data/`, SVGs); change the YAML or the generator in `tools/oniri_gen/`.
2. Write the step as data: id and number (never renumber a published step), title of 4 words or fewer, who and conditions, the parts with counts, one action per frame, at most one line of text, one "Done when" that can be seen or measured.
3. If a mistake in this step destroys a part or hurts someone: add the right-and-wrong pictures, a one-line warning and a two-person check.
4. Put every reason, quote, source and "Not known" in the step's details (the fold-out), not in the step.
5. Count the words of the step, "Done when" included: about 20, never more than 30. More means two steps.
6. Check that every picture has a text description that names the parts and colours, and that colours and icons come only from `docs/src/styles/tokens.css` and the existing icon set.
7. No person's name, supplier contact or product photo.
8. Run `make generate` (twice; the second leaves git clean), `make check` and `make docs-test`. Look at the step on a phone (390 px) and in print.
