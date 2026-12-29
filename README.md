<p align="center"><img src=".github/header.svg" alt="blood-textcodec: Text encodings: detect, decode and encode back" width="100%"></p>

# blood-textcodec

[![BloodPkg](https://bloodpkg.org/badge/msalexms/blood-textcodec.svg)](https://bloodpkg.org/pkg/msalexms/blood-textcodec/)

[![CI](https://github.com/msalexms/blood-textcodec/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/msalexms/blood-textcodec/actions/workflows/test.yml) [![Release](https://img.shields.io/github/v/release/msalexms/blood-textcodec?color=d3202f)](https://github.com/msalexms/blood-textcodec/releases) ![Blood 0.0.23](https://img.shields.io/badge/Blood-0.0.23-d3202f) ![Platforms](https://img.shields.io/badge/platform-Linux%20%7C%20Windows-grey) [![Licence: MIT](https://img.shields.io/badge/licence-MIT-grey)](LICENSE)

**Text encodings for Blood, made for editors.**

Tell the encoding of a file from its bytes, decode it to text, and encode it back with the byte order mark it had. A character that the encoding can't hold is an error that says which one and where. It has no dependencies and does no I/O.

## Features

- UTF-8, UTF-16 and 21 legacy encodings, with the tables and algorithms of the WHATWG Encoding Standard.
- Detection by byte order mark, by the zeros of UTF-16 and by valid UTF-8, with windows-1252 as the last resort.
- Decoding counts the invalid parts and says where the first one is.
- A streaming decoder: feed a file in parts of any size, cut anywhere.
- Names, labels and a menu list with the languages each encoding is for.
- 82 KB of packed tables for everything, unpacked only for the encoding in use.

## Install

Requires Blood 0.0.23. With Blood 0.0.19, use [`v0.1.0`](https://github.com/msalexms/blood-textcodec/tree/v0.1.0). Blood is pre-alpha, so expect this library to change with it.

In your `package.blood`:

```blood
deps: [
    Dep { name: "textcodec", source: .Git { url: "https://github.com/msalexms/blood-textcodec", tag: "v0.1.1" } }
]
```

Then run `blood pkg lock`.

## Quick start

```blood
/// `file` with its tabs as spaces, in the encoding it was in.
fn untab(file: [u8]) -> Vec<u8> fails { textcodec.Unencodable } {
    let encoding = textcodec.detect(file)
    let opened = textcodec.decode(file, encoding)
    if opened.had_errors() {
        // Some bytes didn't decode: saving would not give them back.
    }
    textcodec.encode(opened.text.replace("\t", "    "), encoding)?
}
```

If the text has something the encoding lacks, `message()` of the failure reads

```text
ISO-8859-2 can't hold "π" (U+03C0), at line 1, column 14
```

## Guide

### Encodings

| Encodings | Languages |
| --- | --- |
| UTF-8, UTF-8 BOM, UTF-16 LE, UTF-16 BE | Unicode |
| windows-1252, ISO-8859-15 | Western |
| windows-1250, ISO-8859-2 | Central European |
| windows-1251, KOI8-R, IBM866 | Cyrillic |
| windows-1253, windows-1254, windows-1255, windows-1256 | Greek, Turkish, Hebrew, Arabic |
| windows-1257, windows-1258, windows-874 | Baltic, Vietnamese, Thai |
| macintosh | Mac Roman |
| Shift_JIS, EUC-JP | Japanese |
| GBK, gb18030 | Simplified Chinese |
| Big5 | Traditional Chinese |
| EUC-KR | Korean |

UTF-8 and UTF-16 carry `bom`: whether the file starts with a byte order mark. Decoding drops it and encoding writes it.

### Files in parts

```blood
let decoder = textcodec.Decoder.new(encoding)
for part in parts {
    show(decoder.feed(part))
}
show(decoder.finish())
```

`finish` matters: it reports a file that ends inside a character.

### Encoding many times

`encode` unpacks the tables each time. Keep an `Encoder` instead to ask `can_encode` as the user types, to list every character that is missing with `unencodable`, or to encode text in parts with `append`.

## API

| API | What it does |
| --- | --- |
| `detect(bytes)` | The `Encoding` of a file, from all of it or its first bytes |
| `looks_binary(bytes)` | Whether there is a zero in the first 8192 bytes and they are not UTF-16 |
| `decode(bytes, encoding)` | `Decoded`: `text`, `errors`, `first_error` (a byte offset) and `had_errors()` |
| `encode(text, encoding)` | The bytes, or fails with `Unencodable` |
| `Unencodable` | `encoding`, `scalar`, `at` (bytes), `line`, `column` and `message()` |
| `choices()` | The encodings for a menu, in order |
| `from_label(label)` | The `Encoding` of a label such as `latin1` or `cp1251` |
| `Encoding.name`, `title`, `languages`, `description`, `labels` | `UTF-16LE`; `UTF-16 LE`; `Unicode`; `UTF-16 LE  ·  Unicode`; every label |
| `Encoding.bom`, `with_bom` | The bytes of the mark; the same encoding with or without it |
| `Decoder.new`, `feed`, `finish`, `reset` | Decoding in parts; `reset` starts another file with the same tables |
| `Decoder.errors`, `first_error`, `encoding` | What has happened so far |
| `Encoder.new`, `encode`, `append`, `can_encode`, `encoding` | Encoding; `append` writes no byte order mark |
| `Encoder.unencodable(text, max)` | The first characters that the encoding lacks |
| `Encoder.substitutions(text, max)` | The first characters that the standard writes as another one |

## Standards

| Document | What is covered |
| --- | --- |
| [WHATWG Encoding Standard](https://encoding.spec.whatwg.org/) | the decoders, encoders, indexes and labels of the 24 encodings above |
| [Unicode](https://www.unicode.org/versions/latest/), "Best Practices for Using U+FFFD" | one U+FFFD for each maximal invalid part of UTF-8, as the Encoding Standard asks |

Where the standard itself doesn't give the same back:

- Shift_JIS and EUC-JP write `¥` as the byte of `\`, `‾` as that of `~`, and `−` as `－`. GBK and gb18030 write 18 private use characters as the ones that replaced them in GB18030-2022. These are not errors; `substitutions` finds them.
- Some characters have more than one place: hundreds in Shift_JIS and EUC-JP, 100 in Big5, `€` in GBK and the wide space in GBK and gb18030. They are always written in the same one, so a file that used another decodes well but is saved with different bytes.
- EUC-JP reads JIS X 0212, and Big5 the Hong Kong characters with leading bytes under 0xA1, but neither writes them: they are `Unencodable`.
- gb18030 holds all of Unicode but U+E5E5.

Not covered:

- The other encodings of the standard: ISO-2022-JP, the rest of ISO-8859, KOI8-U, x-mac-cyrillic, `replacement` and `x-user-defined`. `from_label` gives `.None` for them.
- The `decode` hook of the standard, where a byte order mark overrules the encoding asked for. Here you choose: call `detect` first.
- HTML's character references (`&#960;`) for what can't be encoded: it is always an error.

## Limits

- `detect` never says one of the other legacy encodings: telling windows-1251 from windows-1252 takes statistics, so let the user choose from `choices()`.
- As the bytes may be a sample, `detect` takes a character cut by the end for UTF-8. A complete windows-1252 file whose only accented letter is its last byte is also taken so; `had_errors()` tells when you decode it.
- UTF-16 without a byte order mark is only told if most of it is ASCII and there are at least 8 bytes.
- Line endings are left as they are.

## Size and speed

The tables are 82,002 bytes of text in the source and in the program. A Windows program that uses the whole library went from 83 to 202 KB.

Unpacking takes under 1 ms for the largest table. On a desktop PC, 10 MB take 1 to 3 ms in UTF-8, 11 to 23 ms in the legacy encodings (mostly ASCII text), and 36 (encode) and 128 ms (decode) in UTF-16.

## Development

```sh
blood test
```

`tables.blood` and `vectors_tests.blood` are generated from the index files of the standard, with nothing but Python:

```sh
python tools/generate.py indexes --download
```

The tests compare every pair of bytes and every character up to U+2FFFF, in every legacy encoding, with hashes from `tools/whatwg.py`, a separate transcription of the standard. Those hashes were also checked against `encoding_rs` 0.8.44.

## Related

- [blood-editor](https://github.com/msalexms/blood-editor): the headless core of a code editor.
- [blood-highlight](https://github.com/msalexms/blood-highlight): line-based syntax highlighting.
- [blood-filesearch](https://github.com/msalexms/blood-filesearch): search in files too big to load.

## Licence

MIT, see [LICENSE](LICENSE). The tables come from the index files of the [WHATWG Encoding Standard](https://encoding.spec.whatwg.org/), under the BSD 3-Clause licence: see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
