# Onirik V0 — visual design spec

The landing page (oniriklabs.ai), the robot pages and the docs have one look, "Clean white" (owner, 2026-12-22): white pages, near-black text, thin grey lines, the orange of the logo as a small accent, Barlow type.
The landing page is in another repository, so what both share is written twice and has to change in both.
Tokens live in `docs/src/styles/tokens.css`; this file explains how to use them.

## Tokens

| Role | Token | Light | Dark (docs only) |
|---|---|---|---|
| Page background | `--oni-bg` | `#FFFFFF` | `#0E0F13` |
| The column with the menu of the docs | `--oni-side` | `#F8F9FA` | `#131419` |
| The page or the sheet one is on, in a menu | `--oni-chosen` | `#ECEEF1` | `#2A2C35` |
| Cards, panels | `--oni-surface` | `#FFFFFF` | `#17181E` |
| What lies on a card: code, switches | `--oni-surface-2` | `#F4F5F7` | `#24262E` |
| Headings, values, the main button | `--oni-ink` | `#0B0B10` | `#F4F5F7` |
| Body copy | `--oni-ink-2` | `#3A3D45` | `#CDD0D7` |
| Captions, labels | `--oni-muted` | `#5F636D` | `#A0A4AE` |
| The outline of a card, a picture, a button | `--oni-edge` | `#C9CDD3` | `#4A4D57` |
| Thin lines inside a card and between parts of a page | `--oni-line` | `#E3E5E9` | `#2E3038` |
| **The brand, in text**: the name of the robot above a title | `--oni-brand` | `#C2410C` orange | `#FF8A61` |
| **The mark**: the selected part, what a step adds in a picture | `--oni-mark` | `#1854BE` blue | `#8FBBFF` |
| Focus, what the pointer is on, what is chosen | `--oni-accent` | the brand | the brand |
| Status: live / not decided | `--oni-ok` / `--oni-soon` | `#17704A` / `#A34700` | `#5CCB92` / `#EDB26A` |
| Wires in a picture: + and danger / - | `--oni-wire-plus` / `--oni-wire-minus` | `#C9301F` / `#14141A` | `#F0695B` / `#08080C` |
| The cores of a mains cord: brown / blue / green / its yellow stripe | `--oni-core-brown` / `--oni-core-blue` / `--oni-core-earth` / `--oni-core-stripe` | `#A9683A` / `#2F7FE0` / `#2FA35A` / `#F2D21B` | the same |
| The logo / its open panel, and the line under a link and under the page one is on | `--oni-logo-ink` / `--oni-logo` | `#0B0B10` / `#FF5B2E` | `#ECE8E0` / the same |
| Parts of the 3D model | `--oni-system-<system>` | one per system, see `tokens.css` | |

Orange is small: the name of the robot, the line under a link, the page one is on. It never fills a large area. `--oni-logo` is too light for text on white, so words use `--oni-brand`.
Orange and red are close to each other, and red means danger or the + wire. So orange never stands inside a picture of wires or a warning: there what a step adds is blue.

The dark theme comes first in `tokens.css`: `tools/oniri_gen/tokens.py` takes the first value of each name for the films of the simulation, which are dark.
The block for paper at the end of the file repeats the light colours.

Type: **Barlow** 400 and 600 for everything one reads, also small labels, **Barlow Semi Condensed** 700 for titles and large numbers, and the **monospace font of the visitor's system**
for code only. The fonts are npm packages and come from our own site.

Shapes, the same as on the landing page: an outline of 1px, 16px radius for cards and pictures, 8px for buttons, 6px for a label. Only a switch and a number in a circle are round.
The page is white and has no pattern. Text stands on it directly, without a box around it. Above a title stands the name of the robot in orange.

## The bar

Every page has the same bar, in the same place: the Onirik logo, which leads to the landing page, then Robot, Simulate, Docs, Contact.
The page one is on has dark text and an orange line. It is `components/SiteBar.astro` with `styles/site-bar.css` here, and the part `.site-bar` of
`index.html` and `404.html` in the main site. `make journey-test` compares labels, order, targets, size and position.
In the docs the bar also holds the search, the theme switch and the link to GitHub. Nothing else goes in it.

The robot page and the page with the drawings belong together. Both have a second line below the bar, in the same place: 3D view, Drawings. It is `components/RobotNav.astro`.
Both are "Robot" in the bar, and their links take the chosen part along.

Going from page to page is a fade of 0.2 seconds with the bar held still. It is CSS only, and off for visitors who prefer reduced motion.

## The robot

- It is the first thing on its page: on a white card, lit from the front left, with a soft shadow. The film is on the landing page only.
- Each system has its own colour, and every part has dark edges, as on a drawing.
- Blue belongs to the selected part and to the dimension lines, because orange is close to the colour of the sensors. The other parts turn to glass.
- The drawing that stands in for the 3D view is in the page, in `currentColor`, so it has the colour of the lines.

## The drawings

- The sheet is the hero: dark lines on the page, in `currentColor`, as large as the window allows. Its tools stand in one line above it.
- The accent marks the part that somebody tapped. Amber (`--oni-soon`) is only for "Do not cut yet", which stands on the page, on the sheet and in the files.
- This is the one page in two languages. The menu and the rest of the site stay in English.

## The steps of a tutorial

- One step on the screen: picture, warnings, what you need, at most three lines, "Done when" in a green frame, and the rest closed. Back and Next stay at the bottom.
- In a picture, what the step adds is blue (`.new`), and what is there already is grey (`.old`). A wire has its real colour and its name beside it, so nobody needs the colour to read it.
- Red is only for the + wire, for what is dangerous, and for the line that says how to cut the power. The black wire lies on a light line.
- A picture is 360 units wide, so that its words can be read on a phone.

## Building blocks

- **Status label**: an outline, text and dot in the colour of the status: "Onirik V0 · drives by hand".
- **Buttons**: primary: near-black with white text, orange under the pointer. Secondary: white with an outline. Both at least 48px high in the page, 36px in a toolbar.
- **Cards**: `--oni-surface`, an outline, 16px radius. Small things inside a card have a thin line. A chosen card has a line in the accent. A concept has a dashed control.
- **Links**: near-black, 600, with an orange line of 1.5px below; orange under the pointer. The landing page has the same.

## Rules

1. Colour has a meaning. Orange is the brand, blue is the mark, red is danger or +. None of them is decoration.
2. Text has a contrast of at least 4.5 to 1 in both themes (`docs/tests/layout.spec.ts` measures it).
3. Real photos of the robot replace renders as soon as they exist; renders are labelled "concept".
   Shoot V0 in front of a plain light wall, three angles, soft light.
4. Short copy: one idea per block, no jargon on top-level pages; detail lives in the docs.
5. Mobile first: every layout fits 390px without a horizontal scroll, with 20px side padding.
6. No hex values outside `tokens.css`.
7. The robot pages are always light. The docs have both themes. The docs start light, and the switch in the bar changes it.

## Naming

The product name is in `robot.yaml: name` and `astro.config.mjs: title` only. Generated data takes it from there.
