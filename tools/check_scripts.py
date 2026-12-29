"""
Check the story scripts for faults that show script commands as text or freeze the game.

    python tools/check_scripts.py [folder with the .TXT files]

It reads each script the way the game does (text reader 0x8008a25c, fast-forward 0x8008b0b8),
including a button press at every single character, and compares the result with the Japanese
script in extracted/ if that is present. Exit code 1 if anything is wrong.
"""
import os
import re
import sys

WORK = os.environ.get("KURO_WORK", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STORIES = ["KM", "UM", "AU", "RA", "TK", "KK", "ON", "KY", "KT", "SS", "RN", "YM", "HO"]
MAX_LINES = 9
JP_PAUSE = {0x8148, 0x8142, 0x8149, 0x8176, 0x8178, 0x816A, 0x8163}   # ？。！」』）…

def is_pause(code, jp):
    return code in JP_PAUSE if jp else (code & 0xFF) < 8

def read_page(d, pos, jp):
    """Follow one text page from pos. Returns (position after it, chars, lines, faults)."""
    faults = []
    cells = []          # (position after the character, column, line)
    col = line = 0
    while True:
        if pos + 1 >= len(d):
            return pos, cells, line, faults + ["runs past the end of the script"]
        hi, lo = d[pos], d[pos + 1]
        pos += 2
        if hi == 0x0D:
            if lo != 0x0A:
                faults.append("lines are out of step")
                return pos, cells, line, faults
            line, col = line + 1, 0
            continue
        if hi == 0x25:                              # % = picture/sound cue, never drawn
            if not 0x31 <= lo <= 0x36:
                faults.append(f"bad cue %{chr(lo)}")
            continue
        code = hi << 8 | lo
        end = d[pos] == 0x0D
        if code == 0x8140 and end:
            return pos + 2, cells, line, faults     # page terminator
        if lo in (0x0D, 0x0A):
            faults.append("odd-length line")
            return pos, cells, line, faults
        if not jp and (hi >= 0x80 or lo >= 0x80):
            faults.append("untranslated Japanese text")
        if not jp and (hi in b"$*#" and not col or 0x24 in (hi, lo)):
            faults.append(f"command character in text: {chr(hi)}{chr(lo)}")
        cells.append((pos, col, line))
        col += 1
        if is_pause(code, jp) and end:
            pos, line, col = pos + 2, line + 1, 0

def fast_forward(d, pos, jp):
    """Button pressed while text appears: run to the next pause. Returns a fault or None."""
    while True:
        hi, lo = d[pos], d[pos + 1]
        pos += 2
        if hi == 0x0D:
            continue
        code = hi << 8 | lo
        end = d[pos] == 0x0D
        if code == 0x8140 and end:
            return "no pause before the end of the page (freezes if a button is pressed)"
        if hi == 0x25 and 0x31 <= lo <= 0x36:
            return f"%{chr(lo)} is drawn as text if a button is pressed"
        if is_pause(code, jp) and end:
            return None

def check(d, jp=False):
    """Returns (list of (line number, fault), commands/labels, number of text pages, cues)."""
    out, cmds, cues, pages = [], [], [], 0
    pos, choice = 0, False
    lineno = lambda p: d.count(b"\n", 0, p) + 1
    while pos < len(d):
        c = d[pos]
        if c == 0x1A:
            break
        eol = d.find(b"\r\n", pos)
        if c in b"#*":
            cmds.append(d[pos:eol])
            if d[pos:pos + 6] == b"#bunki":
                choice = True
            pos = eol + 2
            continue
        if c == 0x24:                               # $ = new page
            if d[pos:eol] not in (b"$", b"$start"):
                out.append((lineno(pos), f"bad page line {d[pos:eol]!r}"))
            pos = eol + 2
            if d[pos] in b"#*$":
                continue                            # empty page, as in the original
        start = pos
        pos, cells, lines, faults = read_page(d, pos, jp)
        pages += 1
        cues += re.findall(rb"(?m)^%.", d[start:pos])
        if not cells:
            faults.append("empty page")
        if not jp and lines > MAX_LINES:
            faults.append(f"{lines} lines on one page")
        if not jp and any(x[1] >= (19 if choice else 18) and d[x[0]-2:x[0]] != b" \x06" for x in cells):
            faults.append("line too wide")
        if not choice:                              # choices cannot be fast-forwarded
            for p, _, _ in cells:
                # a press on the last character of a sentence is handled by the pause itself
                if is_pause(d[p-2] << 8 | d[p-1], jp) and d[p] == 0x0D:
                    continue
                f = fast_forward(d, p, jp)
                if f:
                    faults.append(f)
        for f in dict.fromkeys(faults):
            out.append((lineno(start), f))
        if faults and pos < len(d) and any("step" in f or "odd" in f or "past" in f for f in faults):
            pos = d.find(b"\x81\x40\r\n", pos) + 4
            if pos < 4:
                break
        choice = False
    return out, cmds, pages, cues

def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WORK, "translated_txt")
    total = 0
    for code in STORIES:
        d = open(os.path.join(folder, f"{code}.TXT"), "rb").read()
        faults, cmds, pages, cues = check(d)
        orig = os.path.join(WORK, "extracted", code, f"{code}.TXT")
        note = "Japanese script not found, commands not compared"
        if os.path.exists(orig):
            jf, jcmds, jpages, jcues = check(open(orig, "rb").read(), jp=True)
            note = f"Japanese: {jpages} pages, {len(jf)} faults"
            blank = [x for x in faults if x[1] == "empty page"]
            if len(blank) == sum(f == "empty page" for _, f in jf):     # ON has one in the original too
                faults = [x for x in faults if x not in blank]
            if cmds != jcmds:
                faults.append((0, "commands or labels differ from the Japanese script"))
            if cues != jcues:
                faults.append((0, "% cues differ from the Japanese script"))
        print(f"{code}: {pages} pages, {len(cmds)} commands, {len(cues)} cues, {len(faults)} faults ({note})")
        for ln, f in faults:
            print(f"    line {ln}: {f}")
        total += len(faults)
    print("ALL SCRIPTS OK" if not total else f"{total} FAULTS")
    return 1 if total else 0

if __name__ == "__main__":
    sys.exit(main())
