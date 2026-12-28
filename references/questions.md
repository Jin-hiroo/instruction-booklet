# What to ask when something is missing

Never fill a gap with a likely value. First look in this order: CAD files, parts list, written guide, photographs, data sheet of a bought part. What none of them says is asked.

**How to ask.** Collect all gaps first, then ask once: at most 7 questions, most blocking first, each with what you looked at and why it matters, and with the choices you see. While waiting, plan the steps that do not depend on the answer. If nobody can answer (the user said not to ask, or the job runs alone), put the point into `open`: it is printed on the first pages as "Not known yet: find out before you build", and the step that depends on it says so in its `note`. A guess is never drawn as if it were known.

## Blocking: without the answer the step cannot be drawn

| Missing | Ask |
|---|---|
| Shape of a part (no STL, STEP, or drawing) | "I have no model of <part>. Can you send the file, or a photograph from the front, the side and above with a ruler in it, and length x width x height in mm?" |
| Where a part goes | "Where does <part> sit: which face of <neighbour>, which hole, counted from which edge? A photograph of the finished place is enough." |
| Which way round | "<Part> fits in two ways. Which mark or side points to the front / up?" |
| Order of assembly | "Can <A> still be fitted when <B> is in place? I plan A, then B, because <reason>. Is that how you built it?" |
| A fastener without size | "Which screw holds <A> to <B>: thread, length, head? Does it go into a nut, an insert, or the plastic?" |
| Counts that do not agree | "The parts list says <n>, the model needs <m>. Which one is right, or is the rest spare?" |
| Wire ends | "To which pin does the <colour> wire of <device> go, on both ends? A photograph of both plugs is enough." |
| Supply voltage | "Which voltage and which plug has the supply, and does the board get it from USB or from a separate supply?" |

## Not blocking: the booklet can go on with an open point

| Missing | Ask |
|---|---|
| Tightening | "Is there a torque for <screw>? If not: what do you see when it is tight enough (head touches, gap closed, part no longer turns by hand)?" Without an answer it goes into `open`; no stopping point is made up. |
| Glue, paint | "Which product? I need the waiting time from its package." |
| Print settings | "Material, supports yes or no, which face on the bed, for: <list>?" |
| Insert | "Which insert (outer size, length), and how deep should it sit?" |
| Fit | "Must <part> move freely in <part>, or be pressed in? What gap did you print?" |
| Test | "How do you know that <unit> works: what do you do, and what must happen? What did you do when it did not?" |
| Tool | "Does a normal hex key reach <screw>, or did you need a ball end or a short one?" |
| Who builds | "Who will use the booklet: have they soldered before, used a drill? Which language? Printed (A4, A5) or on a screen?" |
| Scope | "Where does the booklet start (parts printed? board programmed?) and what is the last step?" |

## No CAD files at all

Pages can still be made if there is a list of parts with sizes: use `make` (box, rod, tube, screw, nut, washer, insert) for simple shapes and say on the first page that they are simplified. A part whose shape decides how it goes in must have a file or measured drawing. Do not build a stand-in for it from a photograph by eye.
