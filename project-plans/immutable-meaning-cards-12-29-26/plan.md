# Immutable Words cards that teach the meaning — part one: layout and flexible words

## Phase syllabus
- [ ] Phase 1: Source data and fields
  - [x] 1.1: Meaning tables, loader and checks              (lane 1)
  - [x] 1.2: Four new fields on both note types             (lane 1, after: 1.1)
- [ ] Phase 2: Card layout
  - [x] 2.1: Template and style blocks for the new layout   (lane 2)
- [ ] Phase 3: Integration
  - [x] 3.1: Wire the layout into both note types           (lane 3, after: 1.2, 2.1)
  - [x] 3.2: Tool that updates notes in place by GUID       (lane 3, after: 3.1)
  - [x] 3.3: Rendered preview of real cards for approval    (lane 3, after: 3.1)
- [ ] Phase 4: Pilot text
  - [x] 4.1: Draft the 10-word pilot table                  (lane 4, after: 3.3)
  - [x] 4.2: Write the approved pilot                       (lane 4, after: 4.1)
- [ ] Phase 5: Flexible words
  - [x] 5.1: Draft batch 1, prepositions                    (lane 4, after: 4.2)
  - [x] 5.2: Write approved batch 1                         (lane 4, after: 5.1)
  - [x] 5.3: Draft batch 2, conjunctions and particles      (lane 4, after: 5.2)
  - [x] 5.4: Write approved batch 2                         (lane 4, after: 5.3)
  - [x] 5.5: Draft batch 3, particles                       (lane 4, after: 5.4)
  - [x] 5.6: Write approved batch 3                         (lane 4, after: 5.5)
  - [x] 5.7: Draft batch 4, adverbs                         (lane 4, after: 5.6)
  - [x] 5.8: Write approved batch 4                         (lane 4, after: 5.7)
  - [x] 5.9: Draft batch 5, adverbs                         (lane 4, after: 5.8)
  - [x] 5.10: Write approved batch 5                        (lane 4, after: 5.9)
  - [x] 5.11: Tool also writes the 63 approved old notes   (lane 4, after: 5.10)
- [ ] Phase 6: Whole-set checks
  - [x] 6.1: Prove nothing old changed and the set is complete (lane 4, after: 3.2, 5.11)

## Goal & scope

**Goal.** Cards in the Immutable Words decks teach what a word means, not only a one-word translation. The chosen design combines mockup A (core idea) with mockup C (list of uses).

**In, part one**
- The new layout, on both note types that hold these words:
  - `Russian - Immutable Words (Ellis Version)`: 2 cards a note.
  - `Russian - Variant Pairs (Ellis Version)`: 3 cards a note, 21 notes, including в / во, с / со and о / об.
- Text for 143 words: 142 flexible ones and `несмотря на`, a one-use word that tests that shape in the pilot.
- Changes to 63 old notes (`Additional Info`), approved by the user on 01-01-27: 2 in batch 1, 13 in batch 2, 12 in batch 3, 22 in batch 4, 14 in batch 5. The sources change in 5.2 to 5.10. The tool learns to write them in 5.11, and Anki follows in Post-landing checks.
- A tool that updates the live notes in place. This plan builds and tests it. Its live run is in Post-landing checks.

**Out**
- The other 218 words. They are saved as `project-plans/proposals/immutable-meaning-cards-part-2-12-30-26.md` and land in their own PR. One plan is archived inside one PR, so one plan cannot cleanly cover two.
- Indeclinable Nouns, Derived Adverbs and all Mutable Words. Indeclinable Nouns share the Immutable Words note type, so their cards must render as they do today.
- 16 source words the user deleted from Anki: `ввиду`, `вдобавок`, `вовсю`, `вплотную`, `вследствие`, `налицо`, `напоследок`, `насквозь`, `наутро`, `недаром`, `подолгу`, `понемногу`, `посредством`, `сбоку`, `следовательно`, `сплошь`. They get no text, and their source rows stay as they are.
- Dark mode for the user's coding cards (their programming decks: Python, Golang, JavaScript, SQL and others), asked on 12-31-26. Those decks are not in this repo's Russian decks. The orchestrator handles that work separately.
- Recordings of example sentences, and any change to a Translation or a cue.

**Scope count.** The sources build 377 notes outside Indeclinable Nouns. Without the 16 deleted words that is 361: Prepositions 57, Conjunctions 38, Particles & Interjections 62, Base Adverbs 204. Checked with `parse_word_list` and `load_pairs` on 12-30-26; it equals the live counts in `.artifacts/asks/meaning-cards-answers.md`.

### What each side shows

"With text" means the note's `Core Idea` is filled. A note without text renders as today.

| Side | With text |
|---|---|
| English front | Deck header, meaning block, core idea as a small ⓘ line |
| English back | Deck header, play button, Russian word, meaning block, ⓘ section (core idea, then the old note), each use with its example and the example's English, Watch out |
| Russian front | As today |
| Russian back | The same as the English back |
| Variant Pairs, English front | As the English front |
| Variant Pairs, English back | As the English back, with both Russian forms and their audio on top |
| Variant Pairs, Russian fronts | As today |
| Variant Pairs, Russian backs | As the Russian back, with the "Alternative Russian" line between the meaning block and the ⓘ section |

- **Meaning block.** One spot, two forms. A word with several uses shows its uses list there (use, case pill, English); its Translation, cue and separate case pills are hidden. A one-use word shows its Translation, cue and pills there, as today. Only the display changes: the fields and their data stay as they are.
- **Core idea.** A small grey ⓘ line, not a big bold one. On the English front it comes after the meaning block. On both backs it is the first line of the ⓘ section (`#additional-info`), and the old note follows it. A word with no old note still gets the section. It keeps its own field.
- **After the flip** the English front's meaning block and core idea are hidden, and the back shows its own below the Russian word, so each appears once in the right place.
- **Look.** Follow the approved pictures `.artifacts/asks/layout-approved-*.png`, with the user's one change: the English back has the play button and Russian word on top, as the Russian back does. Uses are left-aligned with thin dividers between them. The use name is small and grey with its case pill beside it. The use's English is bold; it shows in the uses list and not again beside the examples. Watch out is a tinted box with a purple left bar and its label in the same line as the text.
- **Dark mode.** Every element that has a colour in light mode keeps that colour in dark mode, only lighter, on both note types. This covers old elements too, such as the deck path.
- A one-use word shows one or two examples with no use label. In a word with several uses, each use has exactly one example.
- **Alternatives** in the English of a use are joined with " / ", never with commas.
- **Case pills.** With a uses list, each use that takes a case has its own pill and the separate row of pills is hidden. This holds for every type of word, not only prepositions: `нет`, `вроде`, `можно`, `надо (adverb)`, `жаль`, `рядом`, `столько` and `всё равно` have them too. A one-use word keeps the row.
- **Old `Examples`.** Hidden once a note has text, because the old sentence is now inside the uses. The stored field is unchanged.
- **Old notes** (`Additional Info`). Shown below the core idea, stress marks included. The text is as today, except for the 63 approved changes.

### Markup contract (lanes 1 and 2 both build to this)

1.1 produces exactly this HTML. 2.1 places and styles it. Lane 2's tests use these literals, not lane 1's code.

- `Core Idea` and `Watch Out` hold plain escaped text, no tags.
- `Uses` holds one row per use, in `Order`, joined with nothing between them. The last span is left out when the use has no case:

```html
<div class="use-row"><span class="use-name">In return for</span><span class="use-english">for</span><span class="case-pill case-accusative">Accusative</span></div>
```

- `Use Examples` holds one block per use, in `Order`, joined with nothing between them. The first child is the same `use-row`:

```html
<div class="use-block"><div class="use-row">…</div><div class="use-ru">Спаси́бо за по́мощь.</div><div class="use-en">Thanks for the help.</div></div>
```

- For a one-use word `Uses` is empty, and `Use Examples` holds one `use-block` per example (one or two), without a `use-row`.
- The case class is `case-` + `case_pill.case_slug(name)`.
- The templates wrap the four fields in `<div id="core-idea">`, `<div id="uses">`, `<div id="use-examples">` and `<div id="watch-out">`. `#core-idea` is the English front's element. On the backs the same field is the first line inside `#additional-info`, in an element of its own. `#uses` is also shown on both backs. `{{FrontSide}}` brings the front's copies to the English back; they are hidden there, and scripts must act on the visible copy. The label "Watch out" comes from the template, not from the field.

### Batches

| Batch | Words | Contents |
|---|---|---|
| Pilot | 10 | **Prepositions**: `в / во` · `за` · `до` · `несмотря на`; **Conjunctions**: `и`; **Particles**: `ведь` · `же / ж` · `просто (particle)`; **Base Adverbs**: `ещё` · `уже` |
| 1 | 29 | **Prepositions**: `на` · `по` · `у` · `при` · `через` · `после` · `между` · `против` · `вокруг` · `из-за` · `около` · `сквозь` · `среди` · `мимо` · `позади` · `поверх` · `для` · `про` · `напротив` · `впереди` · `с / со` · `к / ко` · `о / об` · `без / безо` · `из / изо` · `от / ото` · `под / подо` · `над / надо` · `перед / передо` |
| 2 | 27 | **Conjunctions**: `что (conjunction)` · `а` · `но` · `как (conjunction)` · `если` · `когда (conjunction)` · `однако` · `зато` · `тоже` · `также` · `пока (conjunction)` · `чем (conjunction)` · `хоть (conjunction)` · `то (conjunction)` · `пусть / пускай` · `чтобы / чтоб` · `или / иль`; **Particles**: `не` · `вот` · `только` · `даже` · `ни` · `ну` · `разве` · `именно` · `всё-таки` · `вон` |
| 3 | 24 | **Particles**: `уж` · `да` · `нет` · `лишь` · `всё (particle)` · `таки` · `пожалуй` · `будто` · `пожалуйста` · `ладно` · `ничего (particle)` · `это (particle)` · `так (particle)` · `аж` · `вообще-то` · `хоть (particle)` · `угодно` · `небось` · `пусть / пускай` · `мол / дескать` · `бы / б` · `ли / ль` · `неужели / неужто` · `давай / давайте` |
| 4 | 27 | **Base Adverbs**: `тут` · `там` · `назад` · `тогда` · `сейчас` · `теперь` · `потом` · `пока (adverb)` · `опять` · `сразу` · `наконец` · `совсем` · `вовсе` · `зачем` · `как (adverb)` · `так (adverb)` · `наоборот` · `вообще` · `вроде` · `иначе` · `можно` · `надо (adverb)` · `однажды` · `правда (adverb)` · `вполне` · `впрочем` · `где-то` |
| 5 | 26 | **Base Adverbs**: `даром` · `жаль` · `заодно` · `запросто` · `как-нибудь` · `как-то` · `когда-нибудь` · `когда-то` · `кое-как` · `кругом` · `кстати` · `несколько` · `никак` · `прежде (adverb)` · `рядом` · `сверху` · `столько` · `толком` · `чуть` · `значит` · `давно` · `всё равно` · `скажем` · `по-любому` · `некогда` · `наверное / наверно` |

## Stack & MAJOR versions

| Item | Version | Source |
|---|---|---|
| Python | >=3.11 | `libs/python/anki-tools/pyproject.toml` |
| anki | 26.8.1 | root `uv.lock` |
| playwright | 1.61.0 (dev) | `libs/python/anki-tools/pyproject.toml` |
| pytest | dev group, unpinned | `libs/python/anki-tools/pyproject.toml` |
| ruff | 0.16.2 | `.github/workflows/lint-python.yml` |

## Conventions to enforce

- **Base.** The parent branch is at `e099266` (PR #30), equal to `origin/main` on 12-30-26. No lane edits `distinction.py` or `mutable_words_plan.py`.
- **Live wording leads.** Eight in-scope words have a different translation or cue in Anki than in the repo (read-only `anki-source-drift`, 12-30-26): `за`, `просто (particle)`, `будто`, `аж`, `давай / давайте`, `потом`, `вроде`, and `то есть` (part two). Tables, core ideas and the preview use the Anki wording, read from a copy of the collection. The repo wording is not changed here; the drift is saved in `project-plans/proposals/unfinished-items.md`.
- **Frozen text.** `Translation`, `English Distinction`, `Russian Distinction`, `Additional Info` and `Examples` stay byte-identical for every note. The only exception is `Additional Info` on the 63 notes whose new text the user approved. Every "can also mean" line stays. A conflict goes to the user as a question.
- **English fields hold no Cyrillic**: `Core Idea`, `Watch Out`, use name, use English, example English.
- **Alternatives in the English of a use** are joined with " / " on all 143 words (user, 01-01-27).
- **Approved text** is the tables in `.artifacts/asks/pilot-approved/` and `batch-1-approved/` to `batch-5-approved/`. An `extras/` folder replaces the earlier rows of its words. Commas between alternatives in the pilot and batch 1 tables are saved as " / "; no words change. For the old note on `толком`, the later answer in `spec.md` (removed) replaces the batch 5 table.
- **Headwords and new example sentences show no stress marks.** The stored example has its marks; the card strips them on display. Old notes (`Additional Info`) keep their visible marks, because the user approved those lines that way. Pattern: `stressed_field.PLAIN_WORDS_SCRIPT`.
- **Identity.** GUIDs, note type ids (`NEW_NOTE_TYPE_ID`, `variant_pairs.NOTE_TYPE_ID`), card order and audio filenames do not change.
- **Approval first.** No drafted text enters `anki_tools/data/` before the user approves its table. Drafts stay in `.artifacts/notes/l4/`.
- **Old layout choices stay**: deck header, purple play button, case colours, alignment, spacing. The one exception is the order on the English back of a note with text, changed by the user on 12-31-26.
- **Comments.** Almost none; no essays in docstrings or tests.
- **Lint.** `ruff check` and `ruff format --check` with 0.16.2 over `apps/flask apps/microservices libs/python`. Never black.
- **Tests.** From `libs/python/anki-tools`: `uv run --group dev python -m pytest <the files named in the subphase>`. The full suite is CI's.
- **Live Anki.** No subphase opens it for writing. Tests use scratch collections. The preview reads a copy.
- **Docs.** Only the documenter writes docs, under `docs/`, including `docs/changelog` and `docs/libs/python/anki-tools/card-cues.md`. Lanes write none.
- **Git.** No attribution trailers of any kind: no `Co-Authored-By`, no `Claude-Session`, no session URL. No git state commands in a shared tree. Name each staged path.
- **Art.** None. Preview screenshots stay in the run dir and are never committed.

## Phase 1: Source data and fields

### 1.1 — Meaning tables, loader and checks
- **File scope:** new `anki_tools/word_meanings.py`; new `anki_tools/data/russian-vocabulary/word-meanings.tsv` and `word-uses.tsv` (header rows only); new `tests/test_word_meanings.py`; new `tests/data/meaning-out-of-scope.txt` (the 16 words, one a line).
- **Specs:** S1, S2, S4, S5, S6, S7
- **Pattern:** `anki_tools/variant_pairs.py` `load_pairs` (frozen dataclass, `csv.DictReader`, no `anki` import).
- **Table shapes:**
  - `word-meanings.tsv`: `Section`, `Russian`, `Core Idea`, `Watch Out`, `Approved` (date), `Sources` (URLs, ` | ` between them).
  - `word-uses.tsv`: `Section`, `Russian`, `Order`, `Use`, `English`, `Case`, `Example` (stress-marked), `Example English`, `Example Source`.
  - `Section` + `Russian` is the key. It equals `WordRow.pos` + `WordRow.russian` with its qualifier, such as `просто (particle)`. For a pair it is `deck_leaf` + `headword`, such as `в / во`.
  - One row is one use with its one example. A one-use word may have a second row with the same `Use`, which is its second example.
- **Acceptance:** the loader returns four strings per word, exactly as the markup contract says, and four empty strings for a word with no entry. All text is HTML-escaped. A draft mode reads tables from a given folder and accepts a blank `Approved`; every other check still runs.
- **Acceptance:** loading fails with a message naming the row for each of these:
  - an unknown or out-of-scope key, an Indeclinable Nouns key, or a duplicate key. `пусть / пускай` is two valid keys, under Conjunctions and Particles;
  - uses without a meaning row, or a meaning row without uses;
  - a blank core idea, approval date, source, use name, use English, example, example English or example source;
  - Cyrillic in an English cell;
  - a case that `case-government.tsv` does not list for that word's GUID;
  - a preposition with several uses and a use without a case;
  - an example that lacks the word. Compare without marks and case. Either word of a pair counts; for `ни... ни...` style words every part must appear;
  - a Russian word with two or more vowels, no `ё` and no stress mark in an example;
  - a second example on any use of a word with several uses, or more than two examples on a one-use word.
- **Test oracle:** `new contract tests`. Each failure above has a seeded bad row, plus one good row as the control.

### 1.2 — Four new fields on both note types
- **File scope:** `anki_tools/immutable_words_plan.py` (`FIELD_NAMES`, `WordRow.fields`); `anki_tools/variant_pairs.py` (`FIELD_NAMES`, `VariantPair.fields`); `anki_tools/immutable_words.py` (appended field list in `clone_note_type`); `tests/test_immutable_words_plan.py`; `tests/test_immutable_words.py`; `tests/test_variant_pairs.py`; `tests/test_source_drift.py`.
- **Specs:** S1, S2, S10, S11
- **Pattern:** how `distinction.FIELDS` is appended in `clone_note_type`, with `id` set to `None` so fields match by name.
- **Acceptance:**
  - `Core Idea`, `Uses`, `Use Examples`, `Watch Out` are the last four fields, in that order, on both note types. Every older field keeps its position and value.
  - A word in the meaning tables carries its four values; every other note carries four empty ones.
  - GUIDs and both note type ids are unchanged.
  - `source_drift.expected_notes` includes the new fields. A collection that lacks them reports no drift for them.
- **Test oracle:** `new contract tests`; update pinned field counts in the listed files.

## Phase 2: Card layout

### 2.1 — Template and style blocks for the new layout
- **File scope:** new `anki_tools/meaning_block.py`; new `tests/test_meaning_block.py`.
- **Specs:** S2, S3, S4, S5, S6, S13
- **Pattern:** `anki_tools/examples_field.py` and `anki_tools/case_pill.py`: pure text functions that insert a block at an anchor, idempotent, with a CSS constant.
- **Contract:** the markup contract in Goal & scope. The functions add the blocks to one template side, and one constant holds the CSS. They use only the field names from 1.2 and the ids already in the templates (`translation`, `prompt-hint`, `back`, `additional-info`, `examples`). They must work on Immutable Words sides and on `variant_pairs.TEMPLATES`.
- **Changed on 12-31-26** after the user's layout reviews and the approved layout. 2.1 was already merged, so 3.1 makes the changes to its two files.
- **Acceptance:**
  - Everything new sits inside `{{#Core Idea}}`. A side rendered with the four fields empty has the same visible elements, text and order as before.
  - The sides match the table in Goal & scope. The Russian front gets nothing new.
  - No front refers to `Use Examples` or `Watch Out`.
  - On the English front, the core idea is a small ⓘ line after the meaning block.
  - On the English back, the play button and Russian word come right after the deck header. The front's meaning block and core idea are not visible there, so each appears once, below the Russian word. The audio is on the side once and plays once.
  - On both backs the core idea is the first line in `#additional-info`, before the old note, and the ⓘ sign shows once. It works with an empty old note.
  - The uses, dividers and Watch out box follow the "Look" rule in Goal & scope. The use's English is visible in the uses list on the English front and both backs, and not in the blocks with examples.
  - With `Uses` filled, the Translation, the cue and the separate pill row are not visible on any side, and each use shows its own pill. With `Uses` empty they show in the same spot, as today. `.case-pill` is hidden by default in `case_pill.py`, so the new CSS must show it inside a use.
  - With `Core Idea` filled, the old `Examples` block is absent.
  - An empty `Watch Out` leaves no label and no gap.
  - Russian text in `Use Examples` shows no U+0301. The `Additional Info` line shows the old note's text as today, U+0301 included, with or without a core idea above it.
  - A side without the expected anchor raises an error; it is never skipped silently.
  - Applying the functions twice gives the same result as once. Applying them to a side that holds an older version of the blocks or CSS replaces that version. A matching remove function restores the original side exactly.
  - Dark mode follows the "Dark mode" rule in Goal & scope. A test lists every coloured element of both note types and fails if one is white, grey or unchanged in dark mode. Case colours reuse the `case-*` classes. Text has at least 4.5:1 contrast in light mode for new elements, and in dark mode for all of them.
- **Test oracle:** `new contract tests`, rendered through a scratch Anki collection as `tests/test_immutable_words.py` does.

## Phase 3: Integration

### 3.1 — Wire the layout into both note types
- **File scope:** `anki_tools/immutable_words.py` (`clone_note_type`: sides and CSS); `anki_tools/variant_pairs.py` (`TEMPLATES`, `PAIR_CSS`); `anki_tools/meaning_block.py`; `tests/test_meaning_block.py`; `anki_tools/card_dedup.py`; new `tests/card_bench.py` (the `Bench` class moved out of `test_card_dedup.py`); new `tests/check_meaning_draft.py`; `tests/test_immutable_words.py`; `tests/test_variant_pairs.py`; `tests/test_card_dedup.py`; `tests/test_card_layout.py`; `tests/test_case_ban.py`; `tests/test_examples_field.py`; `tests/test_case_coverage.py`.
- **Specs:** S2, S3, S4, S5, S6, S11, S13
- **Pattern:** the chain of `add_*` calls in `clone_note_type`, and the WebKit checks in `tests/test_card_layout.py`.
- **Acceptance:**
  - Both note types render as the Goal & scope table says, for a word with several uses, a one-use word, a word with no text, and a pair. 2.1's acceptance, as changed on 12-31-26, holds for the wired note types.
  - The duplicate check covers the new blocks:
    - It checks only what the side shows. Not shown: the front's hidden copies on an answer side, the Translation, cue and pill row of a word with a uses list, and a use's English inside its example block.
    - It compares a use's name, English and case as three separate parts, not as one joined string.
    - It allows two repeats only: the same case on several uses of one word, and a use's name and case in both the uses list and that use's example block.
    - Every other repeat is still reported. Seeded controls: a use name that equals the old note, and a use name that equals another use's name. The approved `ведь` sample passes.
  - The duplicate check also renders all 21 Variant Pairs notes, three cards each. Today it renders only the Immutable and six Mutable note types. A seeded repeat on `в / во` is reported. Repeats that exist today on pair cards are listed with a reason, and no old text is changed.
  - The case-name ban allows a case only in a use's pill, never in the new free text, and it scans Variant Pairs too.
  - `tests/check_meaning_draft.py <draft folder> <collection copy>` runs the 1.1 checks, the duplicate check and the case ban on a draft, using the translation, cue and note from the copy. It exits non-zero and names each hit. A clean draft and a seeded bad draft prove it.
  - At 390 px, nothing is wider than the screen and nothing overlaps. Existing centre and left alignments hold for old elements.
  - An Indeclinable Noun renders the same as at `e099266` in light mode. In dark mode only its colours differ, because it shares the note type's styles.
- **Test oracle:** `new contract tests`, plus `existing suite` for the listed files.

- **As shipped:** HTML comments are also removed from every front of both note types, Russian fronts included, and the front markers are empty `<template>` elements. A `{{FrontSide}}` inside a back's comment would otherwise end that comment early.

### 3.2 — Tool that updates notes in place by GUID
- **File scope:** new `anki_tools/meaning_cards.py`; new `tests/test_meaning_cards.py`; `package.json` (`bin`); `tests/test_entry_point_bins.py`.
- **Specs:** S10, S11, S12
- **Pattern:** `anki_tools/grammar_deck.py` (`ensure_notetype`, `apply_rows`, `--collection`, `--dry-run`, backup before writing).
- **Why not `anki_sync_and_restore.py --stage rebuild`:** it imports whole packages, which would add back the 16 deleted words, and it also sets some due dates (`set_due_date` in `rebuild`).
- **Acceptance:**
  - Adds the four fields at the end and applies the 2.1 blocks and CSS to both existing note types, found by id. A second run with the same sources changes nothing.
  - Writes only the four new fields, only on notes found by GUID. (5.11 adds one exception: the 63 approved old notes.) It never adds, deletes or retypes a note. A source word missing from the collection is listed and skipped.
  - A filled new field that differs from the source is listed and left alone, because the user may have edited it in Anki.
  - **Corrections.** `--replace <word>` (repeatable, `Section:word` when a word has two notes) overwrites the four new fields of that word only. The list with old and new text is shown to the user before it is used. A corrected layout needs no flag: a run replaces an older version of the blocks and CSS.
  - Adding fields forces a full upload. Without `--allow-full-upload` the tool stops before writing and says so. Without missing fields the flag is not needed.
  - `--dry-run` writes nothing and prints counts per deck, the missing words, and whether a full upload would be needed.
  - Before it finishes, the tool compares before and after: every older field, every note GUID, and for every card its id, note, deck, order, type, queue, due, interval, ease, reviews, lapses, flags and scheduler data, plus every review log row. On any difference it exits non-zero and names it. The backup is taken first.
- **Test oracle:** `new contract tests` on a scratch collection with new, learning, review and suspended cards, review history, a deleted word and one hand-edited value. A seeded due-date change must make the comparison fail.

### 3.3 — Rendered preview of real cards for approval
- **File scope:** none in the repo. The render script and pictures go to `.artifacts/notes/l3/preview/`.
- **Specs:** S3, S5, S6, S8, S13
- **Pattern:** `tests/test_card_layout.py` (Playwright WebKit, 390 px).
- **Acceptance:**
  - Both sides of every card, in light and dark, using the note type styles from a copy of the collection, for:
    - `ведь`: several uses;
    - `за`: a preposition with two cases;
    - `несмотря на`: one use;
    - `наверное / наверно`: the longest headword in scope (18 characters);
    - `перед тем, как`: at 14 characters, tied for the longest text a card shows as one word line, because a pair shows its words separately; preview only, its text belongs to part two;
    - `просто (particle)`: its old note has a stress mark (`про́сто`), which must still show, while the headword and new examples show none;
    - `в / во`: a pair with three cards;
    - a pair with one use: Translation, cue and pills stay in the meaning block;
    - one Indeclinable Noun: no change, apart from lighter colours in dark mode.
  - The pages show the layout approved on 12-31-26, with the Russian word and audio on top of the English back, for every card in the list. The user has approved the look on `ведь`, `за` and `несмотря на`. The page is for the changed English back and the cards not seen yet.
  - Its text is draft. Translations, cues and notes come from the collection copy. For `за` the card shows its uses list and not its translation. The sample uses leave out "beyond", which the translation in Anki has; 4.1 settles that.
  - The user sees one page and answers through the wizard. Requested changes go back to 2.1 or 3.1 and the preview is made again. 4.1 does not start before a yes.
- **Test oracle:** `existing suite` (3.1's layout tests); the user's approval is the result.

## Phase 4: Pilot text

### 4.1 — Draft the 10-word pilot table
- **File scope:** none in the repo. The draft goes to `.artifacts/notes/l4/batch-0/`, as the two 1.1 tables.
- **Specs:** S1, S5, S6, S7, S9, S14
- **Pattern:** the `ведь` and `за` samples in `.artifacts/asks/design-a-plus-c.md`.
- **How each word is checked:**
  1. Read the English Wiktionary entry (senses, cases) and one Russian dictionary entry: gramota.ru, or ru.wiktionary.org if gramota.ru refuses. Record both URLs.
  2. Write the core idea so that it covers all listed uses and says more than the gloss. Leave out rare, dated and dialect senses, unless the current Translation has them.
  3. For a word with several uses, match every meaning in its current Translation (the wording in Anki) to a use. The card no longer shows the Translation, so a meaning without a use is lost from the card.
  4. Read the English front as the user will see it, without the translation and cue. Compare it with the fronts of all its look-alikes in `similarity-groups.tsv`, whether or not they have new text. The use names and core idea must do the cue's work.
  5. Reuse the word's stored example first. Otherwise take a sentence from Wiktionary, a dictionary entry or the Russian National Corpus and record its URL. Tatoeba is not used: its sentences are user-contributed. A shortened or adapted sentence is marked "adapted" in `Example Source`. If no sentence is found, the row is marked for the user and never filled from memory.
  6. Check every stress mark against a dictionary entry.
  7. A second agent that has not seen the reasoning checks sense, case, grammar, stress and translation against the recorded sources. It also repeats steps 3 and 4. Disagreements are fixed or shown to the user.
- **Acceptance:**
  - All 10 pilot words are drafted. `tests/check_meaning_draft.py` passes on the draft before the user sees the table. A clash with a frozen cue or note is solved by rewording the new text. If that is not possible, the table shows the clash.
  - Translation, cue and note in the table come from a copy of the collection, never from the repo.
  - The user's table shows, per word, before (translation, cue, note, example) and after (core idea, uses, case, example, English, Watch out) with source links.
  - For each word with several uses, the table lists every meaning of the current Translation with the use that covers it. A meaning that no use covers is marked as a gap. None is dropped silently. `за` is a known case: the sample uses leave out "beyond".
  - For each word with several uses, the table names its look-alikes and says what on the front tells them apart. A front that could mean two words is marked as ambiguous.
  - The user decides every marked gap and ambiguous front. A word with an open mark is not written in 4.2.
  - Every stored example is inside a new example, with one example per use. If a stored example is wrong, fits no use, or competes with another for the same use, the word's row in the table says so and the user decides.
  - Core ideas of look-alike words, by the groups in `similarity-groups.tsv`, do not contradict the cues in Anki.
  - Watch out is used only for a real trap, and does not repeat the note.
  - The builder returns after drafting. The user's approval or changes come back through the orchestrator.
- **Test oracle:** `existing suite`: `tests/check_meaning_draft.py` on the draft.

### 4.2 — Write the approved pilot
- **File scope:** `anki_tools/data/russian-vocabulary/word-meanings.tsv`, `anki_tools/data/russian-vocabulary/word-uses.tsv`, `tests/test_word_meanings.py`, `tests/test_card_dedup.py`, `tests/card_bench.py` (only to delete allowed repeats that are gone).
- **Specs:** S1, S5, S7, S9, S10, S15
- **Pattern:** 1.1's table shapes.
- **Acceptance:**
  - The written rows equal the approved table, with the user's own wording where given, and carry the approval date. Every meaning gap and ambiguous front marked in the table has the user's decision.
  - A test proves that every stored example of a word with text is contained in one of its new examples, marks ignored. An example the user agreed to drop is listed by name in the test.
  - The duplicate, case-ban and layout tests pass with the real text.
  - Approved text is never reworded by the builder. The draft check uses the wording in Anki and these tests use the repo wording, so approved text can pass the first and fail the second on the eight words named in Conventions. The builder then stops and returns the word, the text and the failure, and the user decides.
- **Test oracle:** `new contract tests` for example reuse, plus `existing suite`: `test_word_meanings`, `test_card_dedup`, `test_case_ban`, `test_card_layout`, `test_immutable_words`, `test_variant_pairs`.

## Phase 5: Flexible words

Each batch repeats 4.1 and 4.2. The next draft starts after the last batch is approved, so corrections carry forward.

**Old notes.** A draft also lists each old note that repeats the new text, is grammar jargon, or is wrong for the new uses. The table shows the old and the new text, and the user decides. The write subphase makes exactly the approved changes, in the sources, and updates only the test values that follow from them.

**Case labels.** A draft gives a case to each use that takes one, for every type of word.

### 5.1 — Draft batch 1, prepositions
- **File scope:** none in the repo; `.artifacts/notes/l4/batch-1/`.
- **Specs:** S1, S5, S6, S7, S9, S14
- **Pattern:** 4.1.
- **Acceptance:** as 4.1, for all 29 words of batch 1. Every case the word governs appears in at least one use.
- **Test oracle:** `existing suite`: `tests/check_meaning_draft.py` on the draft.

### 5.2 — Write approved batch 1
- **File scope:** as 4.2, plus the files an approved old-note change touches: `tests/data/source-word-list.md`, `anki_tools/data/russian-vocabulary/variant-pairs.tsv`, `anki_tools/data/russian-vocabulary/qualifier-classification.tsv`, and the tests that pin old notes or their counts: `tests/test_case_field.py`, `tests/test_examples_field.py`, `tests/test_immutable_words_plan.py`, `tests/test_qualifier_classification.py`.
- **Specs:** S1, S3, S5, S7, S9, S10, S15, S16
- **Pattern:** 4.2.
- **Acceptance:** as 4.2, for batch 1. The note "always" is removed from `для` and `к / ко` (2 note changes). The five words with extra uses use the text in `batch-1-approved/extras/`.
- **Test oracle:** `existing suite`, the files named in 4.2.

### 5.3 — Draft batch 2, conjunctions and particles
- **File scope:** none in the repo; `.artifacts/notes/l4/batch-2/`.
- **Specs:** S1, S5, S6, S7, S9, S14
- **Pattern:** 4.1.
- **Acceptance:** as 4.1, for batch 2. A word that also exists as another part of speech, such as `как`, covers only the uses of this card's part of speech.
- **Test oracle:** `existing suite`: `tests/check_meaning_draft.py` on the draft.

### 5.4 — Write approved batch 2
- **File scope:** as 5.2.
- **Specs:** S1, S3, S5, S7, S9, S10, S15, S16
- **Pattern:** 4.2.
- **Acceptance:** as 4.2, for batch 2. 13 note changes, as the last table of `batch-2-approved/next-words-before-after.md` says.
- **Test oracle:** `existing suite`, the files named in 4.2.

### 5.5 — Draft batch 3, particles
- **File scope:** none in the repo; `.artifacts/notes/l4/batch-3/`.
- **Specs:** S1, S5, S6, S7, S9, S14
- **Pattern:** 4.1.
- **Acceptance:** as 4.1, for batch 3, with the part-of-speech rule of 5.3.
- **Test oracle:** `existing suite`: `tests/check_meaning_draft.py` on the draft.

### 5.6 — Write approved batch 3
- **File scope:** as 5.2.
- **Specs:** S1, S3, S5, S7, S9, S10, S15, S16
- **Pattern:** 4.2.
- **Acceptance:** as 4.2, for batch 3. 12 note changes, as the last table of `batch-3-approved/particles-before-after.md` says.
- **Test oracle:** `existing suite`, the files named in 4.2.

### 5.7 — Draft batch 4, adverbs
- **File scope:** none in the repo; `.artifacts/notes/l4/batch-4/`.
- **Specs:** S1, S5, S6, S7, S9, S14
- **Pattern:** 4.1.
- **Acceptance:** as 4.1, for batch 4, with the part-of-speech rule of 5.3.
- **Test oracle:** `existing suite`: `tests/check_meaning_draft.py` on the draft.

### 5.8 — Write approved batch 4
- **File scope:** as 5.2.
- **Specs:** S1, S3, S5, S7, S9, S10, S15, S16
- **Pattern:** 4.2.
- **Acceptance:** as 4.2, for batch 4. 22 note changes, as the old-notes table of `batch-4-approved/adverbs-before-after.md` says.
- **Test oracle:** `existing suite`, the files named in 4.2.

### 5.9 — Draft batch 5, adverbs
- **File scope:** none in the repo; `.artifacts/notes/l4/batch-5/`.
- **Specs:** S1, S5, S6, S7, S9, S14
- **Pattern:** 4.1.
- **Acceptance:** as 4.1, for batch 5, with the part-of-speech rule of 5.3.
- **Test oracle:** `existing suite`: `tests/check_meaning_draft.py` on the draft.

### 5.10 — Write approved batch 5
- **File scope:** as 5.2.
- **Specs:** S1, S3, S5, S7, S9, S10, S15, S16
- **Pattern:** 4.2.
- **Acceptance:** as 4.2, for batch 5. 14 note changes, as the old-notes table of `batch-5-approved/last-26-words.md` says, with one later change by the user: the note on `толком` is removed, not shortened to "Colloquial". That makes 9 removed and 5 shortened. The case labels go back on four words saved earlier without them: `нет` use 2 Genitive, `вроде` use 2 Genitive, `можно` use 1 Dative, `надо (adverb)` uses 1 and 2 Dative. Nothing else on those four changes.
- **Test oracle:** `existing suite`, the files named in 4.2.

### 5.11 — Tool also writes the 63 approved old notes
- **File scope:** `anki_tools/meaning_cards.py`; `tests/test_meaning_cards.py`; new `anki_tools/data/russian-vocabulary/approved-note-changes.tsv`.
- **Specs:** S10, S11, S12, S16
- **Pattern:** 3.2's own `_plan`, `_report` and `compare`, and the table loading in `word_meanings.py`.
- **Why:** the 3.2 tool writes only the four new fields and fails when an older field differs, so without this the approved note changes never reach Anki. Added on 01-01-27; the user had already approved the 63 changes.
- **Data file:** 63 rows with `Section`, `Russian`, `Old`, `New`. The key is the same as in `word-meanings.tsv`. `Old` and `New` hold the `Additional Info` value as stored on the note, not the source cell: for `для` the old value is `always`. An empty `New` clears the field; the Anki note itself stays. `Old` equals the value built from the sources at `e099266`, and `New` the value built from this branch.
- **Acceptance:**
  - Loading fails, naming the row, on an unknown or duplicate key, an empty `Old`, or an `Old` equal to its `New`. A test proves that the file has 63 rows and that each `New` equals the value built from the sources.
  - A listed note that holds its `Old` text gets its `New` text in `Additional Info`.
  - A listed note that already holds its `New` text is skipped.
  - A listed note that holds anything else is left alone and reported by section and word, with the text it holds.
  - A listed word missing from the collection is reported and skipped, as in 3.2.
  - A note outside the list never has an older field written.
  - `compare` allows `Additional Info` to change only on the notes this run wrote, and only to the listed `New` text. Any other change to an older field still fails: another field on a listed note, a different text on a listed note, or `Additional Info` on a note outside the list. Each has a seeded control.
  - `--dry-run` writes nothing. It also prints how many listed notes hold the old text, how many already hold the new text, and the names of those edited in Anki.
  - A second run changes nothing. Cards, schedules, review log, decks, templates, GUIDs, `--replace` and the full-upload rule behave as in 3.2.
- **One-time aid:** the data file, its tests and the code in `meaning_cards.py` that reads it are needed only until the 63 notes are in Anki. Until then the test ties each `New` to the sources. They are then removed in the follow-up named in Post-landing checks.
- **Test oracle:** `new contract tests` on a scratch collection, plus `existing suite`: the 3.2 tests in `tests/test_meaning_cards.py`.

## Phase 6: Whole-set checks

### 6.1 — Prove nothing old changed and the set is complete
- **File scope:** `tests/test_word_meanings.py`, new `tests/data/meaning-part-one.txt` (the 143 keys of the batch table).
- **Specs:** S1, S2, S3, S4, S10, S11, S12, S15, S16
- **Pattern:** the seeded-edit control in `tests/test_qualifier_classification.py`.
- **Acceptance:**
  - Every key in `meaning-part-one.txt` has approved text, and no other word does.
  - Building all notes from the sources at `e099266` and from this branch gives the same GUIDs and the same value in every older field, except `Additional Info` on exactly 63 notes. Those 63 are the words in the approved old-note tables, plus `для` and `к / ко`, and each new value equals the approved text. A missing change, an extra change or a different text fails. This is a one-time comparison recorded in the exit report, not a permanent test. A seeded one-letter change must be reported, both on one of the 63 and on another note.
  - All "can also mean" lines in the old notes of the 143 words are the same as at `e099266`.
  - No use of the 143 words joins alternatives in its English with a comma.
  - The eight words named under "Case pills" in Goal & scope show their case label next to the approved use.
  - No rendered English front of the 143 words contains Cyrillic in visible text apart from the deck header, before the flip.
  - The next two checks run only after 5.11 is committed, and the exit report names that commit. A result from before it does not count. Both are one-time checks recorded in the exit report, not permanent tests.
  - The tool, run on a scratch collection holding every source note except the 16, fills the new fields on 143 notes, changes `Additional Info` on exactly the 63 listed notes, adds none, and keeps all schedules. The scratch notes start with the old values from `e099266`.
  - `anki-meaning-cards --dry-run` on a copy of the live collection reports how many of the 63 notes match the listed old text and names any that do not. The result goes in the exit report. A note edited in Anki does not fail 6.1; the user decides about it before going live.
- **Test oracle:** `new contract tests` for completeness and the fronts; `equivalence check` for the old fields, with the 63 approved changes as the only allowed difference.

## Risks, open questions, decision points

**Decided by the user on 12-30-26** (yes to the orchestrator's proposal): the layout, 361 words, new fields with one full upload, old notes and examples kept and fitted in, flexible words first.

**Decided by the user on 12-31-26** (layout reviews, then "Use this layout"): the uses list takes the place of the translation line; the core idea is a small ⓘ line; both backs have the audio and Russian word on top; dark mode keeps the colours, lighter.

**Decided by the user on 01-01-27** (answers to the approval prompts, quoted in `spec.md`): the text of all 143 words; extra uses on `же / ж`, `уже`, `на`, `по`, `через`, `от` and `между`; " / " between alternatives; 63 old-note changes; case labels back on `нет`, `вроде`, `можно` and `надо (adverb)`.

**Settled by the user's standing rules, not asked again:** translations and cues unchanged; text approved before it is written.

**Decided by the orchestrator on 12-30-26 from the user's standing rules** (not user answers):
- Headwords and new examples show no stress marks. Old notes keep theirs, as the user approved.
- One example per use, as S5 says. A word with one use may have two. The approved tables follow this.
- The wording in Anki leads over the repo.

**Defaults the user did not state** (questions Q4 and Q6). The user approved every table on 01-01-27 and moved no word, so both are closed for part one:
- A pilot of 10, then 24 to 29 words a table.
- Which words count as flexible: the batch table.

**Risks**
- **Full upload.** It replaces the copy on AnkiWeb, so reviews that exist only on the phone would be lost. Post-landing checks therefore require the phone to be synced first and a separate yes.
- **Live templates may differ from the repo.** The 2.1 functions stop on a missing anchor, and the dry run on a copy finds this before anything live.
- **Dictionary access.** gramota.ru answered HTTP 429 on 12-29-26. ru.wiktionary.org is the named fallback.
- **Hidden translation.** Words with several uses no longer show their Translation or cue, so a missing meaning or a front that fits two words would go unseen. 4.1 makes both visible in the table.
- **Long cards.** Words such as `в / во` have many uses. The draft keeps the common ones and every meaning in the current Translation, and the user can cut more in the table.
- **Lane 4 waits for the user** after 3.3 and after every draft. The run is parked at those points; the worktree must stay.
- **Lane 4 is serial on purpose.** All batches write the same two tables, and each uses the corrections from the one before.

## Skill mapping

| Work | Who |
|---|---|
| 1.1 to 6.1 | `builder`, one per lane, with `coder` and `contract-tester` |
| Preview and table approvals | the orchestrator, through the question wizard |
| Gates | `review-plan`, `review-code`, `review-pr` |
| Docs and changelog | `documenter` with `document-local` |
| PR | `push-pr`; after the merge, `cleanup-merged` |

## Post-landing checks

Run after the PR is on `main`, in this order. Any failure stops the sequence before the upload and becomes a new ask. If the live collection was already changed but not uploaded, copy `before-live.anki2` back over it with Anki closed.

Rules for the whole sequence:

- Never run `anki_sync_and_restore.py` here. `--stage rebuild` and the default `all` import old packages and can add back words the user deleted. `--stage push` refuses, because its saved review state is old.
- Anki stays closed from the first sync to the last check. `pgrep -x anki` must print nothing before each step that opens the live collection.
- Stop if `"$LIVE-wal"` is not empty when a copy is made: `test ! -s "$LIVE-wal"`.
- Run the commands from `/home/icarus64/repos/daedalus-mono/libs/python/anki-tools`, on an up-to-date `main`, with these values set in the same shell:

```bash
KEEP="$HOME/anki-backups/immutable-meaning-cards"
LIVE="$HOME/.local/share/Anki2/User 1/collection.anki2"
COPY="$KEEP/rehearsal/collection.anki2"
RUN="uv run --group dev python"
```

**Prepare**

- Keep the files that cleanup deletes. From the run's worktree, `/home/icarus64/repos/daedalus-mono/.workflows/immutable-meaning-cards`: `mkdir -p "$KEEP/rehearsal"`, `cp -rT .artifacts/asks "$KEEP/asks"`, `cp -rT .artifacts/notes/l3/preview "$KEEP/preview"`.
- Save the three scripts at the end of this section in `$KEEP`.
- Ask the user to sync the phone. Confirm that it has finished.
- Close Anki, then pull with a normal sync: `$RUN "$KEEP/sync_step.py"`. It must end with `sync: NO_CHANGES`. It reads the saved login from `prefs21.db` and never prints it. It sends no media, because this change has none.

**Rehearse on a copy**

- Record the before values: `cp "$LIVE" "$KEEP/before-rehearsal.anki2"`. This file is not changed again. It holds every note, card and review count, GUID, due date and older field value.
- Make the copy to work on: `cp "$LIVE" "$COPY"`.
- Save the drift report: `$RUN -m anki_tools.source_drift_cli --collection "$COPY" > "$KEEP/drift-before.txt"`.
- Dry run: `$RUN -m anki_tools.meaning_cards --collection "$COPY" --dry-run`. It must say `0 edited in Anki` and `Full upload needed: yes`. It exits 0 even when it lists edited notes, so read the output. Show each edited note to the user, who decides about it before the next step.
- Real run: `$RUN -m anki_tools.meaning_cards --collection "$COPY" --allow-full-upload`. Expect `note types saved: 2, notes updated: 143`.
- Compare: `$RUN "$KEEP/compare_live.py" "$KEEP/before-rehearsal.anki2" "$COPY"`. Expect 143 notes with a core idea, 63 of 63 old notes changed (fewer only where the user decided to keep an edited note), `no other difference`, and the same counts as before.
- Save a second drift report from the copy as `"$KEEP/drift-after.txt"` and `diff` the two. The only change expected is that the `Additional Info` differences on the 63 notes are gone, apart from any the user decided to keep, and that the total in the first line drops by as many. Every other line stays the same. That includes `Translation` and cue differences, also on notes among the 63, such as `потом`, `вроде` and `давай / давайте`: the tool never writes those fields.
- Render the preview words with their real text: `uv run --group dev --with playwright==1.66.0 python "$KEEP/render_live_text.py" "$COPY" "$KEEP/pictures"`. Do not run the kept `render.py` itself: it puts draft text on the cards and overwrites the kept pictures.
- Compare those pictures with the approved ones in `$KEEP/asks`: `pilot-approved` for `ведь`, `за`, `несмотря на`, `просто (particle)` and `в / во`; `batch-3-approved` for `неужели / неужто`; `batch-5-approved` for `наверное / наверно`. The only text difference allowed is " / " in place of commas in the pilot pictures. Compare `метро` with its "after" pictures in `$KEEP/preview`. `перед тем, как` has no text until part two, so it must look as it does today, apart from lighter colours in dark mode.

**Go live**

- Warn the user before the live collection is touched: the next run makes a full upload unavoidable, Anki then replaces the whole copy on AnkiWeb, and reviews that are only on the phone would be lost. Ask for a separate yes. The earlier approval does not count for this step.
- After the yes, ask the user to sync the phone once more and not to study until the phone has downloaded the new copy. Then run the normal sync again: `$RUN "$KEEP/sync_step.py"`. It must end with `sync: NO_CHANGES`. This is the last sync before the live run, so that no phone review is lost.
- Record the before values again, because that sync may have brought reviews: `cp "$LIVE" "$KEEP/before-live.anki2"`. This is also the backup.
- Run `$RUN -m anki_tools.meaning_cards --dry-run` on the live collection. The counts must equal the rehearsal's.
- Live run: `$RUN -m anki_tools.meaning_cards --allow-full-upload`. Without `--collection` it uses the live collection. The same run writes the 63 old notes.
- Check it before anything is sent: `$RUN "$KEEP/compare_live.py" "$KEEP/before-live.anki2" "$LIVE"`. Expect the same result as in the rehearsal.
- Upload: `$RUN "$KEEP/sync_step.py" --upload`. It calls `sync_collection` first. Only if that reports `FULL_SYNC` or `FULL_UPLOAD` does it call `close_for_full_sync()` and `full_upload_or_download(auth=..., server_usn=None, upload=True)`. Then it reopens the collection and syncs normally once more. Expect `sync: FULL_SYNC`, then `sync: NO_CHANGES`. Any other answer stops it.
- Last check: run the compare command again, with the same result, and `$RUN -c "from anki_tools import anki_sync as s; print(s.collection_pending(s.get_anki_collection_path()))"` must print 0.
- Tell the user the phone will ask once for a one-way sync and must take the download.

**Afterwards**

- Run `cleanup-merged` only now, after the live run and upload are checked and `$KEEP` holds `asks` and `preview`.
- Once the 63 old notes are in Anki, remove the one-time aid of 5.11 in a small follow-up with its own PR: `approved-note-changes.tsv`, its tests, and the code in `meaning_cards.py` that reads it. The tool then writes only the four new fields again.
- Start part two from its saved proposal. It adds no fields, so it needs no full upload.

**Scripts for these steps.** They were run on 01-01-27 on a copy of the collection against a local Anki sync server with anki 26.8.1, never against AnkiWeb. They are one-time helpers and do not go in the repo.

`sync_step.py`:

```python
import pickle
import sqlite3
import sys
from pathlib import Path

from anki.collection import Collection
from anki.sync_pb2 import SyncAuth, SyncCollectionResponse as R


def normal(col, auth):
    out = col.sync_collection(auth, False)
    if out.new_endpoint:
        auth.endpoint = out.new_endpoint
    print("sync:", R.ChangesRequired.Name(out.required))
    return out.required


def run(path, auth, upload):
    col = Collection(path)
    try:
        required = normal(col, auth)
        if upload:
            if required not in (R.FULL_SYNC, R.FULL_UPLOAD):
                raise SystemExit("stop: no full upload was asked for")
            col.close_for_full_sync()
            col.full_upload_or_download(auth=auth, server_usn=None, upload=True)
            col.reopen(after_full_sync=True)
            required = normal(col, auth)
        if required != R.NO_CHANGES:
            raise SystemExit("stop: the server asks for a full sync")
    finally:
        if col.db:
            col.close()


if __name__ == "__main__":
    base = Path.home() / ".local/share/Anki2"
    prefs = sqlite3.connect(f"file:{base / 'prefs21.db'}?mode=ro", uri=True)
    blob = prefs.execute("select data from profiles where name = 'User 1'").fetchone()[0]
    profile = pickle.loads(blob)
    auth = SyncAuth(hkey=profile["syncKey"], endpoint=profile.get("currentSyncUrl"))
    run(str(base / "User 1/collection.anki2"), auth, sys.argv[1:] == ["--upload"])
```

`compare_live.py`:

```python
import sys

from anki.collection import Collection
from anki_tools import meaning_cards as m


def read(path):
    col = Collection(path)
    try:
        return m.snapshot(col)
    finally:
        col.close()


before, after = read(sys.argv[1]), read(sys.argv[2])
new = {c.guid: c.new for c in m._listed_changes(str(m.CHANGES_PATH))}
allowed = {i: new[guid] for i, (guid, _) in before.notes.items() if guid in new}
differences = m.compare(before, after, allowed)
done = sum(after.notes[i][1][m.INFO_FIELD] == text for i, text in allowed.items())
filled = sum(bool(fields.get("Core Idea")) for _, fields in after.notes.values())
print(f"{len(after.notes)} notes, {len(after.cards)} cards, {len(after.revlog)} reviews")
print(f"{filled} notes with a core idea, {done} of {len(allowed)} old notes changed")
print("\n".join(differences) or "no other difference")
raise SystemExit(bool(differences))
```

`render_live_text.py`:

```python
import sys
from pathlib import Path
from anki.collection import Collection
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).resolve().parent / "preview"))
import render

out = Path(sys.argv[2])
out.mkdir(exist_ok=True)
col = Collection(sys.argv[1])
try:
    with sync_playwright() as p:
        page = p.webkit.launch().new_page(device_scale_factor=2)
        for file, _, headword, section in render.WORDS:
            if section == "Indeclinable Nouns":
                note_id = render.find_note_metro(col)
            else:
                note_id = render.find_note(col, headword, section).id
            for ord_, _, css, front, back in render.rendered(col, note_id):
                for side, body in (("front", front), ("back", back)):
                    for night in (False, True):
                        name = f"{file}-{ord_ + 1}-{side}-{'dark' if night else 'light'}.png"
                        render.shoot(page, css, body, ord_, night, out / name)
finally:
    col.close()
```
