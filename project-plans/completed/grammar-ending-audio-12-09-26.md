# Grammar cards: a play button for every ending in Target

### Ask of record

**12-09-26** — The ask, verbatim as the orchestrator handed it to the planner (dated 2026-12-08 in the brief). The brief was pasted into the dispatch, not passed as a file path, so it is copied here whole and unchanged.

> 1. "Make it so the  audio for the current Russian alphabet plays on the grammar file associated with the ending change"
> 2. (answer to: the Alphabet audio says each letter's name; single-letter endings only, one button per letter, or letters in a row?) "make audio for all non single letter ones. just a single male or female audio (randomly for each)"
>
> Interpretation to plan against: on "Russian - Grammar Rules (Ellis Version)" cards (built by anki_tools/grammar_deck.py; the ending lives in the `Target` field, rendered in `<div class="target">` on the back), each ending gets a play button:
> - Single-letter endings (-а, -е, -и, -у, -ы, -ю, -я, -й, -ь, …) play the EXISTING Russian Alphabet deck clip for that letter. Alphabet media files are named like `Аа.mp3`, `Ее.mp3`, `Йй.mp3`, but `Ъ.mp3`, `Ы.mp3`, `Ь.mp3` have no lowercase pair. Verify the full list in the media folder (/home/icarus64/.local/share/Anki2/User 1/collection.media) read-only.
> - Multi-letter endings (-ам, -ого, -ями, -ешь, -нибудь, -ся, …) get ONE new TTS clip each, in a single voice chosen at random per ending between female and male. Make the choice deterministic (seeded on the ending) so rebuilds don't flip it. Use the project's existing ElevenLabs TTS path and voice slots (see anki_tools/audio_naming.py, card_audio.py, mutable_words_audio.py). Use voices f1 (Alisa) and m2 (Nester) only; m1 has an Odessa accent, never use it.
> - Target values are varied. Get the full list from the grammar data file grammar_deck.py reads (DATA_PATH). Examples: "-е / -и (for -ь)", "-ей (for -ь) / -ев (for -й) / -ь (for -я)", "-ы (-и after к, г, х, ж, ш, ч, щ)", "ты form + -те", "no change", "= Nominative", "бу́ду + infinitive", "-ов (masculine) / no ending (feminine)". The plan must state exactly which tokens get a button. A "(for -ь)" parenthetical names the stem being replaced, not the ending, so it gets no button. Non-ending text gets none. Give a full table: every distinct Target value → its buttons.
> - Pronunciation trap: an adjective -ого/-его is pronounced -ова/-ева, and a bare TTS read of "ого" gives the interjection "o-go". The plan must say what text is sent to TTS for such endings so the clip sounds like the real ending. Weigh stress too.
>
> Project rules the plan must respect, all binding:
> - Audio filenames follow `[word]_[slot].mp3` and never change: no _2, take or hash suffix.
> - Never put several words in one clip.
> - Check every generated clip with ffmpeg silencedetect before upload.
> - Every Russian word on a card carries its stress mark; identity and audio names come from the plain word.
> - Button style: reuse card_audio's existing small play button, the verb-style small ▶.
> - Do not re-pick alignment or wrapping, and touch only what was asked.
> - Minimal code comments.
> - Tests are pinned by counts. Name the test files to update and add a test for the ending→button mapping.
> - Changelog entry in docs/changelog (top, dated 2026-12-08).
> - A rendered phone-width preview (about 400px) of a few representative back sides must be produced and shown to the user for approval BEFORE any live Anki write. Plan that step explicitly.
> - The live apply follows the project's Anki protocol: Anki closed, pull, backup to ~/anki-backups, dry run on a copy, apply, sync including media via anki_tools.anki_sync.sync(names), verify 0 usn=-1 rows.
> - Landing: commit on bug/mol-deskat, squash-merge into main locally, push main. No PRs. No attribution trailers of any kind: no Co-Authored-By, no Claude-Session, no session URL.
> - The ElevenLabs key is in the repo .env (`set -a; . /home/icarus64/repos/daedalus-mono/.env; set +a`). Never echo it.

**12-10-26 — appended, plan gate** — Go

**12-10-26 — appended, preview** — Stack them if its more then one... dont wrap them

**12-10-26 — appended, preview** — Why is there nk space between the button andetters?...

**12-10-26 — appended, preview sign-off** — A

## Phase syllabus
- [x] Phase 1: Code
  - [x] 1.1: Pure `grammar_endings` module: tokens, alphabet files, voice, audio word, spoken text
  - [x] 1.2: `spoken_text_for` reads the ending table                                   (after: 1.1)
  - [x] 1.3: Target field carries the play buttons; `audio_words` lists the ending clips (after: 1.1)
  - [x] 1.4: Full suite and lint green                                                  (after: 1.2, 1.3)
- [x] Phase 2: Ending audio, staged outside Anki
  - [x] 2.1: Read-only media pre-flight and the user's yes for the request count        (after: 1.4)
  - [x] 2.2: Pilot batch of the risky endings, gap check, user listens                  (after: 2.1)
  - [x] 2.3: Remaining endings, gap check every clip                                    (after: 2.2)
- [x] Phase 3: Preview and sign-off
  - [x] 3.1: 400 px renders of representative backs on a copy, user approval            (after: 2.3)
- [x] Phase 4: Live apply
  - [x] 4.1: Pre-flight: Anki closed, pull, backup, drift check                         (after: 3.1)
  - [x] 4.2: Dry run on a post-pull copy                                                (after: 4.1)
  - [x] 4.3: Copy the clips into the media folder and apply live                        (after: 4.2)
  - [x] 4.4: Sync with media, verify zero `usn=-1`                                      (after: 4.3)
- [x] Phase 5: Record and land
  - [x] 5.1: README section and changelog entry                                         (after: 4.4)
  - [x] 5.2: Commit, local squash-merge into `main`, push `main` on the user's yes      (after: 5.1)

Serial, one lane. Phase 1 is a few coupled files, where 1.2 and 1.3 both import 1.1's module, and Phases 2–5 are ordered live steps that run in the main session.

## Goal & scope

**Goal.** On the back of every "Russian - Grammar Rules (Ellis Version)" card, each ending in `Target` gets the verb-style small ▶ placed right before it.
- A single-letter ending plays the existing Russian Alphabet clip for that letter.
- A multi-letter ending plays its own new ElevenLabs clip. The voice is f1 or m2, picked per ending by a deterministic seeded choice.

**In scope**
- New pure module `anki_tools/grammar_endings.py`.
- `anki_tools/grammar_deck.py`: the value written to the `Target` field, and `audio_words`.
- `anki_tools/audio_naming.py`: `spoken_text_for` resolves the ending clips' spoken text.
- Tests: `tests/test_grammar_endings.py` (new), `tests/test_grammar_deck.py`, `tests/test_audio_naming.py`.
- 50 new clips, one per multi-letter ending. 110 of the 135 grammar notes get an updated `Target` field.
- Docs: the `anki-grammar-deck` section of `docs/libs/python/anki-tools/README.md`, and `docs/changelog`.

**Out of scope**
- The TSV `anki_tools/data/russian-grammar/case-endings.tsv` is not edited, so the visible Target text stays byte-identical.
- No change to the note type's templates, CSS, fields, alignment or wrapping. The buttons live in the field value, the way the `Example` field already carries its buttons (`grammar_deck.example_line`).
- The Alphabet deck and its media are not touched.
- Example clips, other decks, scheduling.
- No stress marks are added to the endings shown in Target (see D6).

### Which tokens get a button (the rule)

1. Delete every parenthetical that starts with `(for ` (it names the stem being replaced): `(for -ь)`, `(for -й)`, `(for -я)`, `(for -ие)`.
2. In what is left, every hyphen-prefixed Cyrillic run `-[а-яё]+` that is not preceded by a letter is an ending token. Each gets a button placed immediately before its `-`.
3. Everything else gets no button: `no change`, `no ending`, `= Nominative`, `= Genitive`, `(inanimate)`, `(masculine)`, `(stressed)`, `(same endings as the present tense)`, `ты form +`, `бу́ду + infinitive`, and the bare letters `к, г, х, ж, ш, ч, щ`.
4. One letter → an Alphabet clip. Two or more letters → a new TTS clip.
5. The `-и` inside `(-и after к, г, х, ж, ш, ч, щ)` is a real ending, so it gets a button (D4).

The source has 70 distinct Target values over 135 rows, and 110 of those rows get at least one button. Computed on 12-09-26 from `DATA_PATH` with exactly this rule. There are 10 distinct single-letter tokens (а я ы и у ю е ь л й) and 50 distinct multi-letter tokens. Filenames assume D1's recommended name and the seeded voice in 1.1.

### Every distinct Target value → its buttons

| # | Target (verbatim) | Rows | Buttons, in order |
|---|---|---|---|
| 1 | `no change` | 11 | none |
| 2 | `-а` | 3 | -а → `Аа.mp3` |
| 3 | `-я` | 3 | -я → `Яя.mp3` |
| 4 | `-ы` | 1 | -ы → `Ы.mp3` |
| 5 | `-и` | 3 | -и → `Ии.mp3` |
| 6 | `-у` | 3 | -у → `Уу.mp3` |
| 7 | `-ю` | 4 | -ю → `Юю.mp3` |
| 8 | `-е` | 5 | -е → `Ее.mp3` |
| 9 | `-е / -и (for -ь)` | 2 | -е → `Ее.mp3`, -и → `Ии.mp3` |
| 10 | `no change (inanimate) / = Genitive (animate)` | 4 | none |
| 11 | `-ю / no change (for -ь)` | 1 | -ю → `Юю.mp3` |
| 12 | `-ом` | 4 | -ом → `ом-окончание_f1.mp3` |
| 13 | `-ем / -ём (stressed)` | 1 | -ем → `ем-окончание_m2.mp3`, -ём → `ём-окончание_f1.mp3` |
| 14 | `-ой` | 5 | -ой → `ой-окончание_f1.mp3` |
| 15 | `-ей / -ью (for -ь)` | 1 | -ей → `ей-окончание_f1.mp3`, -ью → `ью-окончание_m2.mp3` |
| 16 | `-ем` | 4 | -ем → `ем-окончание_m2.mp3` |
| 17 | `-ы (-и after к, г, х, ж, ш, ч, щ)` | 1 | -ы → `Ы.mp3`, -и → `Ии.mp3` |
| 18 | `-ов (masculine) / no ending (feminine)` | 1 | -ов → `ов-окончание_m2.mp3` |
| 19 | `-ей (for -ь) / -ев (for -й) / -ь (for -я)` | 1 | -ей → `ей-окончание_f1.mp3`, -ев → `ев-окончание_f1.mp3`, -ь → `Ь.mp3` |
| 20 | `no ending` | 1 | none |
| 21 | `-ей / -ий (for -ие)` | 1 | -ей → `ей-окончание_f1.mp3`, -ий → `ий-окончание_f1.mp3` |
| 22 | `-ам` | 2 | -ам → `ам-окончание_m2.mp3` |
| 23 | `-ям` | 2 | -ям → `ям-окончание_m2.mp3` |
| 24 | `= Nominative (inanimate) / = Genitive (animate)` | 4 | none |
| 25 | `= Nominative` | 4 | none |
| 26 | `-ами` | 2 | -ами → `ами-окончание_m2.mp3` |
| 27 | `-ями` | 2 | -ями → `ями-окончание_f1.mp3` |
| 28 | `-ах` | 2 | -ах → `ах-окончание_f1.mp3` |
| 29 | `-ях` | 2 | -ях → `ях-окончание_m2.mp3` |
| 30 | `-ая` | 1 | -ая → `ая-окончание_m2.mp3` |
| 31 | `-яя` | 1 | -яя → `яя-окончание_f1.mp3` |
| 32 | `-ое` | 1 | -ое → `ое-окончание_f1.mp3` |
| 33 | `-ее` | 1 | -ее → `ее-окончание_m2.mp3` |
| 34 | `-ые` | 1 | -ые → `ые-окончание_m2.mp3` |
| 35 | `-ие` | 1 | -ие → `ие-окончание_m2.mp3` |
| 36 | `-ого` | 2 | -ого → `ого-окончание_m2.mp3` |
| 37 | `-его` | 2 | -его → `его-окончание_m2.mp3` |
| 38 | `-ей` | 4 | -ей → `ей-окончание_f1.mp3` |
| 39 | `-ых` | 2 | -ых → `ых-окончание_m2.mp3` |
| 40 | `-их` | 2 | -их → `их-окончание_f1.mp3` |
| 41 | `-ому` | 2 | -ому → `ому-окончание_m2.mp3` |
| 42 | `-ему` | 2 | -ему → `ему-окончание_m2.mp3` |
| 43 | `-ым` | 3 | -ым → `ым-окончание_m2.mp3` |
| 44 | `-им` | 4 | -им → `им-окончание_f1.mp3` |
| 45 | `-ую` | 1 | -ую → `ую-окончание_m2.mp3` |
| 46 | `-юю` | 1 | -юю → `юю-окончание_f1.mp3` |
| 47 | `-ыми` | 1 | -ыми → `ыми-окончание_m2.mp3` |
| 48 | `-ими` | 1 | -ими → `ими-окончание_m2.mp3` |
| 49 | `-то` | 1 | -то → `то-окончание_m2.mp3` |
| 50 | `-нибудь` | 1 | -нибудь → `нибудь-окончание_m2.mp3` |
| 51 | `-ка` | 1 | -ка → `ка-окончание_f1.mp3` |
| 52 | `-ешь` | 1 | -ешь → `ешь-окончание_m2.mp3` |
| 53 | `-ет` | 1 | -ет → `ет-окончание_f1.mp3` |
| 54 | `-ете` | 1 | -ете → `ете-окончание_m2.mp3` |
| 55 | `-ют` | 1 | -ют → `ют-окончание_f1.mp3` |
| 56 | `-ишь` | 1 | -ишь → `ишь-окончание_m2.mp3` |
| 57 | `-ит` | 1 | -ит → `ит-окончание_f1.mp3` |
| 58 | `-ите` | 1 | -ите → `ите-окончание_f1.mp3` |
| 59 | `-ят` | 1 | -ят → `ят-окончание_m2.mp3` |
| 60 | `-л` | 1 | -л → `Лл.mp3` |
| 61 | `-ла` | 1 | -ла → `ла-окончание_m2.mp3` |
| 62 | `-ло` | 1 | -ло → `ло-окончание_m2.mp3` |
| 63 | `-ли` | 1 | -ли → `ли-окончание_f1.mp3` |
| 64 | `-й` | 1 | -й → `Йй.mp3` |
| 65 | `-ь` | 1 | -ь → `Ь.mp3` |
| 66 | `ты form + -те` | 1 | -те → `те-окончание_f1.mp3` |
| 67 | `-ся` | 1 | -ся → `ся-окончание_f1.mp3` |
| 68 | `-сь` | 1 | -сь → `сь-окончание_m2.mp3` |
| 69 | `бу́ду + infinitive` | 1 | none |
| 70 | `-ю (same endings as the present tense)` | 1 | -ю → `Юю.mp3` |

### What is sent to TTS for each multi-letter ending

This text only feeds the API; it never names a file. `spoken_text_for` then capitalises it and adds a full stop (`audio_naming._sentence_form`), as for every clip.

The stress rules:
- An ending with one vowel gets the mark on that vowel, as `audio_naming.mark_single_vowel_words` does.
- An ending with ё needs no mark.
- An ending with two or more syllables is stressed on its first vowel, the citation reading (стола́ми, большо́го).
- The clitics -то, -ка, -ся, -сь and -нибудь are unmarked. This follows the existing particle overrides `"-то": "то"` and `"-ка": "ка"` (`audio_naming.py`, `SPOKEN_TEXT_OVERRIDES`).

**The -ого/-его trap.** Spoken as `о́ва` / `е́ва`, the way the existing override `"вместо": "вме́ста"` spells a word by its sound. This avoids both the interjection "о́го" and the pronoun его́ [jɪˈvo] (D2).

| Ending | Spoken | Ending | Spoken | Ending | Spoken | Ending | Spoken | Ending | Spoken |
|---|---|---|---|---|---|---|---|---|---|
| ом | о́м | ам | а́м | ое | о́е | ому | о́му | ешь | е́шь |
| ем | е́м | ям | я́м | ее | е́е | ему | е́му | ет | е́т |
| ём | ём | ами | а́ми | ые | ы́е | ым | ы́м | ете | е́те |
| ой | о́й | ями | я́ми | ие | и́е | им | и́м | ют | ю́т |
| ей | е́й | ах | а́х | ого | **о́ва** | ую | у́ю | ишь | и́шь |
| ью | ью́ | ях | я́х | его | **е́ва** | юю | ю́ю | ит | и́т |
| ов | о́в | ая | а́я | ых | ы́х | ыми | ы́ми | ите | и́те |
| ев | е́в | яя | я́я | их | и́х | ими | и́ми | ят | я́т |
| ий | и́й | то | то | ка | ка | нибудь | нибудь | ла | ла́ |
| ло | ло́ | ли | ли́ | те | те́ | ся | ся | сь | сь |

## Stack & MAJOR versions

- Python ≥ 3.11 (`libs/python/anki-tools/pyproject.toml` `requires-python`); interpreter 3.11.7 observed.
- `anki` 26.8.1 (`uv.lock` at the repo root, `name = "anki"`). `requests` ≥ 2.28 (`pyproject.toml`).
- Dev: `pytest`, and `playwright==1.61.0` for the WebKit preview (`pyproject.toml` `[dependency-groups]`).
- Scripts: `pnpm run test` → `py-test`, `pnpm run lint` → `py-lint` (`libs/python/anki-tools/package.json`). Ad-hoc runs use `uv run …`, as earlier plans in this repo did.
- ElevenLabs model `eleven_turbo_v2_5`, `language_code` `ru`.
  - Source: `anki_tools/elevenlabs_tts.py`, `DEFAULT_MODEL_ID` and `DEFAULT_LANGUAGE_CODE`.
  - Voices: f1 = "Alisa - Natural Russian Female", m2 = "Nester Surovy - Gravely yet Refined" (`elevenlabs_tts.py`, `VOICES`).

## Conventions to enforce (hard constraints)

- **Filenames are `[word]_[slot].mp3` and never change.** No `_2`, take or hash suffix. Ending clips are named through `audio_naming.build_filename(ending_audio_word(e), slot)`. No existing key of `AUDIO_WORD_OVERRIDES` or `SPOKEN_TEXT_OVERRIDES` is changed. In particular `"-то"` and `"-ка"` keep naming the immutable deck's `то_*` and `ка_*` files.
- **One word per clip.** Every ending clip is one ending. The gap check expects exactly one sound for every clip.
- **Gap check every clip before it reaches the media folder.**
  - The check: `ffmpeg … -af silencedetect=n=-35dB:d=0.15`. A clip is broken when a silence starts after 0.03 s and more than 0.12 s of audio follows it.
  - Before use, prove the checker on a known-bad take.
  - Source: memory `tts-check-audio-before-upload`, and the 11-22-26 plan's 5.2.
- **Voices f1 and m2 only.** Never m1, never f2.
- **Identity from the plain text.** Ending tokens contain no stress marks. `ending_audio_word` still applies `audio_naming.strip_stress`-equivalent stripping, so a future stressed Target cannot change a filename.
- **Reuse the existing small button.**
  - Markup is `grammar_deck._play`'s: `class="audio-play audio-play-sm"`, `onclick="this.nextElementSibling.play()"`, then `<audio src=… preload="none">`.
  - No new CSS. `card_audio.AUDIO_BUTTON_CSS` is already in `grammar_deck.CSS`.
- **Touch only what was asked.** The visible Target text, templates, CSS, alignment and wrapping stay as they are. If the 400 px preview shows a layout problem, stop and ask; never fix it unasked.
- **Minimal code comments.** `check-diff-hygiene.sh` runs at builder teardown.
- **Lint and format green.** The smart-lint hook fires repo-wide, so route bulk edits through Bash and restore any collateral. Pre-existing debt is out of scope (memory `smart-lint-hook-fires-repo-wide`).
- **No git state commands in the shared worktree** (`checkout`, `restore`, `stash`, `reset`) (memory `parallel-lanes-must-not-run-git-checkout`).
- **Anki protocol.**
  - Anki closed and pulled before any write; back up to `~/anki-backups`; dry run on a copy; apply.
  - Then sync, including media, with `anki_tools.anki_sync.sync(names)`, and verify 0 `usn=-1` rows on a fresh copy.
  - Never hand a sync to the user (memory `sync-anki-yourself`).
- **The ElevenLabs key.** Source it with `set -a; . /home/icarus64/repos/daedalus-mono/.env; set +a`, and never print it.
- **Git.**
  - Name the staged paths; never `git add -A`.
  - No attribution trailers of any kind: no `Co-Authored-By`, no `Claude-Session`, no session URL.
  - Land by a local squash-merge into `main`; no PR (`/home/icarus64/repos/daedalus-mono/CLAUDE.md`).

## Phase 1: Code

The run dir is the parent worktree's `.artifacts/`: `/home/icarus64/repos/daedalus-mono/.workflows/mol-deskat/.artifacts/`. All paths below are relative to `libs/python/anki-tools/` unless absolute.

### 1.1: Pure `grammar_endings` module: tokens, alphabet files, voice, audio word, spoken text
- **File scope:** `anki_tools/grammar_endings.py` (new); `tests/test_grammar_endings.py` (new).
- **Pattern to follow.**
  - `anki_tools/card_audio.py` and `anki_tools/audio_naming.py` are pure stdlib-only modules with module-level constant tables.
  - This module must import **nothing** from `anki_tools`, because `audio_naming` imports it in 1.2, so any import back would be circular. Only `re` and `hashlib` are needed.
- **Contents (names are binding):**
  - `ending_tokens(target: str) -> tuple[str, ...]`
    - Applies the rule in "Which tokens get a button": delete `\(for [^()]*\)`, then match `(?<![А-Яа-яЁёA-Za-z])-([а-яё]+)`.
    - Returns the distinct plain endings, without the hyphen, in order of first appearance.
  - `ALPHABET_FILES: frozenset[str]`: the 33 files observed in the media folder on 12-09-26.
    - Аа, Бб, Вв, Гг, Дд, Ее, Ёё, Жж, Зз, Ии, Йй, Кк, Лл, Мм, Нн, Оо, Пп, Рр, Сс, Тт, Уу, Фф, Хх, Цц, Чч, Шш, Щщ, Ъ, Ы, Ь, Ээ, Юю, Яя, each `.mp3`, all NFC: Й is `d0 99`, Ё is `d0 81`.
  - `alphabet_file(letter: str) -> str`: upper+lower+`.mp3`, but upper only for ъ, ы, ь. It raises `ValueError` if the result is not in `ALPHABET_FILES`.
  - `ending_slot(ending: str) -> str`
    - Computes `hashlib.sha256(("-" + ending).encode("utf-8")).digest()[0] % 2`: 0 → `"f1"`, 1 → `"m2"`.
    - Never the builtin `hash()`, which is salted per process.
  - `ENDING_TAG = "окончание"` and `ending_audio_word(ending: str) -> str`, which returns `f"{plain}-{ENDING_TAG}"` (D1). Example: `"ого"` → `"ого-окончание"`.
  - `SPOKEN_ENDINGS: dict[str, str]`: the 50-entry table above, keyed by plain ending. Stress is U+0301.
  - `SPOKEN_BY_AUDIO_WORD: dict[str, str]` = `{ending_audio_word(e): s for e, s in SPOKEN_ENDINGS.items()}`.
- **Acceptance criteria.**
  - `ending_tokens` returns exactly the "Buttons, in order" column for all 70 Target values in the table. The test reads every distinct Target from `grammar_deck.DATA_PATH` and compares against a literal expected mapping.
  - Counts: 110 rows with ≥ 1 token; 10 distinct single-letter and 50 distinct multi-letter tokens. The following targets return `()`: `no change`, `no ending`, `= Nominative`, `= Nominative (inanimate) / = Genitive (animate)`, `no change (inanimate) / = Genitive (animate)`, `бу́ду + infinitive`.
  - `(for -ь)` tokens are excluded: `-е / -и (for -ь)` → `("е", "и")` and `-ей (for -ь) / -ев (for -й) / -ь (for -я)` → `("ей", "ев", "ь")`. `-ы (-и after к, г, х, ж, ш, ч, щ)` → `("ы", "и")`. `ты form + -те` → `("те",)`.
  - `alphabet_file`: `а`→`Аа.mp3`, `й`→`Йй.mp3`, `ы`→`Ы.mp3`, `ь`→`Ь.mp3`, `ъ`→`Ъ.mp3`. All 10 single-letter tokens resolve inside `ALPHABET_FILES`.
  - `ending_slot` reproduces the voice column of the table for all 50 endings: 21 f1, 29 m2. It is stable across processes; the test pins literal values.
  - `SPOKEN_ENDINGS` keys equal the set of 50 multi-letter tokens exactly. `ого`→`о́ва`, `его`→`е́ва`. Every value is Cyrillic with only U+0301 marks, and no value contains `окончание`.
- **Test approach:** pytest, table-driven with literal expected values, and no Anki imports. Keep the test file nearly comment-free.
- **Test oracle:** `new contract tests`.

### 1.2: `spoken_text_for` reads the ending table
- **File scope:** `anki_tools/audio_naming.py`; `tests/test_audio_naming.py`.
- **Pattern to follow.** `spoken_text_for` already resolves `SPOKEN_TEXT_OVERRIDES.get(stripped, stripped)` and then applies `_sentence_form` (`audio_naming.py`). `elevenlabs_tts.build_and_save` sends `spoken_text_for(word)` (`elevenlabs_tts.py`), so this is the only hook the TTS path needs.
- **Change.**
  - Import `SPOKEN_BY_AUDIO_WORD` from `anki_tools.grammar_endings`.
  - Resolve with `SPOKEN_TEXT_OVERRIDES` first, then `SPOKEN_BY_AUDIO_WORD`, then the stripped text.
  - Adjust the module docstring's "`os`, `re`, `unicodedata` only" line to stay true, in a few words.
  - `SPOKEN_TEXT_OVERRIDES` itself is untouched, so `test_spoken_text_overrides_table_contents` stays as is.
- **Acceptance criteria.**
  - `spoken_text_for("ого-окончание") == "О́ва."` and `spoken_text_for("его-окончание") == "Е́ва."`. For every key `k` of `SPOKEN_BY_AUDIO_WORD`, `spoken_text_for(k)` equals the sentence form of its value.
  - No key of `SPOKEN_BY_AUDIO_WORD` is a key of `SPOKEN_TEXT_OVERRIDES` or `AUDIO_WORD_OVERRIDES`.
  - Existing names keep their output: `"-то"`→`"То."`, `"его"`→`"Его."`, `"ей"`→`"Ей."`.
  - `build_filename("ого-окончание", "m2") == "ого-окончание_m2.mp3"`, and `audio_word` passes ending audio words through unchanged.
- **Test approach:** add parametrized cases to `tests/test_audio_naming.py`; no existing case changes.
- **Test oracle:** `new contract tests` (plus the `existing suite` for the untouched overrides).

### 1.3: Target field carries the play buttons; `audio_words` lists the ending clips
- **File scope:** `anki_tools/grammar_deck.py`; `tests/test_grammar_deck.py`.
- **Pattern to follow.**
  - `grammar_deck._play(word, slot)` emits the small ▶ plus an `<audio>` element.
  - `example_line` puts that markup in the `Example` field value.
- **Change.**
  - Split `_play` so that one helper takes a ready filename (for example `_play_file(name)`) and `_play(word, slot)` calls it. The emitted markup stays byte-identical, so the `Example` field does not change.
  - Add `target_html(target: str) -> str`. It inserts `_play_file(…)` immediately before the `-` of each ending occurrence that `ending_tokens` selects:
    - a single letter uses `alphabet_file(e)`;
    - otherwise it uses `build_filename(ending_audio_word(e), ending_slot(e))`;
    - occurrences inside a `(for …)` parenthetical get nothing.
  - Use the same regex and exclusion as 1.1, sharing the helper rather than duplicating the pattern.
  - `GrammarRow.fields()` returns `target_html(self.target)` in place of `self.target`. `parse_rows` validation is unchanged.
  - `audio_words(rows)` also adds, per slot, `ending_audio_word(e)` for every multi-letter token of every row's Target.
- **Acceptance criteria.**
  - Removing every `_play_file` fragment from `fields()[2]` gives back `row.target` byte-for-byte, for all 135 rows.
  - Per row, the number of `audio-play-sm` buttons in `fields()[2]` equals the number of included token occurrences. That is 0 for the 25 rows without tokens and ≥ 1 for the other 110. The total across all rows is pinned as a literal: count occurrences per row, so `-ем / -ём` is 2.
  - Exact HTML is asserted for `-ого`, `-а`, `ты form + -те`, `-ей (for -ь) / -ев (for -й) / -ь (for -я)` and `no change`. For example `-ого` → `<button class="audio-play audio-play-sm" onclick="this.nextElementSibling.play()">&#9654;</button><audio src="ого-окончание_m2.mp3" preload="none"></audio>-ого`.
  - `fields()[3]` (Example) is unchanged; the existing `test_each_card_has_a_male_and_a_female_example_line` still passes untouched.
  - `audio_words(parse_rows())`: f1 gains exactly the 21 f1 ending audio words and m2 the 29 m2 ones. No `-окончание` word appears under the wrong slot, and none under f2 or m1.
  - `test_apply_builds_decks_and_is_idempotent` still passes as written (135 added, then 135 unchanged). `test_apply_updates_changed_field_without_new_note` still passes.
- **Test approach.** Add the tests above to `tests/test_grammar_deck.py`. The 135 / 110 / 25 counts and the per-slot counts are literals, following the file's `EXPECTED_COUNTS` style.
- **Test oracle:** `new contract tests`.

### 1.4: Full suite and lint green
- **File scope:** none new; fixes stay inside 1.1–1.3's files.
- **Steps:** run `pnpm run test` and `pnpm run lint` in `libs/python/anki-tools`, and run `check-diff-hygiene.sh` over the lane diff.
- **Acceptance criteria:** zero failures and zero lint findings attributable to this change. `git status` in the worktree shows only the six files from 1.1–1.3.
- **Test oracle:** `existing suite`.

## Phase 2: Ending audio, staged outside Anki

All of Phases 2–5 runs in the main session, in the foreground, never in a builder. Clips are generated into a staging dir in the run dir, never straight into `collection.media`. Nothing in Phase 2 writes to the Anki profile.
- Staging: `<run dir>/ending-audio/media/`.
- Primary output: `<run dir>/ending-audio/out/`.
- Scripts live in the run dir and are never committed.

### 2.1: Read-only media pre-flight and the user's yes for the request count
- **File scope:** the media folder (read only); `<run dir>/ending-audio/`.
- **Steps.**
  1. Confirm that all 10 alphabet files the table names exist in `collection.media`.
  2. Confirm that no file matching `*-окончание_*.mp3` exists there, so the namespace is free. `окончание_f1.mp3` and `окончание_m2.mp3` (the word itself) already exist and are expected; they do not match the pattern.
  3. Print `audio_words(parse_rows())`'s ending words per slot: 21 f1 and 29 m2.
  4. Tell the user it is 50 ElevenLabs requests: 14 in the pilot, 36 in the rest. Re-rolls cost one request each. Get an explicit yes.
- **Acceptance criteria:** all 10 present, 0 namespace hits, and the user said yes. Any mismatch stops the run.
- **Test oracle:** `equivalence check`.

### 2.2: Pilot batch of the risky endings, gap check, user listens
- **File scope:** `<run dir>/ending-audio/`; `<run dir>/gapcheck.py` (new, run dir only).
- **Pilot set (14):** ого, его, ые, ее, яя, юю, ет, ит, ся, сь, нибудь, то, ём, ью.
- **Steps.**
  1. Source the key without echoing it.
  2. Per voice, run `uv run anki-word-audio --mode single --gender female --no-sync --output-dir <run dir>/ending-audio/out --anki-media-dir <run dir>/ending-audio/media --yes -- <f1 audio words>`.
     - Use `--gender male` for m2.
     - This is the existing TTS path (`word_audio.py` → `elevenlabs_tts.build_and_save` → `spoken_text_for`).
     - Passing `--anki-media-dir` makes `word_audio.main` skip the sync.
  3. Write `gapcheck.py` with the rule under Conventions. Prove it on a known-bad take: a `вспоминать_m2.mp3` under `~/anki-backups/replaced-audio/` that it reports broken. If none is reported broken, the checker is wrong: stop.
  4. Gap-check all 14 clips.
  5. Re-roll broken ones with `--replace` into the same staging dir.
  6. Play the 14 to the user through a run-dir HTML page with ▶ per clip, next to its ending and spoken text.
- **Acceptance criteria.**
  - The control is reported broken, and the pilot has 0 broken clips.
  - The user confirms that each clip sounds like the ending, specifically -ого ≈ "-ова", -его ≈ "-ева", and that -сь and the clitics are acceptable.
  - Any rejection goes back to the plan as a D2/D3/D5 amendment before 2.3.
- **Test oracle:** `equivalence check` + listening check.

### 2.3: Remaining endings, gap check every clip
- **File scope:** `<run dir>/ending-audio/`.
- **Steps:** generate the other 36 the same way, then gap-check all 50. Re-roll each broken clip, one request apiece, and ask again if re-rolls exceed 10.
- **Acceptance criteria.** The staging dir holds exactly 50 files, one per ending. Each file is in the slot `ending_slot` gives and named `<ending>-окончание_<slot>.mp3`. The gap check reports 0 broken.
- **Test oracle:** `equivalence check`.

## Phase 3: Preview and sign-off

### 3.1: 400 px renders of representative backs on a copy, user approval
- **File scope:** run dir only: `<run dir>/render_grammar_preview.py` (new), `<run dir>/preview_grammar/`, and a scratch copy of the collection.
- **Pattern to follow:** `<run dir>/render_preview.py`, which uses Playwright WebKit over `card.answer()`, the note type's CSS and the `page_html` wrapper.
- **Steps.**
  1. Copy `collection.anki2` (+ `-wal`) to `<run dir>/work/grammar-preview/`.
  2. Run `uv run anki-grammar-deck --collection <copy> --no-backup` with the new code.
  3. Render the back side at 400 px width, light and night. Use one note per Target value:
     - `-а`
     - `-ого`
     - `-ем / -ём (stressed)`
     - `-ей (for -ь) / -ев (for -й) / -ь (for -я)`
     - `-ы (-и after к, г, х, ж, ш, ч, щ)`
     - `ты form + -те`
     - `-нибудь`
     - `no change` (no button)
     - `бу́ду + infinitive` (no button)
  4. Put the staged clips and the 10 alphabet files (copied, read-only source) next to an `index.html`, so every ▶ in the preview actually plays.
  5. Show the user the PNGs and the extracted text.
- **Acceptance criteria.**
  - Every rendered Target text equals the source text with ▶ inserted, and the button count matches the table.
  - No horizontal overflow at 400 px.
  - **The user explicitly approves.** Phase 4 does not start without it. A layout complaint, such as wrapping or the button's vertical alignment, is a question to the user, not a self-directed CSS change.
- **Test oracle:** `equivalence check` + human sign-off.

## Phase 4: Live apply

There is no schema change, so no one-way sync: the templates, fields and CSS are unchanged and only field values move. `ensure_notetype` rewrites identical templates, as on every earlier grammar run.

### 4.1: Pre-flight: Anki closed, pull, backup, drift check
- **File scope:** the live profile (sync and read); `~/anki-backups/`; the run dir.
- **Steps.**
  1. Pull with `uv run python -c "from anki_tools import anki_sync; anki_sync.sync([])"`. It closes Anki, opens it to sync, closes it, and checks that pending is 0.
  2. Confirm `pgrep -x anki` is empty.
  3. Back up `collection.anki2` (+ non-empty `-wal`) to `~/anki-backups/collection-before-grammar-ending-audio-<timestamp>.anki2`, and check that `PRAGMA integrity_check` is `ok`.
  4. Drift check on a copy: run the **current `main`** grammar code from the main checkout (`/home/icarus64/repos/daedalus-mono/libs/python/anki-tools`, never a checkout/stash/reset in the worktree; `apply_rows` against a copy) and expect `added 0, updated 0, unchanged 135`.
     - Any `updated` row is a user edit the new run would overwrite. Report it and stop for a decision.
     - Fields the user changed win (memory `show-card-text-before-writing`).
- **Acceptance criteria:** pull ok, backup integrity `ok`, and the drift check gives 0/0/135.
- **Test oracle:** `equivalence check`.

### 4.2: Dry run on a post-pull copy
- **File scope:** a fresh copy of the post-4.1 collection in the run dir.
- **Steps.**
  1. Run `uv run anki-grammar-deck --collection <copy> --no-backup`.
  2. Assert the result is `added 0, updated 110, unchanged 25`.
  3. Snapshot every grammar card `(id, nid, ord, did, type, queue, due, ivl, flags)` and the revlog count, before and after.
  4. Assert they are identical, and that only the `Target` field of the 110 notes changed.
- **Acceptance criteria:** every assertion passes; the output is saved in the run dir.
- **Test oracle:** `equivalence check`.

### 4.3: Copy the clips into the media folder and apply live
- **File scope:** `collection.media` (50 new files only); the live `collection.anki2`.
- **Steps.**
  1. Confirm `pgrep -x anki` is empty.
  2. Copy the 50 staged clips with `cp -n`, then assert that each destination now byte-equals its staged source. That shows none pre-existed or was overwritten.
  3. Run `uv run anki-grammar-deck`; its own backup also lands in the profile's `backups/`.
  4. Re-run every 4.2 assertion on the live file.
  5. Check the media references: every `src` in the 110 Target fields exists in `collection.media`.
- **Acceptance criteria:** the 4.2 assertions hold on the live file, and 0 referenced files are missing.
- **Test oracle:** `equivalence check`.

### 4.4: Sync with media, verify zero `usn=-1`
- **File scope:** the live profile; AnkiWeb.
- **Steps.**
  1. Run `anki_tools.anki_sync.sync(<the 50 filenames>)`. The alphabet files are already synced.
  2. On a fresh copy, check that `usn=-1` is 0 for notes, cards, revlog and graves, and that `col.ls >= col.mod`.
- **Acceptance criteria:** `sync` raises nothing (all 50 uploaded, pending 0), and all four `usn=-1` counts are 0.
- **Test oracle:** `equivalence check`.

## Phase 5: Record and land

### 5.1: README section and changelog entry
- **File scope:** `docs/libs/python/anki-tools/README.md` (the `anki-grammar-deck` section) and `docs/changelog` (new top entry). Both go through `documenter` → `document-local`.
- **Content.**
  - README: one short paragraph covering:
    - the Target ▶ rule: single letter → Alphabet clip, longer → `<ending>-окончание_<f1|m2>.mp3`;
    - the seeded voice;
    - `(for …)` excluded;
    - spoken text in `grammar_endings.SPOKEN_ENDINGS`.
  - Changelog, top of the file: `## 2026-12-08 — anki-tools: grammar cards play each ending`. Its bullets give the counts: 110 notes, 50 new clips (21 f1 / 29 m2), the 10 alphabet letters, and the -ого/-его spoken as -ова/-ева. No live-schedule changes.
- **Acceptance criteria:** the docs match what shipped, and the plan syllabus is ticked at Record.
- **Test oracle:** `existing suite`.

### 5.2: Commit, local squash-merge into `main`, push `main` on the user's yes
- **File scope:** git only.
- **Steps.**
  1. On `bug/mol-deskat`, commit the named paths: the six code and test files, the two docs, and this plan as moved by `plan-lifecycle.sh`. No attribution trailers of any kind.
  2. In the main checkout, run `git merge --squash bug/mol-deskat` and commit on `main` with the same trailer-free message. Stage nothing else: the main checkout has untracked `learned.json`, `newsibs.json` and `rule_cids.json`, which must stay out.
  3. Push `main` only after the user's explicit yes. No PR.
- **Precondition, verified 12-09-26:** `git diff main bug/mol-deskat` is empty, so the trees are identical and the squash carries only this change. If that no longer holds, or the squash conflicts, stop and ask.
- **Acceptance criteria:** `main` holds one new commit with exactly this change, pushed, and the commit has no attribution trailer.
- **Test oracle:** `existing suite` (rerun on `main` after the merge).

## Risks, open questions, decision points

### Decision points (human gate)

- **D1: Filename identity for ending clips.**
  - Many bare endings collide with existing clips. In `collection.media` on 12-09-26: `ей_*`, `его_*`, `их_*`, `ему_*`, `им_*`, `ими_*`, `те_*` (pronouns), `то_*`, `ка_*`, `ли_*` (particles).
  - The existing sanitizer strips the leading hyphen, so `-его` would name `его_m2.mp3`. `build_and_save` never overwrites media, so the ending would silently play the pronoun его́ [jɪˈvo] — wrong for the ending.
  - Options:
    - **(a, recommended)** `<ending>-окончание_<slot>.mp3` for all 50. The tag follows the existing `замок-а` / `самого-самый` word-then-tag naming. It is uniform, collision-free and never renames anything.
    - (b) Share same-spelled existing clips (ей, им, их, ими, ему, те, то, ка, ли), and use a tagged name only where the sound differs (его, and ого for symmetry). Fewer requests, but those cards play pronoun and particle recordings, and their voices are not the seeded pick.
    - (c) An English tag, `ending-<ending>_<slot>.mp3`.
- **D2: Spoken text for -ого / -его.**
  - **(a, recommended)** `о́ва` / `е́ва`, the user's own "-ова/-ева", spelled by sound like `вместо`→`вме́ста`.
  - (b) `о́во` / `е́во`, which relies on TTS vowel reduction.
  - The 2.2 pilot listening check decides whether (a) holds; "Е́ва" may come out with a name's intonation.
- **D3: Stress on multi-syllable endings and clitics.**
  - Recommended: first-vowel stress on multi-syllable endings, a mark on every one-vowel ending, and the clitics (то, ка, ся, сь, нибудь) unmarked, matching the existing `-то`/`-ка` overrides.
  - The alternative is `нибу́дь`.
  - Unverified assumption: ElevenLabs honours U+0301 for these fragments. Existing overrides such as `са́мого` rely on it. The pilot checks it.
- **D4: Does the `-и` in `-ы (-и after к, г, х, ж, ш, ч, щ)` get a button?**
  - Recommended: yes, it is an ending.
  - The alternative treats every parenthetical like `(for …)`.
- **D5: `-сь` has no vowel.**
  - A TTS read of "сь" may come out spelled ("эс мягкий знак") or as a blip.
  - Recommended: keep it in the pilot. If the user rejects it, choose between dropping the -сь button and keeping the best gap-clean take. Never put two words in one clip.
- **D6: Target endings shown without stress marks.**
  - The stress rule covers words; an ending is not a word, and Target text is untouched as asked. `бу́ду` is already marked.
  - Recommended: no change.

### Risks

- **Seeded voice balance is 21 f1 / 29 m2.** It is deterministic, as asked. If the user wants a closer split, that is a new ask.
- **Short fragments can split into two sounds** (memory `tts-check-audio-before-upload`). The gap check plus the sentence form (capital and full stop) covers this, as it has for words.
- **The Alphabet clips say the letter's name** (Ы, мягкий знак, и краткое, эль for -л). This is accepted in the ask's answer; noted so it surprises no one at preview.
- **Button wrapping on the three-button Target** `-ей (for -ь) / -ев (for -й) / -ь (for -я)` at 400 px. 3.1 shows it; any fix needs the user's call.
- **Drift.** If the user edited a grammar field on a device, 4.1 stops before anything is overwritten.

### Assumptions not verified

- ElevenLabs reads the 50 fragments as the intended sounds. Checked by the 2.2 pilot and the user's listening.
- The Anki media scan counts `<audio src>` in the Target field as a reference. Claimed in `audio_naming.audio_field_value`'s docstring and relied on by the `Example` field already; 4.3 checks that no referenced file is missing.

## Skill mapping

- **1.1–1.4:** one `builder` (single lane, no lane branch, in the existing worktree), dispatching `contract-tester` and `coder` per packet. It is gated by `review-code`.
- **2.1–4.4:** main session, foreground, each step confirmed. Never backgrounded (memory `confirmation-gated-skills-never-background`).
- **5.1:** `documenter` → `document-local`.
- **5.2:** main session. A local squash-merge and a push on the user's yes; no `push-pr`, no PR.
- **Plan gate:** `review-plan` before Phase 1. **Preview gate:** the user, at 3.1.
