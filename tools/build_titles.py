"""Put the English title art into a patched image.

usage: python build_titles.py <original Japanese .bin> <patched .bin, changed in place>

Redraws the title screen, 12 story title cards (RUNNER is already in English) and the logo in OP01.STR,
OP02.STR and ED.STR. The Japanese originals are always read from the first file, so it can be run again.
"""
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import build_patch as bp
import psx_bs as B
import title_art as T
import title_movies as M

SLOT = 30720


def user(f, lba, n):
    f.seek(lba * 2352); d = f.read(n * 2352)
    return b"".join(d[i * 2352 + 24:i * 2352 + 2072] for i in range(n))


def walk(f):
    out = {}
    def go(lba, size, path):
        b = user(f, lba, (size + 2047) // 2048); o = 0
        while o < size:
            n = b[o]
            if not n: o = (o // 2048 + 1) * 2048; continue
            l, = struct.unpack_from("<I", b, o + 2); s, = struct.unpack_from("<I", b, o + 10); nm = b[o + 33:o + 33 + b[o + 32]]
            if nm not in (b"\0", b"\1"):
                p = path + "/" + nm.decode().split(";")[0]
                if b[o + 25] & 2: go(l, s, p)
                else: out[p] = (l, s)
            o += n
    r = user(f, 16, 1); go(struct.unpack_from("<I", r, 158)[0], struct.unpack_from("<I", r, 166)[0], "")
    return out


def seal(sec):
    bcd = lambda v: (v >> 4) * 10 + (v & 15)
    lba = (bcd(sec[12]) * 60 + bcd(sec[13])) * 75 + bcd(sec[14]) - 150
    return bp.build_mode2_form1_sector(lba, bytes(sec[16:24]), bytes(sec[24:2072]))


def still(a):
    name, pic, plain = a
    img = B.decode(pic)[0]
    new = T.CARDS[name](img) if name in T.CARDS else T.title(img, B.decode(plain)[0] if plain else None)
    # exact black is transparent on the PlayStation: the loading screen showed through the original cards
    return name, B.encode(np.clip(new, 11 if name in T.CARDS else 0, 255), SLOT)


_S = {}
def _init(op01, plain):
    fr = M.frames(op01); memo = {}
    def L(k):
        if k not in memo:
            q, lv, _, _ = B.parse(M.get(op01, fr[k])); memo[k] = np.rint(np.clip(B.render(q, lv), 0, 255))
        return memo[k]
    _S["op"] = M.Op01(L); _S["cov"] = M.Cover(plain); _S["trk"] = M.load_track()


def movie(a):
    name, k, bs, limit = a
    if name == "OP01": new = _S["op"].frame(k)
    else:
        q, lv, _, _ = B.parse(bs); new = _S["cov"].frame(np.clip(B.render(q, lv), 0, 255), _S["trk"][name, k])
    d, n, q = B.replace_part(bs, new, limit)
    return name, k, d if n else None, n, q


def main(src, dst):
    with open(src, "rb") as f:
        files = walk(f); jobs = []; where = {}
        for c in list(T.CARDS) + ["OP01", "OP01OFF", "OP01ON"]:
            d = c if c in T.CARDS else "SS"; nm = c + "0005" if c in T.CARDS else c
            l, s = files[f"/{d}/{d}_G_INF.INF"]
            idx = [x.strip().upper() for x in user(f, l, (s + 2047) // 2048)[:s].decode("cp932").splitlines()]
            i = next(j for j, x in enumerate(idx) if x.split(".")[0] == nm)
            where[c] = files[f"/{d}/{d}_ALL.BS"][0] + i * 15
            jobs.append((c, user(f, where[c], 15)))
        plain = dict(jobs)["OP01"]
        jobs = [(c, p, plain if c in ("OP01OFF", "OP01ON") else None) for c, p in jobs]
        mv = {}
        for n in ("OP01", "OP02", "ED"):
            l, s = files[f"/{n}.STR"]; f.seek(l * 2352); mv[n] = (l, bytearray(f.read((s + 2047) // 2048 * 2352)))
    fr = {n: M.frames(d) for n, (l, d) in mv.items()}
    want = [("OP01", k) for k in range(712, 843)] + sorted(M.load_track())
    args = [(n, k, M.get(mv[n][1], fr[n][k]), len(fr[n][k]) * 2016) for n, k in want]
    with ProcessPoolExecutor(8, initializer=_init, initargs=(bytes(mv["OP01"][1]), B.decode(plain)[0])) as p:
        a, b = p.map(still, jobs), p.map(movie, args, chunksize=8)
        stills, movies = list(a), list(b)
    with open(dst, "r+b") as g:
        assert walk(g)["/ED.STR"] == files["/ED.STR"], "file layout differs"
        for c, (d, q) in stills:
            d = d.ljust(SLOT, b"\0"); print(f"{c:8} qscale {q}")
            for i in range(15):
                p = (where[c] + i) * 2352; g.seek(p); s = bytearray(g.read(2352)); s[24:2072] = d[i * 2048:(i + 1) * 2048]
                g.seek(p); g.write(seal(s))
        for n, k, d, cnt, q in movies:
            if d: M.put(mv[n][1], fr[n][k], d, seal)
        for n, (l, d) in mv.items():
            g.seek(l * 2352); g.write(d)
            r = [x for x in movies if x[0] == n]; print(f"{n}.STR  {sum(1 for x in r if x[2])} frames redrawn, qscale up to {max(x[4] for x in r)}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
