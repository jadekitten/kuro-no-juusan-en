import os
import re
import json
import glob
import textwrap

WORK = os.environ.get("KURO_WORK", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXT = os.path.join(WORK, "extracted")
CHUNKS_DIR = os.path.join(WORK, "script_chunks")
TRANS_CHUNKS_DIR = os.path.join(WORK, "translated_chunks")
TRANS_TXT_DIR = os.path.join(WORK, "translated_txt")

os.makedirs(CHUNKS_DIR, exist_ok=True)
os.makedirs(TRANS_CHUNKS_DIR, exist_ok=True)
os.makedirs(TRANS_TXT_DIR, exist_ok=True)

STORIES = ["TK", "UM", "AU", "RA", "KM", "KK", "ON", "KY", "KT", "SS", "RN", "YM", "HO"]

STORY_TITLES = {
    "TK": "Iron Bridge (鉄橋)",
    "UM": "Door of Fate (運命の扉)",
    "AU": "Crying in the Rain (雨に泣いている)",
    "RA": "Lamia (ラミア)",
    "KM": "The Mask (仮面)",
    "KK": "Tales of Demons (今昔鬼譚)",
    "ON": "Misogynist (女嫌い)",
    "KY": "The Hitman (殺し屋)",
    "KT": "Her Library (彼女の図書館)",
    "SS": "Temperance (節制)",
    "RN": "RUNNER (ランナー)",
    "YM": "Snow in Darkness (闇に舞う雪は)",
    "HO": "Sound of Wings (羽音)",
}

PAUSE_JP = set("？！。」』）…")
CHOICE_NUM_MAP = {"壱．": "1. ", "弐．": "2. ", "参．": "3. ", "壱.": "1. ", "弐.": "2. ", "参.": "3. "}

# Map final ASCII char to pause-triggering byte (0x01..0x07) for even-length lines
PAUSE_ENCODE = {
    ".": 0x01,
    "?": 0x02,
    "!": 0x03,
    '"': 0x04,
    ")": 0x05,
    " ": 0x06,
    "'": 0x07,
}

# Four short pages in the original scripts have no "$" line in front of them. The game shows them
# all the same, so they need a translation too. Keyed by story, then by the Japanese paragraph.
LOOSE_TEXT = {
    "UM": {
        "少年たちは、お互いに顔を見合わせた。": "The boys exchanged glances.",
        "校長がゆっくりとうなずいた。": "The principal nodded slowly.",
        "少女の母親は、ウサギのように真っ赤にはらした目に涙をいっぱい浮かべていた。":
            "The girl's mother had tears brimming in her eyes, which were swollen and as red as a rabbit's.",
        "「くそぉ」": "\"Dammit!\"",
        "リイチは、痛む体をかがめると、水の中に手を突っ込んだ。":
            "Riichi bent his aching body down and plunged his hands into the water.",
        "「キクオォー」": "\"Kikuooo!\"",
        "リイチは叫んでいた。": "Riichi was screaming.",
    },
    "HO": {
        "絶叫が、あたしの喉を切り裂いた。": "A scream tore through my throat.",
    },
}

def sanitize_english(s: str) -> str:
    """Normalize smart typography and stray unicode into crisp ASCII."""
    rep = {
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2014": "--", "\u2013": "-", "\u2026": "...", "\u00a0": " ",
        "\u3000": " ", "\u300c": '"', "\u300d": '"', "\u300e": '"', "\u300f": '"',
        "\u3001": ", ", "\u3002": ".", "\uff01": "!", "\uff1f": "?",
        "\u2212": "-", "\u00b7": "-", "\u30fb": " ", "\u2500": "--",
        "\u00e9": "e", "\u00e8": "e", "\u00e0": "a", "\u00fc": "u", "\u00f6": "o", "\u00ef": "i",
        "\u266a": "~", "\u266b": "~", "\u25cb": "O", "\u00d7": "x",
    }
    for k, v in rep.items():
        s = s.replace(k, v)
    # Strip any remaining non-ASCII safely
    out = []
    for ch in s:
        o = ord(ch)
        if 0x20 <= o <= 0x7E:
            out.append(ch)
        elif ch in ("\n", "\r", "\t"):
            out.append(" ")
    return "".join(out)

def parse_script(raw: bytes):
    """
    Parse a story .TXT into a sequence of tokens:
      - {"kind": "raw", "bytes": b"..."} for commands (#...), checkpoints (*...), blank lines outside $, EOF
      - {"kind": "page", "id": int, "dollar_line": b"$..." , "is_choice": bool,
         "segments": [...], "has_terminator": bool, "trailing_raw": [...]}
    Inside a page ($... up to fullwidth-space terminator or next #/$/*):
      We group text lines into logical paragraphs/utterances (splitting on pause-ending lines,
      choice markers 壱．/弐．/参．, or inline %N cues!).
    """
    # Split preserving exact line endings
    raw_lines = raw.splitlines(keepends=True)
    tokens = []
    i = 0
    page_id = 0
    prev_was_bunki = False

    while i < len(raw_lines):
        ln_b = raw_lines[i]
        ln_s = ln_b.decode("cp932", errors="replace").rstrip("\r\n")

        if ln_s.startswith("#bunki"):
            prev_was_bunki = True
            tokens.append({"kind": "raw", "raw_hex": ln_b.hex(), "text": ln_s})
            i += 1
            continue

        if ln_s.startswith("$"):
            is_choice = prev_was_bunki
            prev_was_bunki = False
            dollar_b = ln_b
            i += 1
            page_lines = []
            has_term = False
            while i < len(raw_lines):
                pb = raw_lines[i]
                ps = pb.decode("cp932", errors="replace").rstrip("\r\n")
                # Full-width space alone = page terminator!
                if pb in (b"\x81\x40\r\n", b"\x81\x40\n", b"\x81\x40"):
                    has_term = True
                    i += 1
                    break
                # Next command/label/dollar/EOF ends the page if terminator was omitted
                if ps.startswith(("#", "$", "*")) or pb == b"\x1a":
                    break
                page_lines.append((pb, ps))
                i += 1

            # Group page_lines into translatable entries while preserving %N cues & choice structure!
            entries = []
            if is_choice:
                # Choice page: optional prompt lines before 壱．, then 1., 2., (3.)
                cur_prefix = None
                cur_parts = []
                def flush_choice():
                    nonlocal cur_prefix, cur_parts
                    if cur_parts:
                        entries.append({
                            "type": "choice" if cur_prefix else "prompt",
                            "marker": cur_prefix or "",
                            "jp": "".join(cur_parts),
                        })
                    cur_prefix = None
                    cur_parts = []

                for _, ps in page_lines:
                    matched_marker = None
                    for jp_m, en_m in CHOICE_NUM_MAP.items():
                        if ps.startswith(jp_m):
                            matched_marker = en_m
                            rest = ps[len(jp_m):]
                            break
                    if matched_marker:
                        flush_choice()
                        cur_prefix = matched_marker
                        cur_parts.append(rest)
                    else:
                        # Continuation line (strip leading full-width indent spaces)
                        stripped = ps.lstrip("\u3000 ")
                        if cur_prefix is not None:
                            cur_parts.append(stripped)
                        else:
                            if stripped:
                                cur_parts.append(stripped)
                flush_choice()
            else:
                # Regular story page: group wrapped lines into paragraphs!
                # A paragraph ends when a line ends with PAUSE_JP, or before/after a standalone %N line.
                # Inline %N at the start of a line is kept as a cue tag on that segment.
                cur_parts = []
                cur_cue = ""
                for _, ps in page_lines:
                    if ps == "":
                        # Empty line inside a page (rare, e.g. GATE.BS in UM.TXT)
                        if cur_parts:
                            entries.append({"type": "text", "cue": cur_cue, "pause": False, "jp": "".join(cur_parts)})
                            cur_parts = []
                            cur_cue = ""
                        entries.append({"type": "blank", "cue": "", "pause": False, "jp": ""})
                        continue
                    # Check leading %N (like %1 or %2)
                    m = re.match(r"^(%[0-9A-Za-z])(.*)$", ps)
                    if m:
                        cue_tag, rest = m.group(1), m.group(2)
                        if cur_parts:
                            entries.append({"type": "text", "cue": cur_cue, "pause": False, "jp": "".join(cur_parts)})
                            cur_parts = []
                            cur_cue = ""
                        if rest == "":
                            # Standalone cue line like "%1"
                            entries.append({"type": "cue_only", "cue": cue_tag, "pause": False, "jp": ""})
                            continue
                        cur_cue = cue_tag
                        ps = rest

                    # Check if %N appears mid-line (rare)
                    cur_parts.append(ps)
                    if ps and ps[-1] in PAUSE_JP:
                        entries.append({"type": "text", "cue": cur_cue, "pause": True, "jp": "".join(cur_parts)})
                        cur_parts = []
                        cur_cue = ""
                if cur_parts:
                    entries.append({"type": "text", "cue": cur_cue, "pause": False, "jp": "".join(cur_parts)})

            tokens.append({
                "kind": "page",
                "id": page_id,
                "dollar_hex": dollar_b.hex(),
                "is_choice": is_choice,
                "has_terminator": has_term,
                "entries": entries,
            })
            page_id += 1
        else:
            if not ln_s.startswith("#pic") and not ln_s.startswith("*"):
                # Don't accidentally carry prev_was_bunki across unrelated commands
                if ln_s.startswith("#"):
                    prev_was_bunki = False
            if ln_s and not ln_s.startswith(("#", "*", "\x1a", "\u3000")):
                # Text page without a "$" line (see LOOSE_TEXT)
                paras, cur = [], ""
                while raw_lines[i] != b"\x81\x40\r\n":
                    cur += raw_lines[i].decode("cp932").rstrip("\r\n")
                    if cur[-1] in PAUSE_JP:
                        paras.append(cur)
                        cur = ""
                    i += 1
                assert not cur, f"Loose page without a final pause: {cur}"
                tokens.append({"kind": "loose", "paras": paras})
                continue
            tokens.append({"kind": "raw", "raw_hex": ln_b.hex(), "text": ln_s})
            i += 1

    return tokens

def encode_text_line(text: str, pause: bool) -> bytes:
    """
    Encode one ASCII line (<= 36 chars) into even-length bytes + \r\n.
    If pause=True, encode the final byte as 0x01..0x07 so the game triggers
    its native wait-for-button pause!
    """
    text = sanitize_english(text).rstrip(" ")
    if not text:
        return b"  \r\n"
    b = bytearray(text.encode("ascii"))
    # Avoid accidental leading script control chars on line start
    if b[0] in (ord("#"), ord("$"), ord("*"), ord("%")):
        b = bytearray(b" ") + b
    if pause:
        if len(b) % 2 == 0:
            last_ch = chr(b[-1])
            if last_ch in PAUSE_ENCODE:
                b[-1] = PAUSE_ENCODE[last_ch]
            else:
                # Even length, no punctuation: append space + pause-space (both invisible)
                b.extend(b" \x06")
        else:
            # Odd length -> append pause-space (0x06) to make it EVEN and trigger pause!
            b.append(0x06)
    else:
        if len(b) % 2 == 1:
            b.append(ord(" "))
    assert len(b) % 2 == 0, f"Odd line length: {b!r}"
    assert len(b) <= 38, f"Line too long ({len(b)} bytes): {b!r}"
    return bytes(b) + b"\r\n"

def wrap_paragraph(text: str, width: int = 36, first_prefix: str = "", cont_prefix: str = "") -> list:
    """Wrap English text cleanly to <= width chars per line."""
    clean = sanitize_english(text).strip()
    if not clean:
        return [first_prefix] if first_prefix else []
    wrapped = textwrap.wrap(
        clean,
        width=width,
        initial_indent=first_prefix,
        subsequent_indent=cont_prefix,
        break_long_words=True,
        break_on_hyphens=True,
    )
    return wrapped if wrapped else [first_prefix]

MAX_LINES = 9

def split_page(paras: list) -> list:
    """
    Split a page into pages of <= MAX_LINES lines. paras is a list of paragraphs (lists of str/bytes
    lines), each ending in a pause.

    Every page MUST end with a pause line. When a button is pressed while text is still appearing,
    the game runs ahead to the next pause. If it meets the end of the page first, it does not notice
    that the page is over: it prints the following script commands as text and then freezes.
    """
    pages = []
    for para in paras:
        if pages and len(pages[-1]) + len(para) <= MAX_LINES:
            pages[-1] = pages[-1] + para
        else:
            assert len(para) <= MAX_LINES, f"Paragraph longer than a page: {para}"
            pages.append(list(para))
    return pages

def build_translated_txt(tokens: list, translations: dict, story: str = "") -> bytes:
    """
    Serialize tokens + translated entries back into a PS1 .TXT file.
    translations maps f"{page_id}:{entry_idx}" -> English string.
    """
    out = bytearray()
    for tok in tokens:
        if tok["kind"] == "raw":
            out.extend(bytes.fromhex(tok["raw_hex"]))
            continue
        if tok["kind"] == "loose":
            for jp in tok["paras"]:
                wlines = wrap_paragraph(LOOSE_TEXT[story][jp], width=36)
                for li, wl in enumerate(wlines):
                    out.extend(encode_text_line(wl, pause=(li == len(wlines) - 1)))
            continue  # its page terminator follows as a raw line

        pid = tok["id"]
        dollar_b = bytes.fromhex(tok["dollar_hex"])
        is_choice = tok["is_choice"]
        has_term = tok["has_terminator"]
        entries = tok["entries"]

        if is_choice:
            # Choice screen MUST stay on ONE page (<= 9 lines)!
            # Try width 36; if > 9 lines, widen to 38.
            lines_bytes = []
            for width in (36, 38):
                lines_bytes = []
                for eidx, ent in enumerate(entries):
                    key = f"{pid}:{eidx}"
                    en = translations.get(key, ent["jp"])
                    if ent["type"] == "choice":
                        marker = ent["marker"]  # "1. ", "2. ", "3. "
                        wlines = wrap_paragraph(en, width=width, first_prefix=marker, cont_prefix="   ")
                        for wl in wlines:
                            lines_bytes.append(encode_text_line(wl, pause=False))
                    else:
                        wlines = wrap_paragraph(en, width=width)
                        for wl in wlines:
                            lines_bytes.append(encode_text_line(wl, pause=False))
                if len(lines_bytes) <= 9:
                    break
            assert len(lines_bytes) <= 9, f"Choice page {pid} exceeds 9 lines ({len(lines_bytes)})!"
            out.extend(dollar_b)
            for lb in lines_bytes:
                out.extend(lb)
            if has_term:
                out.extend(b"\x81\x40\r\n")
        else:
            # Regular story page: render all entries into lines, then split across
            # multiple pages (each <= 9 lines) if English expands beyond 9 lines.
            rendered_lines = []  # list of bytes
            for eidx, ent in enumerate(entries):
                etype = ent["type"]
                if etype == "blank":
                    rendered_lines.append(b"\r\n")
                elif etype == "cue_only":
                    rendered_lines.append(ent["cue"].encode("ascii") + b"\r\n")
                elif etype == "text":
                    key = f"{pid}:{eidx}"
                    en = translations.get(key, ent["jp"])
                    cue = ent["cue"]
                    pause = ent["pause"]
                    # If there's a leading %N cue (2 bytes, doesn't print on screen!),
                    # prepend it directly to the first wrapped line's bytes!
                    wlines = wrap_paragraph(en, width=36)
                    if not wlines:
                        if cue:
                            rendered_lines.append(cue.encode("ascii") + b"\r\n")
                        continue
                    for li, wl in enumerate(wlines):
                        is_last = (li == len(wlines) - 1)
                        # If last line is pause=True and even and ends with non-punct, make sure <= 34 chars
                        lb = encode_text_line(wl, pause=(pause and is_last))
                        if li == 0 and cue:
                            lb = cue.encode("ascii") + lb
                        rendered_lines.append(lb)

            # Split into subpages if needed, only ever after a pause
            if len(rendered_lines) <= MAX_LINES:
                pages = [rendered_lines]
            else:
                paras, cur = [], []
                for lb in rendered_lines:
                    if lb.rstrip(b"\r\n")[-1:] < b"\x08" and lb != b"\r\n":
                        paras.append(cur + [lb])
                        cur = []
                    elif not cur and paras and re.fullmatch(rb"(%[0-9A-Za-z])?\r\n", lb):
                        paras[-1].append(lb)     # cue or blank line after a pause stays with it
                    else:
                        cur.append(lb)
                assert not cur, f"Page {pid} does not end in a pause: {cur}"
                pages = split_page(paras)
            for n, sub in enumerate(pages):
                out.extend(dollar_b if n == 0 else b"$\r\n")
                for lb in sub:
                    out.extend(lb)
                # Page terminator on every subpage (except if original had no term on very last)
                if n < len(pages) - 1 or has_term:
                    out.extend(b"\x81\x40\r\n")

    return bytes(out)

def export_all_stories():
    total_pages = 0
    total_entries = 0
    total_chunks = 0
    manifest = {}
    for code in STORIES:
        src = os.path.join(EXT, code, f"{code}.TXT")
        raw = open(src, "rb").read()
        tokens = parse_script(raw)

        # Save parsed tokens for lossless rebuild
        tok_path = os.path.join(CHUNKS_DIR, f"{code}_tokens.json")
        with open(tok_path, "w", encoding="utf-8") as f:
            json.dump(tokens, f, ensure_ascii=False)

        # Collect translatable items (grouped in chunks of ~60 text entries for high-quality literary translation!)
        items = []
        for tok in tokens:
            if tok["kind"] != "page":
                continue
            pid = tok["id"]
            for eidx, ent in enumerate(tok["entries"]):
                if ent["type"] in ("text", "choice", "prompt") and ent["jp"].strip():
                    items.append({
                        "key": f"{pid}:{eidx}",
                        "page_id": pid,
                        "is_choice": tok["is_choice"],
                        "marker": ent.get("marker", ""),
                        "jp": ent["jp"],
                    })

        # Split items into chunks of ~80 items each
        CHUNK_SIZE = 80
        story_chunks = []
        for c_idx, s in enumerate(range(0, len(items), CHUNK_SIZE)):
            c_items = items[s : s + CHUNK_SIZE]
            c_name = f"{code}_chunk_{c_idx:02d}.json"
            c_path = os.path.join(CHUNKS_DIR, c_name)
            with open(c_path, "w", encoding="utf-8") as f:
                json.dump({
                    "story_code": code,
                    "story_title": STORY_TITLES[code],
                    "chunk_index": c_idx,
                    "total_chunks": (len(items) + CHUNK_SIZE - 1) // CHUNK_SIZE,
                    "items": c_items,
                }, f, ensure_ascii=False, indent=2)
            story_chunks.append(c_name)

        n_pages = sum(1 for t in tokens if t["kind"] == "page")
        total_pages += n_pages
        total_entries += len(items)
        total_chunks += len(story_chunks)
        manifest[code] = {"pages": n_pages, "entries": len(items), "chunks": story_chunks}
        print(f"  {code} ({STORY_TITLES[code]:28s}): {n_pages:4d} pages | {len(items):4d} entries | {len(story_chunks):2d} chunks")

    with open(os.path.join(CHUNKS_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"TOTAL: {total_pages} pages, {total_entries} translatable entries across {total_chunks} chunks.")

if __name__ == "__main__":
    export_all_stories()
