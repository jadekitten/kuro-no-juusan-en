"""PlayStation MDEC still pictures (.BS, version 2): decode to RGB and encode back."""
import struct
import numpy as np

# MPEG-1 AC codes: (run, level) -> bits, without the sign bit
_T = """0,1 11|1,1 011|0,2 0100|2,1 0101|0,3 00101|4,1 00110|3,1 00111|7,1 000100|6,1 000101|1,2 000110|5,1 000111
2,2 0000100|9,1 0000101|0,4 0000110|8,1 0000111|13,1 00100000|0,6 00100001|12,1 00100010|11,1 00100011
3,2 00100100|1,3 00100101|0,5 00100110|10,1 00100111|16,1 0000001000|5,2 0000001001|0,7 0000001010|2,3 0000001011
1,4 0000001100|15,1 0000001101|14,1 0000001110|4,2 0000001111
0,11 000000010000|8,2 000000010001|4,3 000000010010|0,10 000000010011|2,4 000000010100|7,2 000000010101
21,1 000000010110|20,1 000000010111|0,9 000000011000|19,1 000000011001|18,1 000000011010|1,5 000000011011
3,3 000000011100|0,8 000000011101|6,2 000000011110|17,1 000000011111
10,2 0000000010000|9,2 0000000010001|5,3 0000000010010|3,4 0000000010011|2,5 0000000010100|1,7 0000000010101
1,6 0000000010110|0,15 0000000010111|0,14 0000000011000|0,13 0000000011001|0,12 0000000011010|26,1 0000000011011
25,1 0000000011100|24,1 0000000011101|23,1 0000000011110|22,1 0000000011111
0,31 00000000010000|0,30 00000000010001|0,29 00000000010010|0,28 00000000010011|0,27 00000000010100|0,26 00000000010101
0,25 00000000010110|0,24 00000000010111|0,23 00000000011000|0,22 00000000011001|0,21 00000000011010|0,20 00000000011011
0,19 00000000011100|0,18 00000000011101|0,17 00000000011110|0,16 00000000011111
0,40 000000000010000|0,39 000000000010001|0,38 000000000010010|0,37 000000000010011|0,36 000000000010100
0,35 000000000010101|0,34 000000000010110|0,33 000000000010111|0,32 000000000011000|1,14 000000000011001
1,13 000000000011010|1,12 000000000011011|1,11 000000000011100|1,10 000000000011101|1,9 000000000011110|1,8 000000000011111
1,18 0000000000010000|1,17 0000000000010001|1,16 0000000000010010|1,15 0000000000010011|6,3 0000000000010100
16,2 0000000000010101|15,2 0000000000010110|14,2 0000000000010111|13,2 0000000000011000|12,2 0000000000011001
11,2 0000000000011010|31,1 0000000000011011|30,1 0000000000011100|29,1 0000000000011101|28,1 0000000000011110|27,1 0000000000011111"""
AC = {}
for part in _T.replace("\n", "|").split("|"):
    k, b = part.split(" ")
    AC[tuple(map(int, k.split(",")))] = b
assert len(AC) == 111 and len(set(AC.values())) == 111
DEC = {b: k for k, b in AC.items()}
EOB, ESC = "10", "000001"

ZZ = sorted(range(64), key=lambda i: (i // 8 + i % 8, (i // 8 if (i // 8 + i % 8) % 2 else i % 8)))
QT = np.array([2, 16, 19, 22, 26, 27, 29, 34, 16, 16, 22, 24, 27, 29, 34, 37, 19, 22, 26, 27, 29, 34, 34, 38,
               22, 22, 26, 27, 29, 34, 37, 40, 22, 26, 27, 29, 32, 35, 40, 48, 26, 27, 29, 32, 35, 40, 48, 58,
               26, 27, 29, 34, 38, 46, 56, 69, 27, 29, 35, 38, 46, 56, 69, 83], float).reshape(8, 8)
_C = np.array([[np.sqrt((1 if u == 0 else 2) / 8) * np.cos((2 * x + 1) * u * np.pi / 16) for x in range(8)] for u in range(8)])


def decode(data, w=320, h=240):
    """Returns (RGB uint8 array, qscale, bytes used)."""
    n, magic, q, ver = struct.unpack_from("<4H", data)
    assert magic == 0x3800 and ver == 2, (hex(magic), ver)
    bits = "".join(f"{x:016b}" for x in struct.unpack_from(f"<{(len(data) - 8) // 2}H", data, 8))
    p, codes = 0, 0
    out = np.zeros((h, w, 3))
    scale = QT * q / 8
    for mx in range(w // 16):
        for my in range(h // 16):
            blk = []
            for _ in range(6):
                c = np.zeros(64)
                dc = int(bits[p:p + 10], 2); p += 10; codes += 1
                c[0] = (dc - 1024 if dc > 511 else dc) * 2
                i = 0
                while True:
                    if bits.startswith(EOB, p):
                        p += 2; codes += 1; break
                    if bits.startswith(ESC, p):
                        run = int(bits[p + 6:p + 12], 2); lv = int(bits[p + 12:p + 22], 2); p += 22
                        lv = lv - 1024 if lv > 511 else lv
                    else:
                        for L in range(2, 17):
                            k = DEC.get(bits[p:p + L])
                            if k: break
                        else: raise ValueError(f"bad code at bit {p}, block {mx},{my}")
                        run, lv = k; lv = -lv if bits[p + L] == "1" else lv; p += L + 1
                    codes += 1; i += run + 1
                    z = ZZ[i]; c[z] = lv * scale.flat[z]
                blk.append(_C.T @ c.reshape(8, 8) @ _C)
            cr, cb = (np.kron(b, np.ones((2, 2))) for b in blk[:2])
            y = np.block([[blk[2], blk[3]], [blk[4], blk[5]]])
            out[my * 16:my * 16 + 16, mx * 16:mx * 16 + 16] = np.stack(
                [y + 1.402 * cr, y - 0.3437 * cb - 0.7143 * cr, y + 1.772 * cb], -1) + 128
    return np.clip(np.rint(out), 0, 255).astype(np.uint8), q, 8 + (p + 15) // 16 * 2, codes, n


# ---------------------------------------------------------------- encoder
def _blocks(rgb):
    """RGB (float or uint8) -> array [mbx][mby][6] of 8x8 DCT coefficients (Cr, Cb, Y1..Y4)."""
    f = rgb.astype(float) - 128
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cr, cb = (r - y) / 1.402, (b - y) / 1.772
    h, w = y.shape
    sub = lambda c: c.reshape(h // 2, 2, w // 2, 2).mean((1, 3))
    cut = lambda c: c.reshape(c.shape[0] // 8, 8, c.shape[1] // 8, 8).transpose(2, 0, 1, 3)   # [bx][by]
    Y, R, B = cut(y), cut(sub(cr)), cut(sub(cb))
    out = np.stack([R, B, Y[0::2, 0::2], Y[1::2, 0::2], Y[0::2, 1::2], Y[1::2, 1::2]], 2)
    return _C @ out @ _C.T


def quantize(rgb, q, dead=0.5):
    """dead = rounding point for AC levels; higher drops more fine detail."""
    c = _blocks(rgb)
    lv = c / (QT * q / 8)
    lv = np.sign(lv) * np.floor(np.abs(lv) + 1 - dead)
    lv[..., 0, 0] = np.rint(c[..., 0, 0] / 2)
    lv = np.clip(lv, -511, 510).astype(int)
    return lv.reshape(*lv.shape[:3], 64)[..., ZZ]


def block_bits(z):
    """64 zigzag levels -> (bit string, MDEC code count)."""
    out = [f"{int(z[0]) & 1023:010b}"]
    last = 0
    for i in np.flatnonzero(z[1:]) + 1:
        run, v = int(i) - last - 1, int(z[i]); last = int(i)
        b = AC.get((run, abs(v)))
        out.append(b + ("1" if v < 0 else "0") if b else ESC + f"{run:06b}{v & 1023:010b}")
    return "".join(out) + EOB, len(out) + 1


def pack(q, bits, codes):
    bits += "0111111111"                       # end of picture
    bits += "0" * (-len(bits) % 16)
    n = -(-(codes + 1) // 2)
    n = -(-n // 32) * 32
    body = b"".join(struct.pack("<H", int(bits[i:i + 16], 2)) for i in range(0, len(bits), 16))
    return struct.pack("<4H", n, 0x3800, q, 2) + body


def encode(rgb, limit=30720, qmin=1, max_codes=20384):
    """Best quality picture within `limit` bytes and the game's largest code count. Returns (bytes, qscale)."""
    for q in range(qmin, 64):
        for dead in (0.5, 0.6):
            lv = quantize(rgb, q, dead)
            r = [block_bits(z) for z in lv.reshape(-1, 64)]
            d = pack(q, "".join(b for b, _ in r), sum(c for _, c in r))
            if len(d) <= limit and struct.unpack_from("<H", d)[0] <= max_codes:
                return d, q
    raise ValueError("picture does not fit")


# ---------------------------------------------------------------- movie frames (partial replacement)
_LUT = None


def _lut():
    """16-bit prefix -> (length, run, level); level 0 = end of block, None = escape."""
    global _LUT
    if _LUT is None:
        t = [None] * 65536
        def put(b, v):
            a = int(b, 2) << (16 - len(b))
            for i in range(a, a + (1 << (16 - len(b)))): t[i] = v
        put(EOB, (2, 0, 0)); put(ESC, (22, None, None))
        for (r, l), b in AC.items():
            if len(b) < 16:
                put(b + "0", (len(b) + 1, r, l)); put(b + "1", (len(b) + 1, r, -l))
            else: put(b, (17, r, l))
        _LUT = t
    return _LUT


def parse(data, blocks=1800):
    """-> (qscale, levels [blocks][64] in zigzag order, [(start, end, codes)] bit spans, bits as str)."""
    n, magic, q, ver = struct.unpack_from("<4H", data)
    assert magic == 0x3800 and ver == 2
    words = np.frombuffer(data[8:len(data) // 2 * 2], "<u2").astype(">u2").tobytes()
    big = int.from_bytes(words, "big"); L = len(words) * 8
    bits = bin(big)[2:].zfill(L) + "0" * 32
    t = _lut(); p = 0; lv = np.zeros((blocks, 64), int); span = []
    for b in range(blocks):
        s = p; dc = int(bits[p:p + 10], 2); p += 10; lv[b, 0] = dc - 1024 if dc > 511 else dc
        i, c = 0, 1
        while True:
            k, r, v = t[int(bits[p:p + 16], 2)]; c += 1
            if v == 0: p += 2; break
            if v is None:
                r = int(bits[p + 6:p + 12], 2); v = int(bits[p + 12:p + 22], 2); v = v - 1024 if v > 511 else v
            elif k == 17 and bits[p + 16] == "1": v = -v
            p += k; i += r + 1; lv[b, i] = v
        span.append((s, p, c))
    return q, lv, span, bits


def render(q, lv, w=320, h=240):
    """Levels -> float RGB."""
    c = np.zeros_like(lv, float); c[:, ZZ] = lv
    c = c * (QT * q / 8).ravel(); c[:, 0] = lv[:, 0] * 2
    px = _C.T @ c.reshape(-1, 8, 8) @ _C
    px = px.reshape(w // 16, h // 16, 6, 8, 8)
    pl = lambda a: a.transpose(1, 2, 0, 3).reshape(h // 2, w // 2)
    cr, cb = (np.kron(pl(px[:, :, k]), np.ones((2, 2))) for k in (0, 1))
    y = np.zeros((h, w))
    for k, (oy, ox) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8))):
        for bx in range(w // 16):
            for by in range(h // 16):
                y[by * 16 + oy:by * 16 + oy + 8, bx * 16 + ox:bx * 16 + ox + 8] = px[bx, by, 2 + k]
    return np.stack([y + 1.402 * cr, y - .3437 * cb - .7143 * cr, y + 1.772 * cb], -1) + 128


def replace_part(data, new, limit, tol=6):
    """Re-encode only the 16x16 blocks where `new` differs from the picture in `data`."""
    q, lv, span, bits = parse(data)
    old = np.clip(render(q, lv), 0, 255); new = np.clip(new, 0, 255)
    h, w = old.shape[:2]
    d = np.abs(new - old).max(-1).reshape(h // 16, 16, w // 16, 16).max((1, 3)).T.ravel() > tol
    if not d.any(): return data, 0, q
    for q2, dead in ((q, .5), (q, .6), (q, .7), (q, .8), (q + 1, .5), (q + 1, .6), (q + 1, .75), (q + 2, .6), (q + 3, .6), (q + 5, .6), (q + 8, .6)):
        nl = quantize(new if q2 != q else new, q2, dead).reshape(-1, 6, 64)
        full = q2 != q                          # another scale means every block has to be written again
        if full: nl2 = quantize(np.where(np.kron(d.reshape(w // 16, h // 16).T, np.ones((16, 16)))[..., None] > 0, new, old), q2, dead).reshape(-1, 6, 64)
        parts, codes = [], 0
        for m in range(len(d)):
            for k in range(6):
                if d[m] or full:
                    b, c = block_bits((nl2 if full else nl)[m, k])
                else:
                    s, e, c = span[m * 6 + k]; b = bits[s:e]
                parts.append(b); codes += c
        out = pack(q2, "".join(parts), codes)
        if len(out) <= limit: return out, int(d.sum()), q2
    raise ValueError("frame does not fit")
