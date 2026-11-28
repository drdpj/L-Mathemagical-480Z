#!/usr/bin/env python3
"""Build L for the RML 480Z (Extended BASIC 5.3 + HRG Level 2) from the BBC Micro disc.

usage: build.py SSD SYSDISK BASICDISK OUTDIR

  SSD        the BBC disc (Disc999-LAMathemagicalAdventure.ssd)
  SYSDISK    an RM CP/M 2.2F system disc image (copied, never changed)
  BASICDISK  a disc holding BASICSG2.COM (Extended BASIC 5.3G + HRG Level 2)

Writes into OUTDIR: the data files, L.BAS, LGAME.BAS and L128.BAS, and l-480z.imd.
"""
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from teletext import render                       # noqa: E402
from hrgpic import pixmap, rectangles, texts, basic_y  # noqa: E402
import rmbasic                                     # noqa: E402

MSG_PER_FILE = 20      # messages per M?.TXT chunk
ROOMS_PER_FILE = 10    # rooms per R?.TXT chunk


# ---------------------------------------------------------------- BBC side
def dfs_files(ssd):
    d = Path(ssd).read_bytes()
    s0, s1 = d[:256], d[256:512]
    out = {}
    for i in range(s1[5] // 8):
        name, e = s0[8 + i * 8:16 + i * 8], s1[8 + i * 8:16 + i * 8]
        ln = e[4] | e[5] << 8 | ((e[6] >> 4) & 3) << 16
        st = e[7] | (e[6] & 3) << 8
        out[chr(name[7] & 0x7F) + '.' + name[:7].decode('latin1').strip()] = d[st * 256:st * 256 + ln]
    return out


def bbc_items(d):
    """Values written by BBC BASIC PRINT#: strings (bytes), ints and reals (floats)."""
    i, out = 0, []
    while i < len(d):
        t = d[i]
        if t == 0:
            n = d[i + 1]
            out.append(d[i + 2:i + 2 + n][::-1])
            i += 2 + n
        elif t == 0x40:
            out.append(struct.unpack('>i', d[i + 1:i + 5])[0])
            i += 5
        elif t == 0xFF:
            m, e = d[i + 1:i + 5], d[i + 5]     # 4-byte mantissa (little-endian), exponent
            mant = int.from_bytes(m, 'little')
            if e == 0:
                out.append(0.0)
            else:
                sign = -1 if mant & 0x80000000 else 1
                mant |= 0x80000000
                out.append(sign * mant / 2 ** 32 * 2 ** (e - 128))
            i += 6
        else:
            raise ValueError(f'bad PRINT# item type {t:02x} at {i}')
    return out


def sections(strings):
    """Group lines after '!n' header lines: {n: [lines]}."""
    out, cur = {}, None
    for s in strings:
        if s[:1] == b'!':
            num = re.match(rb'!(\d+)', s)
            cur = int(num.group(1)) if num else None
            if cur is not None:
                out.setdefault(cur, [])
        elif cur is not None:
            out[cur].append(s)
    return out


def program_lines(tok):
    p, lines = 0, {}
    while tok[p + 1] != 0xFF:
        ln, l = tok[p + 1] << 8 | tok[p + 2], tok[p + 3]
        lines[ln] = tok[p + 4:p + l]
        p += l
    return lines


# ---------------------------------------------------------------- text
def plain(line):
    """A message line as 480Z text: printable ASCII only."""
    return ''.join(chr(c) if 32 <= c < 127 else ' ' for c in line).rstrip()


SPECIAL_TEXT = {
    # Message 129 was a double-height white-on-red calculator display.
    129: ['', '    [ ------ ]'],
    # Message 295 is the keyhole picture, which LGAME draws with the HRG.
    295: [],
}


def message_lines(n, lines):
    if n in SPECIAL_TEXT:
        return SPECIAL_TEXT[n]
    out = []
    for s in lines:
        if b'\x9d' in s and n == 349:   # the calculator's working keys, white on red
            keys = re.findall(rb'\x87(.)', s)
            out.append('  ' + '  '.join('[' + chr(k[0]) + ']' for k in keys))
        else:
            out.append(plain(s))
    return out


def records(n, items, limit=126):
    """Pack items into lines "nnn" + (CHR$(40+len) + item)..., at most `limit` long (BASIC 5 reads
    file lines of up to 130 characters), so finding one costs few INPUT LINEs on the 480Z."""
    out, cur = [], f'{n:03d}'
    for it in items:
        assert len(it) <= 86, it
        piece = chr(40 + len(it)) + it
        if len(cur) + len(piece) > limit:
            out.append(cur)
            cur = f'{n:03d}'
        cur += piece
    return out + [cur]


def rule_tokens(rule):
    """A room rule such as "E1E9F19E40J2" as fixed-width tokens: letter + 6 digits ("E000001...")."""
    text = plain(rule).strip()
    toks = re.findall(r'([A-Z])(-?\d*)', text)
    assert ''.join(a + b for a, b in toks) == text, text
    return ''.join(f'{a}{int(b or 0):06d}' for a, b in toks)


def write_text(path, lines):
    data = ''.join(l + '\r\n' for l in lines).encode('ascii')
    data += b'\x1a' * (-len(data) % 128 or 128)
    Path(path).write_bytes(data)


# ---------------------------------------------------------------- pictures
def data_lines(nums, per=12):
    out = []
    for i in range(0, len(nums), per):
        out.append('DATA ' + ','.join(str(v) for v in nums[i:i + per]))
    return out


def rect_data(cells, top_row, skip, left_col=0, mode='MR4'):
    px = pixmap(cells, mode, {i: i for i in range(8)}, top_row, left_col)
    rects = rectangles(px, skip)
    nums = []
    for c, x1, yt1, x2, yt2 in rects:
        nums += [c, x1, basic_y(mode, yt2), x2, basic_y(mode, yt1)]
    return rects, nums


def rect_lines(nums):
    return [','.join(str(v) for v in nums[i:i + 5]) for i in range(0, len(nums), 5)] + ['-1,0,0,0,0']


def main():
    ssd, sysdisk, basicdisk, outdir = sys.argv[1:5]
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    files = dfs_files(ssd)

    # Messages: M<A..>.TXT, MSG_PER_FILE message numbers each. Rooms: R<A..>.TXT, ROOMS_PER_FILE each.
    # Both are packed records (see records()), so finding one costs few INPUT LINEs on the 480Z.
    msgs = sections(bbc_items(files['L.ONE']))
    for k in range(446 // MSG_PER_FILE + 1):
        recs = []
        for n in range(k * MSG_PER_FILE, (k + 1) * MSG_PER_FILE):
            if n in msgs:
                recs += records(n, message_lines(n, msgs[n]))
        write_text(out / f'M{chr(65 + k)}.TXT', recs + ['999'])

    rooms = sections(bbc_items(files['L.THREE']))
    for k in range(80 // ROOMS_PER_FILE + 1):
        recs = []
        for n in range(k * ROOMS_PER_FILE, (k + 1) * ROOMS_PER_FILE):
            if n in rooms:
                recs += records(n, [rule_tokens(r) for r in rooms[n]])
        write_text(out / f'R{chr(65 + k)}.TXT', recs + ['999'])

    # Vocabulary: lines of at most 126 characters, each holding words with one initial letter:
    # the letter, then for each word its number (3 digits), CHR$(40+length) and the word. Few long
    # strings keep BASIC's string garbage collection quick (it is quadratic in the number of strings).
    voc = bbc_items(files['L.FOUR'])
    words = [plain(w) for w in voc[27:]]
    lines, cur = [], ''
    for w in words:
        piece = f'{int(w[:3]):03d}' + chr(40 + len(w) - 3) + w[3:]
        if cur and (cur[0] != w[3] or len(cur) + len(piece) > 126):
            lines.append(cur)
            cur = ''
        cur = cur or w[3]
        cur += piece
    write_text(out / 'WORDS.TXT', lines + [cur])
    print(f'WORDS.TXT: {len(words)} words in {len(lines) + 1} lines')

    # Pictures.
    gen = {}
    loader = files['$.L']
    title_rows = [m.group(1) for m in re.finditer(rb'\xdc"([^"\r]*)"', loader)][2:]   # 26 rows, scrolled by 1
    cells = render(title_rows)
    _, nums = rect_data(cells, 0, 7)
    gen['title'] = [f'DATA {len(nums) // 5}'] + data_lines(nums)
    tl = [f'DATA {len(texts(cells))}'] + [f'DATA {c},{r},"{s}"' for c, r, fg, bg, s in texts(cells)]
    gen['titletext'] = tl

    prog = program_lines(files['L.L'])
    # PICS.TXT sections, each ending "-1,...": 1 the keyhole plate, 2 its labels.
    pics = []

    # PROCT printed each line after R$ (a teletext colour code), so the picture sat one column right;
    # the key puzzle works in those screen columns. The first line is the blank PRINT.
    key_rows = [b''] + [b'\x87' + l for l in msgs[295]]
    cells = render(key_rows)
    static = [row[:] for row in cells]
    for r in (10, 11):            # the key itself is drawn cell by cell from its codes
        for c in range(14, 24):
            static[r][c] = ('space', 0, 7, 0, False)
    _, nums = rect_data(static, 0, 0, mode='MR5')
    pics += rect_lines(nums)
    pics += [f'{c},{r},{s}' for c, r, fg, bg, s in texts(cells)] + ['-1,0,X']
    write_text(out / 'PICS.TXT', pics)
    # The four lamps, one file each (P1.TXT-P4.TXT). The BBC drew them in separated graphics; here
    # they are solid, which needs a fifth of the rectangles.
    for k, n in enumerate((8840, 8850, 8860, 8870), 1):
        a, b = prog[n].split(b'"')[1::2]
        rows = [a] + [b[i:i + 10] for i in (0, 10, 20)]
        cells = [[(kd, v, fg, bg, False) for kd, v, fg, bg, sep in row] for row in render(rows, 10)]
        _, nums = rect_data(cells, 2, 0, mode='MR5')
        write_text(out / f'P{k}.TXT', rect_lines(nums))
    # Screen codes of the key cells (columns 14-23 of rows 10 and 11) as BBC Mode 7 memory holds them.
    swap = {35: 95, 95: 96, 96: 35}
    codes = []
    for r in (10, 11):
        row = key_rows[r]
        codes += [swap.get(row[c], row[c]) if c < len(row) else 32 for c in range(14, 24)]
    gen['keycodes'] = data_lines(codes, 10)

    # Orchard solutions: BBC bit masks -> 25-character strings of 0/1 (bit k = row*5+col).
    sols = [22034453, 21973, 703136, 22500352, 17978513, 21262612, 10631306, 5315653]
    gen['orchard'] = ['DATA "' + ''.join('1' if s >> k & 1 else '0' for k in range(25)) + '"' for s in sols]

    # Beeper: f = 38900/F Hz. BBC pitch p is 440*2^((p-89)/48) Hz.
    def beep(p):
        return max(1, min(255, round(38900 / (440 * 2 ** ((p - 89) / 48)))))
    gen['notes'] = ['DATA ' + ','.join(str(beep(p)) for p in (53, 61, 69, 73, 81, 89, 97, 101))]
    tune = re.findall(rb'(\d+)', b''.join(prog[n].split(b'\xdc', 1)[1] for n in (4490, 4500, 4510)))
    tune = [int(t) for t in tune]
    pairs = []
    for i in range(0, len(tune), 2):
        pairs += [beep(tune[i]), tune[i + 1]]
    gen['tune'] = data_lines(pairs, 16)

    # L128 copies these to the silicon disc of a 128K machine
    gen['datafiles'] = ['DATA ' + ','.join(f'"{p.name}"' for p in sorted(out.glob('*.TXT'))[i:i + 8])
                        for i in range(0, len(list(out.glob('*.TXT'))), 8)]

    for name, src in (('L', 'title.src'), ('LGAME', 'game.src'), ('L128', 'l128.src')):
        text = []
        body = (HERE.parent / 'src' / src).read_text()
        if os.environ.get('TEST') == '1' and src == 'game.src':
            # Test build for tools/playtest.lua: no random Drogo guard, and a marker string the
            # harness watches to know the game is waiting for a key.
            guard = [] if os.environ.get('TEST_GUARD') == '1' else [('IF RND(1)>=.1 THEN RETURN', 'RETURN')]
            for a, b in guard + [
                         ('k=GET(3):IF k<>0 THEN @lk2', 'k=GET(3):zz$="@@IDLE@@":IF k<>0 THEN @lk2'),
                         ('info:\nk=GET():', 'info:\nk=GET(3):zz$="@@IDLE@@":IF k=0 THEN @info\n'),
                         ('mn=1:GOSUB @msg\n', 'mn=1:GOSUB @msg\nPRINT "MEM";FRE(0);"VD";vd;"DV ";dv$\n')]:
                assert a in body, a
                body = body.replace(a, b)
        for line in body.splitlines():
            m = re.match(r'\s*%include (\w+)', line)
            text += gen[m.group(1)] if m else [line]
        (out / (name + '.src')).write_text('\n'.join(text) + '\n')
        n, v = rmbasic.build(str(out / (name + '.src')), str(out / (name + '.BAS')))
        print(f'{name}.BAS: {n} lines, {v} variables, {(out / (name + ".BAS")).stat().st_size} bytes')

    # Disc: the system disc minus what we don't need, plus BASICSG2.COM and the game.
    img = out / 'l-480z.imd'
    shutil.copyfile(sysdisk, img)
    img.chmod(0o644)
    drop = ['BASIC.COM', 'MOVCPM.COM', 'RELEASE.PRN', 'LIST.BAS', 'DDT.COM', 'FASTCOPY.COM', 'FILEX.COM',
            'NET.COM', 'NDOS.SPR', 'SNIOS.SPR', 'SETNET.COM', 'RAMTEST.COM', 'LOADSD.COM', 'SUBMIT.COM',
            'XSUB.COM', 'VERIFY.COM', 'CCP.SPR',
            'TURNKEY.COM', 'SYSGEN.COM', 'LOAD.COM', 'COPYFILE.COM']
    have = subprocess.run(['cpmdw', 'ls', str(img)], capture_output=True, text=True).stdout
    gone = [f'0:{f}' for f in drop if re.search(rf'\b0:{re.escape(f)}\b', have)]
    if gone:
        subprocess.run(['cpmdw', '-q', 'rm', '--force', str(img)] + gone, check=True)
    tmp = out / 'basic'
    tmp.mkdir(exist_ok=True)
    subprocess.run(['cpmdw', '-q', 'get', '--replace', basicdisk, '0:BASICSG2.COM', str(tmp)], check=True)
    put = sorted(str(p) for p in out.glob('*.TXT')) + [str(out / f'{n}.BAS') for n in ('L', 'LGAME', 'L128')]
    put.append(str(next(tmp.iterdir())))
    subprocess.run(['cpmdw', '-q', 'put', str(img)] + put + ['0:'], check=True)
    print(subprocess.run(['cpmdw', 'ls', str(img)], capture_output=True, text=True).stdout.splitlines()[0])


if __name__ == '__main__':
    main()
