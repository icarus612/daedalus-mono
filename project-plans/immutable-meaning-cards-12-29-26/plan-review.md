# immutable-meaning-cards-12-29-26.plan-review

## Round 1 — 12-30-26

```
verdict: rejected
next: plan-wrong
blocking: 4
non-blocking: 7
```

### Four questions

- Do we understand the ask: yes — the read-back was confirmed on 12-30-26 with the count corrected to 361, and S1-S12 match the Ask of record and `.artifacts/asks/design-a-plus-c.md`.
- Is this what was asked for: yes — the A+C layout, new fields, kept notes and examples and flexible words first are all planned.
- Is there drift: yes — subphase 1.1 allows several examples per use and S5 says one (blocking, no dated answer); the batch sizes (Q4) and the flexible/simple split including `несмотря на` in part one (Q6) have no dated answer (open questions); hiding old `Examples` is settled by the 12-30-26 answer to Q3, and the hidden pill row by "nothing shows twice" in the 12-30-26 go-ahead.
- Is anything asked for missing: no — the two plans list 143 + 218 = 361 keys, with no overlap and no uncovered word, and part one names part two.

### Findings

- [blocking] Longest headword is wrong, so S8 is not proven. 3.3 says `перед тем, как` is "tied for the longest headword in scope" and is part two's. Parsed from the sources, with the part-of-speech qualifier stripped: `наверное / наверно` 18, `неужели / неужто` 16, `давай / давайте` 15, then `перед тем, как` 14. All three longer ones are in part one. Fix: preview `наверное / наверно`, and correct the sentence.
- [blocking] Several examples per use contradicts S5. 1.1 says "Rows with the same `Use` are one use with several examples" and caps only one-use words at two. S5 says each use has one Russian example; the chosen design says the same. No dated answer allows more. All 40 stored examples in part one are a single sentence, so example reuse does not need it. Fix: the loader rejects a second example on a use of a multi-use word, or the user is asked.
- [blocking] Hidden edge between lane 1 and lane 2, which run concurrently. 1.1 emits the `Uses` and `Use Examples` HTML. 2.1 styles it, shows `.case-pill` inside a use and hides it on the flip. The plan names no tags, classes or ids for that HTML, and 2.1's contract lists only field names and existing template ids. 3.1's duplicate and case-ban checks also read this markup. Fix: write the markup contract in the plan, or add `(after: 1.1)` to 2.1.
- [blocking] The sources are not what the user sees. On a copy of the live collection (12-30-26), seven in-scope words, six of them in part one, differ from the repo in `Translation` or `English Distinction`: `за` ("behind / beyond", cue "in exchange"; repo "behind", "Beyond; in exchange"), `просто (particle)`, `будто`, `аж`, `потом`, `вроде`, and `то есть` (part two). `за` and `просто` are pilot words. 4.1's "before (translation, cue, ...)" column and its core ideas and cue check would use stale text. Fix: 4.1 and every batch read the translation and cue from a copy of the collection, and the user is asked whether the repo sources are brought up to the live values. The 3.2 tool writes only the four new fields, so S10 itself holds.
- [non-blocking] Stress marks in old notes. The plan says "no stress marks on cards" is settled, then keeps the marks in `Additional Info`. 33 of the 143 words have a mark there (`про́сто`, `о́бо`, `на́до`). `Additional Info` is frozen and the cards show it today, so this is not a new change. Ask the user.
- [non-blocking] Drafts are only run through the 1.1 checks before approval. The duplicate and case-ban tests first run in 4.2, so a core idea or use that repeats a cue would fail after the user approved it. Run both on each draft.
- [non-blocking] `tests/test_card_dedup.py` renders the Immutable and six Mutable note types, not Variant Pairs. 3.1's "duplicate check covers the new blocks" does not reach `в / во` and the other pairs unless its `Bench` is extended.
- [non-blocking] 1.1 fails on "a duplicate word". `пусть / пускай` is correctly two keys (Conjunctions and Particles). Say "duplicate key".
- [non-blocking] Post-landing expects the 16 deleted words as missing in `anki-source-drift`. The live copy also lacks the Indeclinable Noun `купе`, so expect 17. It also shows existing `Translation` and cue drift (see above).
- [non-blocking] 3.2 leaves alone any non-empty new field that differs from the source, and the 2.1 functions skip a block already present. A later correction of approved text or layout therefore never reaches Anki through this tool. State how corrections are applied.
- [non-blocking] S7 asks for reputable sources. 4.1 allows Tatoeba, which is user-contributed. Also, "The worktree was cut at `d1fdb7c`" is stale: HEAD and `origin/main` are both `e099266`.

### Open questions

- Q4: is a pilot of 10 and then 24 to 29 words a table right? Default, not stated by the user.
- Q6: is the flexible/simple split right, including `несмотря на` in part one as the one-use pilot word?
- May a use of a multi-use word show more than one example? (Only if the planner keeps it.)
- Old notes keep their stress marks in the `Additional Info` line. Keep them, or hide the marks on display?
- Should the repo sources take the user's live wording for the seven words above?

### Verified

- `validate-plan.sh`: OK, 19 subphases. `plan-lifecycle.sh check`: OK.
- Counts: 377 non-Indeclinable notes in the sources, 361 without the 16 deleted words (Prepositions 57, Conjunctions 38, Particles 62, Base Adverbs 204). The live copy holds the same 361. 21 variant-pair notes. Batches are 10/29/27/24/27/26 = 143; part two is 24/20/25/149 = 218.
- Live note types: field order matches the repo. All six Variant Pairs template sides equal `variant_pairs.TEMPLATES`. The Immutable sides carry the anchors 2.1 names (`translation`, `prompt-hint`, `back`, `additional-info`, `examples`). The English-front card's back has no `translation` anchor of its own, only the one inside `FrontSide`.
- `anki_sync_and_restore.py` `rebuild` imports whole packages and calls `set_due_date`, as 3.2 says. `source_drift.compare` skips fields a collection lacks. `anki_sync.collection_pending` exists. anki 26.8.1 and ruff 0.16.2 match the lockfile and workflow.
- Every preposition in part one has a `case-government.tsv` row.
- Apart from the markup edge, lane scopes are disjoint or ordered by `after:`.

## Round 2 — 12-30-26

```
verdict: tentative
next: proceed
blocking: 0
non-blocking: 3
```

### Four questions

- Do we understand the ask: yes — the read-back was confirmed on 12-30-26, with the count corrected to 361, and S1-S12 still match the Ask of record and `.artifacts/asks/design-a-plus-c.md`.
- Is this what was asked for: yes — the A+C layout, new fields, kept notes and examples, and flexible words first are all planned.
- Is there drift: no — one example per use follows S5 and the 12-30-26 design pick; old notes keep their marks under the user's recorded rule; live wording leads and neither copy is changed (settled, per the caller); batch size (Q4) and the flexible/simple split (Q6) are defaults the user sees at this gate.
- Is anything asked for missing: no — 143 + 218 = 361 keys match the sources exactly, with no overlap, and part two has its own proposal and spec.

### Round 1 items, checked in the files

- Longest headword: fixed. 3.3 previews `наверное / наверно` (18) and states `перед тем, как` (14, tied) correctly.
- Several examples per use: fixed by 1.1's last rule.
- Lane 1 / lane 2 hidden edge: fixed by the markup contract.
- Live wording: fixed in Conventions, 4.1, 3.3 and `unfinished-items.md`. All eight differences reproduce.
- The seven notes: all addressed (marks recorded, `check_meaning_draft.py`, Variant Pairs scan, "duplicate key", 24 missing, `--replace`, Tatoeba dropped, `e099266`).

### Findings

- [non-blocking] 3.1's duplicate check, as written today, reports every multi-use English answer side. The front's `#uses` is hidden by CSS after the flip, but `card_dedup` only skips `hidden`, so each `use-row` is seen twice (run on the markup contract's HTML: `equal` violation). 3.1 allows only the repeated case. State that the check treats the front's uses list as not shown on the back.
- [non-blocking] The same check reads a `use-row` as one glued string (`In return forforAccusative`), because its spans are not break tags. A use name, use English or case name inside it is never compared. If 3.1 splits them, a use English that equals a gloss sense (`after all` in the approved `ведь` sample) is reported, and 3.1 allows no such repeat. State that a use's English may repeat a gloss sense, and that the check reads the three spans separately.
- [non-blocking] `check_meaning_draft.py` compares a draft with the live wording, while 4.2's tests (`test_card_dedup`) compare with the repo wording. A draft approved under the first can still fail the second on the eight differing words. A failure there goes to the user; approved text is not reworded silently.

### Open questions

- Q4: a pilot of 10, then 24 to 29 words a table (default, not stated by the user).
- Q6: the flexible/simple split, with `несмотря на` in part one (default, not stated by the user).

### Verified

- `validate-plan.sh`: OK on part one (19 subphases) and part two (2). `plan-lifecycle.sh check`: OK.
- Parsed sources: 361 in scope (57/38/62/204); batches 10/29/27/24/27/26 = 143; part two 24/20/25/149 = 218; no overlap, nothing missing or extra.
- `anki-source-drift` (reads its own copy of the collection): 24 missing (16 deleted, `купе`, 7 adverbs); eight immutable wording differences as named.
- No in-scope part-one `Translation` or `English Distinction` in the repo holds Cyrillic, so 6.1's front check is achievable.
- Guard-hook edits: none.

## Round 3 — 01-01-27

```
verdict: rejected
next: plan-wrong
blocking: 1
non-blocking: 3
```

Scope: the mid-run amendment of 01-01-27 (uncommitted `plan.md`, `spec.md`, `questions.md`).

### Four questions

- Do we understand the ask: yes — the read-back stands, and the 01-01-27 Ask of record entries match `.artifacts/asks/ask.md`.
- Is this what was asked for: yes — S3, S5, S15, S16 and 5.11 follow the 01-01-27 answers.
- Is there drift: no — the picks are the 63 note changes (the "clean them up" answers for batches 2 to 5, "Yes, remove it" for `для` and `к / ко`), " / " ("Yes, use /") and the case labels ("Yes, put them back", plus the batch 5 tables approved with labels on `жаль`, `рядом`, `столько`, `всё равно`). 5.11 is how to deliver S16.
- Is anything asked for missing: no — S15 and S16 have proving subphases, and 5.11 covers the route to Anki.

### Findings

- [blocking] Post-landing check `anki-source-drift` expects something that cannot happen. The amended line says "Expect no difference on the 63 changed notes". `потом`, `вроде` and `давай / давайте` are among the 63 and have `Translation` drift that the tool never writes (Conventions, "Live wording leads"; reproduced by a read-only `source_drift_cli` run on 01-01-27). The check would fail and stop go-live. Fix: expect no `Additional Info` difference on the 63, and the `Translation` and cue drift unchanged.
- [non-blocking] Same bullet: "otherwise the same drift as on 12-30-26" replaces "the same drift as before the run". Today's report also shows 100 `Rank` rows on Mutable Adverbs and `Additional Info` on `пальто`, which the bullet's 12-30-26 summary does not name. Compare with a report taken on the copy before the run.
- [non-blocking] 5.11 requires each `New` to equal the value built from the sources, in a permanent test. A later edit to one of those 63 notes then fails it, while `Old` no longer matches Anki after go-live. Say whether the data file and its test are retired after go-live.
- [non-blocking] Lane 4 has already started 6.1 (`tests/data/meaning-part-one.txt` is untracked and `test_word_meanings.py` modified in the `-l4` worktree), and 5.11 is not committed. 6.1 now runs after 5.11, so its scratch-tool run and dry-run must not be reported before 5.11 lands.

### Open questions

- None.

### Verified

- `validate-plan.sh`: OK, 20 subphases. `plan-lifecycle.sh check <plan dir>`: OK.
- Built all 3366 notes from sources at `e099266` and at `50cc976b` (5.10): same GUIDs, and the only differing field is `Additional Info`, on exactly 63 notes. `для` goes from `always` to empty. Every "can also mean" line in the changed notes stays.
- Batch counts 2 / 13 / 12 / 22 / 14 match the approved answers and tables.
- Live collection (read-only copy): no `Additional Info` drift on any of the 63, so the listed `Old` values should match Anki.
- `word-uses.tsv` at `50cc976b`: 143 words, no comma in a use's English, one example per use on multi-use words. Case labels outside prepositions are on exactly the eight words the plan names.
- Lane 4's diff stays inside the file scopes of 4.2 and 5.2. 5.11's files belong to merged lane 3, so no concurrent lane collides.
- `meaning_cards.py` writes only the four new fields and `compare` rejects any other change, so 5.11's stated reason holds.
- Guard-hook edits: none.

## Round 4 — 01-01-27

```
verdict: tentative
next: proceed
blocking: 0
non-blocking: 2
```

Scope: the Round 3 fixes in the uncommitted `plan.md`, `spec.md` and `questions.md`, with lane 4's uncommitted 5.11 and 6.1 work as evidence.

### Four questions

- Do we understand the ask: yes — the read-back stands, and the 01-01-27 Ask of record entries match `.artifacts/asks/ask.md`.
- Is this what was asked for: yes — S3, S5, S15, S16 and 5.11 follow the 01-01-27 answers.
- Is there drift: no — the user-visible picks are the 63 note changes, " / " and the case labels, each settled by a 01-01-27 answer; 5.11 and removing it after go-live are how-to-build choices.
- Is anything asked for missing: no — S15 and S16 keep their proving subphases.

### Round 3 items

- Post-landing drift check: fixed. Reproduced on a scratch copy of the live collection with lane 4's current code: 180 drift fields before the run, 117 after; the 63 removed lines are all `Additional Info`, none added, orphans and missing (24) unchanged.
- "Before" report: fixed. Taken on the copy before the run; `anki-source-drift --collection` reads a given copy.
- One-time aid: fixed. 5.11 names it, and Post-landing checks removes the data file, its tests and the reading code in `meaning_cards.py`.
- 6.1 after 5.11: fixed in the syllabus and in 6.1's acceptance.

### Findings

- [non-blocking] 5.11's "One-time aid" bullet removes "the data file and its tests"; Post-landing checks also removes the code in `meaning_cards.py`. Post-landing is the complete list. Add the code to the 5.11 bullet.
- [non-blocking] 6.1 does not say whether its two tool checks (scratch run, live-copy dry-run) are permanent tests. A permanent one needs the aid and would fail at the removal follow-up. State that both are one-time and recorded in the exit report, like the old-field comparison, or add such a test to the removal list. Lane 4's `test_word_meanings.py` holds no such test yet.

### Open questions

- None.

### Verified

- `validate-plan.sh`: OK, 20 subphases. `plan-lifecycle.sh check <plan dir>`: OK.
- Same scratch copy: dry run reports 63 listed notes with the old text, 0 edited; the real run updates 143 notes and passes the tool's own `compare`.
- Lane 4's uncommitted 5.11 code matches 5.11's acceptance on `compare`'s allowance, the edited-note report and the dry-run counts, by reading it; its tests were not run.
- Live collection was only copied. The copy was deleted.
- Guard-hook edits: none.
