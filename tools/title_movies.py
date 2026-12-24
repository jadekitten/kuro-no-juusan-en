"""English logo in the movies: OP01 (logo appears and lands on the book), OP02 and ED (book cover in perspective)."""
import json
import os
import cv2
import numpy as np
import psx_bs as B
import title_art as T

cv2.setNumThreads(1)
X0, Y0, X1, Y1 = T.PLATE
YY, XX = np.mgrid[0:240, 0:320].astype(float)


def _res(a, k): return cv2.resize(a.astype(np.float32), None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)


# ------------------------------------------------------------------ OP01
def place(rgb, m, cx, cy, w):
    """Hi-res logo scaled to w pixels wide at (cx, cy) -> premultiplied colour and alpha on a 320x240 frame."""
    ss = 3; k = m.shape[1]; s = w * ss / k
    M = np.float32([[s, 0, cx * ss - s * k / 2 + (s - 1) / 2], [0, s, cy * ss - s * m.shape[0] / 2 + (s - 1) / 2]])
    if s < 1:
        r = .35 / s; pm = np.dstack([rgb * m[..., None], m]).astype(np.float32); pm = cv2.GaussianBlur(pm, (0, 0), r)
    else: pm = np.dstack([rgb * m[..., None], m]).astype(np.float32)
    o = cv2.warpAffine(pm, M, (320 * ss, 240 * ss), flags=cv2.INTER_LINEAR)
    return cv2.resize(o, (320, 240), interpolation=cv2.INTER_AREA)


def big_logo():
    c, m = T.logo(8)                                    # 944 x 376, text inside the 118x47 label
    edge = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 7)
    c = c * np.clip(.80 + .75 * (edge[..., None] - .45), .62, 1.1)   # darker, worn edges like the original
    return np.clip(c, 0, 255), m


class Op01:
    """L(k) -> original frame k (float RGB)."""
    def __init__(s, L):
        s.L = L; s.bg = np.mean([L(k) for k in range(702, 712)], 0)
        s.still = np.mean([L(k) for k in range(792, 803)], 0); s.end = L(842)
        s.still0 = np.mean([L(k) for k in range(752, 768)], 0)
        s.plate = s.bg.copy(); q = T.clean_plate(s.end)
        r = np.zeros((240, 320), np.float32); r[Y0 - 2:Y1 + 3, X0 - 2:X1 + 3] = 1; s.r = cv2.GaussianBlur(r, (0, 0), 1)[..., None]
        s.plate = s.bg * (1 - s.r) + q * s.r
        s.c, s.m = big_logo(); s.E = {}
        lab = (slice(42, 52), slice(98, 130)); s.dim = lambda k: L(k)[lab].mean() / s.bg[lab].mean()
        s.energy = lambda k: (L(k) - s.bg)[85:155, 20:300, 2].clip(0).mean()

    def frame(s, k):
        o = s.L(k)
        if k < 712: return o
        # position: large in the middle, then onto the label (measured on the original frames)
        if k <= 809: t = 0.0
        else: t = float(np.interp(k, [809, 810, 811, 812, 813, 814, 815, 816, 817, 818, 819, 820, 821, 822, 823, 824, 825],
                                  [0, .004, .025, .095, .21, .335, .455, .565, .665, .745, .81, .858, .90, .945, .965, .985, 1]))
        w = 290 + t * (118 - 290); cx = 160 + t * (154 - 160); cy = 117.5 + t * (63.5 - 117.5)
        pm = place(s.c, s.m, cx, cy, w); a = pm[..., 3:]; col = pm[..., :3]
        a0 = np.interp(k, [711, 713, 715, 717, 720], [0, .12, .42, .75, 1])
        if k < 720:                                     # comes in out of focus
            r = np.interp(k, [712, 720], [5, .3]); pm = cv2.GaussianBlur(pm, (0, 0), r); a = pm[..., 3:]; col = pm[..., :3]
        fade = np.clip((1 - s.dim(k)) / (1 - s.dim(842)), 0, 1) if k >= 806 else 0
        base = s.bg * (1 - fade) + s.plate * fade
        g = np.interp(k, [712, 716, 720, 725, 728, 732, 736, 740], [0, .35, .8, 1, .95, .62, .2, 0])
        out = base * (1 - a * a0) + col * a0
        if g > 0:
            m = pm[..., 3]; near = cv2.GaussianBlur(cv2.dilate(m, np.ones((5, 5))), (0, 0), 3); far = cv2.GaussianBlur(cv2.dilate(m, np.ones((9, 9))), (0, 0), 8)
            h = np.clip(near * .75 + far * .45, 0, 1)[..., None] * g
            out = out * (1 - .55 * h) + np.array([0, 96, 235.]) * h
            out = out * (1 - a * g * .8) + np.array([24, 214, 255.]) * a * g * .8
        if 768 <= k <= 794:                             # keep the original sparks
            d = np.minimum(np.abs(o - s.still).max(-1), np.abs(o - s.still0).max(-1)); q = np.clip((cv2.GaussianBlur(d.astype(np.float32), (0, 0), .6) - 26) / 20, 0, 1)[..., None]
            out = out * (1 - q) + o * q
        # only the area of either logo changes; everything else stays the original picture
        z = np.zeros((240, 320), np.float32); z[int(max(cy - w * .32, 4)):int(cy + w * .32), 5:316] = 1
        if k < 826: z[54:180, 5:316] = 1
        if k >= 806: z = np.maximum(z * (k < 826), s.r[..., 0] > .01).astype(np.float32)
        z = cv2.GaussianBlur(z, (0, 0), 2)[..., None]
        keep = np.abs(out - s.bg).max(-1, keepdims=True) < 3
        same = np.abs(o - s.bg).max(-1, keepdims=True) < 9       # untouched background: keep the original pixels
        out = np.where(keep & same, o, out)
        return np.clip(o * (1 - z) + out * z, 0, 255)


# ------------------------------------------------------------------ OP02, ED
class Cover:
    def __init__(s, plain):
        s.k = 6; q = T.clean_plate(plain); jp = plain.astype(float)
        cut = lambda a: _res(a[Y0:Y1, X0:X1], s.k)
        c, m = T.logo(s.k); base = np.clip(cut(q), 0, 255)
        s.en = (base * (1 - m[..., None]) + c * m[..., None]).astype(np.float32); s.base = base; s.jp = np.clip(cut(jp), 0, 255)
        a = np.zeros(m.shape, np.float32); i = 3 * s.k; a[i:-i, i:-i] = 1; s.a = cv2.GaussianBlur(a, (0, 0), s.k * .6)

    def frame(s, o, H):
        """H: title-picture coordinates -> frame coordinates."""
        ss = 4
        Hk = np.diag([ss, ss, 1.]) @ np.array([[1, 0, .5], [0, 1, .5], [0, 0, 1]]) @ H @ np.array([[1 / s.k, 0, X0 + .5 / s.k - .5], [0, 1 / s.k, Y0 + .5 / s.k - .5], [0, 0, 1]])
        Hk = np.array([[1, 0, -.5], [0, 1, -.5], [0, 0, 1]]) @ Hk
        def warp(im):
            im = np.dstack([im * s.a[..., None], s.a]).astype(np.float32)
            return cv2.resize(cv2.warpPerspective(im, Hk, (320 * ss, 240 * ss), flags=cv2.INTER_LINEAR), (320, 240), interpolation=cv2.INTER_AREA)
        j, e = warp(s.jp), warp(s.en); a = j[..., 3:]
        if a.max() < .05: return o
        # match the light in the scene: fit frame = gain * label + offset on the original lettering
        u = a[..., 0] > .9
        J = j[..., :3][u]; F = o[u]
        if len(J) < 30: return o
        b = (J[:, 2] > 90); g = np.ones(3)
        gb = (F[b][:, 2].sum() / max(J[b][:, 2].sum(), 1)) if b.sum() > 8 else 1
        g[:] = np.clip(gb, .1, 1.6)
        off = np.median(F[~b], 0) - np.median(J[~b], 0) * g if (~b).sum() > 8 else 0
        out = o * (1 - a) + e[..., :3] * g + a * off
        return np.clip(out, 0, 255)


# ------------------------------------------------------------------ stream
def frames(d):
    fr = {}
    for i in range(len(d) // 2352):
        q = d[i * 2352:i * 2352 + 64]
        if q[24:28] == b"\x60\x01\x01\x80" and not q[18] & 0x24:
            h = np.frombuffer(q[24:56], "<u2"); fr.setdefault(int(h[4]), {})[int(h[2])] = i
    return fr


def get(d, c): return b"".join(bytes(d[c[k] * 2352 + 56:c[k] * 2352 + 56 + 2016]) for k in range(len(c)))


def put(d, c, bs, seal):
    """Write one frame back into its own sectors. seal(sector) must rebuild EDC/ECC."""
    used = (len(bs) + 3) // 4 * 4; bs = bs.ljust(len(c) * 2016, b"\0")
    for k in range(len(c)):
        p = c[k] * 2352; x = bytearray(d[p:p + 2352])
        x[36:40] = int(used).to_bytes(4, "little"); x[44:52] = bs[:8]; x[56:56 + 2016] = bs[k * 2016:(k + 1) * 2016]
        d[p:p + 2352] = seal(x)


TRACK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cover_track.json")


def load_track():
    return {tuple([k.split(":")[0], int(k.split(":")[1])]): np.array(v).reshape(3, 3) for k, v in json.load(open(TRACK)).items()}
