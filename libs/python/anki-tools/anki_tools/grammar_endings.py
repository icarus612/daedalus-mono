"""Which endings in a grammar card's Target get a play button, and their audio.

Pure module -- `re` and `hashlib` only. `audio_naming` imports it, so it must
import nothing from `anki_tools`.
"""

import hashlib
import re

_FOR_PARENTHETICAL = re.compile(r"\(for [^()]*\)")
_ENDING = re.compile(r"(?<![А-Яа-яЁёA-Za-z])-([а-яё]+)")

ALPHABET_FILES: frozenset[str] = frozenset(
    f"{name}.mp3"
    for name in (
        "Аа Бб Вв Гг Дд Ее Ёё Жж Зз Ии Йй Кк Лл Мм Нн Оо Пп Рр Сс Тт Уу "
        "Фф Хх Цц Чч Шш Щщ Ъ Ы Ь Ээ Юю Яя"
    ).split()
)
_UPPER_ONLY = frozenset("ъыь")

ENDING_TAG = "окончание"

SPOKEN_ENDINGS: dict[str, str] = {
    "ом": "о́м",
    "ем": "е́м",
    "ём": "ём",
    "ой": "о́й",
    "ей": "е́й",
    "ью": "ью́",
    "ов": "о́в",
    "ев": "е́в",
    "ий": "и́й",
    "ло": "ло́",
    "ам": "а́м",
    "ям": "я́м",
    "ами": "а́ми",
    "ями": "я́ми",
    "ах": "а́х",
    "ях": "я́х",
    "ая": "а́я",
    "яя": "я́я",
    "то": "то",
    "ли": "ли́",
    "ое": "о́е",
    "ее": "е́е",
    "ые": "ы́е",
    "ие": "и́е",
    "ого": "о́ва",
    "его": "е́ва",
    "ых": "ы́х",
    "их": "и́х",
    "ка": "ка",
    "те": "те́",
    "ому": "о́му",
    "ему": "е́му",
    "ым": "ы́м",
    "им": "и́м",
    "ую": "у́ю",
    "юю": "ю́ю",
    "ыми": "ы́ми",
    "ими": "и́ми",
    "нибудь": "нибудь",
    "ся": "ся",
    "ешь": "е́шь",
    "ет": "е́т",
    "ете": "е́те",
    "ют": "ю́т",
    "ишь": "и́шь",
    "ит": "и́т",
    "ите": "и́те",
    "ят": "я́т",
    "ла": "ла́",
    "сь": "сь",
}


def ending_spans(target: str) -> list[tuple[int, str]]:
    """(index of the hyphen, plain ending) for every ending occurrence."""
    kept = _FOR_PARENTHETICAL.sub(lambda m: " " * len(m.group()), target)
    return [(m.start(), m.group(1)) for m in _ENDING.finditer(kept)]


def ending_tokens(target: str) -> tuple[str, ...]:
    """The distinct endings in `target`, in order of first appearance."""
    return tuple(dict.fromkeys(ending for _, ending in ending_spans(target)))


def alphabet_file(letter: str) -> str:
    """The Russian Alphabet deck's clip for a single-letter ending."""
    name = letter.upper() if letter in _UPPER_ONLY else letter.upper() + letter
    filename = f"{name}.mp3"
    if filename not in ALPHABET_FILES:
        raise ValueError(f"no alphabet clip for {letter!r}")
    return filename


def ending_slot(ending: str) -> str:
    digest = hashlib.sha256(("-" + ending).encode("utf-8")).digest()
    return "f1" if digest[0] % 2 == 0 else "m2"


def displayed_ending(ending: str) -> str:
    """`ending` with the stress mark its clip carries; clitics stay bare."""
    mark = SPOKEN_ENDINGS.get(ending, "").find("\u0301")
    if mark < 1:
        return ending
    return ending[:mark] + "\u0301" + ending[mark:]


def ending_audio_word(ending: str) -> str:
    plain = ending.replace("́", "")
    return f"{plain}-{ENDING_TAG}"


SPOKEN_BY_AUDIO_WORD: dict[str, str] = {
    ending_audio_word(e): s for e, s in SPOKEN_ENDINGS.items()
}
