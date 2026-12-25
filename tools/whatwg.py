"""A plain transcription of the decoders and encoders of the WHATWG Encoding Standard.

It exists to generate the test vectors: it is written straight from the text of the standard,
with dictionaries and no packing, so that it shares nothing with the library it checks.
"""

SINGLE = """windows-1252 iso-8859-15 windows-1250 iso-8859-2 windows-1251 koi8-r ibm866 windows-1253
windows-1254 windows-1255 windows-1256 windows-1257 windows-1258 windows-874 macintosh""".split()
MULTI = ["shift_jis", "euc-jp", "gbk", "gb18030", "big5", "euc-kr"]
ERROR = 0xFFFD

GB_SIDE = {
    0xE78D: b"\xA6\xD9", 0xE78E: b"\xA6\xDA", 0xE78F: b"\xA6\xDB", 0xE790: b"\xA6\xDC",
    0xE791: b"\xA6\xDD", 0xE792: b"\xA6\xDE", 0xE793: b"\xA6\xDF", 0xE794: b"\xA6\xEC",
    0xE795: b"\xA6\xED", 0xE796: b"\xA6\xF3", 0xE81E: b"\xFE\x59", 0xE826: b"\xFE\x61",
    0xE82B: b"\xFE\x66", 0xE82C: b"\xFE\x67", 0xE832: b"\xFE\x6D", 0xE843: b"\xFE\x7E",
    0xE854: b"\xFE\x90", 0xE864: b"\xFE\xA0",
}
BIG5_PAIRS = {1133: [0xCA, 0x304], 1135: [0xCA, 0x30C], 1164: [0xEA, 0x304], 1166: [0xEA, 0x30C]}


class Standard:
    def __init__(self, index):
        """index(name) gives the entries of an index as a list of (pointer, code point)."""
        self.single = {n: index(n) for n in SINGLE}
        self.jis0208, self.jis0212 = index("jis0208"), index("jis0212")
        self.gb, self.ranges = index("gb18030"), index("gb18030-ranges")
        self.big5, self.euckr = index("big5"), index("euc-kr")

    def range_code_point(self, pointer):
        if 39419 < pointer < 189000 or pointer > 1237575:
            return None
        if pointer == 7457:
            return 0xE7C7
        offset, base = [r for r in self.ranges if r[0] <= pointer][-1]
        return base + pointer - offset

    def range_pointer(self, cp):
        if cp == 0xE7C7:
            return 7457
        pointer, offset = [r for r in self.ranges if r[1] <= cp][-1]
        return pointer + cp - offset

    def decode(self, name, data):
        """The code points of data, U+FFFD for each error, and how many errors there were."""
        out, errors = [], 0
        for cp in self.steps(name, data):
            if cp is None:
                errors += 1
                cp = ERROR
            out.append(cp)
        return out, errors

    def steps(self, name, data):
        """Each decoder as a walk over the bytes: yields a code point, or None for an error."""
        ascii_or = lambda b: b < 0x80
        i, n = 0, len(data)
        if name in self.single:
            table = dict(self.single[name])
            for b in data:
                yield b if b < 0x80 else table.get(b - 0x80)
            return
        table = dict({"shift_jis": self.jis0208, "euc-jp": self.jis0208, "gbk": self.gb,
                      "gb18030": self.gb, "big5": self.big5, "euc-kr": self.euckr}[name])
        extra = dict(self.jis0212)
        while i < n:
            b = data[i]
            i += 1
            if ascii_or(b):
                yield b
                continue
            if name == "shift_jis":
                if b == 0x80:
                    yield b
                    continue
                if 0xA1 <= b <= 0xDF:
                    yield 0xFF61 - 0xA1 + b
                    continue
                lead = 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xFC
            elif name == "euc-jp":
                lead = b in (0x8E, 0x8F) or 0xA1 <= b <= 0xFE
            else:
                if b == 0x80 and name in ("gbk", "gb18030"):
                    yield 0x20AC
                    continue
                lead = 0x81 <= b <= 0xFE
            if not lead or i == n:
                yield None
                continue
            t = data[i]
            i += 1
            cp = None
            if name == "shift_jis":
                if 0x40 <= t <= 0x7E or 0x80 <= t <= 0xFC:
                    p = (b - (0x81 if b < 0xA0 else 0xC1)) * 188 + t - (0x40 if t < 0x7F else 0x41)
                    cp = 0xE000 - 8836 + p if 8836 <= p <= 10715 else table.get(p)
            elif name == "euc-jp":
                if b == 0x8E and 0xA1 <= t <= 0xDF:
                    cp = 0xFF61 - 0xA1 + t
                elif b == 0x8F and 0xA1 <= t <= 0xFE:
                    if i == n:
                        yield None
                        continue
                    b, t = t, data[i]
                    i += 1
                    if 0xA1 <= t <= 0xFE:
                        cp = extra.get((b - 0xA1) * 94 + t - 0xA1)
                elif 0xA1 <= b and 0xA1 <= t <= 0xFE:
                    cp = table.get((b - 0xA1) * 94 + t - 0xA1)
            elif name == "big5":
                if 0x40 <= t <= 0x7E or 0xA1 <= t <= 0xFE:
                    p = (b - 0x81) * 157 + t - (0x40 if t < 0x7F else 0x62)
                    if p in BIG5_PAIRS:
                        yield from BIG5_PAIRS[p]
                        continue
                    cp = table.get(p)
            elif name == "euc-kr":
                if 0x41 <= t <= 0xFE:
                    cp = table.get((b - 0x81) * 190 + t - 0x41)
            else:
                if 0x30 <= t <= 0x39:
                    if i == n:
                        yield None
                        continue
                    if not 0x81 <= data[i] <= 0xFE:
                        i -= 1
                        yield None
                        continue
                    if i + 1 == n:
                        yield None
                        return
                    if not 0x30 <= data[i + 1] <= 0x39:
                        i -= 1
                        yield None
                        continue
                    yield self.range_code_point((b - 0x81) * 12600 + (t - 0x30) * 1260
                                                + (data[i] - 0x81) * 10 + data[i + 1] - 0x30)
                    i += 2
                    continue
                if 0x40 <= t <= 0x7E or 0x80 <= t <= 0xFE:
                    cp = table.get((b - 0x81) * 190 + t - (0x40 if t < 0x7F else 0x41))
            if cp is None and t < 0x80:
                i -= 1
            yield cp

    def encoder(self, name):
        """A function from a code point to its bytes, or None for what the encoding can't hold."""
        def first(entries):
            d = {}
            for p, c in entries:
                d.setdefault(c, p)
            return d

        if name in self.single:
            back = first(self.single[name])
            return lambda c: bytes([c]) if c < 0x80 else bytes([back[c] + 0x80]) if c in back else None
        if name in ("gbk", "gb18030"):
            back = first(self.gb)

            def gb(c):
                if c < 0x80:
                    return bytes([c])
                if c == 0xE5E5:
                    return None
                if name == "gbk" and c == 0x20AC:
                    return b"\x80"
                if c in GB_SIDE:
                    return GB_SIDE[c]
                if c in back:
                    a, t = divmod(back[c], 190)
                    return bytes([a + 0x81, t + (0x40 if t < 0x3F else 0x41)])
                if name == "gbk":
                    return None
                p = self.range_pointer(c)
                return bytes([p // 12600 + 0x81, p % 12600 // 1260 + 0x30, p % 1260 // 10 + 0x81, p % 10 + 0x30])
            return gb
        if name == "big5":
            entries = [e for e in self.big5 if e[0] >= (0xA1 - 0x81) * 157]
            back = first(entries)
            for p, c in entries:
                if c in (0x2550, 0x255E, 0x2561, 0x256A, 0x5341, 0x5345):
                    back[c] = p

            def big5(c):
                if c < 0x80:
                    return bytes([c])
                if c not in back:
                    return None
                a, t = divmod(back[c], 157)
                return bytes([a + 0x81, t + (0x40 if t < 0x3F else 0x62)])
            return big5
        if name == "euc-kr":
            back = first(self.euckr)
            return lambda c: bytes([c]) if c < 0x80 else (
                bytes([back[c] // 190 + 0x81, back[c] % 190 + 0x41]) if c in back else None)
        sjis = name == "shift_jis"
        back = first([e for e in self.jis0208 if not (sjis and 8272 <= e[0] <= 8835)])

        def japanese(c):
            if c < 0x80 or (sjis and c == 0x80):
                return bytes([c])
            if c == 0xA5:
                return b"\x5C"
            if c == 0x203E:
                return b"\x7E"
            if 0xFF61 <= c <= 0xFF9F:
                half = bytes([c - 0xFF61 + 0xA1])
                return half if sjis else b"\x8E" + half
            if c == 0x2212:
                c = 0xFF0D
            if c not in back:
                return None
            if sjis:
                a, t = divmod(back[c], 188)
                return bytes([a + (0x81 if a < 0x1F else 0xC1), t + (0x40 if t < 0x3F else 0x41)])
            return bytes([back[c] // 94 + 0xA1, back[c] % 94 + 0xA1])
        return japanese
