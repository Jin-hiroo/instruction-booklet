---
name: instruction-booklet
description: Makes an assembly booklet (PDF) that explains with pictures only, without words in the steps, in the manner of LEGO building instructions for things that are not bricks - 3D-printed designs, electronics, woodwork, machines, kits - from CAD or STL files, a parts list and a written guide. Parts box, numbered steps, insertion arrows, sub-builds, close-ups, real-size screws, wiring and print tables, warning signs, tests. Asks for what is missing instead of inventing it, and checks the booklet with a fresh reader. Use it whenever the user wants an instruction booklet, assembly or building instructions, a build guide or manual with pictures, "like LEGO", exploded steps, or an existing written guide turned into pictures, also when they do not say "booklet". Also for studying how an existing booklet explains things.
---

# Instruction booklet

You plan the steps; `scripts/booklet.py` draws the pages and checks them. A well-drawn wrong order is still a bad booklet, so most of the work is the plan.

| File | Read it |
|---|---|
| `references/lego-rules.md` | before planning: the rules with their numbers, and what was kept, adapted or dropped for DIY |
| `references/diy-extensions.md` | before planning, the sections the project needs: tools, screws, measuring, glue, wiring, printed parts, no way back, safety, adjusting, tests |
| `references/questions.md` | as soon as something is missing |
| `references/plan-format.md` | before writing the plan file |
| `references/page-layouts.md`, `references/symbols.md` | when choosing a page type or a sign |
| `references/checklist.md` | before the reading test, and before handing over |
| `references/evidence.md` | only to look up where a rule comes from |
| `references/study-a-booklet.md` | only to learn from another booklet |

## No words in the steps

**A step explains with pictures, signs and numbers. No word stands on a step page, a comparing page or a chapter page.** This is the default, and the program enforces it. LEGO does the same: of 1,829 step pages in nine booklets 10 have words, and none of these tells how to build (`evidence.md`, section on words).

- Allowed: numbers with a unit (`2.5 mm`, `10 min`, `0.5 Nm`), counts, sizes (`M3 x 16`), one or two letters as a name (`L`, `R`, `A`), what is really printed on the part (`GND`, `A0`), and a command letter for letter, because the reader sees and types exactly that.
- A sentence comes to mind: **draw what it says.** An order inside the step: a white box with 1, 2, 3, or one more step. "Until it stops": the end state in a `check` or with `dims`. "Must move freely": `moves` with two heads. "Not like this": `wrong`. "If not": `back` with the number of the step. A state: the part in its other look (`state_of`). A tool: its picture comes by itself.
- Words stand only where LEGO has them, before and after the steps: name of the thing, dangers (`safety`), what must be ready, open points, the names in the parts list, fault tables.
- What really cannot be drawn may stay a `note`. The program prints it on the last pages with the number of its step, puts an open book beside the step, and warns. Each one is a picture you still owe; keep them to a few, and tell the user which are left.
- Never leave out a danger, a value or a test to get rid of a word. Safety comes before this rule.
- Only if the user asks for a booklet with text: `"theme": {"wordless": false}`.

## The twelve rules that decide

1. **One step: one place, one direction, one tool.** Aim at 3 parts. More than 7 parts or 4 kinds only when they are equal and go in the same way.
2. **Everything new can be pointed at in two seconds**: it floats beside its place with an arrow, or has an outline, or stands in a white box. No fourth way, and never nothing where the part has the colour of its surroundings.
3. **The camera stays.** Turn only when the work would be hidden; then the turn sign is there.
4. **What is small or made of several parts is built in a white box beside the model** and joined with a black line. More than 3 stages: pages of its own.
5. **The parts box stands top left, holds this step's parts with their counts, and nothing else.** A step that adds nothing has no box.
6. **Look-alikes have a label and a colour of their own.** Every screw shows its length at the hole and is printed in real size.
7. **Form carries the meaning, not colour.** Thin arrow: goes in. Black line: belongs there. Thick arrow: move it. The same in the whole booklet.
8. **What gets covered, glued or closed is checked on the page before.** A motor, board or lamp is tried on the table before it is built in. What moves or works is tested at the end of its unit: what to do, what must happen, what to do if not.
9. **Every number the hand needs is on the page where the hand needs it**: length, torque or visible end, waiting time, distance from edge to edge with its tolerance.
10. **Danger stands twice**: on page 2, and in the step, before the action.
11. **Every cable has two ends, and both are shown** with the name printed on the board. Power off comes first.
12. **Never invent.** A size, order, side or value that no file, data sheet or user gives is asked, or printed under "Not known yet". It is never drawn as if it were known.

## Way of working

### 1. Collect
CAD or STL files, parts list, written guide, photographs, settings and commands. Find out which coordinates the files have: STL files are often turned for printing, then export them again in assembled position without changing the project. `python scripts/render.py part.stl out.png` shows how a file lies. Read photographs yourself or with a cheap model, and check what matters against the CAD.

### 2. Find the gaps
Go through the parts and the guide with the table in `questions.md`. Ask all questions at once, most blocking first, at most 7. No answer possible: `open`. If two sources disagree, that is a question too.

### 3. Plan as a table
One line per step: step, parts, place, direction and way round, tool, how tight or how long, what can go wrong, sign, page type. Then compare with the guide line by line: each warning there becomes a sign, a picture, a comparing page or a line on page 2; each "must run free", "must line up", "until" becomes a `sheet` or a `check`. Then ask of every step:
- Can the hand and the tool still get there, also the caliper? Are two hands enough? Does anything fall off if the model is turned?
- Is it a step that only runs commands? Then it has a number, its signs in the order of doing, the picture of the state before the first command, and its test. More than one command with an answer each: a step `table`.
- Is something fitted now that must come off again later? Is anything glued before the last adjustment that might need it loose?
- Can it be put in the wrong way round? What would the reader see, and when?
- If it is an adjustment: target from ... to, which value, **which way**, how much, where to start, where to stop.

From about 25 steps, or with two working units: chapters (`section`) A, B, C, each with the picture of its finished unit, and a test at its end.

Length: a mechanical step takes about one page, a step with wiring, a command or an adjustment about two, because a test or a table follows it. Our trial with 22 steps, 15 of them with wires, commands or settings, came to 44 pages. Do not save pages by leaving out a test; save them by putting quiet steps together (`per_page`). If the user limits the number of steps, one job per step comes before the limit: say how many steps it takes, and why.

### 4. Write the plan
Beyond about 15 steps generate it with a small script (`plan.py`) that takes positions from the CAD. `bom` comes from the project's list. Colours by job: frame grey, moving parts one strong colour, what is touched often another, screws dark; bought parts, boards and wires as they really look. Say on page 2 that printed parts may have other colours, and in one line what is **not** in this booklet (what comes before step 1 and after the last step): a reader looks for it otherwise.

### 5. Check and draw
`python scripts/booklet.py plan.json --check` until no error is left, then draw: room, labels and arrow lengths only show on paper. Repair each warning or explain it in `NOTES.md`; "runs into parts" is often a real mistake in the order. While trying things: `--steps 7-9`.

`python scripts/booklet.py plan.json --pages pages` (`pages`: a folder of its own; pictures there that the tool did not make, or that somebody has changed, are never overwritten; page folders of the older version have to be removed first), then look at every page at full size with `checklist.md` beside you. Pay most attention to what the program cannot see: does each arrow end at the right hole, does the thing to compare stand out most, does the picture show the state at that moment (plug in or out, lever up or down)?

### 6. Look for what is not there
Take the parts list and the guide and point at each part, screw, cable end, plug, tie, tool, command and warning on a page. Neither the program nor a reader who knows only the booklet notices what is missing.

### 7. Reading test
Copy only the page pictures into an empty folder and give them to a fresh agent that has seen nothing else. In the first round leave out the last pages with words: what the reader cannot do without them is what still has to be drawn.

> You have the parts on the table and only this booklet: pages p001.jpg and so on. For every step: which parts and how many, where, from which direction and which way round, which tool, how tight or how long; and "sure" or "GUESS". Then list every point where you had to guess: page, what is left open, what you would try, what could go wrong. Do not use other knowledge. Could you finish and test it with this alone?

Compare with `report.json` (parts, counts, `comes`, tools, `make`). Each wrong answer and each guess is a fault of the page until you have looked and found otherwise. Three ways out: repair the page; ask the user; or, if nobody knows, `open`. Pass: section G of the checklist. Then test again with a **new** reader, because the first one has learnt. Stop after a round that finds nothing the project's files could answer.

### 8. Hand over
The PDF, `plan.json` and `plan.py`, and `NOTES.md` with: what was not in the input, what you decided and why, open points, warnings left, which steps still have words on the last pages and why, checklist results, and that nobody has built from it yet. "Print at 100 %" if screws or units are shown in real size.

## Running it

Python 3.10 or later with `scripts/requirements.txt` (numpy, numba, pillow, reportlab, pypdfium2); STEP files also need cadquery, other mesh formats trimesh. `pip install -r scripts/requirements.txt`, best into a virtual environment. It draws on the CPU, about a second per page; the first run takes up to a minute longer. If the computer has little memory, draw one booklet at a time.

After changing the scripts: `python scripts/selftest.py DIR` (several minutes on a busy computer; `DIR main`, `plans`, `diy`, `review`, `limits` or `wordless` runs one part). Add a case for every mistake found.

## Limits

- The program sees geometry, not hands: whether a tool reaches the screw, or a cable is long enough, you have to think through or ask.
- Glue, tape and hands are not drawn on the model; they are signs. Where the glue goes is shown by a `check` with `frames` on the bare part. Cables are meshes you make yourself (`plan-format.md`).
- Without CAD or measured sizes only simple shapes can be drawn (`questions.md`, last section).
- Use the way of explaining, never the material: no logo, name, character, page picture, sign or typeface of LEGO or another maker, neither in the skill nor in a booklet. Names of bought parts are fine.
