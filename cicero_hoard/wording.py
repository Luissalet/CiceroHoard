"""Spanish and English words for comparing what was said with what was written: stems, sentences, spoken numbers.

Everything here is plain rules over text. ``numbers`` reads «un 12 %», «doce por ciento» and «1,2 millones» as the same
kind of thing, because a recogniser writes a figure either way.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Any, Iterable, Optional

WORD = re.compile(r"[^\W_]+(?:[’'][^\W_]+)*", re.UNICODE)
TOKEN = re.compile(r"\d[\d.,]*\d|\d|[^\W\d_]+(?:[’'][^\W\d_]+)*|%", re.UNICODE)

STOP = {
    "es": frozenset("""a al algo algun alguna algunas alguno algunos ante antes aqui asi aun aunque bajo bien cada casi como con contra cosa cosas cual
cuales cualquier cuando cuanto de del desde donde dos durante e el ella ellas ellos en entonces entre era eran es esa esas ese eso esos esta estaba
estamos estan estar estas este esto estos fue fueron ha habia hace hacer hacia han hasta hay he hemos incluso la las le les lo los luego mas me mi
mis mismo misma mucho mucha muchos muchas muy nada ni no nos nosotros nuestra nuestras nuestro nuestros o os otra otras otro otros para pero poco
por porque pues que quien quienes se sea ser si sido siempre sin sobre solo son su sus tal tambien tan tanto te tener tenemos tiene tienen toda
todas todo todos tras tu un una unas uno unos va vamos van ver vez y ya yo voy hoy ahora ahi decir digo dice quiero podemos puede pueden""".split()),
    "en": frozenset("""a about after again all also an and any are as at be because been before being both but by can could did do does down during each
few for from further get go going had has have having he her here his how i if in into is it its just like made make many me more most much my no nor
not now of off on once only or other our out over own really same say see she should so some such than that the their them then there these they
thing things this those through to today too under until up us very was we well were what when where which while who will with would you your""".split()),
}
# the shortest list that still separates «crecieron» from «crecimiento» and leaves «ventas» = «venta»
_ENDINGS = {
    "es": sorted("""amientos imientos amiento imiento aciones iciones uciones acion icion ucion idades idad mente adoras adores adora ador ancias ancia
encias encia ables ibles able ible ivas ivos iva ivo ieron ieran iendo aron aban aran aria arian ando ados adas ado ada idos idas ido ida emos amos
imos aba ara era ira are ere ire cion sion eis ais es os as an en ar er ir io ia o a e i s n""".split(), key=len, reverse=True),
    "en": sorted("ations ation ements ement ingly edly ness ings ing ions ion ies ied ers er ed es ly s e y".split(), key=len, reverse=True),
}


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (text or "").lower()) if not unicodedata.combining(c))


@lru_cache(maxsize=20000)
def stem(word: str, lang: str = "es") -> str:
    word = fold(word)
    if word.isdigit():
        return word
    for ending in _ENDINGS.get(lang, _ENDINGS["es"]):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[: -len(ending)]
    return word


def same_root(a: str, b: str) -> bool:
    """«contrat» and «contratacion»: one is the beginning of the other, or they differ in the last letter of a long root."""
    if a == b:
        return True
    short, long = sorted((a, b), key=len)
    return len(short) >= 5 and (long.startswith(short) or (len(long) - len(short) <= 2 and long[: len(short) - 1] == short[:-1]))


def stems(text: str, lang: str = "es") -> list[str]:
    """The words that carry the meaning, by their root, in order. Figures are left to :func:`numbers`."""
    stop = STOP.get(lang, STOP["es"])
    out = []
    for word in WORD.findall(text or ""):
        folded = fold(word)
        if folded in stop or len(folded) < 3 or any(c.isdigit() for c in folded) or folded in _VALUES.get(lang, {}):
            continue
        out.append(stem(folded, lang))
    return out


def overlap(wanted: Iterable[str], said: Iterable[str]) -> float:
    """Share of ``wanted`` that appears in ``said`` (0 when there is nothing to look for)."""
    wanted, said = list(dict.fromkeys(wanted)), list(set(said))
    if not wanted:
        return 0.0
    exact = set(said)
    return sum(1 for w in wanted if w in exact or any(same_root(w, s) for s in said)) / len(wanted)


_SENTENCE = re.compile(r"(?<=[.!?…])[\"»”')\]]*\s+(?=[\"«“¿¡(\[]*[A-ZÁÉÍÓÚÜÑ0-9])|\n+")


def sentences(text: str) -> list[str]:
    """The sentences of a text exactly as written, so each one can be found again in it."""
    return [part.strip() for part in _SENTENCE.split(text or "") if part and part.strip()]


# ---------------- numbers ----------------

_UNITS_ES = {w: i for i, w in enumerate("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete "
                                        "dieciocho diecinueve veinte veintiuno veintidos veintitres veinticuatro veinticinco veintiseis veintisiete "
                                        "veintiocho veintinueve".split())}
_UNITS_ES |= {"un": 1, "una": 1, "veintiun": 21, "veintiuna": 21, "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
              "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100}
_UNITS_ES |= {stem_ + end: value for stem_, value in (("doscient", 200), ("trescient", 300), ("cuatrocient", 400), ("quinient", 500), ("seiscient", 600),
                                                     ("setecient", 700), ("ochocient", 800), ("novecient", 900)) for end in ("os", "as")}
_UNITS_EN = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
                                        "eighteen nineteen".split())}
_UNITS_EN |= {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100}
_VALUES = {"es": _UNITS_ES, "en": _UNITS_EN}
_SCALES = {"es": {"mil": 1_000, "millon": 1_000_000, "millones": 1_000_000}, "en": {"thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}}
_POINT = {"es": ("coma", "punto"), "en": ("point",)}
_JOIN = {"es": "y", "en": "and"}
_PERCENT = {"es": (("por", "ciento"), ("%",)), "en": (("percent",), ("per", "cent"), ("%",))}


def _digits(token: str) -> Optional[float]:
    """1.250.000, 1,5, 4.3 or 12 as one value: a group of exactly three after a separator is thousands."""
    raw = token.strip(".,")
    dots, commas = raw.count("."), raw.count(",")
    try:
        if dots and commas:
            last = max(raw.rfind("."), raw.rfind(","))
            return float(re.sub(r"[.,]", "", raw[:last]) + "." + raw[last + 1:])
        if dots or commas:
            sep = "." if dots else ","
            parts = raw.split(sep)
            if all(len(p) == 3 for p in parts[1:]) and len(parts[0]) <= 3 and parts[0] != "0":
                return float("".join(parts))
            return float(raw.replace(",", ".")) if len(parts) == 2 else None
        return float(raw)
    except ValueError:
        return None


def number_tokens(tokens: list[str], lang: str = "es") -> list[dict[str, Any]]:
    """Every figure in a list of tokens: ``{value, percent, first, last, text}`` (token positions, both included).
    «un», «una» and «one» on their own are articles, not figures."""
    values, scales = _VALUES.get(lang, _UNITS_ES), _SCALES.get(lang, _SCALES["es"])
    folded = [fold(t) for t in tokens]
    out: list[dict[str, Any]] = []
    i = 0
    while i < len(tokens):
        start, total, group, seen, digits = i, 0.0, 0.0, False, False
        while i < len(tokens):
            word = folded[i]
            if word[:1].isdigit():
                if seen and not (group == 0 and total):
                    break
                value = _digits(word)
                if value is None:
                    break
                group, seen, digits = value, True, True
            elif word in values:
                value = values[word]
                if digits or (seen and not _follows(group, value, word)):
                    break
                group = group * 100 if word == "hundred" and group else group + value
                seen = True
            elif word in scales:
                scale = scales[word]
                if not seen and scale != 1_000:
                    break
                if scale >= 1_000_000:
                    total, group = (total + (group or (0 if total else 1))) * scale, 0.0
                else:
                    total, group = total + (group or 1) * scale, 0.0
                seen, digits = True, False
            elif word == _JOIN[lang if lang in _JOIN else "es"] and seen and not digits and i + 1 < len(tokens) and folded[i + 1] in values \
                    and _follows(group, values[folded[i + 1]], folded[i + 1]):
                pass
            elif word in _POINT.get(lang, ()) and seen and not digits and i + 1 < len(tokens) and values.get(folded[i + 1], 99) < 100:
                decimals = ""
                j = i + 1
                while j < len(tokens) and values.get(folded[j], 1000) < 100 and (len(decimals) == 0 or values[folded[j]] < 10):
                    decimals += str(values[folded[j]])
                    j += 1
                group += float("0." + decimals)
                i = j
                if i < len(tokens) and folded[i] in scales:
                    continue
                break
            else:
                break
            i += 1
        if not seen:
            i = max(i, start) + 1
            continue
        last = i - 1
        while last > start and folded[last] == _JOIN.get(lang, "y"):
            last -= 1
        percent = False
        for form in _PERCENT.get(lang, _PERCENT["es"]):
            if tuple(folded[last + 1:last + 1 + len(form)]) == form:
                percent, last = True, last + len(form)
                break
        i = max(last + 1, i)
        if last == start and folded[start] in ("un", "una", "uno", "one") and not percent:
            continue
        out.append({"value": round(total + group, 6), "percent": percent, "first": start, "last": last, "text": " ".join(tokens[start:last + 1])})
    return out


def _follows(group: float, value: float, word: str) -> bool:
    """Whether ``value`` can continue the figure said so far: «doscientos cincuenta», «treinta y dos»; not «dos tres»."""
    if word == "hundred":
        return 0 < group < 10
    if value >= 100:
        return group == 0
    if value >= 10:
        return group == 0 or group % 100 == 0
    return group == 0 or group % 10 == 0 and group % 100 != 10


def tokens_of(text: str) -> list[str]:
    return TOKEN.findall(text or "")


def numbers(text: str, lang: str = "es") -> list[dict[str, Any]]:
    return number_tokens(tokens_of(text), lang)


def values(texts: Iterable[str], lang: str = "es") -> set[float]:
    """Every value the texts give, in all the ways it may be repeated aloud: «1.250.000» is also «1,25 millones»."""
    out: set[float] = set()
    for text in texts:
        for n in numbers(text, lang):
            out.add(n["value"])
    return out


def syllables(word: str) -> int:
    """Good enough to compare the pace of one stretch with another."""
    if any(c.isdigit() for c in word):
        return max(1, 2 * sum(c.isdigit() for c in word))
    return max(1, len(re.findall(r"[aeiouyáéíóúü]+", word.lower())))
