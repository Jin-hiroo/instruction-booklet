# Quality checklist

Answer every item with PASS, FAIL or N/A (only where the item says "if"). One FAIL and the booklet is not finished: repair it, or tell the user which item failed and why. Copy the table into `NOTES.md` beside the booklet, with a page number for every FAIL. "Report" is `report.json`, "guide" is the user's written build guide or parts list.

## A. Input (before planning)

| # | Pass if |
|---|---|
| A1 | Every part in scope has a mesh, or a `make` with sizes from the guide or data sheet. None was drawn by eye |
| A2 | Every size, torque, time, temperature and voltage in the plan can be traced to a file of the project, a data sheet, or an answer of the user |
| A3 | Everything not known was asked (`questions.md`), or stands in `open` **and** in the step it concerns |
| A4 | `bom` was copied from the project's list, not counted from the steps |

## B. Steps

| # | Pass if |
|---|---|
| B1 | Each step has one place of work, one direction and at most one tool |
| B2 | No step adds more than 7 parts or 4 kinds, except equal parts going in the same way (then one kind, up to 12) |
| B3 | Half of all steps or more add at most 3 parts |
| B4 | Nothing has to be taken off again that an earlier step put on, unless the step says so |
| B5 | Before anything is covered, closed or glued, a step or `sheet` before it has shown it |
| B6 | The program reports no error, and each warning is repaired or explained in `NOTES.md` |

## C. Pictures (look at every page at full size)

| # | Pass if |
|---|---|
| C1 | On every step page a finger can be put on each new part at once: it floats with an arrow, is outlined, or stands in a white box |
| C2 | Each arrow head ends at the right opening, and the opening can be seen |
| C3 | No new part is hidden for more than about half, or a close-up shows it |
| C4 | The camera is the same as in the step before, or the turn sign is there |
| C5 | Every hidden or far end (nut behind a plate, second plug of a cable) is shown somewhere |
| C6 | Look-alikes that occur in the booklet have different labels **and** different colours |
| C7 | Nothing overlaps, is cut off by mistake, or is smaller than 6 points |
| C8 | In each frame of a `sheet` the thing to compare is what stands out most |
| C9 | Each number to be measured is a dimension line (`dims`) between two edges, not only a sentence |

## D. Tools, screws, wires, glue (if the project has them)

| # | Pass if |
|---|---|
| D1 | Each tool of the first page is used in a step, and each step that needs one shows it with its size |
| D2 | Each screw shows its length at the hole, and each length is printed once in real size on each page that uses it, or on page 2 |
| D3 | Each step with a screw says or shows how tight, where it is not simply "until it stops in metal" |
| D4 | Each screw left loose is tightened in a later step, and both steps name each other |
| D5 | Each cable has both ends on a page, each end with the name printed on the board |
| D5b | Each cable, hose or belt longer than a hand's width has a page that shows its whole way with a frame at each point where it is held |
| D6 | `power_off` stands before the first wire and after each test under power |
| D7 | Each glue, paint or cooling step has a waiting time or an open point |
| D7b | The place of each glue is shown on the bare part, and nothing is glued, cut off or closed before the last adjustment whose remedy needs it open |
| D8 | Each step that cannot be undone has the sign `one_way`, and the page before it is a check |
| D9 | Each danger on page 2 is repeated in the step in which it occurs |
| D10 | Each printed part that must move or be pressed in is tried before something is built on it |
| D11 | Each typed command is a `type` sign, and what it needs (program, folder, file) stands under `ready` |
| D12 | Each adjustment names target from ... to, value to change, **which way**, step size, starting value and limit |

## E. Tests

| # | Pass if |
|---|---|
| E1 | Each unit that does something ends with a `sheet` that shows what to do, what must happen, and with `back` where to go if not |
| E2 | Each test can be done with what is built at that moment (power, program, other units) |
| E2b | Each remedy (`fail`, fault table) can still be carried out at that moment, and its material is on the list |
| E2c | For each command, the word to look for in its answer is printed as the program writes it; for each settings line to change, the whole line before and after. Or both stand in `open` |
| E2d | Each part that is set at a place no hole or stop gives has a dimension or a page in real size, and pages in real size carry the bar of 50 mm |
| E3 | If a motor, board, lamp, switch or sensor can be tried on the table, it is tried before the step that builds it in |

## F. Whole booklet

| # | Pass if |
|---|---|
| F1 | Every screw, nut, cable, plug, tie and tool of the guide was pointed at on a page, one by one |
| F2 | Every warning of the guide is a sign, a picture, a `sheet` or a line on page 2 |
| F3 | No word stands on a step, comparing or chapter page (the program reports none) |
| F3b | Each entry of `words_at_the_end` was tried as a picture first; what is left is named in `NOTES.md` with the reason. No danger, value or test was dropped to avoid a word |
| F3c | A reader without the last pages names every sign and tool picture rightly |
| F4 | No logo, name, sign, character or typeface of LEGO or another maker, except the names of bought parts |

## G. Reading test (`SKILL.md`, step 7)

| # | Pass if |
|---|---|
| G1 | A fresh reader who saw only the pages named the right parts and counts in every step |
| G2 | ... and the right place and direction in at least 95 % of the steps, and in **every** step with a red sign or a wire |
| G3 | Every point the reader had to guess was repaired, or stands in `open` |
| G4 | The last round was done by a **new** reader on the final pages |
