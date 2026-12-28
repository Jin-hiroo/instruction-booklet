# Instruction Booklet

**Turn your CAD or STL files and a parts list into a picture-only assembly booklet: an agent skill for Claude Code and Codex that plans the steps, draws the PDF and checks it for mistakes.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python 3.10 or later](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](scripts/requirements.txt)
[![Agent skill](https://img.shields.io/badge/agent%20skill-Claude%20Code%20%C2%B7%20Codex-417E68)](SKILL.md)

[Example PDF](examples/cart/booklet.pdf) · [Install](#install) · [Usage](#usage) · [How it works](#how-it-works) · [Limits](#limits) · [Plan format](references/plan-format.md)

<p>
  <a href="docs/images/step-5-6.png"><img src="docs/images/step-5-6.png" alt="Booklet page with steps 5 and 6: two rods slide into yellow axle blocks, then four wheels go onto the rods, each with a green arrow. A box at the top left of each step shows the parts and their count." width="640"></a>
</p>

_A page of the [example booklet](examples/cart/booklet.pdf), a small rolling cart. The program drew it from the STL files and [one plan file](examples/cart/plan.json)._

<p>
  <a href="docs/images/step-3-4.png"><img src="docs/images/step-3-4.png" alt="Steps 3 and 4: the axle blocks go onto the deck, then four screws, with a 2.5 mm hex key and the screw printed in real size." height="165"></a>
  <a href="docs/images/step-7-8.png"><img src="docs/images/step-7-8.png" alt="Steps 7 and 8: the cart now stands on its wheels, and the blue tray is lowered onto the deck." height="165"></a>
  <a href="docs/images/check.png"><img src="docs/images/check.png" alt="Test page: the finished cart in a red frame with a two-headed arrow, so it must roll both ways." height="165"></a>
</p>

_Left to right: a tool and a screw in real size, the turned-over cart with its tray, and the test at the end. The cart is a demo made for this page and has not been printed._

## Overview

A written build guide leaves the reader to work out which screw, which hole and which way round. This skill makes an agent answer those questions in pictures, for things that are not bricks: 3D prints, electronics, woodwork, machines and kits.

- **No words in the steps.** Parts boxes, arrows, close-ups and signs carry the meaning. Whatever still needs a sentence goes to the last pages and is reported as a picture you still owe.
- **Mistakes found before printing.** The program compares the steps with your parts list, and reports hidden parts, parts that run into each other on the way in, and arrows that end in the wrong place.
- **Made for real hardware.** Screws in real size, tools with their size, torque, waiting times, wiring tables, dimensions, warning signs and tests.
- **Asks instead of inventing.** A size, order or value that no file gives is asked for, or printed under "Not known yet".
- **Tested by a fresh reader.** The skill has the agent give only the pages to a new agent, which lists every point where it had to guess.
- **Rules with evidence.** They come from a study of 32 building sets (8,366 pages) and 8 manuals by other makers, with counts and exceptions in [evidence.md](references/evidence.md).

## Install

Requirements: Python 3.10 or later, and an agent that reads `SKILL.md` skills. Developed and tested on Windows 11 with Python 3.12; macOS and Linux are untested.

For Claude Code, on macOS, Linux or Git Bash:

```sh
git clone https://github.com/Jin-hiroo/instruction-booklet.git ~/.claude/skills/instruction-booklet && python -m pip install -r ~/.claude/skills/instruction-booklet/scripts/requirements.txt
```

In Windows PowerShell:

```powershell
git clone https://github.com/Jin-hiroo/instruction-booklet.git "$HOME\.claude\skills\instruction-booklet"
python -m pip install -r "$HOME\.claude\skills\instruction-booklet\scripts\requirements.txt"
```

For Codex, use `.agents/skills` instead of `.claude/skills`. STL files work straight away. STEP files also need `cadquery`, and other mesh formats need `trimesh`.

On Windows, if `numba` cannot be imported ("DLL load failed"), install the [Microsoft Visual C++ Redistributable](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist).

To update, run `git pull` in that folder.

## Usage

Start your agent in the folder with your design and ask:

```text
Make an instruction booklet for this project. The STL files are in parts/,
the parts list is BOM.md and the written guide is BUILD.md.
```

The agent asks about what is missing, plans the steps, draws the PDF and has it read by a fresh agent.

You can also run the drawing program yourself. From the skill's folder:

```sh
cp -r examples/cart my-cart
python scripts/booklet.py my-cart/plan.json --check
python scripts/booklet.py my-cart/plan.json --pages pages
```

1. The copy keeps the example as it is.
2. `--check` compares parts, steps and geometry without drawing pages.
3. The last command writes `my-cart/booklet.pdf`, and one picture per page into `pages`.
4. Change a step in `my-cart/plan.json` and run it again. [plan-format.md](references/plan-format.md) describes every key.

The first run takes up to a minute longer, because the renderer is compiled.

## How it works

| File | What it holds |
| --- | --- |
| [SKILL.md](SKILL.md) | The twelve rules and the way of working, from collecting files to the reading test |
| [lego-rules.md](references/lego-rules.md) | What the studied booklets do, with numbers, and what was kept, adapted or dropped |
| [diy-extensions.md](references/diy-extensions.md) | Screws, glue, wiring, printed parts, safety, adjusting and tests |
| [symbols.md](references/symbols.md), [page-layouts.md](references/page-layouts.md) | Signs and page types |
| [questions.md](references/questions.md), [checklist.md](references/checklist.md) | What to ask, and what a finished booklet must pass |
| [booklet.py](scripts/booklet.py), [render.py](scripts/render.py) | The program that checks the plan and draws the pages, on the CPU |
| [study.py](scripts/study.py) | Helps to study how another booklet explains things |

## Limits

- **Not proven by a real build yet.** The trials behind the rules used AI agents as readers, on one project. Look at every page before you hand out a booklet.
- **It sees geometry, not hands.** Whether a tool reaches a screw or a cable is long enough, you have to think through.
- **Some rules are general knowledge.** They are marked in [diy-extensions.md](references/diy-extensions.md). The data sheet of your part wins.

## Development

After changing the scripts, run the self-test and add a case for every mistake you find:

```sh
python scripts/selftest.py OUT
```

It takes several minutes. `main`, `plans`, `diy`, `review`, `limits` or `wordless` after `OUT` runs one part.

## License

[MIT](LICENSE). The bundled Poppins fonts are under the [SIL Open Font License](assets/OFL.txt).

LEGO® is a trademark of the LEGO Group, which does not sponsor, authorize or endorse this project. The skill describes how building instructions explain things. It contains no pages, pictures, logos or typefaces from them.
