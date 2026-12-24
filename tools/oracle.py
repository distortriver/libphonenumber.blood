"""Writes oracle_tests.blood: numbers with the answers of the Python port of libphonenumber.

    pip install phonenumbers==9.0.46       the version of METADATA_VERSION, best in a venv
    python tools/oracle.py

The numbers are the same on every run. Rows are described in the header of the written file.
"""

import pathlib
import random
import re
import sys

import phonenumbers as pn
from phonenumbers.phonemetadata import PhoneMetadata

DIGITS = {"wide": 0xFF10, "arabic": 0x660, "persian": 0x6F0, "devanagari": 0x966}
KINDS = {0: "f", 1: "m", 2: "b", 3: "t", 4: "p", 5: "s", 6: "v", 7: "n", 8: "g", 9: "u", 10: "o", 99: "-"}
POSSIBLE = {0: "y", 4: "l", 1: "c", 2: "s", 5: "i", 3: "g"}
# Characters that would be invisible in the written file.
ESCAPES = {"\n": "\\n", "|": "\\p", "\u200b": "\\z", "\u00a0": "\\h", "\u3000": "\\i"}
ERRORS = ["InvalidCountryCode", "NotANumber", "TooShortAfterInternationalPrefix", "TooShort", "TooLong"]


def answer(region, text):
    """The row for `text`, and the number if there is one."""
    assert "\\" not in text
    row = [region, text.translate(str.maketrans(ESCAPES))]
    try:
        n = pn.parse(text, region or None)
    except pn.NumberParseException as error:
        return "|".join(row + [ERRORS[error.error_type]]), None
    nsn, kind = pn.national_significant_number(n), pn.number_type(n)
    formats = [pn.format_number(n, f) for f in range(4)]
    prefix = f"+{n.country_code}"
    assert pn.is_valid_number(n) == (kind != 99)
    assert formats[0] == prefix + nsn and formats[1].startswith(prefix + " ")
    grouped = formats[1][len(prefix) + 1:]
    rfc = formats[3].removeprefix(f"tel:{prefix}-")
    row += [str(n.country_code), nsn, n.extension or "", KINDS[kind] + POSSIBLE[pn.is_possible_number_with_reason(n)],
            pn.region_code_for_number(n) or "", grouped, "" if formats[2] == grouped else formats[2],
            "" if rfc == grouped.replace(" ", "-") else rfc]
    return "|".join(row).rstrip("|"), n


def write_oddly(rng, region, text):
    """`text` the way somebody might write it."""
    def digits(s):
        zero = rng.choice(list(DIGITS.values()))
        return re.sub(r"\d", lambda m: chr(zero + int(m[0])), s)
    return rng.choice([
        digits,
        lambda s: s.replace(" ", rng.choice(["-", ".", "/", "\u2010", "\u00a0", "\u3000", " - ", "\u200b", "~"])),
        lambda s: rng.choice(["Tel: ", "call (", "\uff0b", "+", "00", "011 ", "0", "1", "*", "tel:", "+ "]) + s,
        lambda s: s + rng.choice(["#", ".", " or so", "/x3", " / 555 0100", "\n", "\u2026", " ", "-", "x", ";isub=12"]),
        lambda s: s + rng.choice([" ext. ", "x", ";ext=", " extn 0", ",", ",,", ";", " #", " - 4", " int. ", " Anexo ",
                                  " доб. ", " extensi\u00f3n ", " \uff58\uff54", " ~ "]) + str(rng.randrange(10 ** rng.randrange(1, 11)))
        + rng.choice(["", "", "#"]),
        lambda s: s + ";phone-context=" + rng.choice(["+1", "+44-20", "example.com", "a.b-c.", "", "+", "-x", "1.2"]),
        lambda s: re.sub(r"\d(?=\D*$)", lambda m: rng.choice("ABCKLXYZaz"), s),
        lambda s: re.sub(r"\d{3}(?=\D*$)", lambda m: "".join(rng.choices("ABCKLXYZaz", k=3)), s),
    ])(text)


def change_digits(rng, digits):
    digits = list(digits)
    for _ in range(rng.choice([1, 1, 2, 4])):
        digits[rng.randrange(len(digits))] = rng.choice("0123456789")
    change = rng.randrange(8)
    if change == 0:
        digits.pop()
    elif change == 1:
        digits.append(rng.choice("0123456789"))
    elif change == 2:
        digits = digits[:rng.randrange(1, len(digits) + 1)]
    return "".join(digits)


def cases(rng, rounds):
    """`(region, text)` for every type of every region, changed a little more in each round."""
    entities = [(r, PhoneMetadata.metadata_for_region(r)) for r in sorted(pn.SUPPORTED_REGIONS)]
    entities += [("", PhoneMetadata.metadata_for_nongeo_region(c)) for c in sorted(pn.COUNTRY_CODES_FOR_NON_GEO_REGIONS)]
    for region, data in entities:
        for name in ["fixed_line", "mobile", "toll_free", "premium_rate", "shared_cost", "voip", "personal_number",
                     "pager", "uan", "voicemail"]:
            desc = getattr(data, name)
            if desc is None or not desc.example_number:
                continue
            plain = desc.example_number
            number = pn.parse(f"+{data.country_code}{plain}")
            yield region, pn.format_number(number, rng.randrange(1, 4) if region else 1)
            for _ in range(rounds):
                changed = change_digits(rng, plain)
                abroad = rng.choice(["", region]) if region else ""
                yield abroad, f"+{data.country_code} {changed}"
                if region:
                    yield region, rng.choice(["", data.national_prefix or "", str(data.country_code)]) + changed
                yield abroad, write_oddly(rng, region, pn.format_number(number, rng.randrange(1, 4) if abroad else 1))
        yield region, "".join(rng.choices("0123456789", k=rng.randrange(1, 19)))


HEADER = """// Written by tools/oracle.py with the Python package phonenumbers {version}. Do not edit.
//
// The rows hold `region|text|error`, or `region|text|country code|national significant number|
// extension|type and possibility|region of the number|international|national|RFC 3966`, where the
// international form comes without its `+code `, a blank national form equals it, and a blank RFC 3966
// form is that with hyphens for spaces. In the text, `\\n` is a line feed, `\\p` a bar, `\\z` U+200B,
// `\\h` U+00A0 and `\\i` U+3000.
namespace phonenumber

priv const ORACLE_VERSION: str = "v{version}"

"""


def main():
    rng = random.Random(1)
    rows = list(dict.fromkeys(answer(region, text)[0] for region, text in cases(rng, 1)))
    text = "\n".join(rows)
    assert '"#' not in text and "\r" not in text
    target = pathlib.Path(__file__).resolve().parent.parent / "oracle_tests.blood"
    out = HEADER.format(version=pn.__version__) + f'priv const ORACLE: str = r#"{text}"#\n'
    target.write_text(out, encoding="utf-8", newline="\n")
    print(f"{target.name}: {len(rows)} rows, {len(out)} bytes")


if __name__ == "__main__":
    main()
