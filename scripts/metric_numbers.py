"""Resolve source metrics without silently guessing a separator convention."""
import math
import re
from textwrap import shorten


MONTH = (r"january|januari|jan|february|februari|feb|march|maret|mar|april|apr|may|mei|"
         r"june|juni|jun|july|juli|jul|august|agustus|aug|september|sept?|october|oktober|oct|okt|"
         r"november|nov|december|desember|dec|des")
UNITS = (
    r"persen|percent|per\s+cent|%|ribu|juta|miliar|triliun|thousand|million|billion|trillion|"
    r"kilometers?|kilometres?|meters?|metres?|meter|km|hours?|jam|days?|hari|months?|bulan|"
    r"years?|tahun|watts?|kwh|kw|ml|kg|mg|kilograms?|grams?|liters?|litres?|liter|"
    r"cm|mm|kali|seconds?|detik|minutes?|menit|°[CF]|units?|fps|idr|usd|rupiah|dollars?|x"
)
METRIC = re.compile(
    rf"(?<![\w.,])(?P<sign>[+\u2212-])?\s*(?P<currency>Rp\.?|IDR|USD|\$)?"
    rf"\s*(?P<number>[+\u2212-]?(?:[0-9]+(?:[.,][0-9]+)*|[.,][0-9]+))(?P<unit>\s*(?:{UNITS}))?"
    rf"(?!\w|[.,][0-9])", re.I
)
NON_METRIC = re.compile(
    r"(?<!\w)(?:(?:(?:release|version|versi|build)\s+v?|v(?=[0-9]))[0-9]+(?:\.[0-9]+)+"
    r"|[0-9]{4}([/\-.])[0-9]{1,2}\1[0-9]{1,2}(?:T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]+)?)?(?:Z|[+-][0-9]{2}:?[0-9]{2})?)?"
    r"|[0-9]{1,2}([/\-.])[0-9]{1,2}\2[0-9]{4}"
    r"|(?:1[5-9][0-9]{2}|20[0-9]{2})\s*[-\u2013\u2014]\s*(?:1[5-9][0-9]{2}|20[0-9]{2})"
    rf"|[0-9]{{1,2}}\s+(?:{MONTH})\s+[0-9]{{4}}|(?:{MONTH})\s+[0-9]{{1,2}},?\s+[0-9]{{4}})(?!\w)",
    re.I,
)
YEAR_CONTEXT = re.compile(r"\b(?:tahun|year|sejak|pada|era|since|in)\s*$", re.I)
CLAUSE = re.compile(r"[!?;\n]|[.,](?=\s|$)|\b(?:dan|and|vs|versus|dibanding(?:kan)?|bandingkan)\b", re.I)
LOCALES = {"id": (",", ".", "id-ID"), "en": (".", ",", "en-US")}
LANGUAGE_HINTS = {
    "id": re.compile(r"\b(?:rp|idr|persen|ribu|juta|miliar|triliun|jumlah|pesanan|harga|biaya|nilai|"
                     r"pendapatan|durasi|detik|menit|tahun|indonesia|perubahan|naik|turun|sebesar|sebanyak)\b", re.I),
    "en": re.compile(r"\b(?:us|usa|uk|usd|english|orders?|units|revenue|sales|demand|price|cost|count|customers?|"
                     r"totaling|minutes?|seconds?|percent|thousand|million|billion|trillion)\b", re.I),
}
MULTIPLIERS = {
    unit: 10 ** power
    for alternatives, power in (("ribu thousand", 3), ("juta million", 6),
                                ("miliar billion", 9), ("triliun trillion", 12))
    for unit in alternatives.split()
}


def number_locale(value):
    locale = (value or "auto").strip().lower()
    if locale not in ("auto", *LOCALES):
        raise ValueError("Choose number locale auto, id or en.")
    return locale


def language_hint(text):
    matches = [locale for locale, pattern in LANGUAGE_HINTS.items() if pattern.search(text)]
    return matches[0] if len(matches) == 1 else None


def parse_amount(text, locale):
    decimal, group, _ = LOCALES[locale]
    whole, marker, fraction = text.partition(decimal)
    if marker and whole in ("", "+", "-"):
        whole += "0"
    groups = whole.lstrip("+-").split(group)
    if (not all(part.isascii() and part.isdecimal() for part in groups)
            or (len(groups) > 1 and (len(groups[0]) > 3 or any(len(part) != 3 for part in groups[1:])))
            or (marker and (not fraction.isascii() or not fraction.isdecimal()))):
        return None
    whole = whole.replace(group, "")
    return whole + ("." + fraction if marker else ""), len(fraction)


def extract_metrics_and_numbers(text, *, locale="auto", warnings=None):
    """Keep raw source, layout locale and units. Skip unresolved or non-metric tokens."""
    locale = number_locale(locale)
    scrubbed = NON_METRIC.sub(lambda match: " " * len(match[0]), text)
    scene_hint = language_hint(text)
    metrics = []
    previous_end = None
    for match in METRIC.finditer(scrubbed):
        start = match.start()
        prefix = scrubbed[:start]
        number = match["number"].replace("\u2212", "-")
        sign = (match["sign"] or "").replace("\u2212", "-")
        currency_prefix = (match["currency"] or "").upper().rstrip(".")
        unit = (match["unit"] or "").strip()
        currency = currency_prefix or {"idr": "IDR", "rupiah": "IDR", "usd": "USD", "dollars": "USD", "dollar": "USD"}.get(unit.lower())
        if (not currency and not unit and re.fullmatch(r"(?:1[5-9][0-9]{2}|20[0-9]{2})", number)
                and YEAR_CONTEXT.search(prefix)):
            continue
        if (sign == "-" and previous_end is not None and not scrubbed[previous_end:start].strip()
                and scrubbed[match.start("sign") + 1].isspace()):
            start = match.start("sign") + 1
            sign = ""
        if sign and number[:1] in "+-":
            if warnings is not None:
                warnings.append(f"Metric {text[start:match.end()].strip()!r} skipped. Use one sign before the amount.")
            continue
        if sign:
            number = sign + number
        options = {key: result for key in LOCALES if (result := parse_amount(number, key))}
        if not options and number.count(".") >= 2 and "," not in number and not currency and not unit and not sign:
            continue
        label = CLAUSE.split(prefix)[-1].strip(" ,:")
        currency_locale = {"RP": "id", "IDR": "id", "$": "en", "USD": "en"}.get(currency)
        hint = currency_locale or language_hint(f"{label} {unit}") or scene_hint
        if locale != "auto":
            chosen = locale
        elif len(options) == 1:
            chosen = next(iter(options))
        else:
            chosen = hint or ("id" if "." not in number and "," not in number else None)
        raw = text[start:match.end()].strip()
        if chosen not in options:
            if warnings is not None:
                warnings.append(f"Metric {raw!r} skipped. Use --number-locale id/en (MCP number_locale) or write unambiguous digits.")
            continue
        normalized, decimals = options[chosen]
        significant = normalized.lstrip("+-").replace(".", "").lstrip("0").rstrip("0")
        if decimals > 15 or len(significant) > 15 or len(normalized) > 320:
            if warnings is not None:
                warnings.append(f"Metric {raw!r} skipped. Its precision exceeds the visual renderer's numeric range.")
            continue
        value = float(normalized)
        base = value * MULTIPLIERS.get(unit.lower(), 1)
        if not math.isfinite(base) or abs(base) > 2**53 - 1:
            if warnings is not None:
                warnings.append(f"Metric {raw!r} skipped. Its value exceeds the visual renderer's numeric range.")
            continue
        percent = re.sub(r"\s+", " ", unit.lower()) in ("%", "persen", "percent", "per cent")
        metrics.append({
            "raw": raw, "value": value, "baseValue": base, "locale": LOCALES[chosen][2],
            "prefix": {"RP": "Rp ", "IDR": "IDR ", "USD": "USD ", "$": "$"}.get(currency_prefix, ""),
            "suffix": "%" if percent else (" " + unit if unit else ""), "decimals": decimals,
            "sourceLabel": label or "Nilai", "label": shorten(label, width=36, placeholder="…") or "Nilai",
            "unit": {"RP": "currency", "IDR": "currency", "USD": "currency:USD", "$": "currency:$"}.get(
                currency, "%" if percent else unit.lower()),
            "source": "narration",
            "visualWidget": ("ROLLING_CURRENCY_ODOMETER" if currency else
                             "PROPORTIONAL_BAR_GAUGE" if percent else "TELEMETRY_STAT_PILL"),
        })
        previous_end = match.end()
    return metrics[:8]
