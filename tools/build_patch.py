import os
import re
import glob
import struct
import shutil
from PIL import Image, ImageDraw, ImageFont

WORK = os.environ.get("KURO_WORK", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXT = os.path.join(WORK, "extracted")
TRANS_DIR = os.path.join(WORK, "translated_txt")
os.makedirs(TRANS_DIR, exist_ok=True)

# ============================================================================
# 1. MODE 2 FORM 1 EDC & REED-SOLOMON ECC (verified bit-exact against kuro.bin)
# ============================================================================
def _make_edc_table():
    tbl = []
    for i in range(256):
        x = i
        for _ in range(8):
            x = (x >> 1) ^ 0xD8018001 if (x & 1) else (x >> 1)
        tbl.append(x)
    return tbl

EDC_TBL = _make_edc_table()

def calc_edc(data: bytes) -> int:
    edc = 0
    for b in data:
        edc = (edc >> 8) ^ EDC_TBL[(edc ^ b) & 0xFF]
    return edc

ECC_F_LUT = [0] * 256
ECC_B_LUT = [0] * 256
for _i in range(256):
    _j = (_i << 1) ^ (0x11D if (_i & 0x80) else 0)
    ECC_F_LUT[_i] = _j
    ECC_B_LUT[_i ^ _j] = _i

def _ecc_compute_block(src, major_count, minor_count, major_mult, minor_inc, dest, dest_off):
    size = major_count * minor_count
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        ecc_a = 0
        ecc_b = 0
        for _ in range(minor_count):
            temp = src[index]
            index += minor_inc
            if index >= size:
                index -= size
            ecc_a ^= temp
            ecc_b ^= temp
            ecc_a = ECC_F_LUT[ecc_a]
        ecc_a = ECC_B_LUT[ECC_F_LUT[ecc_a] ^ ecc_b]
        dest[dest_off + major] = ecc_a
        dest[dest_off + major + major_count] = ecc_a ^ ecc_b

def build_mode2_form1_sector(lba: int, subheader: bytes, user_data: bytes) -> bytes:
    assert len(subheader) == 8 and len(user_data) == 2048
    sec = bytearray(2352)
    sec[0:12] = b"\x00\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\x00"
    f_tot = lba + 150
    mm = f_tot // (75 * 60)
    ss = (f_tot // 75) % 60
    ff = f_tot % 75
    def bcd(n): return ((n // 10) << 4) | (n % 10)
    sec[12:16] = bytes([bcd(mm), bcd(ss), bcd(ff), 2])
    sec[16:24] = subheader
    sec[24:24 + 2048] = user_data
    edc = calc_edc(sec[16:2072])
    struct.pack_into("<I", sec, 2072, edc)
    ecc_src = bytearray(2236)
    ecc_src[4:2064] = sec[16:2076]
    _ecc_compute_block(ecc_src, 86, 24, 2, 86, sec, 2076)
    ecc_src[2064:2236] = sec[2076:2248]
    _ecc_compute_block(ecc_src, 52, 43, 86, 88, sec, 2248)
    return bytes(sec)

# ============================================================================
# 2. 8x16 4BPP ENGLISH FONT GENERATOR (128 glyphs * 64 bytes = 8,192 bytes)
# ============================================================================
# Pause-triggering duplicate glyphs at codes 0x01..0x07:
PAUSE_CHAR_MAP = {
    0x01: ".",
    0x02: "?",
    0x03: "!",
    0x04: '"',
    0x05: ")",
    0x06: " ",
    0x07: "'",
}

def render_font_8x16(ttf_path: str, base_size: int = 12, y_offset: int = 1, gamma: float = 0.75, boost: float = 1.15) -> bytes:
    table = bytearray(128 * 64)
    font_cache = {}
    def get_font(sz):
        if sz not in font_cache:
            font_cache[sz] = ImageFont.truetype(ttf_path, sz)
        return font_cache[sz]

    for code in range(128):
        if code in PAUSE_CHAR_MAP:
            ch = PAUSE_CHAR_MAP[code]
        elif 0x20 <= code <= 0x7E:
            ch = chr(code)
        else:
            ch = " "
        img_hi = Image.new("L", (32, 64), 0)
        draw = ImageDraw.Draw(img_hi)
        if ch != " ":
            sz_hi = base_size * 4
            f_hi = get_font(sz_hi)
            bbox = draw.textbbox((0, 0), ch, font=f_hi)
            gw = bbox[2] - bbox[0]
            cur_y = y_offset * 4
            # Keep exact full height/baseline for every glyph; gently condense wide glyphs (m/w/M/W) horizontally!
            if gw > 28:
                tmp = Image.new("L", (gw + 4, 64), 0)
                td = ImageDraw.Draw(tmp)
                td.text((-bbox[0] + 2, cur_y), ch, font=f_hi, fill=255)
                tmp = tmp.resize((30, 64), Image.Resampling.LANCZOS)
                img_hi.paste(tmp, (1, 0))
            else:
                x0 = (30 - gw) // 2 - bbox[0]
                draw.text((x0, cur_y), ch, font=f_hi, fill=255)
        img = img_hi.resize((8, 16), Image.Resampling.LANCZOS)
        px = img.load()
        for y in range(16):
            row_vals = []
            for x in range(8):
                v = px[x, y] / 255.0
                if v > 0.06:
                    v = min(1.0, (v ** gamma) * boost)
                    q = max(1, min(15, int(round(v * 15))))
                else:
                    q = 0
                row_vals.append(q)
            for x in range(0, 8, 2):
                table[code * 64 + y * 4 + (x // 2)] = (row_vals[x] & 0xF) | ((row_vals[x + 1] & 0xF) << 4)
    return bytes(table)

# ============================================================================
# 3. COMPLETE UI / MENU / SOUND TEST / MEMORY CARD TRANSLATIONS FOR SLPS_005.05
# ============================================================================
# All 13 story titles (consistent across chapter select, sound test, and scripts):
#   TK: 鉄橋         -> Iron Bridge
#   UM: 運命の扉     -> Door of Fate
#   AU: 雨に泣いている -> Crying in the Rain
#   RA: ラミア       -> Lamia
#   KM: 仮面         -> The Mask
#   KK: 今昔鬼譚     -> Tales of Demons
#   ON: 女嫌い       -> Misogynist
#   KY: 殺し屋       -> The Hitman
#   KT: 彼女の図書館 -> Her Library
#   SS: 節制         -> Temperance
#   RN: RUNNER       -> RUNNER
#   YM: 闇に舞う雪は -> Snow in Darkness
#   HO: 羽音         -> Sound of Wings

UI_TRANSLATIONS = {
    # Main menu / Chapter select / Prompts
    "正常にセーブできませんでした。": "Failed to save properly.",
    "\u3000\u3000\u3000もう一度セーブしますか？": "   Try saving again?",
    "運命の扉": "Door of Fate",
    "雨に泣いている": "Crying in the Rain",
    "今昔鬼譚": "Tales of Demons",
    "彼女の図書館": "Her Library",
    "ＲＵＮＮＥＲ": "RUNNER",
    "闇に舞う雪は": "Snow in Darkness",
    "一度読んだシナリオですが、": "You have already read this story.",
    "\u3000\u3000\u3000もう一度読みますか？": "   Read it again?",
    "はじめから": "New Game",
    "「鉄\u3000橋」": "\"Iron Bridge\"",
    "つづきから": "Continue",
    "環境\u3000設定": "Options",
    "仮面": "The Mask",
    "ラミア": "Lamia",
    "節制": "Temperance",
    "女嫌い": "Misogynist",
    "羽音": "Sound of Wings",
    "殺し屋": "The Hitman",
    "はい": "Yes",
    "いいえ": "No",
    "やめる": "Back",

    # Memory Card screens (note: some are displayed on consecutive lines!)
    "ロードしたデータ": "The loaded data",
    "は壊れています。": "is corrupted.",
    "最初からゲームを": "Starting the game",
    "はじめます": "from the beginning.",
    "メモリーカード": "Memory Card",
    "アクセス中": "Accessing...",
    "ロード中": "Loading...",
    "エラーが発生しま": "An error has",
    "した。": "occurred.",
    "もう一度ロード": "Try loading",
    "しますか？": "again?",
    "セーブ中": "Saving...",
    "もう一度セーブ": "Try saving",
    "フォーマット中": "Formatting...",
    "メモリーカードを": "Do not remove",
    "抜かないでくださ": "the Memory Card",
    "い。": "please.",
    "もう一度フォーマ": "Try formatting",
    "ットしますか？": "again?",
    "ここにセーブしま": "Save data here?",
    "すか？": "",
    "フォーマット": "Format",
    "フォーマットされ": "This card is not",
    "ていませんが、": "formatted yet.",
    "フォーマットしま": "Format it now?",
    "メモリーカードが": "No Memory Card",
    "ささっていません。": "is inserted.",
    "さしてください。": "Please insert one.",
    "さしてません": "Not inserted",
    "さした": "Inserted",
    "エラー": "Error",
    "メモリーカードの空きがありません。": "Not enough free Memory Card blocks.",
    "ゲームデータをセーブするには１ブロ": "Saving game data requires at least",
    "ック以上の空きのあるメモリーカード": "1 free block on a Memory Card.",
    "が必要です。": "",
    "データ無し": "No Data",
    "セーブしない": "Don't Save",
    "ロードしない": "Don't Load",
    "セーブ": "Save",
    "ロード": "Load",
    "使用中": "In Use",
    "１：": "1:",
    "２：": "2:",
    "３：": "3:",

    # Options menu
    "環境設定": "Options",
    "文字速度": "Text Speed",
    "文字書体": "Font Style",
    "音声出力": "Audio Mode",
    "音楽テスト": "Sound Test",
    "ステレオ": "Stereo",
    "モノラル": "Mono",
    "半古印体": "Horror Serif",
    "角ゴシック体": "Clean Sans",
    "はやい": "Fast",
    "ふつう": "Normal",
    "おそい": "Slow",

    # Debug menu (if ever reached)
    "デバグ": "Debug",
    "しない": "Off",
    "分岐１": "Branch 1",
    "分岐２": "Branch 2",
    "分岐３": "Branch 3",
    "分岐４": "Branch 4",
    "分岐５": "Branch 5",
    "分岐６": "Branch 6",

    # Sound Test Track Names
    "口笛とブラシ": "Whistle & Brushes",
    "小さな不安": "A Small Unease",
    "やってきた怪奇": "The Strange Arrives",
    "不安のワルツ": "Waltz of Unease",
    "恐怖１６ビート": "16-Beat Terror",
    "怪奇モールス": "Eerie Morse Code",
    "口笛マーチ": "Whistling March",
    "アクションビート": "Action Beat",
    "シティポップス": "City Pops",
    "怪奇タンバリン": "Eerie Tambourine",
    "疑惑のつまみ弦": "Plucked Suspicion",
    "追跡のビート": "Beat of Pursuit",
    "雨メインテーマ": "Rain Main Theme",
    "真由子のテーマ": "Mayuko's Theme",
    "壊れる日常": "Shattering Routine",
    "ラミアのテーマ": "Lamia's Theme",
    "悲しい家庭": "A Sad Home",
    "…怪奇…": "...Uncanny...",
    "ラミアはそこに": "Lamia Is There",
    "血まみれの惨劇": "Bloody Tragedy",
    "恐怖の出迎え": "Dreaded Welcome",
    "恐怖南極物語": "Antarctic Terror",
    "ペンダント": "The Pendant",
    "やり切れぬ思い": "Unbearable Grief",
    "地下の恐怖": "Terror Below",
    "オルゴールⅡ": "Music Box II",
    "少女のささやき": "Girl's Whisper",
    "オルゴールⅢ": "Music Box III",
    "巨大な闇": "Vast Darkness",
    "昔語りⅠ": "Old Tale I",
    "闇夜の探検": "Night Exploration",
    "恐怖！！": "Terror!!",
    "昔語りⅡ": "Old Tale II",
    "寂しげな瞬間": "A Lonely Moment",
    "迫りくる影Ⅰ": "Looming Shadow I",
    "不安が……": "Unease...",
    "迫りくる影Ⅱ": "Looming Shadow II",
    "静かにピアノ": "Quiet Piano",
    "朝のピアノ": "Morning Piano",
    "不安なピアノ": "Anxious Piano",
    "恐怖再来": "Terror Returns",
    "暗欝なピアノ": "Gloomy Piano",
    "日常のピアノⅡ": "Daily Piano II",
    "ピアノ不協和音": "Piano Dissonance",
    "顔のない恐怖": "Faceless Terror",
    "さまよう怨霊": "Wandering Spirit",
    "緊迫のピアノ": "Tense Piano",
    "フルート＆弦": "Flute & Strings",
    "日常ポップスⅠ": "Daily Pops I",
    "不条理のリズム": "Absurd Rhythm",
    "日常スクラッチ": "Daily Scratch",
    "チャカポコ中国": "Playful Chinese",
    "怪しい日常": "Suspicious Days",
    "ヤバイ！恐怖": "Watch Out! Terror",
    "不安のコーラス": "Anxious Chorus",
    "日常ポップスⅡ": "Daily Pops II",
    "不条理な買い物": "Absurd Shopping",
    "怪奇逆回転": "Eerie Backmasking",
    "日常ポップス": "Daily Pops",
    "今日も今日とて": "Another Usual Day",
    "怪しの調べ": "Eerie Melody",
    "重大な過失": "A Fatal Mistake",
    "安らかなピアノ": "Peaceful Piano",
    "ピアノメロディー": "Piano Melody",
    "悲しみの弦": "Sorrowful Strings",
    "チャイニーズⅠ": "Chinese I",
    "怪しい気配": "Eerie Presence",
    "チャイニーズⅡ": "Chinese II",
    "疑惑の四重奏": "Quartet of Doubt",
    "不安のピアノ": "Uneasy Piano",
    "日常のピアノⅠ": "Daily Piano I",
    "平和な家庭": "Peaceful Home",
    "ランナー": "RUNNER",
    "哀愁の男": "Melancholy Man",
    "食堂にて": "At the Diner",
    "恐怖の琴線": "Strings of Fear",
    "殺し屋の悲しみ": "Hitman's Sorrow",
    "走れチョッパー": "Run, Chopper",
    "慌ただしい日常": "Hectic Everyday",
    "メインテーマ": "Main Theme",
    "美帆のテーマⅠ": "Miho's Theme I",
    "美帆のテーマⅡ": "Miho's Theme II",
    "漠然とした不安": "Vague Unease",
    "《奴》来襲": "It Strikes",
    "迫りくる足音": "Closing Footsteps",
    "美帆のテーマⅢ": "Miho's Theme III",
    "美帆のテーマⅣ": "Miho's Theme IV",
    "《奴》来襲Ⅱ": "It Strikes II",
    "意外な真実": "Unexpected Truth",
    "仮\u3000面": "The Mask",
    "不条理": "Absurdity",
    "羽\u3000音": "Sound of Wings",
    "節\u3000制": "Temperance",
    "走る！": "Run!",
    "追跡": "Pursuit",
    "尾行": "Tailing",
    "惨状": "Carnage",
    "危機": "Crisis",
}

# Story select screen: right-hand titles start at column 11 and only 8 cells
# (16 characters) fit before the screen edge, so longer titles need a short form
# there. Everywhere else (sound test etc.) keeps the full title.
SELECT_RIGHT_COLUMN = 11
SELECT_RIGHT_MAX_CHARS = 16
SELECT_SHORT_TITLES = {
    "Crying in the Rain": "Crying in Rain",
}

# Floating-letter cutscene overrides (exact call-site PC -> 2-byte ASCII pair!)
# Line 1 (15 pairs): "Please cure Mother's illness. "
FLOATING_LINE1 = "Please cure Mother's illness. "
FLOATING_PC1 = [
    0x800be870, 0x800be8bc, 0x800be908, 0x800be954, 0x800be9a0,
    0x800be9ec, 0x800bea38, 0x800bea84, 0x800bead0, 0x800beb1c,
    0x800beb68, 0x800bebb4, 0x800bec00, 0x800bec4c, 0x800bec98,
]
# Line 2 (13 pairs): "Bring Mother back to life."
FLOATING_LINE2 = "Bring Mother back to life."
FLOATING_PC2 = [
    0x800bed74, 0x800bedc0, 0x800bee0c, 0x800bee58, 0x800beea4,
    0x800beef0, 0x800bef3c, 0x800bef88, 0x800befd4, 0x800bf020,
    0x800bf06c, 0x800bf0b8, 0x800bf104,
]

# ============================================================================
# 4. MIPS ASSEMBLER HELPERS & SLPS_005.05 PATCHER
# ============================================================================
def mips_j(addr): return 0x08000000 | ((addr & 0x0FFFFFFF) >> 2)
def mips_jal(addr): return 0x0C000000 | ((addr & 0x0FFFFFFF) >> 2)
def mips_lui(rt, imm): return 0x3C000000 | (rt << 16) | (imm & 0xFFFF)
def mips_addiu(rt, rs, simm): return 0x24000000 | (rs << 21) | (rt << 16) | (simm & 0xFFFF)
def mips_ori(rt, rs, imm): return 0x34000000 | (rs << 21) | (rt << 16) | (imm & 0xFFFF)
def mips_andi(rt, rs, imm): return 0x30000000 | (rs << 21) | (rt << 16) | (imm & 0xFFFF)
def mips_sltiu(rt, rs, imm): return 0x2C000000 | (rs << 21) | (rt << 16) | (imm & 0xFFFF)
def mips_srl(rd, rt, sa): return (rt << 16) | (rd << 11) | (sa << 6) | 2
def mips_sll(rd, rt, sa): return (rt << 16) | (rd << 11) | (sa << 6) | 0
def mips_addu(rd, rs, rt): return (rs << 21) | (rt << 16) | (rd << 11) | 0x21
def mips_lw(rt, rs, simm): return 0x8C000000 | (rs << 21) | (rt << 16) | (simm & 0xFFFF)
def mips_sw(rt, rs, simm): return 0xAC000000 | (rs << 21) | (rt << 16) | (simm & 0xFFFF)
def mips_lhu(rt, rs, simm): return 0x94000000 | (rs << 21) | (rt << 16) | (simm & 0xFFFF)
def mips_bne(rs, rt, pc, target): return 0x14000000 | (rs << 21) | (rt << 16) | (((target - (pc + 4)) >> 2) & 0xFFFF)
def mips_beq(rs, rt, pc, target): return 0x10000000 | (rs << 21) | (rt << 16) | (((target - (pc + 4)) >> 2) & 0xFFFF)
def mips_slt(rd, rs, rt): return (rs << 21) | (rt << 16) | (rd << 11) | 0x2A
def mips_jr(rs): return (rs << 21) | 8

R_ZERO, R_AT, R_V0, R_V1 = 0, 1, 2, 3
R_A0, R_A1, R_A2, R_A3 = 4, 5, 6, 7
R_T0, R_T1, R_T2, R_T3, R_T4, R_T5, R_T6 = 8, 9, 10, 11, 12, 13, 14
R_SP, R_FP, R_RA = 29, 30, 31

def split_hi_lo(addr: int):
    lo = addr & 0xFFFF
    hi = (addr >> 16) & 0xFFFF
    if lo >= 0x8000:
        hi = (hi + 1) & 0xFFFF
        lo = lo - 0x10000
    return hi, lo

def patch_exe(orig_exe: bytes) -> bytes:
    exe = bytearray(orig_exe)
    BASE = 0x80080000
    def w32(vaddr, val):
        struct.pack_into("<I", exe, 0x800 + (vaddr - BASE), val)
    def r32(vaddr):
        return struct.unpack_from("<I", exe, 0x800 + (vaddr - BASE))[0]

    # ------------------------------------------------------------------
    # A. Hook get_glyph (0x8009f660) -> fast ASCII pair compositor @ 0x800ffe00
    # ------------------------------------------------------------------
    # Displaced instructions at 0x8009f660..0x8009f664:
    #   8009f660: 27bdf7a8  addiu sp, sp, -2136
    #   8009f664: afbf0850  sw ra, 2128(sp)
    assert r32(0x8009f660) == 0x27bdf7a8
    assert r32(0x8009f664) == 0xafbf0850

    CAVE = 0x80081820  # Pure .rodata (unused debug printf strings), never cleared by BSS!
    w32(0x8009f660, mips_j(CAVE))
    w32(0x8009f664, 0) # nop

    # Build fast ASCII pair compositor at CAVE:
    # Input: a0 = uint16 code ((left<<8)|right), a1 = uint8* out128
    # If (a0 & 0xFFFF) >= 0x8000: fallback to Japanese get_glyph!
    # Else:
    #   t0 = (a0 >> 8) & 0x7F  (left char)
    #   t1 = a0 & 0x7F         (right char)
    #   t2 = 0x801066bc + (t0 << 6)
    #   t3 = 0x801066bc + (t1 << 6)
    #   t4 = 16
    # loop:
    #   t5 = lw 0(t2); t6 = lw 0(t3)
    #   sw t5, 0(a1); sw t6, 4(a1)
    #   t2 += 4; t3 += 4; a1 += 8; t4 -= 1
    #   bne t4, zero, loop; nop
    #   jr ra; nop
    # fallback:
    #   addiu sp, sp, -2136
    #   sw ra, 2128(sp)
    #   j 0x8009f668; nop
    insns = []
    pc = CAVE
    def emit(w):
        nonlocal pc
        insns.append((pc, w))
        pc += 4

    emit(mips_andi(R_T0, R_A0, 0xFFFF))        # t0 = a0 & 0xFFFF
    emit(mips_srl(R_T0, R_T0, 8))              # t0 = hi byte (0..255)
    emit(mips_sltiu(R_T1, R_T0, 0x80))         # t1 = (hi < 0x80)
    fallback_branch_idx = len(insns)
    emit(0)                                    # beq t1, zero, fallback (patched below)
    emit(0)                                    # nop
    # ASCII fast path:
    emit(mips_andi(R_T1, R_A0, 0x7F))          # t1 = lo & 0x7F
    emit(mips_sll(R_T0, R_T0, 6))              # t0 = hi * 64
    emit(mips_sll(R_T1, R_T1, 6))              # t1 = lo * 64
    f_hi, f_lo = split_hi_lo(0x801066bc)
    emit(mips_lui(R_T2, f_hi))
    emit(mips_addiu(R_T2, R_T2, f_lo))         # t2 = 0x801066bc
    emit(mips_addu(R_T3, R_T2, R_T1))          # t3 = srcR
    emit(mips_addu(R_T2, R_T2, R_T0))          # t2 = srcL
    emit(mips_ori(R_T4, R_ZERO, 16))           # t4 = 16 rows
    loop_pc = pc
    emit(mips_lw(R_T5, R_T2, 0))
    emit(mips_lw(R_T6, R_T3, 0))
    emit(mips_addiu(R_T2, R_T2, 4))
    emit(mips_addiu(R_T3, R_T3, 4))
    emit(mips_sw(R_T5, R_A1, 0))
    emit(mips_sw(R_T6, R_A1, 4))
    emit(mips_addiu(R_T4, R_T4, -1))
    emit(mips_bne(R_T4, R_ZERO, pc, loop_pc))
    emit(mips_addiu(R_A1, R_A1, 8))            # delay slot: a1 += 8
    emit(mips_jr(R_RA))
    emit(0)                                    # nop
    fallback_pc = pc
    # Patch beq t1, zero, fallback_pc
    b_pc, _ = insns[fallback_branch_idx]
    insns[fallback_branch_idx] = (b_pc, mips_beq(R_T1, R_ZERO, b_pc, fallback_pc))
    # Fallback to Japanese get_glyph
    emit(0x27bdf7a8)                           # addiu sp, sp, -2136
    emit(0xafbf0850)                           # sw ra, 2128(sp)
    emit(mips_j(0x8009f668))
    emit(0)                                    # nop

    for addr, word in insns:
        w32(addr, word)
    print(f"Wrote get_glyph ASCII fast-path at 0x{CAVE:08x}..0x{pc:08x} ({len(insns)} insns)")

    # ------------------------------------------------------------------
    # B. Patch 3 line-end punctuation pause checks -> trigger on (code & 0xFF) < 8
    # ------------------------------------------------------------------
    def patch_pause_check(start_pc, end_pc, pause_target, cont_target):
        # Verify first word is lhu v0, 32(fp) = 0x97c20020
        assert r32(start_pc) == 0x97c20020, f"Unexpected at 0x{start_pc:08x}: {hex(r32(start_pc))}"
        seq = [
            mips_lhu(R_V0, R_FP, 32),
            0,                                  # nop (load delay)
            mips_andi(R_V0, R_V0, 0xFF),
            mips_sltiu(R_V1, R_V0, 8),
            mips_bne(R_V1, R_ZERO, start_pc + 16, pause_target),
            0,                                  # nop
            mips_j(cont_target),
            0,                                  # nop
        ]
        for i, w in enumerate(seq):
            w32(start_pc + i * 4, w)
        for p in range(start_pc + len(seq) * 4, end_pc, 4):
            w32(p, 0)

    patch_pause_check(0x8008a440, 0x8008a4b8, 0x8008a4b8, 0x8008a6f4)
    patch_pause_check(0x8008b250, 0x8008b2c8, 0x8008b2c8, 0x8008b550)
    patch_pause_check(0x800a6258, 0x800a62a0, 0x800a62a0, 0x800a6350)
    print("Patched 3 line-end punctuation pause checks.")

    # ------------------------------------------------------------------
    # C. Patch choice row markers: 壱/弐/参 -> 1./2./3. (0x312e/0x322e/0x332e)
    # ------------------------------------------------------------------
    choice_patches = [
        (0x800a6354, 0x88eb, 0x312e),
        (0x800a638c, 0x88eb, 0x312e),
        (0x800a6364, 0x93f3, 0x322e),
        (0x800a63ac, 0x93f3, 0x322e),
        (0x800a6374, 0x8e51, 0x332e),
        (0x800a63cc, 0x8e51, 0x332e),
    ]
    for addr, old_imm, new_imm in choice_patches:
        w = r32(addr)
        assert (w & 0xFFFF) == old_imm, f"Mismatch at 0x{addr:08x}: {hex(w)}"
        w32(addr, (w & 0xFFFF0000) | new_imm)
    print("Patched 6 choice marker checks (1./2./3.).")

    # ------------------------------------------------------------------
    # D. Patch OP.TXT EOF marker: 'e' (0x65) -> 0x1A
    # ------------------------------------------------------------------
    for addr in (0x800bf624, 0x800bf634):
        w = r32(addr)
        assert (w & 0xFFFF) == 0x0065
        w32(addr, (w & 0xFFFF0000) | 0x001A)
    print("Patched OP.TXT EOF marker ('e' -> 0x1A).")

    # ------------------------------------------------------------------
    # E. Relocate ALL 0x8008902c UI strings into verified pure-UI .rodata slots
    # ------------------------------------------------------------------
    # 100% audited read-only UI/debug string blocks (ZERO non-UI refs, ZERO jump tables, ZERO .data/BSS!)
    pools = [
        (0x80081898, 0x80081c18),  # 896 B (after CAVE @ 0x80081820..0x80081890)
        (0x800809d4, 0x80080a30),  #  92 B
        (0x80080a74, 0x80080aa4),  #  48 B
        (0x80080ba8, 0x80080be0),  #  56 B (stops strictly BEFORE 0x80080be0 '\OP01.STR;1 842'!)
        (0x80080bf0, 0x80080c20),  #  48 B (starts strictly AFTER '\OP01.STR;1 842'!)
        (0x80080c90, 0x80080cb8),  #  40 B (dead debug printf)
        (0x80080df4, 0x80080e50),  #  92 B (dead debug printf)
        (0x80081584, 0x800815cc),  #  72 B
        (0x800817f0, 0x8008180c),  #  28 B (stops strictly BEFORE 0x8008180c 'BISLPS-00505KURPS'!)
        (0x80081cb4, 0x80081cf0),  #  60 B
        (0x80081d08, 0x80081d98),  # 144 B
        (0x80081e08, 0x80081e70),  # 104 B (stops strictly BEFORE 0x80081e70 'studioB 6'!)
        (0x80081fa4, 0x80082018),  # 116 B
        (0x8008213c, 0x8008219c),  #  96 B
        (0x80082294, 0x80082308),  # 116 B
        (0x80082464, 0x800824cc),  # 104 B
        (0x80082600, 0x800826a8),  # 168 B
        (0x80082854, 0x800828d0),  # 124 B
        (0x80082a28, 0x80082a7c),  #  84 B
        (0x80082b78, 0x80082c10),  # 152 B
        (0x80082d88, 0x80082db8),  #  48 B
        (0x80082e50, 0x80082e80),  #  48 B
        (0x80082fa8, 0x80083040),  # 152 B
    ]
    pool_idx = 0
    pool_ptr = pools[0][0]
    interned = {}

    def alloc_str(text: str) -> int:
        nonlocal pool_idx, pool_ptr
        # Pad ASCII text to EVEN length so 0x8008902c (2 bytes/step) never reads past NUL!
        b = text.encode("ascii")
        if len(b) % 2 == 1:
            b += b" "
        b += b"\x00"
        if b in interned:
            return interned[b]
        while pool_ptr + len(b) > pools[pool_idx][1]:
            pool_idx += 1
            assert pool_idx < len(pools), f"Ran out of EXE rodata string pool space! Needed {len(b)}B for {text!r}"
            pool_ptr = pools[pool_idx][0]
        addr = pool_ptr
        off = 0x800 + (addr - BASE)
        exe[off:off + len(b)] = b
        pool_ptr += len(b)
        interned[b] = addr
        return addr

    # Build map of floating-letter call-site overrides
    float_overrides = {}
    for i, fpc in enumerate(FLOATING_PC1):
        float_overrides[fpc] = FLOATING_LINE1[i*2 : i*2 + 2]
    for i, fpc in enumerate(FLOATING_PC2):
        float_overrides[fpc] = FLOATING_LINE2[i*2 : i*2 + 2]

    # Walk all 330 calls to 0x8008902c
    nwords = (len(exe) - 0x800) // 4
    jal_draw = 0x0c000000 | ((0x8008902c & 0x0FFFFFFF) >> 2)
    patched_ui_calls = 0
    untranslated = set()

    def draw_column(idx):
        """Column argument (a2) of the draw call at word idx, or None if not a constant."""
        for k in range(idx + 1, max(0, idx - 30), -1):  # idx + 1 = delay slot
            w = r32(BASE + k * 4)
            if (w & 0xFFFF0000) == 0x34060000:          # ori a2, zero, imm
                return w & 0xFFFF
            if k < idx and (w >> 26) == 3:              # reached the previous call
                return None
        return None

    for idx in range(nwords):
        if r32(BASE + idx * 4) != jal_draw:
            continue
        call_pc = BASE + idx * 4
        target_reg = 4 # a0
        lo_imm = None
        lo_pc = None
        hi_imm = None
        hi_pc = None
        for k in range(idx - 1, max(0, idx - 30), -1):
            w = r32(BASE + k * 4)
            op = (w >> 26) & 0x3F
            rs = (w >> 21) & 0x1F
            rt = (w >> 16) & 0x1F
            rd = (w >> 11) & 0x1F
            fn = w & 0x3F
            imm = w & 0xFFFF
            simm = imm - 0x10000 if imm >= 0x8000 else imm
            if op == 0 and fn == 0x21 and rd == target_reg and rt == 0:
                target_reg = rs
            elif op == 9 and rt == target_reg and lo_imm is None:
                lo_imm = simm
                lo_pc = BASE + k * 4
                target_reg = rs
            elif op == 0x0f and rt == target_reg:
                hi_imm = imm << 16
                hi_pc = BASE + k * 4
                break
            elif op == 0x23 and rt == target_reg:
                break
        if hi_imm is None or lo_imm is None:
            continue
        str_addr = (hi_imm + lo_imm) & 0xFFFFFFFF
        str_off = 0x800 + (str_addr - BASE)
        end_off = orig_exe.find(b"\x00", str_off)
        jp = orig_exe[str_off:end_off].decode("cp932", errors="replace")

        if lo_pc in float_overrides:
            en = float_overrides[lo_pc]
        elif jp in UI_TRANSLATIONS:
            en = UI_TRANSLATIONS[jp]
            if draw_column(idx) == SELECT_RIGHT_COLUMN:
                en = SELECT_SHORT_TITLES.get(en, en)
                assert len(en) <= SELECT_RIGHT_MAX_CHARS, f"Too long for the right column: {en!r}"
        else:
            untranslated.add(jp)
            continue

        new_addr = alloc_str(en)
        nhi, nlo = split_hi_lo(new_addr)
        w_hi = r32(hi_pc)
        w_lo = r32(lo_pc)
        w32(hi_pc, (w_hi & 0xFFFF0000) | (nhi & 0xFFFF))
        w32(lo_pc, (w_lo & 0xFFFF0000) | (nlo & 0xFFFF))
        patched_ui_calls += 1

    # ------------------------------------------------------------------
    # F. Developers' debug menu: hold L1+R1 while a story shows "Now Loading"
    # ------------------------------------------------------------------
    # The menu at 0x800a76f8 (Debug/Off, then Branch 1-6) is complete, but nothing calls it.
    # It takes the script position and returns the position to start from.
    DEBUG_CAVE = 0x800c481c      # unused movie function, 62 words up to 0x800c4914
    DEBUG_CAVE_END = 0x800c4914
    DEBUG_MENU, READ_PAD, WAIT_RELEASE = 0x800a76f8, 0x800db998, 0x8008add0
    BUTTONS = 0x000c             # L1 (4) + R1 (8)
    assert r32(DEBUG_CAVE) == 0x27bdffd0 and r32(DEBUG_CAVE_END) == 0x27bdffe8
    assert [r32(a) for a in (0x8008a064, 0x8008a068, 0x8008a06c, 0x8008a168)] == [0x0802281d, 0, 0x0802285c, 0x08022819]
    assert r32(0x800a75fc) == mips_j(0x800a753c) and r32(0x800a7600) == 0

    menu_len, search_len = 27, 12
    LIMIT = DEBUG_CAVE + (menu_len + search_len) * 4   # end of script for the label search
    SEARCH = DEBUG_CAVE + menu_len * 4
    lim_hi, lim_lo = split_hi_lo(LIMIT)
    menu = [
        mips_addiu(R_SP, R_SP, -0x20),
        mips_sw(R_RA, R_SP, 0x1c),
        mips_sw(R_A0, R_SP, 0x18),
        mips_jal(READ_PAD), mips_ori(R_A0, R_ZERO, 1),
        mips_andi(R_V0, R_V0, BUTTONS),
        mips_ori(R_V1, R_ZERO, BUTTONS),
        mips_bne(R_V0, R_V1, DEBUG_CAVE + 7 * 4, DEBUG_CAVE + 21 * 4), 0,
        mips_jal(WAIT_RELEASE), 0,
        mips_lw(R_V0, R_FP, 0x14),          # script size (the loader's local)
        mips_lui(R_AT, lim_hi),
        mips_sw(R_V0, R_AT, lim_lo),
        mips_sw(R_ZERO, R_SP, 0x14 - 0xe0), # the menu never sets this draw option (0 = white text)
        mips_jal(DEBUG_MENU), mips_lw(R_A0, R_SP, 0x18),
        mips_sw(R_V0, R_SP, 0x18),
        mips_lui(R_V1, 0x7fff),             # no limit again for normal bookmarks
        mips_lui(R_AT, lim_hi),
        mips_sw(R_V1, R_AT, lim_lo),
        mips_lw(R_V0, R_SP, 0x18),          # exit
        mips_lw(R_RA, R_SP, 0x1c),
        mips_addiu(R_SP, R_SP, 0x20),
        mips_jr(R_RA), 0,
        0,
    ]
    # The label search never stopped if the story has no such branch, which froze the game.
    # Past the end of the script, return the position the search started from instead.
    search = [
        mips_lw(R_V0, R_FP, 0x3c),
        mips_lui(R_V1, lim_hi),
        mips_lw(R_V1, R_V1, lim_lo),
        0,
        mips_slt(R_V0, R_V0, R_V1),
        mips_beq(R_V0, R_ZERO, SEARCH + 5 * 4, SEARCH + 9 * 4), 0,
        mips_j(0x800a753c), 0,
        mips_lw(R_V0, R_FP, 0x64),          # caller's start position
        mips_j(0x800a76e0), 0,
    ]
    assert len(menu) == menu_len and len(search) == search_len
    assert LIMIT + 4 <= DEBUG_CAVE_END
    for i, w in enumerate(menu + search + [0x7fff0000]):
        w32(DEBUG_CAVE + i * 4, w)
    w32(0x8008a064, mips_jal(DEBUG_CAVE))
    w32(0x8008a068, mips_lw(R_A0, R_FP, 0x18))
    w32(0x8008a06c, mips_sw(R_V0, R_FP, 0x18))
    w32(0x8008a168, mips_j(0x8008a074))     # keep the script loop from re-entering the hook
    w32(0x800a75fc, mips_j(SEARCH))
    print("Enabled the debug menu (hold L1+R1 while a story loads).")

    print(f"Patched {patched_ui_calls} UI string call sites ({len(interned)} unique English strings, pool #{pool_idx} ptr=0x{pool_ptr:08x}).")
    if untranslated:
        print("WARNING untranslated UI strings:", untranslated)
    return bytes(exe)

# ============================================================================
# 5. TRANSLATED OP.TXT & END.TXT
# ============================================================================
def format_op_txt() -> bytes:
    # CRITICAL: Every line of OP.TXT MUST be EXACTLY 32 bytes (16 tiles)!
    # Because 0x800bf850 subtracts 960 (= 12 rows * 16 tiles * 5 sprites) at row 12!
    lines = [
        "            WARNING",
        "",
        " From now on, this monitor is",
        " under our control. All video",
        " and audio are subject to our",
        " authority. To \"play back\"",
        " this <Book>, you must obey us.",
        "",
        " This <Book> can only be read",
        " upon this monitor screen.",
        " Stay silent, and keep pressing",
        " the buttons on your controller.",
        "",
        " However...",
        " Along each tale, you will come",
        " to several forks in the road.",
        " Which way you go is up to you,",
        " yet if you choose wrongly...",
        " We'll save that surprise for",
        " later.",
        "",
        " Now, savor these tales of",
        " horror and dark fantasy.",
        " Turn to the first page...",
    ]
    out = bytearray()
    for ln in lines:
        b = ln.encode("ascii")
        assert len(b) <= 32, f"OP.TXT line > 32 bytes: {ln!r}"
        b = b.ljust(32, b" ")
        out.extend(b + b"\r\n")
    out.extend(b"\x1a\r\n  ")
    return bytes(out)

# ============================================================================
# 6. ISO9660 PATCHER (in-place for same-sector files, append for larger files!)
# ============================================================================
def patch_bin(orig_bin_path: str, out_bin_path: str, replacements: dict):
    """
    replacements: dict mapping uppercase ISO path like 'SLPS_005.05' or 'RN/RN.TXT' -> bytes
    """
    print(f"\nCopying {orig_bin_path} -> {out_bin_path} ...")
    shutil.copyfile(orig_bin_path, out_bin_path)

    with open(out_bin_path, "r+b") as f:
        f.seek(0, os.SEEK_END)
        total_sectors = f.tell() // 2352

        def read_sec_data(lba):
            f.seek(lba * 2352)
            raw = f.read(2352)
            return raw[16:24], raw[24:24 + 2048]

        def write_sec_data(lba, subheader, data2048):
            sec = build_mode2_form1_sector(lba, subheader, data2048)
            f.seek(lba * 2352)
            f.write(sec)

        # Read PVD
        pvd_sub, pvd = read_sec_data(16)
        pvd = bytearray(pvd)
        root_rec = pvd[156:156 + 34]
        root_lba = struct.unpack_from("<I", root_rec, 2)[0]
        root_size = struct.unpack_from("<I", root_rec, 10)[0]

        # Collect all directory records (with exact dir_lba, offset inside dir)
        file_entries = {}
        dir_buffers = {}

        def walk(dir_lba, dir_size, path=""):
            n_sec = (dir_size + 2047) // 2048
            sub_list = []
            chunks = []
            for i in range(n_sec):
                sh, d = read_sec_data(dir_lba + i)
                sub_list.append(sh)
                chunks.append(d)
            buf = bytearray(b"".join(chunks))
            dir_buffers[dir_lba] = (sub_list, buf)

            off = 0
            while off < dir_size:
                rec_len = buf[off]
                if rec_len == 0:
                    off = ((off // 2048) + 1) * 2048
                    continue
                flba = struct.unpack_from("<I", buf, off + 2)[0]
                fsize = struct.unpack_from("<I", buf, off + 10)[0]
                flags = buf[off + 25]
                name_len = buf[off + 32]
                name = buf[off + 33:off + 33 + name_len].decode("ascii", "replace")
                if name not in ("\x00", "\x01"):
                    clean = name.split(";")[0]
                    full = (path + "/" + clean).lstrip("/").upper()
                    if flags & 2:
                        walk(flba, fsize, full)
                    else:
                        file_entries[full] = (dir_lba, off, flba, fsize)
                off += rec_len

        walk(root_lba, root_size)

        dirty_dirs = set()
        next_append_lba = total_sectors
        in_place_cnt = 0
        reloc_cnt = 0

        for rel_path, new_data in sorted(replacements.items()):
            key = rel_path.replace("\\", "/").lstrip("/").upper()
            assert key in file_entries, f"File not found in ISO: {key}"
            dir_lba, rec_off, old_lba, old_size = file_entries[key]
            old_n_sec = (old_size + 2047) // 2048
            new_n_sec = (len(new_data) + 2047) // 2048
            # Preserve exact subheader pattern from first sector of old file (standard data file: 00 00 08 00 repeated; last sector gets EOR+EOF 00 00 89 00)
            old_sub0, _ = read_sec_data(old_lba)
            sub_mid = bytes([old_sub0[0], old_sub0[1], 0x08, old_sub0[3]] * 2)
            sub_end = bytes([old_sub0[0], old_sub0[1], 0x89, old_sub0[3]] * 2)

            if new_n_sec <= old_n_sec:
                target_lba = old_lba
                in_place_cnt += 1
            else:
                target_lba = next_append_lba
                next_append_lba += new_n_sec
                reloc_cnt += 1

            for i in range(new_n_sec):
                chunk = new_data[i * 2048 : (i + 1) * 2048]
                if len(chunk) < 2048:
                    chunk = chunk + b"\x00" * (2048 - len(chunk))
                sh = sub_end if i == new_n_sec - 1 else sub_mid
                write_sec_data(target_lba + i, sh, chunk)

            if target_lba != old_lba or len(new_data) != old_size:
                _, dbuf = dir_buffers[dir_lba]
                struct.pack_into("<I", dbuf, rec_off + 2, target_lba)
                struct.pack_into(">I", dbuf, rec_off + 6, target_lba)
                struct.pack_into("<I", dbuf, rec_off + 10, len(new_data))
                struct.pack_into(">I", dbuf, rec_off + 14, len(new_data))
                dirty_dirs.add(dir_lba)

        # Write back modified directory sectors
        for dir_lba in dirty_dirs:
            sub_list, dbuf = dir_buffers[dir_lba]
            for i, sh in enumerate(sub_list):
                write_sec_data(dir_lba + i, sh, bytes(dbuf[i * 2048 : (i + 1) * 2048]))

        # Update PVD volume space size and append 150-sector safety lead-out if we appended sectors
        if next_append_lba > total_sectors:
            pad_sub = bytes([0, 0, 0x08, 0] * 2)
            zero_2048 = b"\x00" * 2048
            for pad_i in range(150):
                write_sec_data(next_append_lba + pad_i, pad_sub, zero_2048)
            final_sectors = next_append_lba + 150
            struct.pack_into("<I", pvd, 80, final_sectors)
            struct.pack_into(">I", pvd, 84, final_sectors)
            write_sec_data(16, pvd_sub, bytes(pvd))
        else:
            final_sectors = total_sectors

        print(f"Patched ISO9660: {in_place_cnt} files in-place, {reloc_cnt} files relocated (total sectors {total_sectors} -> {final_sectors}).")

def build_all(out_bin_name="kuro_en_test.bin", include_translated_stories=False):
    print("Rendering 8x16 4bpp English fonts...")
    serif_8k = render_font_8x16(r"C:\Windows\Fonts\georgia.ttf", base_size=12, y_offset=1, gamma=0.75, boost=1.15)
    sans_8k = render_font_8x16(r"C:\Windows\Fonts\tahoma.ttf", base_size=12, y_offset=1, gamma=0.75, boost=1.15)
    assert len(serif_8k) == 8192 and len(sans_8k) == 8192

    replacements = {}

    # 1. Patch SLPS_005.05
    orig_exe = open(os.path.join(EXT, "SLPS_005.05"), "rb").read()
    patched_exe = patch_exe(orig_exe)
    replacements["SLPS_005.05"] = patched_exe

    # 2. Patch all 27 *FONT.DAT and *CODE.DAT files
    for p in sorted(glob.glob(os.path.join(EXT, "**", "*FONT.DAT"), recursive=True)):
        rel = os.path.relpath(p, EXT).replace(os.sep, "/").upper()
        orig = bytearray(open(p, "rb").read())
        assert len(orig) == 131072
        # HFONT.DAT and OPFONT.DAT use Horror Serif; regular FONT.DAT uses Clean Sans
        is_serif = rel.endswith("HFONT.DAT") or rel.endswith("OPFONT.DAT")
        orig[0:8192] = serif_8k if is_serif else sans_8k
        replacements[rel] = bytes(orig)

    for p in sorted(glob.glob(os.path.join(EXT, "**", "*CODE.DAT"), recursive=True)):
        rel = os.path.relpath(p, EXT).replace(os.sep, "/").upper()
        orig = bytearray(open(p, "rb").read())
        assert len(orig) == 4096
        # Clear any cache entries pointing to glyph slots 0..63 (used by our 8KB ASCII table)
        # so any stray Japanese character gracefully falls back to CD .FNT!
        for i in range(1024):
            sjis, idx = struct.unpack_from("<HH", orig, i * 4)
            if sjis != 0 and idx < 64:
                struct.pack_into("<HH", orig, i * 4, 0, 0)
        replacements[rel] = bytes(orig)

    # 3. Translated OP.TXT
    replacements["OPENING/OP.TXT"] = format_op_txt()

    # 4. Translated story .TXT files (if present in translated_txt/)
    if include_translated_stories:
        for p in sorted(glob.glob(os.path.join(TRANS_DIR, "*.TXT"))):
            code = os.path.splitext(os.path.basename(p))[0].upper()
            if code in ("OP", "END"):
                replacements[f"OPENING/{code}.TXT"] = open(p, "rb").read()
            else:
                replacements[f"{code}/{code}.TXT"] = open(p, "rb").read()

    out_bin = os.path.join(WORK, out_bin_name)
    patch_bin(os.path.join(WORK, "kuro.bin"), out_bin, replacements)
    out_cue = os.path.splitext(out_bin)[0] + ".cue"
    with open(out_cue, "w", encoding="ascii") as cf:
        cf.write(f'FILE "{os.path.basename(out_bin)}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n')
    print(f"Built {out_bin} and {out_cue}!")

if __name__ == "__main__":
    import sys
    inc = "--stories" in sys.argv
    out_name = "kuro_en.bin" if inc else "kuro_en_test.bin"
    build_all(out_bin_name=out_name, include_translated_stories=inc)
