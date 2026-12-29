import os
import re
import json
import sys

sys.path.insert(0, r".")
import script_codec as sc

WORK = os.environ.get("KURO_WORK", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXT = os.path.join(WORK, "extracted")
CHUNKS_DIR = os.path.join(WORK, "script_chunks")
TRANS_CHUNKS_DIR = os.path.join(WORK, "translated_chunks")
TRANS_TXT_DIR = os.path.join(WORK, "translated_txt")
os.makedirs(TRANS_TXT_DIR, exist_ok=True)

def validate_story_txt(code: str, orig_raw: bytes, new_raw: bytes):
    orig_lines = orig_raw.splitlines()
    new_lines = new_raw.splitlines()

    # 1. Exact # command and * checkpoint preservation
    orig_cmds = [l for l in orig_lines if l.startswith((b"#", b"*"))]
    new_cmds = [l for l in new_lines if l.startswith((b"#", b"*"))]
    assert orig_cmds == new_cmds, f"{code}: Command/label mismatch! orig={len(orig_cmds)} new={len(new_cmds)}"

    # 2. Exact % inline cue preservation
    def count_cues(lines):
        c = []
        for l in lines:
            if not l.startswith((b"#", b"*", b"$")) and l.startswith(b"%") and len(l) >= 2:
                c.append(l[:2])
        return c
    oc, nc = count_cues(orig_lines), count_cues(new_lines)
    assert oc == nc, f"{code}: Inline % cue mismatch! orig={len(oc)} new={len(nc)}"

    # 3. Validate every page block inside $
    in_page = False
    is_bunki = False
    page_line_cnt = 0
    bad_even = []
    bad_len = []
    bad_high = []
    max_page_lines = 0
    for lno, l in enumerate(new_lines, 1):
        if l.startswith(b"#bunki"):
            is_bunki = True
            in_page = False
            continue
        if l.startswith(b"$"):
            in_page = True
            page_line_cnt = 0
            continue
        if l.startswith((b"#", b"*")) or l == b"\x1a":
            in_page = False
            if not l.startswith((b"#pic", b"*")):
                is_bunki = False
            continue
        if in_page:
            if l == b"\x81\x40":
                if page_line_cnt > max_page_lines:
                    max_page_lines = page_line_cnt
                assert page_line_cnt <= 9, f"{code} L{lno}: Page has {page_line_cnt} > 9 lines!"
                in_page = False
                is_bunki = False
                continue
            if l == b"":
                page_line_cnt += 1
                continue
            check = l
            if check.startswith(b"%") and len(check) >= 2:
                check = check[2:]
            if check == b"":
                continue
            page_line_cnt += 1
            if len(check) % 2 != 0:
                bad_even.append((lno, check))
            if len(check) > 38:
                bad_len.append((lno, len(check), check))
            for b in check:
                if b >= 0x80:
                    bad_high.append((lno, hex(b), check))
                    break

    assert not bad_even, f"{code}: Odd byte-length lines: {bad_even[:5]}"
    assert not bad_len, f"{code}: Lines > 38 bytes: {bad_len[:5]}"
    assert not bad_high, f"{code}: Non-ASCII bytes in text: {bad_high[:5]}"
    return max_page_lines

def assemble_all():
    manifest = json.load(open(os.path.join(CHUNKS_DIR, "manifest.json"), encoding="utf-8"))
    total_missing = 0
    for code in sc.STORIES:
        tokens = json.load(open(os.path.join(CHUNKS_DIR, f"{code}_tokens.json"), encoding="utf-8"))
        tmap = {}
        for cname in manifest[code]["chunks"]:
            cpath = os.path.join(TRANS_CHUNKS_DIR, cname)
            assert os.path.exists(cpath), f"Missing translated chunk: {cpath}"
            chunk_t = json.load(open(cpath, encoding="utf-8"))
            tmap.update(chunk_t)

        # Verify every translatable entry is present
        missing = []
        for tok in tokens:
            if tok["kind"] != "page":
                continue
            pid = tok["id"]
            for eidx, ent in enumerate(tok["entries"]):
                if ent["type"] in ("text", "choice", "prompt") and ent["jp"].strip():
                    k = f"{pid}:{eidx}"
                    if k not in tmap or not tmap[k].strip():
                        missing.append((k, ent["jp"]))
        if missing:
            print(f"ERROR {code}: {len(missing)} missing translations! First 5: {missing[:5]}")
            total_missing += len(missing)
            continue

        orig_raw = open(os.path.join(EXT, code, f"{code}.TXT"), "rb").read()
        new_raw = sc.build_translated_txt(tokens, tmap, code)
        max_pl = validate_story_txt(code, orig_raw, new_raw)

        out_path = os.path.join(TRANS_TXT_DIR, f"{code}.TXT")
        with open(out_path, "wb") as f:
            f.write(new_raw)
        orig_sec = (len(orig_raw) + 2047) // 2048
        new_sec = (len(new_raw) + 2047) // 2048
        print(f"  OK {code}.TXT: {len(orig_raw):6d} B ({orig_sec:2d} sec) -> {len(new_raw):6d} B ({new_sec:2d} sec) | max_lines/page={max_pl}")

    assert total_missing == 0, f"Total missing translations: {total_missing}"
    print("\nALL 13 STORIES ASSEMBLED & VALIDATED 100% CLEAN!")

if __name__ == "__main__":
    assemble_all()
