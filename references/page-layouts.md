# Page layouts

Page: landscape, 270 x 192 mm (765 x 544 points), margin 5 mm. It prints on A4 at 100 % with a border, and fills a tablet. The tool does the arranging; this file says which page to choose and what must hold for it.

## Order of the pages

1. **Cover**: finished thing, name, what it is part of. White.
2. **Before step 1**: dangers in words (at most 7 sentences), points not known yet, pictures of the tools and consumables with sizes, ruler with real-size screws.
3. **Tables at the front** if needed: print list, cut list.
4. **Chapter opener** (from about 25 steps or two units on): letter A, B, C, its parts, the finished unit. No words.
5. **Steps** with their boxes; tables of connections and comparing pages stand between them, where they are needed.
6. **Finished thing**, then **all parts** with number and count.
7. **Last pages with words**: what could not be drawn, with the step number. Best: none.
8. **Tables at the back**: faults and what to do.

## The step page

```
+--------------------------------------------------------------+
| [parts box]        [framed signs, tools]          [turn sign] |
| 12                                                            |
|                                                               |
|   +-----------+                                               |
|   | white box |------+                                        |
|   | 1  2  3   |      v                                        |
|   +-----------+     MODEL, the same place and size as before  |
|                                                               |
|                                            [close-up, red]    |
|                                            [screw 1:1]        |
| 24 =========O------------------------------------------------ |
+--------------------------------------------------------------+
```

| Element | Fixed |
|---|---|
| Parts box | top left of its column, 155 points wide, 48 to 154 high. Only parts, each with `Nx`, all lying the same way, all in one scale as far as they fit |
| Step number | 26 points, straight below the parts box. One series through the whole booklet, never starting again, also through sub-assemblies |
| Model | in the free middle. At most 2.0 points per mm (0.7 of real size), and the same scale through a run of steps |
| Close-up | red frame, 92 to 124 points wide; 160 to 240 if words must be read in it |
| Real-size screw | bottom corner of each page that uses the screw |
| Smallest letter | 8 points; pin names in a close-up at least 1.6 mm high on paper |
| Free page | 60 % or more. Do not fill space |

## Steps on a page

The program puts steps together only as long as the pictures stay large enough and everything finds room. It never pairs steps of two models, an enlarged step, a chapter or a step after a `sheet`, and puts a step with a close-up, a white box, `wrong` or a `note` on a page of four only where `per_page: 4` asks for it. The rest of the column "When" (red signs, stages of a box, number of parts) it does **not** check: set `per_page` there.

| Layout | When | Key |
|---|---|---|
| **1 step** | the normal case. Always with a close-up, a white box of 2 or more stages, a framed red sign, or a large model | `per_page: 1`; automatic only for a large model and where there is no room |
| **2 steps**, line between them | same camera, at most 3 parts each, no red sign | `per_page: 2` |
| **4 steps** | tiny units built on their own, 1 or 2 parts each | `per_page: 4` |
| **Large model, cut off by the page edge** | the work is less than a quarter of the model's length | `zoom`, `focus`. The new part and its neighbours stay whole. Show the whole model again at the latest when the place of work changes |

## Pages between the steps

| Page | Put it | Must hold |
|---|---|---|
| **Comparing page** (`sheet`) | after a step whose fault would show only later; before something is closed; at the end of each unit | view straight on for places and gaps, slanted for what a hand presses; 1 to 3 frames, arrows or dimensions; `back` when it is a test. No sentence |
| **Right and wrong** (`wrong`) | in the step itself | both pictures from the same side, differing in one thing only |
| **Real size** (`sheet` with `real`) | a ring, clamp, bent or cut part sits where no hole or stop holds it, and the unit is at most about 25 x 15 cm | the unit alone (`hide` the rest), straight on, `1:1`, a bar of 50 mm; the reader lays the real unit on the page |
| **Way of a cable** (`sheet`) | after its first end is fixed, before the second | whole machine straight from the side, a frame at each point where it is held, tags at both ends; the spare length is dealt with in the next step |
| **Table of connections** (step `table`) | before the first wire of a chapter | wire colour as a swatch, both ends with the names printed on the board |
| **Print or cut list** (`tables`, front) | before step 1 | picture as it lies on the bed, name, count, and only columns for which the project has values |
| **Faults** (`tables`, back) | last | what you see, likely cause, step to go back to |

## Not to do

- A unit that enters from the page edge on a black line without its picture. It occurs in the sets, but the reader has to leaf back to learn what it is. Show the unit floating (`from`) or in a white box.
- Text beside the picture. If the picture needs it, the picture is not finished.
- Two different camera directions in one step without the turn sign between them.
- A parts box for a step that adds nothing. Such a step is a comparing page.
