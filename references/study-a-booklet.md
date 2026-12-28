# Studying another booklet

Only for learning from a new example. What is known already stands in `lego-rules.md` (rules) and `evidence.md` (numbers, sets, error rates). A new booklet either confirms a rule, gives an exception, or shows something new; write down which, with set and page number.

1. **Source.** Only the maker's own site, only for study. Never put pages, pictures or logos into the skill or into a booklet. If the site blocks the download, tell the user; take no copies from elsewhere.
2. **Measure what can be measured.** `python scripts/study.py booklet.pdf OUT` writes every page as a picture and `pages.json` with the texts, sizes, colours and boxes of the PDF. Step numbers, counts of parts, 1:1 marks and page sizes come from there, never from looking. Two booklets of one set may be the same book in two languages: compare the pictures first.
3. **Let a cheap model with eyes read the signs** (Claude Haiku), 3 pages per request, 1200 points wide or more, with fixed fields and fixed answers. In the last study the largest gains came from these five rules:
   - Define every answer by what is **visible**, and say what does not count ("the thin edges that every part has are no outline").
   - "Not there" is `no`; `unclear` only for something that is there and cannot be made out.
   - Say in which order to search the page (inside each box first, then the model, then long lines).
   - Keep one record per page and save after each request, so that a stop costs nothing.
   - Do not ask for what the PDF knows, or for what needs knowledge of the product (it took hoses for cables: field dropped).
4. **Check the reader.** A stronger model reads a random 10 % of the pages without seeing the first answers. A field that is wrong on more than 5 % of the pages gets a better wording and is read again. Then it also reads every page with `unclear` and every page that says something rare. In the last study nearly all rare findings were wrong (52 of 54 odd outlines, all 11 cutaways, 28 of 36 function tests): **never write a rule from a rare reading that nobody looked at.**
5. **Count by set, not by page.** One set of 700 pages must not outvote eleven others. A pattern counts for a set when it is on at least 3 pages. Name: consistent (90 % of the sets or more), common (half or more), theme-specific (fewer).
6. **Test the rule on sets that were not used to write it**, drawn at random, before relying on it.

`python scripts/study.py --check OUT readings/*.jsonl --step-size 26` compares the step numbers of a reading with the PDF (look up the size of the step numbers in `pages.json`; name call-outs that are no steps with `--known 8,12`).

## Fields that proved useful

Page type; step numbers; place of the parts box; length label (circle, square, none) and whether it is also on the model; new parts outlined and in which colour; view (slanted, straight on), seen from above or below; model cut off by the page edge; turn sign; number of boxes with sub-builds, stages in the largest, repeated how often, joined by what; preview of the unit; arrows (colour, form, use, count); enlarged detail; hidden part shown how; alignment mark; right and wrong; function test; motion drawn; progress bar; words on the page and why they are needed (first count them in the PDF, then look at a sample: letters can be drawn as shapes); anything unusual in at most 15 words.

For other makers' manuals also: tools; fasteners with size and count; drawn 1:1; how tight; glue, paint, drying time; wiring; polarity; measuring, cutting, drilling; safety; checkpoint; warning that something cannot be undone.
