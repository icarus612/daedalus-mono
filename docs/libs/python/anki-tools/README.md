# Anki Tools

A grab-bag of small standalone scripts for working with the Anki spaced-repetition app: building decks from delimited text files, inspecting a local Anki collection's deck/options-group structure, rebalancing review due dates across a deck and its subdecks (plus a read-only report on the same), and a one-off script for renaming MP3 filenames used in a Japanese-vocabulary deck build. The scripts are independent entry points, not a cohesive library.

**Path:** `libs/python/anki-tools`
**Workspace name:** `lib.python.anki-tools`

## Stack

- Python `>=3.11`, managed with [uv](https://docs.astral.sh/uv/) and built with hatchling (`pyproject.toml`, PEP 621 `[project]`). Dependencies resolve from the workspace-root `uv.lock`; there is no per-package lockfile.
- Runtime dependency: `anki`, unpinned — the resolved version comes from the root `uv.lock`. The tool is not tied to a specific Anki release; the suite is verified against whatever version the lock resolves.
- Runtime dependency: `requests` (`>=2.28.0`), for `elevenlabs_tts.py`'s HTTP calls.
- Dev dependency: `playwright` (pinned `==1.61.0`, which wants WebKit revision 2311; where only 2405 is installed, its WebKit tests skip, and `uv run --offline --group dev --with playwright==1.66.0 python -m pytest <files>` runs them from the uv cache), for the WebKit layout check (see [`card-cues.md`](card-cues.md#the-three-mechanical-checks)). Needs the host's WebKit system libraries; on a fresh machine run `playwright install-deps`.
- Dev dependency: `pytest`, declared in this package's `[dependency-groups] dev`. Declaring it there is load-bearing — without it the runner falls through to an ambient interpreter's pytest. Wired to `pnpm test` via `package.json`'s `"test": "py-test"`.

## Structure / entry points

- `anki_tools/__init__.py` — makes the package explicit. `import anki_tools` worked before this too (an implicit PEP 420 namespace package), so this is a packaging-stability fix, not a bugfix.
- `anki_tools/build_deck.py` — `build_deck()`/`build_decks()`, writes pipe-delimited deck text files from card data; has a CLI (`argparse`) entry point.
- `anki_tools/get_deck_info.py` — reads the local Anki collection (via the `anki` package's `Collection`), lists decks grouped by options group; has a `main()` CLI entry point.
- `anki_tools/mp3_filename_update.py` — one-off script hardcoded to a specific user's Anki media directory and a `created-decks/jlptsensei/...` folder structure; not general-purpose.
- `anki_tools/due_plan.py` — pure due-date rebalancing algorithm and feasibility analysis, zero Anki imports, fully unit-testable. See below.
- `anki_tools/rebalance_due.py` — CLI that resolves a deck against a real Anki collection and applies `due_plan`'s result. See below.
- `anki_tools/due_stats.py` — read-only CLI that reports `due_plan`'s feasibility/shape analysis for a deck without planning or writing anything. See below.
- `anki_tools/immutable_words_plan.py` / `anki_tools/immutable_words.py` — pure core + CLI for the `Languages::Russian::3. Immutable Words` deck package. See [`anki-immutable-words`](#anki-immutable-words) below.
- `anki_tools/word_meanings.py` / `anki_tools/meaning_block.py` / `anki_tools/meaning_cards.py` — the meaning text, its card layout, and the in-place update. See [`anki-meaning-cards`](#anki-meaning-cards) below.
- `anki_tools/elevenlabs_tts.py` — standalone ElevenLabs text-to-speech CLI, Anki-agnostic. See [`anki-elevenlabs-tts`](#anki-elevenlabs-tts) below.
- `anki_tools/audio_naming.py` — shared filename/spoken-text conventions (`build_filename`, `spoken_text_for`, `get_anki_media_dir`) used by both the immutable and mutable audio pipelines.
- `anki_tools/anki_identity.py` — pure, `hashlib`-only deterministic Anki GUID/notetype-id helpers (`base91`, `guid_for_row`, `notetype_id_for_name`), hoisted out of `immutable_words*.py` so both the immutable and mutable decks share one implementation.
- `anki_tools/card_audio.py` — pure, parameterized random-audio-picker template block (`audio_block`), hoisted out of `immutable_words_plan.py` for the same reason.
- `anki_tools/mutable_words_plan.py`, `anki_tools/mutable_words.py`, `anki_tools/mutable_words_audio.py`, `anki_tools/renumber_russian_decks.py` — the `Languages::Russian::4. Mutable Words` deck package pipeline (committed TSVs → deck build → audio → live renumber/import). The TSVs under `anki_tools/data/russian-vocabulary/` are the only source. See [`mutable-words.md`](mutable-words.md) for the full design and [`mutable-words-runbook.md`](mutable-words-runbook.md) for its live-collection execution record.
- `anki_tools/case_field.py`, `anki_tools/case_pill.py`, `anki_tools/case_ban.py`, `anki_tools/prompt_hint.py`, `anki_tools/card_dedup.py`, `anki_tools/collisions.py`, `anki_tools/form_census.py`, `anki_tools/form_fill.py` — case pills, cue handling, the mechanical card checks, and the form fill. See [`card-cues.md`](card-cues.md).
- `anki_tools/grammar_deck.py` — installs the `Languages::Russian::2. Grammar` deck from `anki_tools/data/russian-grammar/case-endings.tsv`. See [`anki-grammar-deck`](#anki-grammar-deck).
- `anki_tools/source_drift.py` / `anki_tools/source_drift_cli.py` — the source-drift tool. See [`anki-source-drift`](#anki-source-drift).
- `anki_sync_and_restore.py` (package root) — the staged AnkiWeb sync. See [`anki_sync_and_restore.py`](#anki_sync_and_restorepy).
- `package.json` `bin` entries: `anki-build-deck`, `anki-get-deck-info`, `anki-mp3-filename-update`, `anki-rebalance-due`, `anki-due-stats`, `anki-immutable-words`, `anki-elevenlabs-tts`, `anki-mutable-words`, `anki-mutable-words-audio`, `anki-renumber-russian-decks`, `anki-word-audio`, `anki-source-drift`, `anki-grammar-deck`, `anki-meaning-cards`.
- `tests/test_due_plan.py`, `tests/test_rebalance_due.py`, `tests/test_due_stats.py`, `tests/test_followup_fixes.py` — pytest suites, 192 tests total. See [`mutable-words.md`](mutable-words.md#testing) for the mutable/immutable-words test suites.
- `anki_tools/stressed_field.py` — the plain/stressed headword split. See [Headword fields](#headword-fields-plain-and-stressed).

## Headword fields: plain and stressed

Every Russian note type keeps its headword plain and puts the stressed form in a field of its own:

| Note type | Plain headword field | Stressed field |
|---|---|---|
| Mutable Nouns, Adjectives, Adverbs, Pronouns, Numerals | `Russian` / `Russian (m)` / `Adverb` | `Russian Stressed` (third field, where `Stress` used to be) |
| Mutable Verbs | `Imperfective`, `Perfective` | `Imperfective Stressed`, `Perfective Stressed` (blank when that aspect is blank) |
| Immutable Words | `Russian` | `Russian Stressed`, right after `Russian` |
| Variant Pairs | `Russian`, `Variant` | `Russian Stressed`, `Variant Stressed`, each right after its word |

The plain field differs from the stressed one only by the removed U+0301 marks; й and ё are never
touched. Templates show the plain field, without stress marks
(`stressed_field.shown`); conditional guards and the browser column stay on the plain field. GUIDs,
audio filenames, TTS text and cue/case keys are all built from the plain word, so the split changed
none of them. The source columns are described in the vocabulary
[README](../../../../libs/python/anki-tools/anki_tools/data/russian-vocabulary/README.md#stress-marks).

Form fields (pronoun `Form 1`–`Form 11`, plural, genitive, conjugation, short form, …) store only
the stressed form. The mutable card templates drop the marks when they render
(`stressed_field.add_plain_words_script`), so no word or form on a card shows one. Additional Info
and Examples keep theirs.

## `anki-rebalance-due`

Rebalances the due dates of review cards in an Anki deck **and all of its subdecks** (Anki's `::` hierarchy) so that **every day of the window** holds between `--min` and `--max` cards. Both bounds are hard in every mode: if they cannot be met the run fails and writes nothing.

```
anki-rebalance-due DECK [--min N] [--max N] [--max-shift N] [--set-earlier]
                        [--sliding] [--strict-sliding]
                        [--dry-run] [--yes]
                        [--start-offset N | --range LO-HI]
                        [--collection PATH] [--backup-dir PATH] [--no-backup]
```

| Flag | Default | Meaning |
|---|---|---|
| `DECK` (positional) | — required | Full deck name including `::` separators, e.g. `programming::coding`. Subdecks are always included. |
| `--min N` | none | Hard minimum cards per day on every day of the window (no exempt tail). Unmet → fails with `min unmet`. At least one of `--min`/`--max` is required. |
| `--max N` | none | Maximum cards per day — the hard cap, never exceeded regardless of mode. Unmet → fails with `max unmet`. |
| `--max-shift N` | `14` | Furthest a card may move **earlier** than its original day, measured cumulatively from where it started. `--max-shift 0` disables all earlier movement; `--max-shift none` disables the cap entirely. A `--min` that cannot be reached under the cap fails with `min unmet`; only the sliding *ramp target* is best-effort. |
| `--set-earlier` | off | Enables a mirrored push-later rescue pass when `--max` can't be satisfied by moving cards earlier alone, and lets the `--min` pass borrow surplus from earlier days (see Invariant below). The only mode in which a card can move to a later date. |
| `--sliding` | off | Replace the flat `--min`/`--max` band with a per-day *target* that ramps linearly from `--max` at the window start down to `--min` at the horizon — the user's "slide" shape. `--max` stays the hard cap regardless. Requires both `--min` and `--max`. |
| `--strict-sliding` | off | With `--sliding`, fail (`InfeasibleRebalance`) instead of best-effort when `--max-shift` prevents the ramp from being fully reached. No effect without `--sliding`. |
| `--dry-run` | off | Prints the plan (day-by-day histogram) and writes nothing. A backup is still taken first (see Safety). |
| `--yes` / `-y` | off | Skips the interactive `y/N` confirmation before writing. |
| `--start-offset N` | `0` | Day offset where the rebalance window begins; day 0 = today, so today is part of the window. Overdue cards are never touched, in either mode. Mutually exclusive with `--range`. |
| `--range LO-HI` | none (full window) | Anki-style day-offset slice, e.g. `8-30` (or a bare `N` for `N-N`), with day 0 = today (`0-30` is valid). Only cards due in `[today+LO, today+HI]` are in scope; moves are contained inside that window in both directions and the horizon never extends past `HI`. `--max-shift` is additionally clamped by `LO`. Mutually exclusive with `--start-offset`. Omit for the full window, which spans to the last card — so `--min` without `--set-earlier` will often fail there, since sparse far-future days cannot be filled; narrow with `--range` or pass `--set-earlier`. |
| `--collection PATH` | auto-detected | Override the Anki collection path (`~/.local/share/Anki2/User 1/collection.anki2` on POSIX, the `%AppData%` equivalent on Windows). |
| `--backup-dir PATH` | `<collection dir>/backups` | Where the pre-write `.colpkg` backup is written. |
| `--no-backup` | off | Skip the pre-write backup. |

### Core invariant

**A card's due date only ever moves earlier, never later — by default.** Max enforcement sweeps from the latest day backward, pushing overflow one day earlier at a time; min enforcement pulls cards forward from later days to fill underfull ones, and with `--set-earlier` the min pass may also borrow surplus from earlier days. When `--max` cannot be satisfied without moving something later, the default behavior is to **exit non-zero having written nothing** rather than violate the invariant. `--set-earlier` is the single, explicit escape hatch: after the earlier-only pass runs and comes up short, a mirrored pass may push excess cards **later** (extending the horizon past the last day if needed, unless `--range` pins it) so the run succeeds. Even with `--set-earlier`, no card is ever placed before the window start (`--start-offset`, default 0 = today, or `--range`'s `LO`), and overdue cards are never touched.

### Move mechanics

- **Minimal moves.** Only the cards that must move are moved. A day already inside `[--min, --max]` is never used as a stepping stone and never gives up a card it needs. First, each card above `--max` goes straight to the nearest day below `--min` it may legally reach (later only with `--set-earlier`). Remaining excess goes to the nearest day with free room (earlier first; later only in the reverse pass). Remaining shortfalls are filled from the nearest day's *surplus* above `--min`, never by draining a day to its own shortfall.
- **Tiebreakers by interval (`ivl`).** After the untouched-first key, the max passes prefer the largest-`ivl` card (a one-day nudge is proportionally smallest for a long-interval card); the min pass prefers the smallest-`ivl` card (cheapest to advance a longer distance). Final tiebreak is ascending card id, for determinism.
- **Card scope.** Only review-queue cards (`queue == 2 and type == 2`) that are not in a filtered deck and are not overdue (and, under `--range`, are inside the window). New, learning, relearning, suspended, buried, filtered-deck, and out-of-range cards are left untouched and counted in a skip report.
- **Interval preserved.** Moves go through `col.sched.set_due_date(cids, "N")` (non-bang form), which changes `due` and leaves `ivl` — and therefore the card's memory state — untouched. This tool moves *when* a card is seen next, not its scheduling strength.

### Feasibility precheck

Before anything else happens, a pure arithmetic check runs over the in-scope cards: the global average against `--max` and (if given) `--min`, plus a window (Hall-style) condition over every contiguous day range, which is what catches distributions that pass the average check but are still impossible to place (a dense early cluster, for example). **Both sides hard-fail with no escape flag** — this is deliberate, strict-by-default behavior, not a bug:

- `avg > max` (or a binding window inside it) → infeasible.
- `avg < min` (or a binding window) → infeasible. There is no `--skip-precheck`.

On failure the tool prints the arithmetic (total cards, horizon, avg/day, the violated bound, and the binding day range when relevant) and a suggested feasible `--min`/`--max`, then exits non-zero **before taking a backup or planning anything**. The three ways out are: lower `--min`, omit `--min` entirely (a max-only run skips the lower check), or narrow the window with `--range` to a denser slice.

In `--sliding` mode the precheck's hard gate is always against the flat `--max`/`--min`, never the ramp `T(d)` — a deck can be "shape-unreachable" (see below) while still being perfectly feasible. Reachability of the sliding shape itself is reported, never a reason to hard-fail, unless `--strict-sliding` is given.

### Sliding mode (`--sliding`)

Instead of a flat `[--min, --max]` band, the per-day target ramps linearly from `--max` at the window start down to `--min` at the horizon. `--max` remains the **hard cap** throughout — sliding never allows a day to exceed it — the ramp is a **soft target**: the algorithm first guarantees the hard cap exactly as in flat mode, then shapes downward toward the ramp as far as `--max-shift` allows.

Days that cannot be brought down to the ramp under the shift cap are left where they legally can be (still within `--min`..`--max`; the ramp pass never drains a day below `--min`) and reported as **over-target days**, plus the minimum `--max-shift` that *would* reach the full shape — this is `anki-due-stats`' best-effort default (DP-F). Pass `--strict-sliding` to turn that into a hard failure instead.

**On a back-loaded deck, the far end of the window may stay above the ramp under the default 14-day `--max-shift`** — moving a card scheduled eight months out down to a day-10 target is outside that budget. `anki-due-stats --sliding` reports the actual minimum `--max-shift` that would close the gap, so raising the cap (at the cost of moving mature cards further) is a deliberate choice rather than a discovery.

### Safety

The order is fixed and load-bearing: **open collection → collect in-scope cards → feasibility precheck → (pass) backup → plan → confirm → apply**. A failed precheck writes nothing and creates **no backup** — there is nothing to roll back, since nothing was touched. Once the precheck passes, a `.colpkg` backup is taken **on every run, including `--dry-run`** (unless `--no-backup`), before planning starts — so an `InfeasibleRebalance` raised later by planning itself (`min unmet` / `max unmet`) still leaves a backup behind and writes nothing to the collection. After backup: `plan_rebalance` runs, the day-by-day histogram prints, and the run pauses for a `y/N` confirmation (unless `--yes` or `--dry-run`).

### Examples

Sliding dry-run, ramping from 16 cards/day near today down to 8 cards/day at the horizon:

```
anki-rebalance-due programming::coding --min 8 --max 16 --sliding --dry-run
```

Rebalance only the offset-8-to-30 slice of the deck (leaving everything else untouched):

```
anki-rebalance-due programming::coding --min 8 --max 16 --range 8-30
```

## `anki-due-stats`

Read-only feasibility/shape report — no planning, no writes, no backup, no prompt. Exits `0` whether the deck is feasible or not; it is a report, not a gate.

```
anki-due-stats DECK [--min N] [--max N] [--sliding]
                     [--start-offset N | --range LO-HI]
                     [--collection PATH]
```

Prints:
- totals, horizon, and average cards/day over the window (or the `--range` slice)
- the feasible flat `--min`/`--max` range for that window
- when `--min`/`--max` are given, whether that pair is feasible, with the binding arithmetic when not
- the sliding-shape profile: whether the ramp is reachable at the default `--max-shift` (14), the worst-window gap when it isn't, and **the minimum `--max-shift` that would make it reachable** — the same cap-aware reachability check `--sliding`/`--strict-sliding` rely on

Example — check whether `--min 8 --max 16 --sliding` would need a larger `--max-shift` before running it for real:

```
anki-due-stats programming::coding --min 8 --max 16 --sliding
```

## `anki-immutable-words`

Builds the `Languages::Russian::3. Immutable Words` `.apkg` package (five subdecks — Prepositions,
Conjunctions, Particles, Indeclinable Nouns, Base Adverbs — one note type,
`Russian - Immutable Words (Ellis Version)`) from a source word-list markdown document, without ever
touching the live Anki collection.

```
anki-immutable-words --source PATH [--out PATH] [--collection PATH] [--audio-dir DIR]
                      [--dry-run] [--force]
```

| Flag | Default | Meaning |
|---|---|---|
| `--source` | — required | Path to the source word-list markdown document. No baked-in default — the document's permanent repo location is a separate concern from this CLI. |
| `--out` | — | Where to write the `.apkg`. Required unless `--dry-run`. |
| `--collection` | auto-detected | Override the collection path used only to read the source note-type CSS — never written. |
| `--audio-dir` | none | Directory of already-generated `<word>_<slot>.mp3` files (see `anki-elevenlabs-tts` below) to attach as real media. Omitted: exports with `AudioRefs` `[sound:…]` tags marking the names as used but no bytes attached. |
| `--dry-run` | off | Parse the source and print per-deck counts; open no collection, write nothing. |
| `--force` | off | Allow `--out` to overwrite an existing file. |

The source note type is looked up by id (`1698803891108`), never by name — its real name carries a
trailing space typo (`"Russian - Common Words (Ellis Version) "`). The audio-picker template block
this deck's cards use lives in `anki_tools/card_audio.py` (shared with the Mutable Words deck); the
GUID/notetype-id derivation lives in `anki_tools/anki_identity.py` (same).

The built package carries the four meaning fields, their card layout and their text.

## `anki-meaning-cards`

Updates the word and pair notes already in the collection, matched by GUID (Anki must be closed).
It has not been run on the real collection yet, so the cards in Anki still have the old layout.

```
anki-meaning-cards [--collection PATH] [--source PATH] [--tables DIR] [--changes TSV]
                   [--replace WORD] [--dry-run] [--allow-full-upload] [--no-backup]
```

- Adds `Core Idea`, `Uses`, `Use Examples` and `Watch Out` to both note types, with the layout and
  styles. It never adds, deletes or retypes a note. A source word with no note is listed and skipped.
- Fills only empty meaning fields. A filled field that differs from the source is listed and left
  alone. `--replace WORD` (or `Section:WORD`, repeatable) overwrites that word's four fields.
- Writes the `Additional Info` changes listed in `approved-note-changes.tsv` (`--changes`), only
  where the note still holds the listed old text. A note edited in Anki is reported and left alone.
- Adding fields forces a full upload, so it stops without `--allow-full-upload`. A full upload
  replaces the AnkiWeb copy: sync every device first.
- Takes a backup, then compares older fields, GUIDs, cards and review history before and after.
  `--dry-run` writes nothing.

Use this tool, not `anki_sync_and_restore.py --stage rebuild`, for the meaning cards: a package
import would add back words deleted from Anki. The steps for the first real run are under
"Post-landing checks" in the `immutable-meaning-cards-12-29-26` plan. Known gaps are in
[known issues](../../../known-issues.md).

`approved-note-changes.tsv`, its tests and the code that reads it are a one-time aid, to be removed
once the 63 notes are in Anki.

### Meaning tables

Both are in `anki_tools/data/russian-vocabulary/`, keyed by `Section` and `Russian`.

| File | One row is | Columns after the key |
|---|---|---|
| `word-meanings.tsv` | a word | `Core Idea`, `Watch Out`, `Approved`, `Sources` |
| `word-uses.tsv` | one use with one example | `Order`, `Use`, `English`, `Case`, `Example`, `Example English`, `Example Source` |

Loading fails, naming the row, on an unknown key, a blank required cell, Cyrillic in an English
cell, a case the word does not govern, or an example that lacks the word. Text is approved before it
enters these files. Alternatives in a use's English are joined with " / ".

## Intentionally omitted words

36 immutable words were removed on purpose: 26 Derived Adverbs and 10 Indeclinable Nouns that are rare in the Russian National Corpus frequency dictionary (Lyashevskaya & Sharoff 2009, dict.ruslang.ru; under 10 ipm) and were never studied. They are listed in `anki_tools/data/russian-vocabulary/omitted-words.tsv` and guarded by `tests/test_omitted_words.py`. When the decks differ from the original word list, check this file first: the gaps are intentional, including broken adjective-adverb pairs (e.g. безопасный stays, безопасно is gone). Regenerating `similarity-groups.tsv` dropped 9 one-member groups and left some groups mutable-only.

## `anki-grammar-deck`

```
anki-grammar-deck [--collection PATH] [--source TSV] [--no-backup] [--dry-run]
```

Writes the grammar-rule deck straight into the collection (Anki must be closed): note type
`Russian - Grammar Rules (Ellis Version)` (fields Type, Front, Target, Example, Notes; one card),
deck `Languages::Russian::2. Grammar` with one subdeck per source table — `a. Singular Noun Endings`
(36), `b. Plural Noun Endings` (24), `c. Adjective Endings` (48, hard and soft split), `d.
Particles` (3), `e. Verb Endings` (24). The TSV's `Table` column picks the subdeck, and the card
title is `Russian - Grammar`, with the subdeck as a subtitle beneath it, minus "Endings" (`Singular
Nouns`, `Plural Nouns`, `Adjectives`, `Particles`, `Verbs`), so `Front` leaves the category out. Notes are keyed by
the TSV's `GUID` column (pinned to the GUIDs the original fronts produced), falling back to a GUID
derived from `Front` for a new row, so a re-run updates changed fields in place and never touches
scheduling; new decks take the `Languages::Russian` deck's options. Pronoun forms live in the
vocabulary deck, not here. The TSV is hand-edited — nothing regenerates it.

**Ending audio.** Every ending in `Target` (a `-` followed by Cyrillic letters, e.g. `-ого`) gets a
small play button right before it; text in brackets that names the letter being replaced, like
`(for -ь)`, gets none. A one-letter ending plays the existing `Russian - Alphabet` clip (`Аа.mp3`,
`Ь.mp3`, …), which says the letter's name. A longer ending plays its own clip,
`<ending>-окончание_<slot>.mp3`, in one voice — `f1` or `m2`, picked by a hash of the ending so it is
stable across runs. The spoken text is stressed on the first vowel; `-ого` / `-его` are spoken
"а́ва" / "е́ва", every о is voiced as а, and `-то`, `-ка`, `-ся`, `-сь`, `-нибудь` are left unmarked. A target with more than
one ending stacks them one per line, never wrapping within a line. The displayed endings carry no
stress marks (`STRESS_DISPLAYED_ENDINGS = False`). The back autoplays the `Target` clips in order, `ENDING_GAP_MS` (500 ms)
apart; the example clips only play on tap.

**Animacy cards.** The 8 Accusative animacy cards answer in two lines, "things: no change" and
"people & animals: `<ending>` (same as Genitive)"; any line containing ": " wraps at a smaller size
(class `t-wrap`). The TSV takes optional `Example N Noun` / `Example N Noun Form` columns, shown in
grey under the adjective (class `ex-noun`, no audio), and an optional third example (`Example 3
Base/Form/Note`, voice `m2`), so each listed ending gets an example.

## `anki-source-drift`

```
anki-source-drift [--collection PATH] [--format {text,tsv}] ...
```

Read-only report of where the collection's word notes differ from what the committed sources
(the word-list markdown, the six TSVs, `case-government.tsv`) would build. The collection file is
copied to a temp dir and the copy is read; the tool asserts the original's hash and mtime are
unchanged. It reports three things:

- **drift** — fields whose collection value differs from the source value, one row per field with
  the note GUID, note type, headword, field, collection value and source value;
- **orphans** — collection notes with no source row (a GUID the source does not build);
- **missing** — source rows with no note in the collection.

The four meaning fields are compared only on a collection that has them.

Zero drift, zero orphans, zero missing is the "collection and source agree" state. Run it after every
pull, before editing sources: a value the user changed on a device shows up as drift and is adopted
into the source (the collection value wins), so the next rebuild does not overwrite it.

## `anki_sync_and_restore.py`

Pulls reviews down from AnkiWeb, re-imports the rebuilt packages, and pushes up. Adding fields bumps
the collection schema, so AnkiWeb forces a one-sided full sync: a download alone loses the new
fields and an upload alone loses reviews done elsewhere, which is why the flow is pull, rebuild,
push. It aborts rather than guess whenever the server asks for a direction it was not told to take.

| `--stage` | Does |
|---|---|
| `pull` | Download only, under the refuse-if-upload guard. Backs up before and after. |
| `rebuild` | Re-import both packages (`mutable-words.apkg`, `immutable-words.apkg`) into the local collection and record the review-state snapshot. No login. |
| `push` | Upload. Refuses (exit 2, nothing sent) if Anki is running, the packages are missing, or the collection no longer matches the snapshot. |
| `all` (default) | The three in one pass; aborts before the push if review state drifted after the snapshot. |

**Snapshot guard.** `rebuild` records `(revlog count, studied count, suspended count)` to a snapshot
file. `push` recomputes it and refuses on any difference, so a review done between rebuild and push
(on a phone, or by opening Anki desktop) cannot be silently overwritten by the upload. Re-run
`--stage rebuild` after any such change. The no-study window therefore runs from the pull until the
push completes.

Credentials come from `ANKI_SYNC_USER`/`ANKI_SYNC_PASS` or an interactive prompt and stay in memory.

**Anki-desktop route.** The prompt cannot be answered non-interactively. When the script's login is
unavailable, do the network steps through Anki desktop instead: open it with auto-sync on to pull,
close it, run `--stage rebuild` (it needs no login), reopen it and choose Upload on the full-sync
prompt. Verify direction afterwards: the collection's `ls` equals `mod` and the revlog count is
unchanged; a re-run of `anki-source-drift` still shows zero. The 11-05-26 cues-rework run used this
route for the pull and the upload.

## `anki-elevenlabs-tts`

Standalone ElevenLabs text-to-speech CLI — Anki-agnostic, no deck/note/`.apkg` knowledge. Given a
Russian word or word list, produces one `.mp3` per configured voice.

```
anki-elevenlabs-tts (--word WORD | --file PATH) [--all | --count N] [--all-voices]
                     [--stability F] [--similarity-boost F] [--output-dir DIR]
                     [--model-id ID] [--replace] [--anki-media-dir DIR] [--yes]
```

**The default run produces exactly one `.mp3`** — one word, one voice (`f1`, Alisa) — and stops.
`--all`/`--count` widen the word axis (every word in `--file`, or an explicit count); `--all-voices`
widens the voice axis (all four roster voices instead of one). Neither implies the other; combine
them explicitly to widen both.

| Flag | Default | Meaning |
|---|---|---|
| `--word` / `-w` | — | A single word/phrase (mutually exclusive with `--file`). |
| `--file` / `-f` | — | A word list: plain text (one per line, `#`-comments allowed) or a JSON list of strings. |
| `--all` | off | Process every word in `--file`, not just the first. Spends real credits per word. |
| `--count N` / `-n` | none | Process exactly N words from `--file`. Mutually exclusive with `--all`. |
| `--all-voices` | off | Synthesize each selected word in all four roster voices instead of just `f1`. |
| `--stability` | `DEFAULT_STABILITY` | ElevenLabs `voice_settings.stability`, 0.0–1.0. Out-of-range values are rejected, never clamped. |
| `--similarity-boost` | `DEFAULT_SIMILARITY_BOOST` | Same, for `similarity_boost`. |
| `--output-dir` / `-o` | `DEFAULT_OUTPUT_DIR` | Directory to write `.mp3` files into. |
| `--model-id` | `DEFAULT_MODEL_ID` | ElevenLabs model id (the documented multilingual model, needed for Russian). |
| `--replace` | off | Regenerate and overwrite files that already exist. Default: skip. Never applies to the Anki media directory — an existing file there is always left alone and reported as a collision. |
| `--anki-media-dir` | auto-detected | Override the Anki media directory. |
| `--yes` / `-y` | off | Skip the confirmation prompt before a run of more than one word. |

The account roster is four voices, one per slot (`f1` Alisa, `f2` Elena Gromova, `m1` Alexandr
Vlasov, `m2` Nester Surovy) out of the verified Russian voices on the account; m1 was Mishka
Yaponcik until 2026-11-17, dropped for his Odessa accent (г spoken as h); a fifth
character voice (Elen Kuragina) stays defined but is never included in the default roster. Every
request goes through `fetch_tts_audio_metered`, which requires a `RequestBudget` — new callers
construct one sized to their own computed work set rather than bypassing the choke point.
`ELEVENLABS_API_KEY` is read from the environment only (`get_api_key()`), never a flag, never
printed.

## `due_plan.py` — the pure rebalancing core

`anki_tools/due_plan.py` has no Anki imports and does all of its work over plain `CardDue(card_id, day, ivl)` records and per-day target mappings, which is what makes the algorithm and its feasibility analysis unit-testable without a real collection. Its public surface:

- `validate_bounds(min_per_day, max_per_day)` — the "at least one of `--min`/`--max`" and `min <= max` checks.
- `plan_rebalance(cards, start_day, min_per_day, max_per_day, max_shift=14, set_earlier=False, sliding=False, strict_sliding=False, end_day=None) -> RebalanceResult` — the orchestration entry point: builds the day buckets (bounded by `end_day` in range mode), runs the max pass, the reverse (push-later) pass if needed and allowed, a shape pass toward the sliding ramp when `sliding=True`, then the min/floor pass, and validates post-conditions (no card below `start_day`, none above `end_day` in range mode, no unintended later moves, hard cap respected, multiset of card ids preserved).
- `InfeasibleRebalance` — raised when `--max` can't be satisfied without `--set-earlier` (or, in the pathological case, even with it), when `--range` containment can't absorb the excess, or (with `--strict-sliding`) when the ramp can't be fully reached; carries the offending days, their counts, and the reason (`"sink overflow"` / `"shift cap"` / a sliding-target reason).
- `RebalanceResult` — `moves` (`card_id -> new_day`, changed cards only), `before`/`after` per-day counts, `end_day` (possibly extended by the reverse pass, unless `--range` pins it), `sink_overflow`, `short_days` (days left under `--min`/the ramp floor because the shift cap blocked a fill — legal, reported rather than raised), `reverse_pass_used`, and `over_target_days` (days left above the sliding ramp `T(d)` — `[]` in flat mode).
- `check_feasibility(cards, start_day, end_day, min_per_day, max_per_day, max_shift, sliding=False, set_earlier=False) -> FeasibilityReport` — the precheck: always runs the hard flat-bound + window (Hall) check (`check_hard_feasibility`), and in sliding mode also runs the informational shape-reachability check (`analyze_shape`). Only the hard leg can make `feasible` false; the shape leg only ever populates `shape_reachable` / `predicted_over_target_days` / `min_feasible_max_shift` for reporting.
- `build_target_line(start_day, end_day, min_per_day, max_per_day) -> dict[int, int]` — the sliding ramp `T(d)`, linear from `max_per_day` at `start_day` to `min_per_day` at `end_day`.

`anki_tools/rebalance_due.py` is the only caller for planning: it resolves the deck (`resolve_deck_ids` — via `col.decks.id_for_name` + `col.decks.deck_and_child_ids`, so subdecks are always included), extracts in-scope cards (`collect_cards`, range-aware), runs `check_feasibility` before touching the collection, takes the backup, calls `plan_rebalance`, renders the histogram, and applies the result (`apply_moves`, one `set_due_date` call per distinct target day) after confirmation. `anki_tools/due_stats.py` calls the same `check_feasibility`/`build_target_line`/`analyze_shape` functions read-only, never `plan_rebalance`.

## Usage

- `package.json` scripts (`build`, `lint`, `dev`, `test`) shell out to `libs/bash/build-tools`'s `py-build`/`py-lint`/`py-dev`/`py-test` wrappers, declared via a `workspace:*` devDependency on `lib.bash.build-tools`.
- Run via `pnpm --filter lib.python.anki-tools <script>` or the `bin` commands (`anki-build-deck`, `anki-get-deck-info`, `anki-mp3-filename-update`, `anki-rebalance-due`, `anki-due-stats`) once installed.

## Testing

`tests/test_due_plan.py`, `tests/test_rebalance_due.py`, `tests/test_due_stats.py`, and `tests/test_followup_fixes.py` — the original 192 rebalance tests (the whole package suite is now about 2,700 tests; see [`card-cues.md`](card-cues.md#the-three-mechanical-checks) for the card checks) (pytest, run via `uv run --group dev pytest` inside this package, or `pnpm --filter lib.python.anki-tools test` from the repo root). The `due_plan` suite is table-driven, hand-built distributions asserting on move counts and card *identity* (not just final counts) for the one-day-cascade and untouched-first-selection rules, plus the feasibility precheck, the sliding target line, and the cap-aware reachability bisection. The `rebalance_due` suite drives a synthetic temporary Anki collection end to end — subdeck inclusion, skip-report correctness, real (non-dry-run) apply, `--dry-run` no-op, `--set-earlier` rescue, `--max-shift` capping, `--range` containment, `--sliding`/`--strict-sliding`, and default-mode infeasibility (both the precheck failure and a mid-plan `InfeasibleRebalance`) leaving the real collection byte-for-byte unchanged, with backup presence asserted differently for each failure mode. `test_due_stats.py` covers the read-only report end to end, including that it never creates a backup or changes the collection's mtime. No test opens the user's real collection.

## Notes

- **In the pnpm workspace** (matched by the `libs/*/*` glob) and driven by root turbo.
- Two independent lint toolchains apply to this package: `pnpm lint` runs `ruff check .` (unpinned, currently 0.16.2, default rule set); a separate `PostToolUse` editor hook enforces `black` formatting + `flake8` (88-column). New code is clean under both; the pre-existing 11 findings in `build_deck.py`/`get_deck_info.py`/`mp3_filename_update.py` are untouched legacy debt, out of scope for this change.
- `libs/python/anki-tools/BUILD` is a 0-byte vestigial Bazel file — legacy and unused.
- The pre-existing `args = parser.parse_known_args()` bug in `build_deck.py` (a tuple used as if it were the namespace) is a known, separate issue — not touched by the rebalance feature.
