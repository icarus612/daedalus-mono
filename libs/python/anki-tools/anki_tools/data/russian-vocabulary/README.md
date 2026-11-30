# Russian Vocabulary Source Data

These six TSV files are the only source of the vocabulary. They are edited
directly and tracked in git; there is no workbook and no importer, and nothing
regenerates them.

## Files

| Sheet      | File            |
| ---------- | --------------- |
| Nouns      | nouns.tsv       |
| Verbs      | verbs.tsv       |
| Adjectives | adjectives.tsv  |
| Adverbs    | adverbs.tsv     |
| Pronouns   | pronouns.tsv    |
| Numerals   | numerals.tsv    |

## Editing

Add or change rows in place. Every TSV carries an `Examples` column between
`Additional Info` and `Status`, holding standalone Russian usage phrases. New
rows are tagged `New` in the `Status` column. Pronouns and Numerals have their
own field sets (see `mutable_words_plan.py`'s `FIELD_NAMES["Pronouns"]` /
`FIELD_NAMES["Numerals"]` for the exact columns).

## Stress marks

Every Russian word displayed on a card carries its stress mark (combining
acute, U+0301). In the stressed headword columns that includes one-syllable
words (то́, го́д, бы́ть; `audio_naming.mark_single_vowel_words`); only words
with ё, words with no vowel (в, с) and suffix particles (-то, -ка) carry
none. A test fails on any unmarked one-syllable word. The headword
columns (`Russian`, `Russian (m)`, `Adverb`, `Imperfective`, `Perfective`, and
the word list's Russian cell) hold the plain word. The stressed headword lives
in its own column: `Russian Stressed` (nouns, adjectives, adverbs, pronouns,
numerals, `immutable-stress.tsv`, `variant-pairs.tsv`), `Imperfective
Stressed` / `Perfective Stressed` (verbs, one word each, blank when that
aspect is blank) and `Variant Stressed` (`variant-pairs.tsv`).
`immutable-stress.tsv` is keyed by section and the word list's Russian cell.

On a note the same split holds: the headword field keeps the plain word (only
U+0301 is ever removed; й, ё, и and е are separate letters and stay), and the
matching `... Stressed` field holds the stressed form. Cards display the
stressed field and fall back to the plain one when it is empty.
Identity always uses the plain word: GUIDs, audio filenames, TTS text, cue and
case-government keys. Code that reads a stressed value back strips the marks
first (`audio_naming.strip_stress`).

## Similarity groups and cues

`similarity-groups.tsv` lists every group of words that share an English meaning.
It is generated; regenerate it after any vocabulary change with
`uv run python -m anki_tools.collisions --write-similarity-table` (a test fails
when it is stale). Rules for the `English Distinction` cue:

- Each English meaning is its own group, and so is each English word two cards
  share ("then" groups то, тогда́, так "well then", впро́чем "then again"...),
  ignoring filler words such as "the", "of", "to". A word with several
  meanings sits in several groups, across all decks and parts of speech.
- A grouped card whose English already names exactly one word (двести "two
  hundred" against триста "three hundred") is listed with its reason in
  `cue-not-needed.tsv` instead of getting a cue.
- A word whose `told apart by` is `cue` needs a cue, even when its other
  meanings already differ from its partners'.
- A word in no group gets no cue.
- Cues are for immutable words. A pair needs one only when at least one word
  is immutable and the pair is not a crossover between nouns, verbs,
  adjectives and adverbs. Pairs of mutable words get no cue; neither does a
  noun, verb or adjective against an adverb, or an adjective against its
  derived adverb. Two adverbs, or an immutable word against a pronoun,
  numeral, preposition, conjunction, particle or indeclinable noun, still
  need one, and a test fails while any is missing.
- When a noun and a verb (or adjective) share identical English, the English
  tells them apart instead of a cue: "(a) drink" / "(to) drink", "(the)
  autumn" / "autumn". Fruit/colour pairs (апельсин / оранжевый "orange") keep
  their cues.
- A cue holds only what separates the word within its groups, as short as
  possible; a word in several groups may run slightly longer.
- Partner cues must sound different from each other.
- A cue never repeats the English or the Info, never names a part of speech or a
  case, and is never "general use".
- Rare exception: a cue may reuse an English word when it names the category the
  word belongs to (e.g. "business" as the category for commerce). Use sparingly.
- Parenthetical qualifiers do not stay in the English; they move to the cue.
- Anything else about usage goes in `Additional Info`.

## Variant pairs

`variant-pairs.tsv` holds pairs of words that mean exactly the same thing and
differ only in register (пусть / пускай, чтобы / чтоб, мол / дескать). Each pair
is one note of the "Russian - Variant Pairs (Ellis Version)" note type
(`anki_tools/variant_pairs.py`): the default word, the variant and its register,
with three cards — default → English, variant → English, and English → both
words, each on its own line with its own audio. A pair belongs here only when
neither word does anything the other can't; near-synonyms with a real
difference stay as separate cards with cues.

## Build input

These TSV files are the build input for everything downstream in this package.
