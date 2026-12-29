# libphonenumber.blood

[![ci](https://github.com/distortriver/libphonenumber.blood/actions/workflows/ci.yml/badge.svg)](https://github.com/distortriver/libphonenumber.blood/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/tag/distortriver/libphonenumber.blood?label=release&color=dc1f3a)](https://github.com/distortriver/libphonenumber.blood/releases)
[![Blood 0.0.25](https://img.shields.io/badge/Blood-0.0.25-dc1f3a)](https://blood-lang.org)
[![license](https://img.shields.io/github/license/distortriver/libphonenumber.blood?color=dc1f3a)](LICENSE)
[![BloodPkg](https://bloodpkg.org/badge/distortriver/libphonenumber.blood.svg)](https://bloodpkg.org/pkg/distortriver/libphonenumber.blood/)

Parse, validate and format phone numbers of every country in [Blood](https://blood-lang.org). A port of Google's
[libphonenumber](https://github.com/google/libphonenumber), with the metadata of **v9.0.46**.

- **The same answers as the original's Python port**, compared on hundreds of thousands of numbers.
- **Pure Blood.** `caps: []`, no dependencies, no FFI, no `unsafe`.
- **Fast and small.** About a microsecond to parse a number, and nothing to load at start-up.

[Install](#install) · [Use](#use) · [API](#api) · [Updating the data](#data) · [Tests](#tests) · [Limits](#limits)

## Install

You need Blood 0.0.25. In your project:

```sh
blood pkg add github:distortriver/libphonenumber.blood@v0.1.0 --name phonenumber
```

## Use

```blood
let n = phonenumber.parse("044 668 18 00", "CH")?   // a region for numbers without a country calling code
n.is_valid()                 // true
n.region_code()              // .Some("CH")
n.kind()                     // .Some(.FixedLine)
n.format(.E164)              // +41446681800
n.format(.International)     // +41 44 668 18 00
n.format(.National)          // 044 668 18 00
n.format(.Rfc3966)           // tel:+41-44-668-18-00
```

A complete program is in [example/main.blood](example/main.blood). In a clone of this repository:

```sh
blood run example.main -- "044 668 18 00" CH
```

## API

| | |
|---|---|
| `parse(text, region_code) -> Number fails { Error }` | Reads national and international forms, `tel:` links, extensions, letters on keys (`1-800-FLOWERS`) and digits of other scripts. `""` as region accepts international numbers only. |
| `Number { country_code, national_number, leading_zeros, extension }` | Plain data, comparable with `==`. |
| `n.is_valid()`, `n.is_valid_for(region_code)` | Whether it fits the numbering plan. |
| `n.is_possible()`, `n.possibility()`, `n.possibility_for(kind)` | Whether its length exists, and if not, why: `TooShort`, `TooLong`, `InvalidLength`, `InvalidCountryCode`. |
| `n.region_code()`, `n.kind()` | Where it belongs, and what it is: `FixedLine`, `Mobile`, `TollFree` and eight more. |
| `n.format(format)`, `n.national_significant_number()` | `E164`, `International`, `National` or `Rfc3966`. |
| `n.match_number(other)`, `n.match_text(text)`, `match_texts(a, b)` | `Exact`, `Nsn` (one has no country calling code), `ShortNsn` (one is the end of the other) or `None`. |
| `example(region_code, kind)`, `example_non_geographic(country_code)` | A valid number to show or test with. |
| `region_codes()`, `country_codes()`, `country_code_for(region_code)`, `region_codes_for(country_code)` | What is known. |

`Error` is `InvalidCountryCode`, `NotANumber`, `TooShort`, `TooShortAfterInternationalPrefix` or `TooLong`.
`parse` accepts more than valid numbers, so call `is_valid` before you store one. A valid number formatted
as E.164 parses back to the same number, without its extension.

## Data

`metadata.blood` is one text constant of 144 KB that is read in place: nothing is parsed or allocated at
start-up, and a call looks only at the regions it needs. To move to another release of libphonenumber
(Python 3, standard library only):

```sh
python tools/generate.py v9.0.46
```

The tests then want answers of the same version: `pip install phonenumbers==9.0.46` and
`python tools/oracle.py`.

### Why not `pkg/regex`

The metadata has 1,862 different regular expressions, but they use a small part of the syntax.
`pattern.blood` interprets them straight from the table in about 180 lines. Measured with Blood 0.0.22 on
Windows, in release builds that match the 1,140 patterns with an example number:

| | `pattern.blood` | `pkg/regex` |
|---|---|---|
| Executable | 260 KB | 1,014 KB |
| First build | 2.3 s | 5.6 s |
| Rebuild | 1.1 s | 1.7 s |
| Compiling a pattern | none | 17 µs and 58 KB allocated |
| Matching | 0.10 µs, no allocation | 0.08 µs |

A compiled pattern is slightly faster, but it takes several hundred matches to win back its compilation, and
compiling these patterns allocated 65 MB in all.

A program that only prints a line is 96 KB, and the example above is 337 KB. For nine numbers from different
countries, `parse` took 0.6 to 2.3 µs, `is_valid` 0.3 to 6 µs and `format` 0.2 to 1.6 µs.

## Tests

`blood test` runs offline:

- **Against the Python port** (`phonenumbers` 9.0.46): 4,783 numbers over every region and type, valid,
  invalid and oddly written. Parsing, possibility, validity, type, region and all four formats are the same
  for all of them.
- **Upstream's own cases**: the parts of `PhoneNumberUtilTest` that cover this API. Like the original they
  run on libphonenumber's made-up testing metadata, so they check the code and not the real data.
- **Properties**: random text and extreme numbers never trap, and valid numbers survive a round trip.

## Limits

- Valid means that a number fits the numbering plan, not that it is in use.
- Region codes are upper case: `US`, not `us`. An unknown one counts as no region.
- Text of more than 250 characters is refused, not searched. To find numbers in a longer text, cut it first.
- Digits of other scripts are those of Unicode 15.1.
- Symbols after a number are ignored, as in the original, but combining marks and letters newer than
  Unicode 15.1 make the text `NotANumber` there. This is the only known difference in the results.
- An extension is kept as it was written, digits of other scripts included.
- Blood is pre-alpha and breaks compatibility between releases.
- Not ported: formatting while typing (it needs more metadata and a formatter of its own), dialling from
  another country or from a mobile, carrier codes, custom formats, keeping the raw input, finding numbers in
  text, short numbers such as 112, and the geocoding, carrier and time zone data.

More for Blood: [telegram-bot.blood](https://github.com/distortriver/telegram-bot.blood), Telegram bots · [html-sanitizer.blood](https://github.com/distortriver/html-sanitizer.blood), cleaning untrusted HTML.

## License

[Apache 2.0](LICENSE), like libphonenumber. [NOTICE](NOTICE) says what comes from it. Not affiliated with Google.
