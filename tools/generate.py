"""Writes tables.blood and vectors_tests.blood from the index files of the Encoding Standard.

    python tools/generate.py INDEX_DIR [--download]

INDEX_DIR holds index-*.txt and encodings.json; --download fetches the missing ones from
https://encoding.spec.whatwg.org/. Nothing outside the Python standard library is needed.

The packed format, read by table.blood. An index is a list of code points by pointer, 0 where
there is none. It becomes a string of symbols, `prev` being the last code point:

    gap N    N empty places             run N    the N code points after prev
    plus N   prev + 1 + N               minus N  prev + 1 - N

N is written as the position of its top bit and the bits below it. Kind and position make a
symbol with a canonical Huffman code of its table, the rest goes as it is. The stream starts with
the length of the list (16 bits) and the 76 code lengths (4 bits each), and is stored 13 bits at a
time, high bits first, as two digits of base 91.
"""
import collections
import heapq
import json
import pathlib
import sys
import urllib.request

import whatwg

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://encoding.spec.whatwg.org/"
CLASSES = 19
# In menu order, by the names of the standard. The labels are written in this order.
ENCODINGS = ["UTF-8", "UTF-16LE", "UTF-16BE", "windows-1252", "ISO-8859-15", "windows-1250", "ISO-8859-2",
             "windows-1251", "KOI8-R", "IBM866", "windows-1253", "windows-1254", "windows-1255",
             "windows-1256", "windows-1257", "windows-1258", "windows-874", "macintosh", "Shift_JIS",
             "EUC-JP", "GBK", "gb18030", "Big5", "EUC-KR"]
VARIANTS = dict(zip(ENCODINGS[3:], [
    "Windows1252", "Iso8859_15", "Windows1250", "Iso8859_2", "Windows1251", "Koi8R", "Ibm866",
    "Windows1253", "Windows1254", "Windows1255", "Windows1256", "Windows1257", "Windows1258",
    "Windows874", "Macintosh", "ShiftJis", "EucJp", "Gbk", "Gb18030", "Big5", "EucKr"]))


def symbols(values):
    """(kind, N) for each step; kinds are 0 gap, 1 run, 2 plus, 3 minus."""
    out, prev, i = [], 0, 0
    while i < len(values):
        j = i
        if values[i] is None:
            while j < len(values) and values[j] is None:
                j += 1
            out.append((0, j - i))
        elif values[i] == prev + 1:
            while j < len(values) and values[j] == prev + 1:
                prev += 1
                j += 1
            out.append((1, j - i))
        else:
            d = values[i] - prev - 1
            out.append((2, d) if d > 0 else (3, -d))
            prev = values[i]
            j += 1
        i = j
    return out


def code_lengths(used):
    freq = collections.Counter(used)
    heap = [(n, s, [s]) for s, n in freq.items()]
    heapq.heapify(heap)
    lengths = [0] * (4 * CLASSES)
    if len(heap) == 1:
        lengths[heap[0][1]] = 1
    order = 4 * CLASSES
    while len(heap) > 1:
        a, b = heapq.heappop(heap), heapq.heappop(heap)
        for s in a[2] + b[2]:
            lengths[s] += 1
        heapq.heappush(heap, (a[0] + b[0], order, a[2] + b[2]))
        order += 1
    assert max(lengths) <= 15
    return lengths


def pack(values):
    steps = [(kind * CLASSES + n.bit_length() - 1, n) for kind, n in symbols(values)]
    lengths = code_lengths([s for s, _ in steps])
    codes, code = {}, 0
    for size in range(1, 16):
        for s, length in enumerate(lengths):
            if length == size:
                codes[s] = format(code, f"0{size}b")
                code += 1
        code <<= 1
    bits = [format(len(values), "016b")] + [format(n, "04b") for n in lengths]
    for s, n in steps:
        bits.append(codes[s] + format(n, "b")[1:])
    bits = "".join(bits)
    bits += "0" * (-len(bits) % 13)
    # 91 characters from `#` to `}`, with others for the two that mean something in a string.
    digit = lambda d: chr(d + 0x23).translate({ord("\\"): "~", ord("$"): "!"})
    return "".join(digit(int(bits[i:i + 13], 2) // 91) + digit(int(bits[i:i + 13], 2) % 91)
                   for i in range(0, len(bits), 13))


def fnv(data, h=0xCBF29CE484222325):
    for b in data:
        h = (h ^ b) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return h


def main():
    folder = pathlib.Path(sys.argv[1])
    download = "--download" in sys.argv
    stamps = {}

    def read(name):
        path = folder / name
        if download and not path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            path.write_bytes(urllib.request.urlopen(SITE + name).read())
        return path.read_text(encoding="utf8")

    def index(name):
        entries, stamp = [], {}
        for line in read(f"index-{name}.txt").split("\n"):
            if line.startswith("#"):
                if ": " in line:
                    key, value = line[1:].strip().split(": ", 1)
                    stamp[key] = value
            elif line.strip():
                pointer, cp = line.split("\t")[:2]
                entries.append((int(pointer), int(cp, 16)))
        stamps[name] = f"{stamp['Date']} {stamp['Identifier']}"
        return entries

    std = whatwg.Standard(index)

    def dense(entries, size=None):
        table = dict(entries)
        return [table.get(p) for p in range(size or max(table) + 1)]

    singles = [cp for n in whatwg.SINGLE for cp in dense(std.single[n], 128)]
    packed = [
        ("SINGLE", "The upper halves of the single-byte encodings, 128 places each.", singles),
        ("JIS0208", "Index jis0208.", dense(std.jis0208)),
        ("JIS0212", "Index jis0212.", dense(std.jis0212)),
        ("GB18030", "Index gb18030.", dense(std.gb)),
        ("GB18030_RANGES", "Index gb18030 ranges: the pointers, then their code points.",
         [p for p, _ in std.ranges] + [c for _, c in std.ranges]),
        ("BIG5", "Index Big5.", dense(std.big5)),
        ("EUC_KR", "Index EUC-KR.", dense(std.euckr)),
    ]
    out = ["/// Generated by tools/generate.py from the index files of the WHATWG Encoding Standard:",
           "/// do not edit. The packed format is described there and read by table.blood.", "///"]
    out += [f"/// index-{n}.txt {s}" for n, s in stamps.items()]
    out += ["namespace textcodec", ""]
    total = 0
    for name, doc, values in packed:
        text = pack(values)
        total += len(text)
        print(f"{name:15} {len(values):6} places {len(text):6} bytes")
        out += [f"/// {doc}", f'const {name}: str = "{text}"', ""]
    print(f"{'total':15} {total:20} bytes")
    names = {e["name"]: e["labels"] for g in json.loads(read("encodings.json")) for e in g["encodings"]}
    labels = "\\n".join(" ".join(names[n]) for n in ENCODINGS)
    out += ["/// The labels of each encoding, a line for each, in the order of `slot`.",
            f'const LABELS: str = "{labels}"', ""]
    (ROOT / "tables.blood").write_text("\n".join(out), encoding="utf8", newline="\n")

    out = ["/// Generated by tools/generate.py with tools/whatwg.py, a plain transcription of the standard:",
           "/// do not edit. Each row has 64-bit FNV-1a hashes of what the standard says.",
           "namespace textcodec", "",
           "/// `text` is of the decoded [[pairs]] and `bytes` of the encoded [[repertoire]].",
           "@derive(Copy)", "struct Vector {", "    enc: Encoding", "    text: u64", "    errors: u64", "    bytes: u64",
           "    held: u64", "}", "", "fn vectors() -> Vec<Vector> {", "    ["]
    pairs = bytes(b for a in range(256) for t in range(256) for b in (a, t, 10))
    for name in whatwg.SINGLE + whatwg.MULTI:
        shown = next(n for n in ENCODINGS if n.lower() == name)
        text, errors = std.decode(name, pairs)
        encode, held, h = std.encoder(name), 0, fnv(b"")
        for cp in range(0x80, 0x30000):
            if 0xD800 <= cp < 0xE000:
                continue
            data = encode(cp)
            if data is not None:
                held += 1
                h = fnv(chr(cp).encode() + data, h)
        out.append(f"        Vector {{ enc: .{VARIANTS[shown]}, text: {fnv(''.join(map(chr, text)).encode())}, "
                   f"errors: {errors}, bytes: {h}, held: {held} }},")
    out += ["    ]", "}", ""]
    three = bytes(b for a in range(0xA0, 256) for t in range(0xA0, 256) for b in (0x8F, a, t, 10))
    four = b"".join(bytes([p // 12600 + 0x81, p % 12600 // 1260 + 0x30, p % 1260 // 10 + 0x81, p % 10 + 0x30])
                    for p in range(0, 126 * 12600, 13))
    for const, doc, name, data in [("THREE", "EUC-JP, [[triples]]", "euc-jp", three),
                                   ("FOUR", "gb18030, [[quads]]", "gb18030", four)]:
        text, errors = std.decode(name, data)
        out += [f"/// {doc}: hash of the text, and errors.",
                f"const {const}: (u64, u64) = ({fnv(''.join(map(chr, text)).encode())}, {errors})", ""]
    (ROOT / "vectors_tests.blood").write_text("\n".join(out), encoding="utf8", newline="\n")


main()
