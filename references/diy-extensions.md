# DIY extensions: what brick booklets do not cover

Nothing in this file is a LEGO finding, except where [L] stands. Every rule carries its source:

- **[M]** seen in an official manual. `code:page` (PDF page): `HEM` IKEA HEMNES 3-drawer chest, `MIT` IKEA MITTZON desk frame, `VOR` Voron V0.2r1 printer, `CRE` Creality Ender-3 V3 SE, `K99` Velleman K8099SE clock kit, `K89` Velleman K8089 clock kit, `ADA` Adafruit Adabot, `EST` Estes 1221 rocket. A rule seen in one manual only is an example of good practice, not a standard.
- **[T]** found in our own reading test: a fresh reader had to guess at exactly this point of a booklet that did not follow the rule (`evidence.md`, reading test).
- **[L]** a rule of `lego-rules.md`, by its number.
- **[G]** general workshop knowledge, not taken from a manual. Check it against the data sheet of the thing in hand. If the two differ, the data sheet wins.

Values in a booklet (size, torque, time, temperature, voltage) come from the project's files, the data sheet, or the user. If none of them gives the value, it goes into `open`, never into a step.

## 0. Without words

The booklet has no words in its steps (`SKILL.md`). Many rules below name `note`, `fail` or a sentence as the place for something, because the manuals they come from use text. What must be **said** stays the same; say it like this:

| The rule asks for | Draw |
|---|---|
| "until the head touches", "flush", "2 mm deep" | `check` of the end state straight from the side, or `dims`; torque as sign `tight` with `0.5 Nm` |
| "must run free", "must spring back" | `sheet` with `moves`, `"both": true`; the part in both looks (`state_of`) |
| "try without glue first" | the same step once without the sign `glue`, and a `sheet` |
| "in this order" | white box with 1, 2, 3, or one step for each |
| "not the other way round" | `wrong` |
| "if not, go back and ..." | `back` with the number of the step where it can be put right |
| "one drop here, none there" | `check` with `frames` on the bare part, sign `glue` |
| "hold it by the rim", "press here" | thick arrow (`slide`) at the place |
| which pin, which wire | `print` on the board, colour of the wire, `check` large enough to read it; a `table` of colours and pin names has no words |
| what the program answers | `table` with the literal answer. It counts as words and goes to the last pages |
| which way to correct a value, limits, causes of faults | rarely possible as a picture: `note` or a `table` at the back, and tell the user |
| danger | red sign in the step, sentence in `safety` before step 1 |

## 1. Tools and consumables

| Rule | How in the plan | Source |
|---|---|---|
| One page before step 1 shows every tool with its size, and every consumable | `tools`, `consumables` | [M] HEM:3, K99:3, K89:4, EST:1, CRE:6 |
| A step that needs a tool shows it in that step, with its size. It is not enough that it stood on the first page | `tools` of the step | [M] HEM:8, HEM:13, VOR:29 ("2mm hex drive") |
| Name the kind of tool when the usual one does not reach: ball end, long shaft, thin blade | `tools`: `"2 mm ball end"` | [M] VOR:44, VOR:46 |
| A bought part whose size decides whether it fits (cable tie through a slot, wire in a terminal) has this size in its name: "Cable tie, at most 3.6 mm wide" | `name` | [T] |
| Consumables stand with an amount when the project gives one | `"Tape, 4 x 10 cm"` | [M] EST:6 (tape 4 in) |
| Glue, tape and screwdrivers have a kind and a size, or stand in `open`: "glue" and "small screwdriver" are not enough | `tools`, `consumables` | [T] |
| No tool in the list that no step uses, no tool in a step that is not in the list | checklist | [G] |
| Hands only, where a tool would do harm | sign `hand` | [M] HEM:8 (a hand drawn beside the dowels) |

## 2. Screws and other fasteners

| Rule | How in the plan | Source |
|---|---|---|
| Thread, length and head stand **at the hole**, in every step, not only in the list | `label` with the length, `name` with thread, length, head | [M] VOR:35, VOR:46, CRE:7 to 9 |
| Two fasteners in one booklet that differ by 5 mm or less in length or by one size in thread: different label **and** different colour in the picture; both also in real size | `label`, `color`, `ruler: true` | need seen in [M] VOR:27 (M3x6 next to M3x10), HEM:8 (wrong dowel crossed out); the 5 mm limit is [G] |
| Say how the length is measured when both kinds occur: under the head, but a countersunk screw over all | `note` at the first countersunk screw | [M] VOR:134 |
| Name what the screw goes into when it is not visible: nut, insert, bare plastic, wood | `note` or the nut in the same step | [M] VOR:38 |
| Nuts that must be in place **before** a slot or hole is closed: a step of their own, with the count, and a count check just before closing | step, then `sheet` with `frames` round each nut | [M] VOR:27, VOR:30, VOR:62, VOR:96, VOR:241 |
| Tightening has three states and each step with a screw is in one of them. **Loose**: something is still to be aligned; name the step that tightens it. **Finger-tight / until it touches**: into plastic. **Tight**: the rest | signs `loose`, `hand`, `tight` | [M] VOR:120 with VOR:125, VOR:134, VOR:164; the three names are ours |
| A step that leaves screws loose has a later step that tightens them, with the same screws marked | second step with `check` on the screws, sign `tight` | [M] VOR:29 then VOR:47 and 48, VOR:120 then VOR:125 |
| Order of tightening when it matters: from the middle outward, or crosswise; number the screws in the picture | `tags` in a `sheet` | [M] VOR:21 (rail, middle outward), VOR:48 (numbered screws); crosswise is [G] |
| Screw straight into plastic: stop when the head touches | sign `hand` with text, or `tight` with `"stop when the head touches"` | [M] VOR:245 (over-tightening strips the plastic) |
| Torque in Nm only if the project or data sheet gives it | `tight` with the value | [G] |
| Thread locker, washers, spring washers: shown as parts or named in the step. Never on a thread in bare plastic unless its maker allows it | `add`, sign `glue` | [M] VOR:44, VOR:150, CRE:6; plastic: [G] |
| Cable tie: show where the band runs and on which side its head lies. A tie drawn closed does not say how it gets there | `check` with `frames` round the head, `note` | [T] |
| Turning direction, where a quarter turn locks (cam locks) | `note` or `moves` | [M] HEM:13 to 15, HEM:18 |

Real-size pictures: print the screw in real size on the page that uses it (`ruler`), and one line on page 2 or 3 to check the printer's scale. In the manuals read here only IKEA draws fasteners large with a part number (HEM:5 to 9) and none is marked 1:1; the real-size mark comes from Technic booklets (`evidence.md`).

## 3. Measuring, cutting, drilling, tolerances

| Rule | How in the plan | Source |
|---|---|---|
| A place without a hole or stop, on a unit of at most about 25 x 15 cm: print the unit in real size and let the reader lay the real one on it, instead of measuring. Only if the page can be printed; on a screen the dimension stays | `sheet` with `real` | LEGO rule G9; the last sentence is [G] |
| Every dimension is measured from an edge that the reader can touch, and both ends of the arrow are shown | sign `measure`: `"38 mm from the end of the bar"`, `sheet` straight on with `frames` | [M] VOR:22 (38 mm from the edge), VOR:26, EST:1 |
| One unit in the whole booklet. A second one in brackets only if the reader needs it | text | [M] EST:1 to 3 (inch with cm) |
| Marks are made in one step, cutting or drilling is the next | two steps, signs `measure` then `cut` or `drill` | [M] EST:1 (mark, then cut), HEM:23 |
| Drill: diameter, depth, material. Pilot hole and through hole are different steps | sign `drill`: `"3 mm, 30 mm deep, wood"` | [M] HEM:23 (8 mm, 70 mm deep or 3 mm, 30 mm deep, by wall), VOR:12 |
| Use the part itself or a printed guide as a template when there is one | `note` | [M] VOR:12, K99:5, K89:6, EST:2 and 3 |
| Equal distances: say "equal", do not give two numbers that must be compared | `frames` round both gaps, `note` | [M] HEM:20 (X = X), VOR:48 |
| A tolerance is written as from ... to, never as "about" | `"37.0 to 37.5 mm"` | [G]; the manuals mostly give one number (VOR:57, VOR:71) |
| A check dimension after each stack that can add up its errors | `sheet` with `note`: `"The stack is 18 mm high."`, `fail` | [M] VOR:71 |
| Cut list as a table before the first cut: piece, material, length, number, where it goes | `tables` with `place: "front"` | [M] VOR:13 to 15 in drawings; the table form is [G] |

## 4. Glue, paint, waiting

| Rule | How in the plan | Source |
|---|---|---|
| Where glue goes is shown on the bare part, before the other part is in the picture. A sign that says "1 drop between horn and crank" is not enough: a reader asked where on it | `check` with `frames` on the bare face, or a step of its own, sign `glue` with name of the glue | [M] EST:1 (bead between two marks), EST:2, EST:3; [T] |
| **Glue comes after the last adjustment that could need the parts apart again.** Read every `fail` and every remedy in a table: can it still be done once the glue is hard, the tie cut, the lid closed? If not, move the glue behind it | order of the steps | [T] ("turn the horn by one tooth" stood two steps after the horn had been glued into the crank) |
| Say where glue must **not** go | text of `glue` or `wrong` | [M] VOR:161 (not on the threads, not on the bearing) |
| Dry fit before glue, always, as a step of its own | sign `test`: `"without glue"` | [M] VOR:160 (check the fit of the bearing first); as a general rule [G] |
| Every wait is a sign with a time and what may be done meanwhile. The time comes from the package | sign `wait`: `"30 min: go on with chapter C"` | need seen in [M] EST:2 and 3: seven "LET DRY" without a time, and the reader has to guess. The time is our addition |
| How to hold the parts while the glue sets | `note` | [M] EST:2 ("hold until set") |
| Paint: before assembly if parts cover each other, after it if one colour runs over several parts. Layers and waiting between them each count as a wait | steps, sign `wait` | [M] EST:3 (primer, dry, sand, repeat); the choice of order is [G] |
| Surfaces for tape or glue: clean, say how firmly to press and that the position cannot be corrected | sign `one_way` | [M] VOR:198, VOR:193; ADA:38 |

## 5. Wiring

| Rule | How in the plan | Source |
|---|---|---|
| **Power off** stands as the first sign on the first page of every wiring chapter, and again on the first step after each test under power | sign `power_off` with what to unplug | [M] VOR:201, MIT:1 (unplugged, step 1); repeating it is [G] |
| Mains voltage: only a qualified person. If the project has mains wiring outside a closed, certified power supply, the booklet says so and leaves these steps out | `safety`, `open` | [M] VOR:203 |
| Voltage switch or type of supply is set and checked before the first power on | step with sign `test` | [M] VOR:197, CRE:10, K89:10 (AC not DC) |
| One cable per step. Both ends are shown, each with its pin name as printed on the board | step, `check` with `width` on each end | pin names: [M] ADA:54 to 56, K89:10; one per step: [G], from an earlier reading test |
| All connections in one table: from, pin, colour, to, pin. It is a page of its own before the first wire | step `table` | [M] VOR:210 (one diagram of the board), K89:14 and 15; the table form is [G] |
| Wire colours are the real ones. If the kits differ, the pin name counts and the booklet says so | `note` in the table | [M] VOR:203, VOR:207 (colours differ by region or have no meaning) |
| A plug with a latch is pushed in until it clicks; without a latch, until no metal shows. Then a light pull | sign `click` with "no metal shows"; `note` | [M] VOR:51 (click); [L] G4; the pull is [G] |
| Polarity is shown with the mark that is on the part itself: band, notch, plus, short leg, red dot | `check`, `print`, `note` | [M] K99:5 to 7, K89:6, 7, 9 |
| Say when the direction does **not** matter, so the reader need not look for it | `note` | [M] VOR:107, VOR:207 |
| Soldering: low parts first, high parts last; a check box for every component; picture of a good and a bad joint | `tables` with a tick column, `wrong` | [M] K89:5 to 7, K99:4 |
| Taping a wire: say which metal must be covered, and whether before or after it is plugged in. "Each bare pin" leaves open which one is still bare | sign `tape`: `"over the metal that still shows at the servo plug"` | [T] twice |
| A plug whose shape can differ from the drawing (three single sockets or one block): say how to tell, and what to do with the wire that must stay free in both cases | `note`, table | [T] |
| A test that needs a hand on the machine while it is under power says that this is meant, and why it is safe here. Otherwise it contradicts the warning on page 2 | `note` of the `sheet` | [T] |
| Wire length and cross-section with the step that cuts it | sign `cut`: `"20 cm"` | [M] ADA:32 to 34, VOR:203, VOR:206 |
| Cable path: a page of its own for each cable longer than a hand's width: the whole machine straight from the side from which most of the way shows, a frame at each point where it is held or passes through, a tag at both ends. Then what to do with the spare length, and what it must not touch. Movement needs slack | `sheet` straight on with `frames` and `tags`, `note` | [L] E5; [M] CRE:10, ADA:57; slack is [G] |
| First power on is a test page: what lights up, what must not get warm, what to do if nothing happens | sign `power_on`, `sheet` with `note` and `fail` | [M] K99:7 (value to measure and five causes), ADA:56, CRE:11 |

## 6. 3D-printed parts

| Rule | How in the plan | Source |
|---|---|---|
| Print list as a table before step 1: picture, name, number, material, which face lies on the bed, supports yes or no. Leave a column out if the project does not state it, and list it under `open` | `tables`, `place: "front"`, part pictures with `rot` as on the bed | [M] ADA:9 (as supplied, no supports, copies of each part), VOR:4 (settings for all parts); columns are ours |
| Built-in supports: a step that removes them, with the finished face shown | step, sign `file` or `cut` | [M] VOR:159 |
| Test fit of moving or press-fit parts before anything else is built on them. Say what is right: "slides on and off by hand" | sign `test`, `fail`: what to sand or reprint | [M] VOR:160 |
| Heat-set inserts: a step of their own on the bare part; which hole, from which side, how deep (flush, or sunk by how much) | `make: insert`, sign `heat`, `sheet` or `check` from the side | [M] VOR:75 (bottom out below the surface), VOR:157 (check that the iron touches nothing else) |
| Iron temperature, if the project gives none: open point, with the maker's value for the insert and the plastic | `open` | [G] |
| Left and right prints: letters in the picture, and tell the reader what tells the real parts apart (a mark, the side of a hole) | `label`, `note` | [M] VOR:75 (sides are embossed), VOR:87 (taller top) |
| Layer lines: a screw or a pull across them can split the part; say which way to press | `note` | [M] VOR:159; pressing direction is [G] |
| Similar parts of the same shape: say that they are the same | `note`: "all 6 are equal" | [M] VOR:70, VOR:76 |

## 7. Irreversible steps

A step cannot be undone if it cuts, drills, glues, melts, snaps on for good, sets a program that erases something, or closes the only way to a place that is still needed.

1. The step carries the sign `one_way` and one sentence: what is final. [M] for the need: VOR:62 and VOR:96 ("last chance" pages before the frame is closed), ADA:15 (erases all files).
2. The step **before** it is a check: `sheet` with frames round what will be closed in or can no longer be corrected. [M] VOR:62 to 65.
3. If two ways round fit, `wrong` shows both. [M] HEM:8 (right and wrong dowel), HEM:16 (right depth, and driven in too far).

## 8. Safety

| Rule | Source |
|---|---|
| General safety on one page before step 1, at most seven sentences, only for dangers this project has | [M] VOR:2, EST:1, HEM:2; seven is ours |
| The danger is named **again in the step**, before the action, with sign and red border: `heat`, `power_off`, `one_way`, `wear` | [M] CRE:23, K99:7, HEM:23 |
| Text says danger, result, what to do: "Tip is 200 degrees C: burns. Hold the part with pliers." | [G] |
| Two people: say so in the step in which it is needed, with what each holds | [G] |
| Things that can fall, slide out or roll away when the model is turned: hold them with tape or a nut, in the step before the turn | [M] VOR:19, VOR:22, VOR:71 |

## 9. Commands, settings and adjusting

| Rule | How in the plan | Source |
|---|---|---|
| What must be true before step 1 is a list with boxes to tick: program loaded, in which window and folder commands are typed, where the settings file lies, parts printed and cleaned | `ready` | [T]; [M] ADA:12 and 13 (the program is loaded before the hardware is built) |
| A command is a sign, letter for letter, never part of a sentence. Its answer is said too: what appears when it is right | signs `type`, `wait`; `note` | [T]; [M] ADA:13 ("a new disk drive will appear called ...") |
| What the program answers is printed letter for letter, at least the word to look for and where it stands. "The switch reads open" is not enough if the reader has never seen the line. If no file of the project shows the answer, ask for a copy of it | step `table`: "you see", "it means" | [T] twice |
| A line to change in a settings file is shown before and after, whole, with its commas and brackets, and with the line above it | step `table` or `type` | [T] twice |
| Command, wait, unplug, then touch: the whole chain stands in this order in every step in which it is needed | signs `power_on`, `type`, `wait`, `power_off` | [T] |
| An option or word on the screen that could be misunderstood is explained once, at its first use | `note` | [T] ("--printer-off" was read as an instruction to switch the printer off) |
| **An adjustment has six parts.** What to measure (from edge to edge, as a dimension line); the target from ... to; which value to change; **which way**: "too high: larger, too low: smaller"; by how much, and what that does; when to stop and what must never be passed | `sheet` with `dims`, `note` and `fail`; more than two lines: step `table` | [T]; [M] K99:7 (value to measure, causes) |
| The starting value is printed in the step that uses it, and an example sequence starts from it | `note` or `table` | [T] (an example that began at another number stopped the reader) |
| A target without a tolerance is an open question, not an exact demand | `open` | [T] |
| "Highest", "at most", "not more than": also say what to do with a part that is over the limit. For a target with a limit on one side only, say how far off on the other side is still right | `fail`, `note` | [T] |
| Each value to be measured names the tool that measures it. A gap of 1.2 mm is not judged by eye: a drill, a printed gauge or the caliper | `tools`, `note` | [T] |
| A mark (tape flag, pen line) that has to point somewhere is put on **after** the thing has moved to its known place, never before | order of the signs | [T] |
| The two faces of a measurement are named in the sentence and marked in the picture ("from the BACK of the ear to the face the pin stands on"), and the line runs square to them. Where a part has two parallel faces, two of three readers asked which one | `dims`, `tags`, `note` | [T] three times |
| Something driven by a motor or servo that does not line up: say whether the hand may turn it (mostly not, the gears break) and how else it gets into place (which command) | `note` of the step that joins it | [T] |
| How the thing is held or lies while it is measured is shown, with the tool in place if its position matters. Think it through: a jaw does not get under something that lies flat on the table, so say "at the edge of the table" | tool as a part (`make`, `attached`), `dims` | [T] |

## 10. Checkpoints and troubleshooting

| Rule | How in the plan | Source |
|---|---|---|
| A remedy names its material and size: "a strip of paper", "a disc 0.5 mm thick, cut from ...". "A thin strip of plastic" is a part that nobody has on the table | `fail`, `consumables` | [T] |
| Nothing in the booklet points to what the reader does not have: a file of the CAD project, a constant in a program, "write it down" without saying what for | checklist | [T] |
| A test has three parts: what to do, what must happen (seen, heard or measured), what to do if not | `sheet` with `note` and `fail` | [M] K99:7, VOR:48, VOR:51 (click); giving all three at each test is our rule |
| A bought part that works by itself (motor, board, lamp, switch, sensor) is tried on the table before it is built in. If nobody knows a simple way to try it, that is an open point | `sheet` before the step that adds it, with `note` and `fail` | [L] G6; one set only, extending it to all such parts is [G] |
| Place it: before something is covered; after the last loose screw is tight; at the end of each working unit; at first power on | `sheet` | [M] VOR:48, VOR:51, VOR:62, VOR:178, ADA:56 |
| Last page: a table of faults: what you see, likely cause, step to go back to. Only faults that follow from the project's files or that the user reports | `tables`, `place: "back"` | [M] CRE:24, K99:10; the step number is our addition |

## 11. What the manuals do that we leave out

- Blue tint for new parts on a grey model (VOR): the outline does the same and leaves the part colour free.
- Screw size only in running text far from the hole (CRE:7 to 9).
- Jokes in warnings (VOR): a reader who skims misses the warning.
- "Let dry" without a time (EST:2, EST:3).
- Part numbers as the only name for a screw (HEM, MIT): works only if every bag is printed with them.
