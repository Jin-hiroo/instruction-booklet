# Symbols

All signs are drawn by `scripts/booklet.py`. They are our own drawings: never copy a sign, picture, logo or typeface from LEGO or another maker. One sign has one meaning in the whole booklet, and must be understood without an explanation: there is no page that explains them in words (a booklet with `"legend": true` or `"wordless": false` has one).

## Signs in the picture

| Sign | Means | Key |
|---|---|---|
| Thin arrow, starts at a part that floats | this loose part goes in here, along this line. The head ends at the opening | `from` |
| Coloured outline | new in this step, already drawn in place | automatic, or `highlight` |
| Black line with a black head, right angles, white edge | what was built in the box belongs here | automatic for a white box or a unit built on its own pages |
| Thick arrow with a cut tail, straight or curved | move, press (straight) or turn (curved) something that is already there | `slide`, `moves` |
| White box | build this on the side first | `model` in `add` |
| Small 1, 2, 3 in the box | order inside this one step | automatic |
| `2x` at the box | make it this many times | automatic |
| Faint picture above the parts box | this is what the next steps make | automatic, sub-assembly with its own pages |
| Square with two curved arrows | the model has been turned | automatic when `view` turns by more than 20 degrees; `turn: true` for less |
| Number in a circle | length in mm (screws, rods). It stands in the parts box **and** at the part | `label`, `shape: "circle"` |
| Letter or number in a square | side (L, R) or size that is not a length | `label`, `shape: "square"` |
| Red frame or red circle with a line | look closely: compare with yours | `check`, `frames` |
| Green tick, red cross | right and wrong, side by side | `wrong` |
| Black line with two heads and a number | this distance, measured between the two thin lines | `dims` |
| Tick in a box at the top of a page | nothing to add here: compare or test | `sheet` |
| Bar at the foot of the page with a nut on it | how far one is | automatic |
| `1:1` | printed in real size: lay the part, or the whole unit, on it | `ruler`; `sheet` with `real` |
| Red cross, arrow, number | not like the picture: go back to this step | `sheet` with `back` |
| Open book | the last pages have words about this step. As few as possible | automatic, from a `note` and other words |
| Plus and cube in a circle | this part does not lie in the bag of this chapter | `loose` |

**Colour.** Colour alone never carries the meaning: the form (thin with a floating part, black with corners, thick with a cut tail) does. That is also what the sets do: the forms are the same in all of them, the colours are not (`evidence.md`, arrows). Within one booklet the colours stay: insertion green, joining black, warning and checking red. If a part is itself green, the thin arrow is drawn in the second colour so that it stands out.

## Pictures of tools

Beside the step number and before step 1, each with its size as a number (`"Hex key 2.5 mm"` becomes the picture and `2.5 mm`). Known by their English names: ruler, knife, hex key, screwdriver, (side) cutters, saw, file, caliper, (set) square, (luggage) scale, tape, glue, drill, pliers, soldering iron, brush, wrench, hammer, pen, computer, each with nothing but a size behind it. A name that says more (`"Torque wrench"`, `"Glue for wood"`) gets no picture, because the rest would be lost: it is printed before step 1 and on the last pages. Give it a picture of its own only if that picture says it all. Any other tool or language: `"icons": {"Inbus 2.5": "hex_key", "pull_hook": "hook"}`, a name of this list (`hex_key`, `iron` with an underline as in `TOOLS`) or a part of the plan, whose picture is then used.

## Framed signs (DIY extensions, not from LEGO)

They stand beside the step number: a drawing and, where needed, a number with its unit (`10 min`, `0.5 Nm`, `USB`). The words in the table are printed only with `"wordless": false`. Words in `text` go to the last pages, so write `"10 min"`, not `"wait 10 minutes until it is dry"`; only the command of `type` stays as it is, with its blanks and lines (a line too long for the page is broken, with a warning; a tab, and a character the typeface lacks, are refused). `"10 to 15 min"` is printed as `10 - 15 min` and `"at most 3 mm"` with the sign for it; `from ... to` stays in words except in `dims`, because it may be a change. The built-in typeface has no ohm sign: give the `theme` another `font`. A red border means danger or no way back.

| `sign` | Word printed | `text` | Use when |
|---|---|---|---|
| `power_off` (red) | power off: | needed: which plug | before the first touch of a wire, and again after each test under power |
| `power_on` | power on: | which plug or switch | a test needs power |
| `wait` | wait | needed: how long | glue, paint, cooling, charging |
| `glue` | glue: | needed: which, and where | glue, thread locker. Picture: a glue bottle with a white drop (two readers could not tell what liquid a plain blue drop was). A drop drawn on the model is white, too |
| `tape` | tape: | needed: which, and round or on what | insulating, masking or double-sided tape |
| `hand` | finger-tight | optional | a screw into plastic, or a tool would do harm |
| `tight` | tighten | needed: how far | final tightening: torque, or a visible end, from the guide, a data sheet or the user ("until the head touches" is right for many screws and wrong for a clamp, a spring or a gasket) |
| `loose` | leave loose | step that tightens it | something is still to be aligned |
| `measure` | measure | needed: what and how much | a distance has to be set or checked |
| `cut` | cut | needed: length | wire, tube, tape, wood |
| `drill` | drill | needed: diameter, depth, material | |
| `file` | file or sand | what | removing supports, freeing a fit |
| `heat` (red) | heat | needed: temperature or tool | heat-set insert, shrink tube, soldering |
| `one_way` (red) | cannot be undone: | needed: what is final | see section 7 of `diy-extensions.md` |
| `test` | test: | needed: what must happen | a quick test inside a step; a larger one gets a `sheet` |
| `click` | push until it clicks | optional: what must be flush then | connectors with a latch, clips, snap fits: the sound is the proof. LEGO has a sign for this, too (71860), drawn differently |
| `type` | type: | needed: the command, letter for letter | something is typed at a computer |
| `wear` (red) | wear | needed: what | wordless: pictures for glasses (goggles), gloves and mask, also together. Everything else, also a kind ("heat-resistant gloves") or a "no", shows a warning triangle and the book, so that no picture says the wrong thing. Put it into `safety`, too |

At most 3 framed signs at one step. More means that the step holds two jobs: split it. One exception: a chain that is always done as a whole, in the order of the signs (`power_on`, `type`, `wait`, `power_off`). In another language translate the words in `words` (`sign_wait` and so on).

## Which sign for which doubt

Ask of every new part: *which one, where, which way round, from which side, how far?* Give one sign for each question that the picture leaves open, and none for the others.

| The reader could doubt | Sign |
|---|---|
| nothing: the part is large, differs in colour, the camera has not moved | none, or the outline that comes by itself |
| which part: two look alike | label and own colour; a screw also `ruler` |
| which hole, or from which side | `from` with an arrow per hole |
| it is small, or made of several parts first | white box and black line |
| which way round, and both ways fit | `wrong` |
| exact place cannot be judged in the slanted view (row of holes, gap, angle) | `check` or `sheet`, straight on, with `frames` |
| it goes in behind or below | turn the model; never an arrow that points away behind the model |
| how far, how tight, how long | framed sign with a number, `dims`, or the end state in a `check` |
| whether it works | `sheet` with `moves`, `dims` or `frames`, and `back` |
