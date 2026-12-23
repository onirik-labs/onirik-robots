# How we write build tutorials

The robot is built by people who have never built a robot: a welder, an electrician, a student, a hobbyist. Our tutorials must work for all of them, in any language, and they must work just as well for the AI assistant that many of them will ask for help. This page is the rule book for every build, wiring and test tutorial in this repo. The page "2. Wheels on the table" (`hardware/assembly/motor-test.yaml`, shown at `/robot/start-here/motor-test/`) is the first page in this form.

## The short version

- The picture does the work. Text says only what a picture cannot: a value, a warning, a check.
- One step, one screen, one action.
- About 20 words per step. A title of 2 to 4 words.
- Every step ends with one check that a person can see or measure.
- The why and the sources are behind a fold-out, never on the step itself.
- Every step exists as data, so that a person, a printer and an AI read the same thing.

## Anatomy of a step

From top to bottom:

1. **Number and title.** For example "3c · Red and black in". At most 4 words, a verb or a result. No sentence.
2. **Who and the conditions**, as icons: how many people, the trade (electrician, mechanic, software), "everything off and unplugged". Not as sentences.
3. **The parts box.** Everything this step uses, each with a count: `1×` driver, `1×` red wire, a screwdriver. A step that needs nothing new has no box.
   A bolt with a length ("M4 x 10, washer, nut") gets its picture at 1:1 under its line, with a millimetre ruler: printed at 100 %, a bolt laid on it
   shows whether it is the right one, as in the parts list of a flat-pack manual (`tools/oniri_gen/fastener_pictures.py`).
4. **The picture row.** One frame per action, numbered 1, 2, 3. The same view as the step before. What is new is drawn strong; the rest is grey.
5. **At most one line of text**, only for what the picture cannot show: a value ("24.0 V"), a name on the board ("DC−"), a time ("about 30 s").
6. **Warning**, only if a mistake breaks something or hurts someone. One line, and the matching right and wrong pictures (below).
7. **Done when.** One check, written in the source and kept in the plain-text copy; the page does not show it (owner, 2026-12-14). Something to read, see or measure: "The meter shows 24.0 V." Not "make sure that everything is correct".
8. **Fold-out "Why and sources", not on the table.** The guides for the table have it only in their Markdown twin; a danger or a stop that stands there is also on the step, as `careful` or in `notes`. For the other guides: The reasons, the datasheet quotes, the open questions, the links. Readers who want them open it; the step stays short.

### A step of the table

The guides of the table (`motor-test.yaml`) are read beside a wheel that turns, so they are shorter still (owner, 2026-12-15). The same order on every step: title, picture, the one warning, "You need", the wires with both ends, the lines to do, "Go on only if".

- **No box "Do this" and no box "Write down".** A line to do stands only where the picture and the title do not say it already: at most two, without a heading.
- **"Go on only if" is the `done` of the step**, and here the page shows it. It is the limit itself: "+24.0 V, no minus sign", and not "measure the wires". Never take it out, and never make it softer.
- **The box to tick and the field for a number are in the checklist of the guide**, which a person prints or fills in.
- `notes` is for what the step cannot do without and the picture cannot say: a check, the right tool, who does it, two parts that can be mixed up. Four at most.
- A tap on a picture or a photo opens all those of the step over the whole screen, one at a time.
- A step with a meter has the fold-out "How to use the meter".
- **On the table, short first.** A step shows its picture and photos, the warning, at most two lines and "Go on only if". The parts, each wire with both ends, and the other checks are each behind one fold-out, closed at first and open on paper. A danger of 230 V is never only in a fold-out. A test allows at most 110 words outside the drawings.

## Step 0: check the parts

The first page of the build (part 1, the chassis) starts with every part, bolt and tool of the steps on that page, made from their parts boxes
(`inventory: true`), with the robot at the end of the page as its picture: the parts with their counts, the bolts at 1:1, then the tools. A part that a step only measures and another step fits says `again: true`, so
it is counted once.

## The three picture styles

| Style | When | Example |
|---|---|---|
| **Parts box and picture row** (the default) | Every step | A box with `1×` driver, `1×` red, `1×` black; then frames 1 black in, 2 red in, ✓ pull test |
| **Right and wrong, side by side** | Only where a mistake destroys a part or is dangerous: polarity, power on, the relay, the emergency stop | Green tick: black at DC−, red at DC+. Red cross: swapped |
| **Real photo with numbered marks** | Added as soon as a real photo of the step exists; it does not replace the drawing | A photo of the board with ring 1 on DC− and ring 2 on DC+ |
| **Turned over** (`turned: true` on a frame) | Work under the robot: the frame is drawn underside up, as it lies on the bench; a round arrow marks the frame where the view turns over or back | Step 9: the wheel brackets on the upturned frame |
| **On the bench** (`bench: [parts]` on a frame) | A sub-assembly made before it goes on the robot, larger, in a dashed box of its own, as the call-outs of a building-toy manual | Step 18: the lidar on its plate |

Not used: wordless pages without any value (we need numbers such as volts), emoji as icons (they look different on every phone and read as a joke next to 24 V), and generated video or AI-drawn pictures of the hardware (they invent terminals and colours).

## Drawings

- Drawings are generated from the robot's data, never drawn by hand, so that they change when the design changes. A step's picture comes from `tools/oniri_gen/` and its data file in `hardware/assembly/`.
- Line drawings with few confident shapes, in the colours of `docs/src/styles/tokens.css`. No colour is defined anywhere else.
- **Each colour means one thing, everywhere:** red is + (and the red wire), black is − (and the black wire), green is done or right, a red cross is never, the highlight colour is "this is new in this step". Nothing else uses these colours.
- Every icon comes from our one icon set (`docs/src/data/motor-test/thing-*.svg` today). A new part gets a new icon in the same style before it appears in a step.
- Every picture has a text description (`<title>` in the SVG) that says what it shows, including the names and colours: "The black wire goes to DC−, the red wire to DC+". This is for screen readers and for AI assistants.
- Real photos: our own only, never product photos from shops or makers.

## Words

- About 20 words per step, the "Done when" included. Count them; more than 30 means the step is two steps.
- Write for someone who knows their own trade but not robots. No jargon without its picture. Use the names that are printed on the part ("DC−", "CANH").
- Short active sentences, imperative: "Clamp the plate." One term per thing, always the same.
- Numbers with their unit and their limit: "24.0 V", "under 1 V", "about 30 s".
- Never say "simply", "just", "easy" or "carefully". Say what to do instead.
- Every fact about a part that we did not measure ourselves has a source in the fold-out. What nobody knows yet says "Not known" there, and the step does not guess.

## Safety

- A step that can destroy a part or hurt someone has a right-and-wrong picture and a one-line warning, and its "Done when" is checked by two people.
- The way to cut the power is shown before the first step that switches it on.
- The tutorial stops ("Stop here") where the design is not finished, instead of improvising.
- An AI assistant may help a person check a step. It never replaces the check: the person still reads the board.

## Made for AI assistants too

Everybody can ask an AI today, so every tutorial must be as clear to an assistant as to a person.

- **Data first.** A tutorial is a YAML file in `hardware/assembly/` with a schema. The page, the print version and the text for AI are all generated from it. Nobody writes the same step twice.
- **Stable ids.** Every step has an id (for example `check_wires`) and a number (`3a`) that do not change once published, so that a link or an AI answer can point to it.
- **Plain text version.** Each tutorial is also published as plain Markdown at `tutorials/<name>.md`, and each step at `tutorials/<name>-<step>.md` (`docs/src/scripts/plain.ts`). The site's `llms.txt` lists them, so an assistant can read a tutorial whole. Each guide with steps also has its Markdown twin at its own address plus `.md`, such as `start-here/motor-test.md`, and a link to it at its end.
- **"Ask your AI" button** (planned). It copies a ready prompt with the step's parts, actions, values, "Done when", its warnings and the rule "if you are not sure, stop; never guess a polarity". The person pastes it, with a photo of their work if they like, into any assistant. The page itself calls no AI service.
- **Pictures with words.** Because every picture has a text description, an assistant knows what the drawing shows without seeing it.

## Before you publish a step

- [ ] Title of 4 words or fewer; about 20 words in the whole step.
- [ ] Parts box with counts; one frame per action; same view as the step before.
- [ ] One "Done when" that can be seen or measured.
- [ ] Right-and-wrong pictures and a warning, if a mistake breaks something.
- [ ] Colours and icons only from `tokens.css` and our icon set.
- [ ] Every picture has its text description.
- [ ] Sources and open questions in the fold-out; nothing guessed.
- [ ] No person's name, no supplier contact, no product photo.
- [ ] `make generate`, `make check` and `make docs-test` pass; looked at on a phone (390 px) and on paper.

## Where these rules come from

- Heiser, Phan, Agrawala, Tversky, Hanrahan: instructions built on cognitive design principles cut assembly time by about 35% and errors by about 50%. https://graphics.stanford.edu/papers/assembly_instructions_study/ and https://graphics.stanford.edu/papers/assembly_instructions
- iFixit: one idea per line, split a step with more than 4 or 5 marks, marks in a fixed colour order, pictures carry the explanation. https://www.ifixit.com/Info/Writing_Guides and https://edu.ifixit.com/write-guide-text
- IKEA: clarity and continuity, start with the finished product, pictures that work in every language. https://www.fastcompany.com/3052604/how-ikea-designs-its-infamous-instruction-manuals
- LEGO and IKEA: the parts of each step, with counts, before the step.
