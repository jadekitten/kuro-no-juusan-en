"""English title logo and story title cards (redrawn from the game's own pictures)."""
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FD = r"C:\Windows\Fonts"
UD = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Fonts")
W, H, S = 320, 240, 4


def font(name, size):
    p = os.path.join(FD, name)
    return ImageFont.truetype(p if os.path.exists(p) else os.path.join(UD, name), size)


def down(a):
    return cv2.resize(a.astype(np.float32), (W, H), interpolation=cv2.INTER_AREA)


def text(s, fnt, cx, cy, w, h=None, track=0.0):
    """Hi-res (4x) mask 0..1 of one line, scaled so its ink is w wide (and h high) and centred on (cx, cy)."""
    f = font(fnt, 300)
    x = 0; pos = []
    for ch in s:
        pos.append(x); x += f.getlength(ch) + track * 300
    im = Image.new("L", (int(x) + 400, 700)); d = ImageDraw.Draw(im)
    for ch, p in zip(s, pos):
        d.text((200 + p, 150), ch, font=f, fill=255)
    im = im.crop(im.getbbox())
    hh = h * S if h else im.height * w * S / im.width
    im = im.resize((round(w * S), round(hh)), Image.LANCZOS)
    out = Image.new("L", (W * S, H * S)); out.paste(im, (round(cx * S - im.width / 2), round(cy * S - im.height / 2)))
    return np.asarray(out, float) / 255


def blur(m, r): return cv2.GaussianBlur(m.astype(np.float32), (0, 0), r)
def grow(m, r): return cv2.dilate(m.astype(np.float32), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2))
def shift(m, x, y): return np.roll(np.roll(m, x, 1), y, 0)
def noise(seed, sx, sy, w=W * S, h=H * S):
    n = blur_xy(np.random.default_rng(seed).random((h, w)), sx, sy); n -= n.mean(); return n / n.std()
def blur_xy(m, sx, sy): return cv2.GaussianBlur(m.astype(np.float32), (0, 0), sigmaX=max(sx, .01), sigmaY=max(sy, .01))
def ramp(stops, n):
    xs = [s[0] for s in stops]
    return np.stack([np.interp(n, xs, [s[1][k] for s in stops]) for k in range(3)], -1)
def mix(bg, col, a): return bg * (1 - a[..., None]) + np.asarray(col, float) * a[..., None]
YY, XX = np.mgrid[0:H * S, 0:W * S] / S
BLACK = np.zeros((H, W, 3))


def hole(img, mask, r=5):
    return cv2.inpaint(img.astype(np.uint8), (mask * 255).astype(np.uint8), r, cv2.INPAINT_TELEA).astype(float)


def up(img): return cv2.resize(img.astype(np.float32), (W * S, H * S), interpolation=cv2.INTER_LINEAR)


def card_KM(o):                                    # The Mask: opposite gradients
    d = np.add.outer(np.arange(H), np.arange(W)); g = o.mean(-1)
    line = np.array([np.median(g[d == k]) for k in range(H + W - 1)])
    line = np.maximum.accumulate(line)
    bg = np.repeat(line[d][..., None], 3, 2)
    m = text("The Mask", "LinLibertine_R_G.ttf", 160, 118, 232)
    t = np.interp(XX + (YY - 118) * 1.2, [40, 170, 192, 230], [228, 165, 120, 0])
    halo = np.clip(blur(grow(m, 3), 4), 0, 1) * np.interp(XX, [140, 185, 215], [0, .8, 0])
    lite = np.clip(blur(grow(m, 3), 4), 0, 1) * np.interp(XX, [196, 222], [0, .3])
    a = mix(mix(up(bg), [0, 0, 0], halo), [190, 190, 190], lite)
    return down(mix(a, t[..., None] * np.ones(3), m))


def card_UM(o):                                    # Door of Fate: carved stone and a glint
    m = text("Door of Fate", "arialbd.ttf", 162, 119, 232, 40)
    b = blur(m, 5); e = shift(b, 5, 5) - shift(b, -5, -5)
    n = noise(1, 7, 1.6) * 24 + noise(2, 2, 2) * 12
    v = np.clip(92 + e * 170 + n, 0, 235)
    ex = shift(m, 8, 7) * (0.5 + 0.5 * (noise(3, 9, 1) > 0))
    a = mix(np.zeros((H * S, W * S, 3)), [48, 48, 50], ex)
    a = mix(a, v[..., None] * np.array([1, 1, 1.02]), m)
    gx, gy = 148.5, 117
    r = np.hypot(XX - gx, YY - gy)
    gl = np.exp(-(r / 4.5) ** 2) + .4 * np.exp(-(r / 17) ** 2)
    gl += .5 * np.exp(-np.abs(XX - gx) / 1.2) * np.exp(-np.abs(YY - gy) / 18) + .35 * np.exp(-np.abs(YY - gy) / .9) * np.exp(-np.abs(XX - gx) / 22)
    a = 255 - (255 - a) * (1 - np.clip(gl, 0, 1)[..., None] * np.array([.93, .96, .93]))
    return down(a)


def card_RA(o):                                    # Lamia
    k = np.zeros((H, W)); k[56:117, 86:240] = 1
    bg = hole(o, k, 6)
    # rebuild the burst: soften the fill and lay the light back over it
    s = blur(k, 5)[..., None]; bg = bg * (1 - s) + cv2.GaussianBlur(bg.astype(np.float32), (0, 0), 6) * s
    ray = cv2.warpPolar(np.random.default_rng(5).random((720, 1)).astype(np.float32).repeat(400, 1), (W, H), (160, 98), 260, cv2.WARP_INVERSE_MAP)
    bg += ((ray - .5) * 38)[..., None] * s
    m = text("Lamia", "arialbd.ttf", 163, 86, 158)
    a = up(bg)
    a = mix(a, [20, 40, 34], np.clip(blur(grow(m, 6), 8), 0, 1) * .75)
    a = mix(a, [12, 24, 20], blur(shift(m, 8, 9), 5) * .85)
    v = np.interp(YY, [64, 110], [255, 205]) + noise(4, 30, 30) * 5
    return down(mix(a, np.repeat(v[..., None], 3, 2), m))


def card_AU(o):                                    # Crying in the Rain
    f = o.astype(float); k = (f[..., 2] - f[..., 0] > 42) | (f.sum(-1) < 270)
    k[:88] = 0; k[142:] = 0
    k = grow(k.astype(np.uint8), 3)
    bg = hole(o, k, 6); s = blur(k, 1.5)[..., None]
    bg = bg * (1 - s) + cv2.GaussianBlur(bg.astype(np.float32), (0, 0), 2.5) * s
    m = text("Crying in the Rain", "timesbd.ttf", 161, 118, 284)
    c = ramp([(98, (0, 62, 205)), (118, (6, 48, 160)), (138, (16, 26, 62))], YY)
    return down(mix(up(bg), c, m))


def card_SS(o):                                    # Temperance: chalk
    m = text("Temperance", "ArchitectsDaughter.ttf", 160, 126, 262, 82)
    m = grow(m, 2)
    w = 3.2
    dx, dy = noise(8, 5, 5) * w, noise(9, 5, 5) * w
    gy, gx = np.mgrid[0:H * S, 0:W * S].astype(np.float32)
    m = cv2.remap(m.astype(np.float32), gx + dx.astype(np.float32), gy + dy.astype(np.float32), cv2.INTER_LINEAR)
    m = blur(m, 1.6) * np.clip(.93 + noise(10, 2.5, 2.5) * .16, .35, 1)
    bg = np.ones((H * S, W * S, 3)) * np.median(o.reshape(-1, 3), 0)
    return down(mix(bg, [238, 246, 232], np.clip(m, 0, 1)))


def card_ON(o):                                    # Misogynist: embers
    m = text("Misogynist", "timesbd.ttf", 162, 110, 256)
    n = noise(11, 3.4, 3.4) + noise(12, 9, 9) * .5
    c = ramp([(-2, (20, 6, 0)), (-.7, (96, 34, 6)), (.1, (190, 92, 18)), (.9, (246, 170, 52)), (1.8, (255, 244, 170))], n)
    return down(mix(np.zeros((H * S, W * S, 3)), c, m))


def card_HO(o):                                    # Sound of Wings: sound waves
    a = text("Sound of", "arialbd.ttf", 160, 85, 200); b = text("Wings", "arialbd.ttf", 160, 137, 158)
    m = np.maximum(a, b)
    st = lambda cx, cy: .5 + .5 * np.clip(3 * np.sin(np.hypot(XX - cx, YY - cy) * 2 * np.pi / 7.4), -1, 1)
    p = np.where(YY < 111, np.where(XX < 160, st(110, 85), st(210, 85)), st(160, 137))
    c = p[..., None] * np.array([240, 250, 255]) + (1 - p[..., None]) * np.array([62, 160, 232])
    z = mix(np.zeros((H * S, W * S, 3)), [20, 104, 160], np.clip(blur(grow(m, 8), 7), 0, 1) * .85)
    return down(mix(z, c, m))


def card_KK(o):                                    # Tales of Demons: brush
    row = np.median(o.reshape(H, W, 3), 1); bg = np.repeat(row[:, None], W, 1)
    m = text("Tales of Demons", "MarkMyWordsClean.otf", 161, 131, 284)
    c = np.ones((H * S, W * S, 3)) * np.array([78, 22, 206])
    fade = np.interp(YY, [138, 172], [1, .55])
    return down(mix(up(bg), c, m * fade))


def splat(m, cx, cy, r, seed, spikes=30):
    g = np.random.default_rng(seed); im = Image.fromarray((m * 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    t = np.linspace(0, 2 * np.pi, 90, endpoint=False); q = r * (1 + .05 * np.sin(5 * t + 1) + g.normal(0, .025, 90))
    d.polygon([((cx + a * np.cos(b)) * S, (cy + a * np.sin(b)) * S) for a, b in zip(q, t)], fill=255)
    for a in np.linspace(0, 2 * np.pi, spikes, endpoint=False) + g.normal(0, .07, spikes):
        L = r * g.uniform(1.2, 1.85); w = r * g.uniform(.03, .085)
        x, y = np.cos(a), np.sin(a)
        d.polygon([((cx + x * r * .9 - y * w * 1.6) * S, (cy + y * r * .9 + x * w * 1.6) * S), ((cx + x * L) * S, (cy + y * L) * S),
                   ((cx + x * r * .9 + y * w * 1.6) * S, (cy + y * r * .9 - x * w * 1.6) * S)], fill=255)
        if g.random() < .4:
            k = L * g.uniform(1.02, 1.15); e = r * .05 + .3
            d.ellipse([(cx + x * k - e) * S, (cy + y * k - e) * S, (cx + x * k + e) * S, (cy + y * k + e) * S], fill=255)
    return np.asarray(im, float) / 255


def card_KY(o):                                    # The Hitman: blood
    m = np.maximum(text("The", "timesbd.ttf", 82, 66, 132, 78), text("Hitman", "timesbd.ttf", 160, 158, 300, 92))
    m = (blur(m, 2) + noise(13, 2.2, 2.2) * .10 > .5).astype(float)
    for a in ((212, 66, 25, 3, 34), (283, 92, 8, 4, 22), (171, 98, 4, 5, 12), (258, 34, 3.4, 6, 9), (36, 212, 4.5, 7, 10)):
        m = splat(m, *a)
    return down(mix(np.zeros((H * S, W * S, 3)), [250, 0, 6], blur(m, 1)))


def card_KT(o):                                    # Her Library
    k = np.zeros((H, W)); k[90:149, 43:278] = 1
    f = o.astype(float); glow = (f[..., 2] > 95) | ((f[..., 0] > 205) & (f[..., 1] > 120))
    k = grow((k * glow).astype(np.uint8), 3) * k
    bg = hole(o, k, 3)
    bg += (np.random.default_rng(2).normal(0, 7, (H, W, 1)) * k[..., None])
    m = text("Her Library", "timesbd.ttf", 160, 120, 250, 50)
    a = up(bg)
    a = mix(a, [70, 225, 205], np.clip(blur(grow(m, 14), 6), 0, 1))
    a = mix(a, [246, 255, 240], np.clip(blur(grow(m, 8), 3), 0, 1))
    a = mix(a, [150, 62, 0], grow(m, 3))
    c = ramp([(94, (255, 206, 30)), (142, (240, 124, 8))], YY)
    return down(mix(a, c, m))


def card_YM(o):                                    # Snow in Darkness
    m = text("Snow in Darkness", "timesbd.ttf", 158, 118, 296)
    bg = np.ones((H * S, W * S, 3)) * np.median(o.reshape(-1, 3), 0)
    a = mix(bg, [96, 96, 98], np.clip(blur(shift(m, 13, 13), 5), 0, 1) * .8)
    return down(mix(a, [0, 0, 0], m))


def card_TK(o):                                    # Iron Bridge: rust and light
    a = text("Iron", "arialbd.ttf", 82, 104, 84, 46); b = text("Bridge", "arialbd.ttf", 226, 104, 146, 55)
    b = shift(b, 0, 17)                            # line up the baselines
    m = np.maximum(a, b)
    ray = np.zeros_like(m, np.float32); src = m.astype(np.float32); c = (160 * S, 152 * S)
    N = 60
    for i in range(N):
        z = 1 + 1.0 * i / N
        ray += cv2.warpAffine(src, np.float32([[z, 0, c[0] * (1 - z)], [0, z, c[1] * (1 - z)]]), (W * S, H * S)) * (1 - i / N) ** 1.3
    ray = blur(ray / N, 5) * 2.0
    glow = np.clip(ray, 0, 1) * np.interp(YY, [138, 152], [1, 0])
    z = glow[..., None] * np.array([176, 70, 22])
    n = noise(14, 3, 3) * 26 + noise(15, 8, 8) * 14
    t = np.clip(np.array([206, 92, 40]) + n[..., None] * np.array([1, .62, .35]), 0, 255)
    z = down(mix(z, t, m))
    out = o.astype(float).copy(); out[:150] = z[:150]
    out[150:] = np.maximum(out[150:], z[150:])
    return out


CARDS = {"KM": card_KM, "UM": card_UM, "RA": card_RA, "AU": card_AU, "SS": card_SS, "ON": card_ON, "HO": card_HO,
         "KK": card_KK, "KY": card_KY, "KT": card_KT, "YM": card_YM, "TK": card_TK}   # RUNNER is already in English


# ------------------------------------------------------------------ title logo
PLATE = (95, 40, 213, 87)                         # black label on the book cover, in the title picture


def logo(k=8):
    """Logo at k times label size (118x47). Returns (RGB, alpha)."""
    global W, H, S, YY, XX
    old = W, H, S, YY, XX
    W, H, S = 118, 47, k; YY, XX = np.mgrid[0:H * S, 0:W * S] / S
    try:
        m = np.maximum(text("BLACK", "LinLibertine_RB_G.ttf", 59, 13.5, 84, 15.5, .06), text("THIRTEEN", "LinLibertine_RB_G.ttf", 59, 33.5, 106, 15.5, .03))
        n = noise(21, 2.2 * k, 1.1 * k, W * k, H * k) + .6 * noise(22, .5 * k, .5 * k, W * k, H * k)
        c = ramp([(-2.6, (0, 34, 96)), (-1.1, (0, 92, 190)), (0, (12, 158, 246)), (1.6, (60, 206, 255))], n)
        return c, m
    finally:
        W, H, S, YY, XX = old


def clean_plate(img):
    """The label without its Japanese lettering."""
    out = img.astype(float).copy(); x0, y0, x1, y1 = PLATE
    p = out[y0:y1, x0:x1]
    blue = grow(((p[..., 2] > 34) & (p[..., 2] > p[..., 0] + 8)).astype(np.uint8), 1) > 0
    yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0]
    blue &= (xx > 2) & (xx < x1 - x0 - 4) & (yy > 3) & (yy < y1 - y0 - 4)
    dark = np.median(p[~blue & (p.sum(-1) < 60)], 0)
    p[blue] = dark + np.random.default_rng(1).normal(0, 1.2, (blue.sum(), 1))
    return out


def small_text(s, size, fnt="consolab.ttf"):
    f = font(fnt, size * 4); l = int(f.getlength(s))
    im = Image.new("L", (l + 32, size * 4 + 40)); ImageDraw.Draw(im).text((16, 12), s, font=f, fill=255)
    im = im.crop((0, 0, im.width // 4 * 4, im.height // 4 * 4))
    return np.asarray(im.resize((im.width // 4, im.height // 4), Image.BOX), float) / 255


def title(o, plain=None):
    """Title picture. `plain` is OP01.BS (no text), used to clear the old credit line."""
    out = clean_plate(o)
    c, m = logo(4); x0, y0, x1, y1 = PLATE
    c = cv2.resize(c.astype(np.float32), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
    m = cv2.resize(m.astype(np.float32), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
    out[y0:y1, x0:x1] = mix(out[y0:y1, x0:x1], c, m)
    if plain is not None:
        out[205:229] = plain[205:229]
        for s, y in (("Supervised by Yukito Ayatsuji", 197), ("© tonkinhouse 1996", 211)):
            t = small_text(s, 12); h, w = t.shape; x = 160 - w // 2
            box = out[y:y + h, x:x + w]
            box[:] = mix(box, [4, 7, 12], np.clip(blur(grow(t, 2), .7) * 1.3, 0, 1))
            n = noise(23, 5, 2.5, w, h)
            box[:] = mix(box, ramp([(-2, (0, 96, 214)), (0, (20, 160, 250)), (2, (96, 226, 255))], n), np.clip(t * 1.25, 0, 1))
    return out
