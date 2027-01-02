# Immutable Words cards that teach the meaning — part two: simple words

## Phase syllabus
- [ ] Phase 1: Text for the simple words
  - [ ] 1.1: Draft the text in batches of about 30 for approval
  - [ ] 1.2: Write each approved batch to the sources        (after: 1.1)

## Goal & scope

Saved from: immutable-meaning-cards-12-29-26 S1

**Why it stopped.** The user agreed on 12-30-26 to do flexible words first and simpler words after. One plan is archived inside one PR, so the second PR has its own plan. Batches, checks and pinned counts are planned when part one is on `main`.

**In.** Text for these 218 words:
- Prepositions (24): `кроме` · `вместо` · `возле` · `вдоль` · `внутри` · `вне` · `ради` · `насчёт` · `из-под` · `вопреки` · `благодаря` · `согласно (preposition)` · `навстречу` · `посреди` · `помимо` · `спустя` · `включая` · `относительно` · `путём` · `накануне` · `вблизи` · `свыше` · `подобно` · `прежде (preposition)`
- Conjunctions (20): `хотя` · `потому что` · `так как` · `то есть` · `поэтому` · `словно` · `либо` · `ни... ни...` · `то... то...` · `как только` · `с тех пор, как` · `до того, как` · `перед тем, как` · `причём` · `притом` · `как будто` · `поскольку` · `итак` · `ибо` · `плюс`
- Particles (25): `во (particle)` · `ну и` · `здравствуйте` · `спасибо` · `извините` · `простите` · `привет` · `конечно` · `поздравляю` · `помогите` · `всего (particle)` · `якобы` · `может быть` · `пока (particle)` · `ага` · `ок` · `угу` · `ой` · `алло` · `господи` · `ах` · `ох` · `эх` · `фу` · `ай`
- Base Adverbs (149): `где` · `здесь` · `везде` · `нигде` · `дома` · `куда` · `сюда` · `туда` · `домой` · `откуда` · `отсюда` · `оттуда` · `вперёд` · `когда (adverb)` · `сегодня` · `завтра` · `вчера` · `всегда` · `иногда` · `никогда` · `снова` · `вдруг` · `очень` · `немного` · `слишком` · `почти` · `едва` · `чуть-чуть` · `вместе` · `почему` · `пешком` · `зря` · `наверняка` · `нарочно` · `вслух` · `наизусть` · `затем` · `мало` · `много` · `сколько` · `сначала` · `поблизости` · `более` · `вверх` · `вдали` · `вдвое` · `вдвоём` · `весьма` · `влево` · `вниз` · `внизу` · `вовремя` · `во-вторых` · `вот-вот` · `впервые` · `вправе` · `вправо` · `всерьёз` · `вскоре` · `всюду` · `в-третьих` · `втроём` · `где-нибудь` · `гораздо` · `дважды` · `еле` · `заново` · `заранее` · `зачастую` · `зачем-то` · `издалека` · `изнутри` · `изредка` · `кое-где` · `куда-нибудь` · `куда-то` · `менее` · `наверх` · `наверху` · `навсегда` · `надолго` · `наедине` · `наиболее` · `намного` · `наполовину` · `например` · `напрямую` · `наружу` · `насколько` · `настолько` · `негде` · `некуда` · `нельзя` · `ненадолго` · `неподалёку` · `нечего` · `никуда` · `нисколько` · `ничуть` · `опять-таки` · `откуда-то` · `оттого` · `отчасти` · `отчего` · `подряд` · `поначалу` · `пополам` · `попросту` · `пора (adverb)` · `по-своему` · `почему-то` · `прочь` · `разом` · `разумеется` · `слегка` · `следом` · `снаружи` · `снизу` · `трижды` · `чересчур` · `нету` · `немножко` · `по-моему` · `недавно` · `далее` · `замуж` · `вряд ли` · `стыдно` · `сзади` · `кажется` · `вначале` · `вернее` · `туда-сюда` · `молча` · `лень` · `неохота` · `позавчера` · `почём` · `бывало` · `потихоньку` · `послезавтра` · `сперва` · `супер` · `замужем` · `бегом` · `более-менее` · `давным-давно` · `босиком` · `туда-обратно`

**Out.** The words of part one, Indeclinable Nouns, Derived Adverbs, Mutable Words, and 16 words the user deleted from Anki: `ввиду`, `вдобавок`, `вовсю`, `вплотную`, `вследствие`, `налицо`, `напоследок`, `насквозь`, `наутро`, `недаром`, `подолгу`, `понемногу`, `посредством`, `сбоку`, `следовательно`, `сплошь`.

**Needs.** Part one merged: the layout, `word-meanings.tsv`, `word-uses.tsv` and the `anki-meaning-cards` tool.

## Stack & MAJOR versions

As part one: Python >=3.11 (`pyproject.toml`), anki 26.8.1 (`uv.lock`), ruff 0.16.2 (`.github/workflows/lint-python.yml`). Check again when this is planned.

## Conventions to enforce

As part one. Above all: no text is written before the user approves its table, old translations and cues do not change, and live Anki changes only after the merge. Translations and cues in the tables come from a copy of the collection: `то есть` reads "that is / in other words / i.e." in Anki and "that is" in the repo.

## Phase 1: Text for the simple words

### 1.1 — Draft the text in batches of about 30 for approval
- **File scope:** none in the repo; drafts in the run dir.
- **Specs:** S1, S2, S3
- **Pattern:** part one, subphases 4.1 and 5.1.
- **Acceptance:** as part one, subphase 4.1, for all 218 words. Most have one use: core idea, translation, one or two examples, no uses list.
- **Test oracle:** `existing suite`: part one's `tests/check_meaning_draft.py` on the draft.

### 1.2 — Write each approved batch to the sources
- **File scope:** `anki_tools/data/russian-vocabulary/word-meanings.tsv`, `anki_tools/data/russian-vocabulary/word-uses.tsv`, `tests/test_word_meanings.py`.
- **Specs:** S1, S3, S4, S5
- **Pattern:** part one, subphases 4.2 and 6.1.
- **Acceptance:** all 361 words in scope have approved text; older fields, GUIDs and schedules are unchanged.
- **Test oracle:** `existing suite`.

## Risks, open questions, decision points

- None new. Corrections from part one's tables apply here.

## Skill mapping

- `builder` for both subphases, the orchestrator for approvals, `documenter` for docs.

## Post-landing checks

- As part one, without the full upload: no fields are added, so a normal sync is enough. Expect 218 notes updated and 0 added.
