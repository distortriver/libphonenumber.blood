"""Writes metadata.blood and testing_metadata_tests.blood from libphonenumber's XML.

    python tools/generate.py v9.0.46            downloads the two files at that tag
    python tools/generate.py v9.0.46 FOLDER     reads them from FOLDER instead

Standard library only. The table layout is described in table.blood.
"""

import pathlib
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

SOURCE = "https://raw.githubusercontent.com/google/libphonenumber/{}/resources/{}"
# The order in which upstream tests a number's type; FIXED_LINE and MOBILE come last.
TYPES = ["premiumRate", "tollFree", "sharedCost", "voip", "personalNumber", "pager",
         "uan", "voicemail", "fixedLine", "mobile"]
LENGTHS = "0123456789abcdefgh"
# The whole regular expression syntax that pattern.blood understands ("~" is a plain character).
SYNTAX = re.compile(r"(\\d|[\d~]|\[[\d-]+\]|\(\?:|\(|\)|\||\$|\{\d+(,\d+)?\}|\?)*")


def pattern(text, capturing=False):
    text = re.sub(r"\s", "", text or "")
    if not SYNTAX.fullmatch(text) or "){" in text:
        raise ValueError("pattern.blood cannot match " + text)
    if not capturing:
        return re.sub(r"\((?!\?)", "(?:", text)
    if re.search(r"\((?!\?)[^)]*\((?!\?)", re.sub(r"\(\?:[^()]*\)", "", text)):
        raise ValueError("pattern.blood does not record nested groups: " + text)
    return text


def lengths(elements, attribute):
    found = set()
    for element in elements:
        for part in filter(None, re.split(r",(?![^\[]*\])", element.get(attribute, ""))):
            low, _, high = part.strip("[]").partition("-")
            found.update(range(int(low), int(high or low) + 1))
    return found


def number_type(tag, element, own):
    """`lengths!local-only lengths!example!pattern`"""
    national, local = lengths(own, "national"), lengths(own, "localOnly")
    show = lambda values: "".join(LENGTHS[n] for n in sorted(values))
    return "!".join([show(national), show(local - national), element.findtext("exampleNumber") or "",
                     pattern(element.findtext("nationalNumberPattern"))])


def formats(territory, national_prefix):
    """One `pattern!leading digits!national format!international format` per numberFormat."""
    elements = territory.findall("availableFormats/numberFormat")
    international = [e.findtext("intlFormat") for e in elements]
    if all(f == "NA" for f in international):
        international = [None] * len(elements)
    for element, intl in zip(elements, international):
        plain = element.findtext("format")
        rule = element.get("nationalPrefixFormattingRule",
                           territory.get("nationalPrefixFormattingRule", ""))
        rule = rule.replace("$NP", national_prefix, 1).replace("$FG", "$1", 1)
        # The rule replaces the first group in the format, and its $1 stands for that group.
        national = re.sub(r"\$\d", lambda m: rule.replace("$1", m[0]), plain, count=1) if rule else plain
        intl = intl or plain
        leading = [pattern(e.text) for e in element.findall("leadingDigits")]
        yield "!".join([pattern(element.get("pattern"), capturing=True), leading[-1] if leading else "", national,
                        "" if intl == national else intl])


def record(territory):
    national_prefix = territory.get("nationalPrefix", "")
    fields = [
        territory.get("id"),
        pattern(territory.get("internationalPrefix")),
        pattern(territory.get("nationalPrefixForParsing", national_prefix), capturing=True),
        re.sub(r"\s", "", territory.get("nationalPrefixTransformRule", "")),
        pattern(territory.get("leadingDigits")),
        territory.get("preferredExtnPrefix", ""),
    ]
    found = [(tag, territory.find(tag)) for tag in TYPES]
    every = [p for tag, e in found if e is not None for p in e.findall("possibleLengths")]
    fields.append(number_type("generalDesc", territory.find("generalDesc"), every))
    fields += [number_type(tag, e, e.findall("possibleLengths")) if e is not None else "" for tag, e in found]
    fields += formats(territory, national_prefix)
    if any(re.search(r'[;"\n]', f) or f.count("!") not in (0, 3) for f in fields):
        raise ValueError("a separator inside the data of " + territory.get("id"))
    return ";".join(fields)


def table(xml):
    territories = ET.fromstring(xml).find("territories")
    # sorted() is stable: regions that share a calling code stay in file order, main one first.
    ordered = sorted(territories, key=lambda t: (int(t.get("countryCode")), t.get("mainCountryForCode") != "true"))
    records = [record(t) for t in ordered]
    offset, index = 15 * len(records), []
    for territory, line in zip(ordered, records):
        index.append(f'{territory.get("id"):3} {int(territory.get("countryCode")):03} {offset:06}\n')
        offset += len(line) + 1
    text = "".join(index) + "\n".join(records) + "\n"
    if not text.isascii():
        raise ValueError("the metadata is no longer plain ASCII")
    return text


HEADER = """// Written by tools/generate.py from libphonenumber {tag}, resources/{name}. Do not edit.
//
// Copyright (C) 2009 The Libphonenumber Authors
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
namespace phonenumber

"""


def main():
    if not 2 <= len(sys.argv) <= 3:
        sys.exit(__doc__)
    tag, package = sys.argv[1], pathlib.Path(__file__).resolve().parent.parent
    for name, target, const in [
        ("PhoneNumberMetadata.xml", "metadata.blood", "METADATA"),
        ("PhoneNumberMetadataForTesting.xml", "testing_metadata_tests.blood", "TESTING_METADATA"),
    ]:
        if len(sys.argv) == 3:
            xml = (pathlib.Path(sys.argv[2]) / name).read_bytes()
        else:
            with urllib.request.urlopen(SOURCE.format(tag, name)) as reply:
                xml = reply.read()
        out = HEADER.format(tag=tag, name=name)
        if const == "METADATA":
            out += f'/// The libphonenumber release this package\'s metadata comes from.\npub const METADATA_VERSION: str = "{tag}"\n\n'
        text = table(xml)
        out += f'priv const {const}: str = r"{text}"\n'
        (package / target).write_text(out, encoding="utf-8", newline="\n")
        print(f"{target}: {len(text)} bytes of metadata")


main()
