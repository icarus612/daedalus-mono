# code-review

## Round 1 — 01-01-27

```
verdict: tentative
next: proceed
blocking: 0
non-blocking: 2
```

Scope: `origin/main...d98539bf`.

Tests: cited `ran: uv run --offline --group dev --with playwright==1.66.0 python -m pytest -q <32 affected test files, 4 parts> @ d98539bf -> pass`. HEAD is that commit, so no recorded test was rerun. Lint was not rerun; the progress log records it clean at the same commit.

Checked on copies of the live collection (the live file was only copied):

- Dry run: 63 listed notes hold the old text, 0 edited, full upload needed. Real run: 2 note types saved, 143 notes updated. Second run: 0 and 0.
- Table-by-table SQLite diff: cards, review log, decks and GUIDs identical. `compare` is empty with only the 63 listed `Additional Info` changes. 392 notes get new `mod`, `usn` and `flds` because the note types gain fields. CSS is the old CSS plus the meaning block.
- A run interrupted after 70 note writes, then rerun, ends with the same notes, cards, review log and note types as one clean run.
- Anki 26.08.1 and 24.06.3: all 805 cards render the same once HTML comments are removed.
- WebKit at 390 px, every card with text: one core idea, uses list where expected, a pill beside each use that has a case, no Cyrillic on English fronts, no stress marks in example Russian, nothing wider than the screen.
- Cards without text: 996 sides compared before and after the tool; no visible difference.
- Saved text equals the approved files for all 143 words; the only differences are " / " and the approved case labels. Seven pilot words have no approved text file: `в / во`, `за`, `до`, `несмотря на`, `и`, `ведь`, `просто (particle)` were checked against the approval pictures.
- The 63 old-note rows match the approved tables; every "can also mean" line is kept.
- `test_meaning_block.py`: 12 deliberate defects in `meaning_block.py`, run on a scratch copy, were all caught.

Not checked: the content behind the source URLs (S7: only that every row has one), and a dark-mode screenshot in a real Anki window.

### Findings

- [non-blocking] libs/python/anki-tools/anki_tools/meaning_cards.py:275 — a hand removal is only recognised when `Uses` is filled. On a one-use word, a cleared `Core Idea` (which switches the new layout off) is filled again by the next run without `--replace`; reproduced on `несмотря на`. A cleared `Watch Out` or single other field is refilled the same way. Part two runs this same tool. The plan only promises to keep filled fields, so this is not a deviation.
- [non-blocking] libs/python/anki-tools/anki_tools/meaning_cards.py:401 — recovery is partial. After a failed comparison only field values are written back; the saved note types (new fields, templates, CSS) stay, so a full upload is still pending, and the message does not say so. An error raised during the write loop does no write-back and prints no backup path. A rerun converges, and the post-landing steps rehearse on a copy first.

### Open questions

- `прежде (adverb)` keeps the cue "In earlier times, or first" on its front, while its one use and core idea cover only "earlier". Should a "first" use be added later, or is it left as is? (Listed as open in the lane 4 exit report; the cue is frozen.)
