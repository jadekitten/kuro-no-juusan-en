"""Generate English-subtitled/translated PNG frames and jPSXdec XMLs for Black Thirteen FMVs.

Videos processed:
  1. OP01.STR (item #5): Subtitle "Black Thirteen" under the glowing logo (frames 714..841)
  2. STROLL.STR (item #11): All 21 ending staff credit cards (full-black + split art/text)
  3. HO/SND2/DEAD.DUS (item #1071): All 16 Japanese dev-team easter egg title/credit cards
"""
import os
import glob
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

WORK = os.environ.get("KURO_WORK", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IN_ROOT = os.path.join(WORK, "video_frames")
OUT_ROOT = os.path.join(WORK, "video_frames_out")
SCRATCH = os.path.join(WORK, "preview_sheets")
os.makedirs(SCRATCH, exist_ok=True)

FONT_SERIF = r"C:\Windows\Fonts\georgia.ttf"
FONT_SERIF_B = r"C:\Windows\Fonts\georgiab.ttf"
FONT_SANS = r"C:\Windows\Fonts\tahoma.ttf"
FONT_SANS_B = r"C:\Windows\Fonts\tahomabd.ttf"

# Cache loaded fonts
_FONTS = {}
def get_font(path, size):
    key = (path, size)
    if key not in _FONTS:
        _FONTS[key] = ImageFont.truetype(path, size)
    return _FONTS[key]


def text_size(draw, text, font):
    bb = draw.textbbox((0, 0), text, font=font)
    return bb[2] - bb[0], bb[3] - bb[1], bb[0], bb[1]


def draw_centered_lines(draw, lines, cx, cy, font_path, size, color, line_gap=4, box_w=300):
    """Draw a list of (text, optional_size_override, optional_extra_gap_before) centered around (cx, cy)."""
    parsed = []
    for item in lines:
        if isinstance(item, tuple):
            txt = item[0]
            sz = item[1] if len(item) > 1 and item[1] else size
            pre_gap = item[2] if len(item) > 2 else 0
        else:
            txt, sz, pre_gap = item, size, 0
        f = get_font(font_path, sz)
        # Shrink font slightly if wider than box_w
        w, h, ox, oy = text_size(draw, txt, f)
        while w > box_w and sz > 9:
            sz -= 1
            f = get_font(font_path, sz)
            w, h, ox, oy = text_size(draw, txt, f)
        parsed.append((txt, f, w, h, ox, oy, pre_gap))

    total_h = sum(p[3] + p[6] for p in parsed) + line_gap * max(0, len(parsed) - 1)
    y = cy - total_h / 2.0
    for idx, (txt, f, w, h, ox, oy, pre_gap) in enumerate(parsed):
        y += pre_gap
        x = cx - w / 2.0 - ox
        draw.text((round(x), round(y - oy)), txt, font=f, fill=color)
        y += h + line_gap


def draw_star(draw, cx, cy, r_outer, color):
    """Draw a crisp 5-pointed star polygon (used for Ma★)."""
    pts = []
    r_inner = r_outer * 0.42
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    draw.polygon(pts, fill=color)


def write_xml(xml_path, entries):
    """Write jPSXdec v0.2 frame replacement XML.
    entries: list of (tag, frame_idx, png_path, extra_attrs_dict)
    """
    lines = ['<?xml version="1.0"?>', '<str-replace version="0.2">']
    for tag, frame_idx, png_path, attrs in entries:
        attr_str = f'frame="{frame_idx}"'
        for k, v in attrs.items():
            attr_str += f' {k}="{v}"'
        lines.append(f'  <{tag} {attr_str}>{png_path}</{tag}>')
    lines.append('</str-replace>')
    with open(xml_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')


# ============================================================================
# 1. OP01.STR (Item #5)
# ============================================================================
def build_op01():
    in_files = sorted(glob.glob(os.path.join(IN_ROOT, "OP01", "*.png")))
    out_dir = os.path.join(OUT_ROOT, "OP01")
    os.makedirs(out_dir, exist_ok=True)
    xml_entries = []

    font = get_font(FONT_SERIF, 17)
    label = "Black Thirteen"
    # Pre-measure label
    tmp = ImageDraw.Draw(Image.new("RGBA", (320, 240)))
    tw, th, ox, oy = text_size(tmp, label, font)
    tx = round(160 - tw / 2.0 - ox)
    ty = round(207 - th / 2.0 - oy)

    # Logo starts fading in around frame 714, full by 722, holds through 841
    start_f, fade_end, end_f = 714, 722, 841
    for fi in range(start_f, end_f + 1):
        alpha = 1.0 if fi >= fade_end else (fi - start_f + 1) / float(fade_end - start_f + 1)
        base = Image.open(in_files[fi]).convert("RGBA")
        overlay = Image.new("RGBA", (320, 240), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)

        # Soft dark translucent backing bar so subtitle reads cleanly against stone book & vignette
        pad_x, pad_y = 14, 5
        rx0 = round(160 - tw / 2.0 - pad_x)
        rx1 = round(160 + tw / 2.0 + pad_x)
        ry0 = round(207 - th / 2.0 - pad_y)
        ry1 = round(207 + th / 2.0 + pad_y)
        d.rounded_rectangle([rx0, ry0, rx1, ry1], radius=5, fill=(4, 8, 16, round(155 * alpha)))

        # Crisp drop shadow + cool off-white text
        sh_a = round(220 * alpha)
        fg_a = round(242 * alpha)
        d.text((tx + 1, ty + 1), label, font=font, fill=(0, 0, 0, sh_a))
        d.text((tx, ty), label, font=font, fill=(228, 238, 250, fg_a))

        comp = Image.alpha_composite(base, overlay).convert("RGB")
        out_path = os.path.join(out_dir, f"op01_{fi:04d}.png")
        comp.save(out_path)
        # partial-replace preserves all untouched macroblocks bit-for-bit!
        xml_entries.append(("partial-replace", fi, out_path, {"tolerance": "5"}))

    xml_path = os.path.join(WORK, "op01_replace.xml")
    write_xml(xml_path, xml_entries)
    print(f"OP01: generated {len(xml_entries)} frames -> {xml_path}")
    return [os.path.join(out_dir, f"op01_{fi:04d}.png") for fi in (716, 740, 825)]


# ============================================================================
# 2. STROLL.STR (Item #11)
# ============================================================================
# Each card k = 0..20 spans frames (16 + 75*k) .. (74 + 75*k)
STROLL_CARDS = [
    # 0
    {"type": "full", "lines": [('"Black Thirteen" Staff', 15)]},
    # 1
    {"type": "full", "lines": [("Supervisor", 13), ("Yukito Ayatsuji", 15, 4)]},
    # 2 (art in BR)
    {"type": "split", "quads": {"TL": [('"Iron Bridge"', 13), ("Yukito Ayatsuji", 12, 4)]}},
    # 3 (art in TR, BL)
    {"type": "split", "quads": {"BR": [('"Crying in the Rain"', 12), ('"Her Library"', 12, 2), ("Yuji Hayami", 12, 4)]}},
    # 4 (art in TL, BR)
    {"type": "split", "quads": {
        "TR": [('"Lamia"', 13), ("Shogo Fukuda", 12, 4)],
        "BL": [('"Misogynist"', 13), ("Yuji Hayami", 12, 4)],
    }},
    # 5 (art in TR, BL)
    {"type": "split", "quads": {
        "TL": [('"Door of Fate"', 13), ("Hitori Katori", 12, 4)],
        "BR": [('"Snow in Darkness"', 12), ("Atsuro Kotoge", 12, 4)],
    }},
    # 6 (art in TL, BR)
    {"type": "split", "quads": {"BL": [('"Temperance"', 13), ('"The Hitman"', 13, 2), ("Yoshihiro Nakamura", 11, 4)]}},
    # 7 (art in TR, BL)
    {"type": "split", "quads": {
        "TL": [('"RUNNER"', 13), ("Shinji Ito", 12, 4)],
        "BR": [('"Sound of Wings"', 12), ("Toriko. Imahashi", 12, 4)],
    }},
    # 8 (art in TL, BR)
    {"type": "split", "quads": {"TR": [('"The Mask"', 13), ('"Tales of Demons"', 12, 2), ("Junko Ibata", 12, 4)]}},
    # 9
    {"type": "full", "lines": [
        ("Photography", 13),
        ("Keiji Okada (Okada Photo Studio)", 12, 5),
        ("Yukari Nagase", 12, 2),
        ("Naoki Wakabayashi (STUDIO Kaido)", 12, 2),
    ]},
    # 10
    {"type": "full", "lines": [
        ("Photography Coordination", 13),
        ("Kyoko Denda (Renpika Ltd.)", 13, 5),
    ]},
    # 11: Special Thanks (2 columns + bottom centered)
    {"type": "special_thanks",
     "left": [
         "Ryosui Seiryoin",
         "Shoichi Kimura",
         "Takeshi Onishi",
         "Masaki Kodera",
         "Kimiki Kawane",
         "Jun Nakajo",
         "Norito Takiuchi",
     ],
     "right": [
         "Yuko Takiuchi",
         "Kazuhisa Kaneko",
         "Kyosuke Kudo",
         "Yuki Takahashi",
         "Hirotaka Nakazato",
         "Sawako Hara",
         "Ryogo Iwasaki",
     ],
     "bottom": "Sachiko Otani"},
    # 12
    {"type": "full", "lines": [
        ("Opening & Ending CG", 13),
        ("Takashi Yanai", 13, 4),
        ("Yuko Shibata", 13, 2),
        ("Movie Editing", 13, 18),
        ("Kazuya Kato", 13, 4),
    ]},
    # 13
    {"type": "full", "lines": [
        ("2D CG Production", 12),
        ("Jun Shimizu", 12, 3),
        ("Mitsuhiro Ota", 12, 1),
        ("Takaya Suzuki", 12, 1),
        ("Rieko Iida", 12, 1),
        ("Takuya Suzuki", 12, 1),
        ("System Graphics", 12, 14),
        ("Masayoshi Minowa", 12, 3),
    ]},
    # 14
    {"type": "full", "lines": [
        ("Sound", 13),
        ("Yasuhiro Kawasaki", 13, 4),
        ("Otojiro", 13, 2),
        ("Akira Kurita", 13, 2),
    ]},
    # 15
    {"type": "full", "lines": [
        ("Main Program", 12),
        ("Atsushi Umehara", 13, 3),
        ("Sub Program", 12, 14),
        ("Shinichi Furuhata", 13, 3),
        ("Technical Support", 12, 14),
        ("Hideo Takiuchi", 13, 3),
    ]},
    # 16
    {"type": "full", "lines": [
        ("Assistant Directors", 13),
        ("Kazuya Kato", 13, 4),
        ("Ken Sakurai", 13, 2),
    ]},
    # 17
    {"type": "full", "lines": [("Director", 13), ("Takuya Suzuki", 15, 5)]},
    # 18
    {"type": "full", "lines": [("Producer", 13), ("Takeshi Ishigaki", 15, 5)]},
    # 19
    {"type": "full", "lines": [
        ("Executive Producers", 13),
        ("Shogo Fukuda", 14, 5),
        ("Yasuharu Shimizu", 14, 2),
    ]},
    # 20
    {"type": "full", "lines": [("Produced & Copyright", 13), ("Tonkin House", 15, 5)]},
]

# Quadrant safe erase boxes (stay well clear of artwork at x=160 and y=120)
QUAD_BOXES = {
    "TL": (4, 16, 156, 108),
    "TR": (164, 16, 316, 108),
    "BL": (4, 132, 156, 224),
    "BR": (164, 132, 316, 224),
}


def render_stroll_full_card(spec, brightness):
    img = Image.new("RGB", (320, 240), (0, 0, 0))
    d = ImageDraw.Draw(img)
    col = (brightness, brightness, brightness)
    if spec["type"] == "full":
        draw_centered_lines(d, spec["lines"], 160, 120, FONT_SERIF, 13, col, line_gap=4, box_w=296)
    elif spec["type"] == "special_thanks":
        hdr_f = get_font(FONT_SERIF, 14)
        w, h, ox, oy = text_size(d, "Special Thanks", hdr_f)
        d.text((round(160 - w / 2 - ox), round(28 - oy)), "Special Thanks", font=hdr_f, fill=col)
        name_f = get_font(FONT_SERIF, 11)
        y0 = 60
        step = 19
        for idx, nm in enumerate(spec["left"]):
            w, h, ox, oy = text_size(d, nm, name_f)
            d.text((round(88 - w / 2 - ox), round(y0 + idx * step - oy)), nm, font=name_f, fill=col)
        for idx, nm in enumerate(spec["right"]):
            w, h, ox, oy = text_size(d, nm, name_f)
            d.text((round(232 - w / 2 - ox), round(y0 + idx * step - oy)), nm, font=name_f, fill=col)
        w, h, ox, oy = text_size(d, spec["bottom"], name_f)
        d.text((round(160 - w / 2 - ox), round(y0 + 7 * step + 6 - oy)), spec["bottom"], font=name_f, fill=col)
    return img


def build_stroll():
    in_files = sorted(glob.glob(os.path.join(IN_ROOT, "STROLL", "*.png")))
    out_dir = os.path.join(OUT_ROOT, "STROLL")
    os.makedirs(out_dir, exist_ok=True)
    xml_entries = []
    preview_paths = []

    for k, spec in enumerate(STROLL_CARDS):
        s = 16 + 75 * k
        e = 74 + 75 * k
        mid = 45 + 75 * k
        for fi in range(s, e + 1):
            orig = Image.open(in_files[fi]).convert("RGB")
            arr = np.array(orig)
            # Measure fade alpha from text region (or full frame for full cards)
            if spec["type"] == "split":
                # Measure peak brightness in the first text quadrant
                q0 = next(iter(spec["quads"].keys()))
                x0, y0, x1, y1 = QUAD_BOXES[q0]
                peak = int(arr[y0:y1, x0:x1].max())
                alpha = min(1.0, peak / 255.0)
                bri = round(235 * alpha)
                out_im = orig.copy()
                d = ImageDraw.Draw(out_im)
                for qname, qlines in spec["quads"].items():
                    bx0, by0, bx1, by1 = QUAD_BOXES[qname]
                    # Cleanly erase original Japanese text inside safe quadrant box
                    d.rectangle([bx0, by0, bx1, by1], fill=(0, 0, 0))
                    if bri > 0:
                        draw_centered_lines(
                            d, qlines, (bx0 + bx1) / 2.0, (by0 + by1) / 2.0,
                            FONT_SERIF, 12, (bri, bri, bri), line_gap=3, box_w=144
                        )
                out_path = os.path.join(out_dir, f"stroll_{fi:04d}.png")
                out_im.save(out_path)
                # partial-replace keeps every single artwork macroblock 100% untouched!
                xml_entries.append(("partial-replace", fi, out_path, {"tolerance": "5"}))
            else:
                peak = int(arr.max())
                alpha = min(1.0, peak / 255.0)
                bri = round(235 * alpha)
                out_im = render_stroll_full_card(spec, bri)
                out_path = os.path.join(out_dir, f"stroll_{fi:04d}.png")
                out_im.save(out_path)
                xml_entries.append(("replace", fi, out_path, {}))

            if fi == mid:
                preview_paths.append(out_path)

    xml_path = os.path.join(WORK, "stroll_replace.xml")
    write_xml(xml_path, xml_entries)
    print(f"STROLL: generated {len(xml_entries)} frames -> {xml_path}")
    return preview_paths


# ============================================================================
# 3. HO/SND2/DEAD.DUS (Item #1071)
# ============================================================================
# Cards 0..1 are already English.
# Cards 2..11 are the 10 racer intro cards (each ends in a 3-frame flash to white).
# Cards 12..17 are the 6 ending fade cards.
DEAD_INTRO_CARDS = [
    (192, 231, [
        ("The legendary man known", 14, -18),
        ("as the soul of sound: Kurita", 14, 18),
    ]),
    (409, 449, [
        ("The rabbit who burns his life", 13, -24),
        ("alongside his cards", 13, 0),
        ("Rabbit Minowa", 14, 28),
    ]),
    (627, 666, [
        ("Reveres the VF strategy guide", 13, -24),
        ("as his bible", 13, 0),
        ("Wizard Suzuki", 14, 28),
    ]),
    (844, 884, [
        ("Met an untimely end", 13, -24),
        ("deep in India", 13, 0),
        ("Necromancer Umehara", 14, 24),
    ]),
    (1062, 1101, [
        ("The woman dwelling by a lake", 13, -24),
        ("deep within the forest", 13, 0),
        ("Undine Morita", 14, 28),
    ]),
    (1280, 1319, [
        ("Would throw his life away", 13, -24),
        ("for a single cup", 13, 0),
        ("Drunkard Tadachi", 14, 28),
    ]),
    (1497, 1536, [
        ("A flash of light surging", 13, -24),
        ("through the deep sea", 13, 0),
        ("Siren Tsuchiya", 14, 28),
    ]),
    (1715, 1754, [
        ("Devotedly loves Shiori", 13, -24),
        ("and Ma{STAR}", 13, 0),
        ("Tokimemo Fan Sakurai", 14, 24),
    ]),
    (1932, 1971, [
        ("Goddesses,", 13, -46),
        ("black tea,", 13, -20),
        ("and Misonoo--", 13, 10),
        ("Moe Moe", 13, 36),
        ("Class-1 Unlimited God Kato", 13, 0),
    ]),
    (2149, 2189, [
        ("--All of them.", 14, -36),
        ("...Beneath the Legendary Tree", 14, 22),
    ]),
]

DEAD_END_CARDS = [
    (2367, 2425, "stagger", [
        ("And now,", 14, -40),
        ("each of their", 14, 0),
        ("races begins", 14, 36),
    ]),
    (2443, 2501, "center", [
        ("...?", 16),
    ]),
    (2519, 2577, "center", [
        ("Music & SFX Cooperation", 12),
        ("Sound Dept. (Ghost)", 12, 2),
        ("Patrasche, Tadachi, Meg", 11, 5),
        ("Adrian, Jinbo, Joe", 11, 1),
        ("Williams, Suzuki, Beth", 11, 1),
        ("Four Sisters, Kurita, Amy", 11, 1),
    ]),
    (2595, 2653, "center", [
        ("Programmer", 12),
        ("Atsushi Umehara", 13, 3),
        ("Production Manager", 12, 18),
        ("Takuya Suzuki", 13, 3),
    ]),
    (2671, 2729, "center", [
        ("Produced by Shin Sacom Spirits", 13),
        ("Chief Director", 13, 6),
        ("Kazuya Kato", 14, 4),
    ]),
    (2747, 2805, "dedication", None),
]


def draw_staggered_lines(draw, lines, fg_col, line_gap=7):
    parsed = []
    for txt, sz, x_off in lines:
        f = get_font(FONT_SANS, sz)
        clean = txt.replace("{STAR}", "  ")
        w, h, ox, oy = text_size(draw, clean, f)
        parsed.append((txt, f, w, h, ox, oy, x_off))
    total_h = sum(p[3] for p in parsed) + line_gap * max(0, len(parsed) - 1)
    y = 120 - total_h / 2.0
    for txt, f, w, h, ox, oy, x_off in parsed:
        # Clamp x so text always has >=14px margin on both sides
        x = 160 + x_off - w / 2.0
        x = max(16.0, min(304.0 - w, x))
        if "{STAR}" in txt:
            pre, post = txt.split("{STAR}")
            draw.text((round(x - ox), round(y - oy)), pre, font=f, fill=fg_col)
            pw, _, _, _ = text_size(draw, pre, f)
            draw_star(draw, x + pw + 7, y + h * 0.52, 5.5, fg_col)
            if post:
                draw.text((round(x + pw + 14 - ox), round(y - oy)), post, font=f, fill=fg_col)
        else:
            draw.text((round(x - ox), round(y - oy)), txt, font=f, fill=fg_col)
        y += h + line_gap


def build_dead_dus():
    in_files = sorted(glob.glob(os.path.join(IN_ROOT, "DEAD_DUS", "**", "*.png"), recursive=True))
    out_dir = os.path.join(OUT_ROOT, "DEAD_DUS")
    os.makedirs(out_dir, exist_ok=True)
    xml_entries = []
    preview_paths = []

    # 1. Intro cards (fade-in over first 6 frames, hold, then blend into exact white flash bg!)
    for s, e, lines in DEAD_INTRO_CARDS:
        mid = (s + e) // 2
        for fi in range(s, e + 1):
            arr = np.array(Image.open(in_files[fi]).convert("RGB"))
            bg = int(np.median(arr[:10, :10]))
            # First 6 frames smoothly fade in (matching original reveal duration)
            rel = fi - s
            if rel < 6 and bg < 10:
                alpha = (rel + 1) / 6.0
                fg = round(238 * alpha)
            else:
                fg = max(bg, 240 if bg < 10 else 250)
            img = Image.new("RGB", (320, 240), (bg, bg, bg))
            d = ImageDraw.Draw(img)
            draw_staggered_lines(d, lines, (fg, fg, fg))
            out_path = os.path.join(out_dir, f"dead_{fi:04d}.png")
            img.save(out_path)
            xml_entries.append(("replace", fi, out_path, {}))
            if fi == mid:
                preview_paths.append(out_path)

    # 2. Ending fade cards
    for s, e, mode, lines in DEAD_END_CARDS:
        mid = (s + e) // 2
        for fi in range(s, e + 1):
            arr = np.array(Image.open(in_files[fi]).convert("RGB"))
            peak = int(arr.max())
            alpha = min(1.0, peak / 255.0)
            fg = round(238 * alpha)
            col = (fg, fg, fg)
            img = Image.new("RGB", (320, 240), (0, 0, 0))
            d = ImageDraw.Draw(img)
            if fg > 0:
                if mode == "stagger":
                    draw_staggered_lines(d, lines, col)
                elif mode == "center":
                    draw_centered_lines(d, lines, 160, 120, FONT_SANS, 13, col, line_gap=4, box_w=296)
                elif mode == "dedication":
                    f1 = get_font(FONT_SANS, 13)
                    t1 = "...Dedicated to all Thirteen freaks..."
                    w1, h1, ox1, oy1 = text_size(d, t1, f1)
                    d.text((round(160 - w1 / 2 - ox1), round(112 - h1 / 2 - oy1)), t1, font=f1, fill=col)
                    f2 = get_font(FONT_SANS, 11)
                    t2 = "Sacom Brainwashing Committee"
                    w2, h2, ox2, oy2 = text_size(d, t2, f2)
                    d.text((round(302 - w2 - ox2), round(204 - h2 / 2 - oy2)), t2, font=f2, fill=col)
            out_path = os.path.join(out_dir, f"dead_{fi:04d}.png")
            img.save(out_path)
            xml_entries.append(("replace", fi, out_path, {}))
            if fi == mid:
                preview_paths.append(out_path)

    xml_path = os.path.join(WORK, "dead_dus_replace.xml")
    write_xml(xml_path, xml_entries)
    print(f"DEAD.DUS: generated {len(xml_entries)} frames -> {xml_path}")
    return preview_paths


def make_sheet(paths, cols, out_name):
    rows = (len(paths) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * 324, rows * 244), (40, 40, 40))
    for i, p in enumerate(paths):
        r, c = divmod(i, cols)
        canvas.paste(Image.open(p), (c * 324 + 2, r * 244 + 2))
    out = os.path.join(SCRATCH, out_name)
    canvas.save(out)
    print(f"Preview sheet: {out}")


if __name__ == "__main__":
    p_op = build_op01()
    p_st = build_stroll()
    p_dd = build_dead_dus()
    make_sheet(p_op, 3, "preview_op01.png")
    make_sheet(p_st[:11], 2, "preview_stroll_0.png")
    make_sheet(p_st[11:], 2, "preview_stroll_1.png")
    make_sheet(p_dd, 4, "preview_dead_dus.png")
