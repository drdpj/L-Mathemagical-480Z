#!/usr/bin/env python3
"""Build L for BBC BASIC (Z80) on the LINK 480Z (the RML-BBCBASIC edition) from the BBC Micro disc.

usage: build_bbc.py SSD SYSDISK BBCDIR OUTDIR

  SSD      the BBC disc (Disc999-LAMathemagicalAdventure.ssd)
  SYSDISK  an RM CP/M 2.2F system disc image (copied, never changed)
  BBCDIR   the RML-BBCBASIC checkout: bin/rml480z/*.COM, and tools/mkbbc.py, which tokenises the
           programs by typing them into BBC BASIC in MAME

The game is ATM's own BBC BASIC program (src/bbc/lgame.txt, detokenised from L.L and changed for the
480Z: MODE 10 graphics instead of Mode 7). The data files are rewritten in Z80 BBC BASIC's PRINT#
format, which differs from the BBC Micro's, under CP/M names:

  LONE.DAT    messages (L.ONE)          strings end in CR; "!n" heads message n
  LTHREE.DAT  room rules (L.THREE)      the same, "!n" heads room n
  LFOUR.DAT   vocabulary (L.FOUR)       27 numbers (first word of each letter), then the words
  LFIVE.DAT   PTR# of each message and room (L.FIVE), as numbers
  LPICS.DAT   pictures, read with BGET#: see pictures()

Writes OUTDIR/L.BBC, LGAME.BBC, the data files and l-bbc-480z.imd.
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
from build import dfs_files, bbc_items, sections, program_lines, plain, message_lines  # noqa: E402
from teletext import render                                                     # noqa: E402
from hrgpic import pixmap, rectangles, texts                                     # noqa: E402


def z80_int(n):
    """A number as Z80 BBC BASIC's PRINT# writes it: 32-bit integer, low byte first, then exponent 0."""
    return struct.pack('<i', n) + b'\0'


def z80_str(s):
    return s.encode('latin1') + b'\r'


def cpm_file(data):
    """Pad to a whole number of 128-byte records with ^Z, as CP/M text files are."""
    return data + b'\x1a' * (-len(data) % 128)


def headed(secs, convert):
    """'!n' then the lines of section n, for each n; returns the file and {n: PTR# after the header}."""
    out, ptr = bytearray(), {}
    for n in sorted(secs):
        if n >= 9999:
            continue
        out += z80_str(f'!{n}')
        ptr[n] = len(out)
        for line in convert(n, secs[n]):
            out += z80_str(line)
    out += z80_str('!9999')
    return bytes(out), ptr


def rects(cells, top_row, skip, geom, clip=95):
    out = []
    for c, x1, y1, x2, y2 in rectangles(pixmap(cells, geom, {i: i for i in range(8)}, top_row), skip):
        if y1 > clip:
            continue
        out.append((c, x1, y1, x2, min(y2, clip)))
    return out


def rect_bytes(rs):
    return bytes(v for r in rs for v in r) + b'\xff'


def label_bytes(ls):
    out = bytearray()
    for col, row, s in ls:
        out += bytes([col, row, len(s)]) + s.encode('latin1')
    return bytes(out) + b'\xff'


def pictures(files, msgs):
    """LPICS.DAT: 9 little-endian offsets, then the sections.

    Rectangles are bytes colour,x1,y1,x2,y2 in 160x96 pixels with y counted down from the top
    (inclusive corners), ending with colour 255. Labels are column,row,length,text, ending with 255.
      0  title picture (maze L)        1-4  the four lamps         5  keyhole plate
      6  keyhole plate labels          7    the key blank's 20 Mode 7 cell codes
      8  title labels
    A 480Z text row is 5 pixels of the 96 (the HRG has 192 lines, the text screen 240).
    """
    secs = [b''] * 9
    # Title: the maze "L" on white, the title in a blue band (as the RM BASIC port draws it).
    loader = files['$.L']
    title_rows = [m.group(1) for m in re.finditer(rb'\xdc"([^"\r]*)"', loader)][2:]
    cells = render(title_rows)
    secs[0] = rect_bytes([(7, 0, 0, 159, 95), (4, 80, 24, 159, 55)] + rects(cells, 0, 7, 'MR4'))
    secs[8] = label_bytes([(c, r, s) for c, r, fg, bg, s in texts(cells)])
    # Lamps: PROCSpot printed each in a 10-column window from text row 2. Drawn solid here.
    prog = program_lines(files['L.L'])
    for k, n in enumerate((8840, 8850, 8860, 8870), 1):
        a, b = prog[n].split(b'"')[1::2]
        rows = [a] + [b[i:i + 10] for i in (0, 10, 20)]
        cells = [[(kd, v, fg, bg, False) for kd, v, fg, bg, sep in row] for row in render(rows, 10)]
        secs[k] = rect_bytes(rects(cells, 2, 0, 'MR5'))
    # Keyhole plate: PROCT(295) printed a blank line, then each line after R$ (one column).
    key_rows = [b''] + [b'\x87' + l for l in msgs[295]]
    cells = render(key_rows)
    static = [row[:] for row in cells]
    for r in (10, 11):            # the key blank is drawn cell by cell from its codes
        for c in range(14, 24):
            static[r][c] = ('space', 0, 7, 0, False)
    secs[5] = rect_bytes(rects(static, 0, 0, 'MR5'))
    secs[6] = label_bytes([(c, r, s) for c, r, fg, bg, s in texts(cells)])
    swap = {35: 95, 95: 96, 96: 35}   # what the BBC MOS put in Mode 7 screen memory
    codes = []
    for r in (10, 11):
        row = key_rows[r]
        codes += [swap.get(row[c], row[c]) if c < len(row) else 32 for c in range(14, 24)]
    secs[7] = bytes(codes)
    head = 2 * len(secs)
    out, offs = bytearray(), []
    for s in secs:
        offs.append(head + len(out))
        out += s
    return b''.join(struct.pack('<H', o) for o in offs) + bytes(out)


def main():
    ssd, sysdisk, bbcdir, outdir = sys.argv[1:5]
    out, bbc = Path(outdir).resolve(), Path(bbcdir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    files = dfs_files(ssd)

    msgs = sections(bbc_items(files['L.ONE']))
    one, p = headed(msgs, lambda n, ls: message_lines(n, ls))
    rooms = sections(bbc_items(files['L.THREE']))
    three, rp = headed(rooms, lambda n, ls: [plain(s) for s in ls])
    five = b''.join(z80_int(p.get(n, 0)) for n in range(1, 447))
    five += b''.join(z80_int(rp.get(n, 0)) for n in range(1, 81))
    voc = bbc_items(files['L.FOUR'])
    four = b''.join(z80_int(int(v)) for v in voc[:27]) + b''.join(z80_str(plain(w)) for w in voc[27:])
    assert int(voc[26]) - 1 == len(voc) - 27
    for name, data in (('LONE', one), ('LTHREE', three), ('LFOUR', four), ('LFIVE', five),
                       ('LPICS', pictures(files, msgs))):
        (out / f'{name}.DAT').write_bytes(cpm_file(data))
        print(f'{name}.DAT {len(data)} bytes')

    # Disc: the system disc cut down to what boots CP/M, PIP and STAT, plus BBCBASIC.COM and the game.
    img = out / 'l-bbc-480z.imd'
    # BBCBASIC.COM only: the game does not fit in BBCLITE's memory
    make_disc(sysdisk, img, [str(bbc / 'bin' / 'rml480z' / 'BBCBASIC.COM')])
    # Tokenise the programs: BBC BASIC types them in from a text file under MAME and saves them.
    src = HERE.parent / 'src' / 'bbc'
    progs = [(n, (src / f'{n.lower()}.txt').read_text()) for n in ('L', 'LGAME')]
    if os.environ.get('TEST') == '1':
        # Test build for tools/playtest.lua: the input loops read the marker "@@IDLE@@" while they
        # wait for a key, and the random Drogo guard is off unless TEST_GUARD=1.
        text = progs[1][1]
        subs = [('220 REPEAT:L%=GETOR32:', '220 REPEAT:L%=INKEY(3)OR32:Z$="@@IDLE@@":'),
                ('4140 L%=INKEY(3)', '4140 L%=INKEY(3):Z$="@@IDLE@@"')]
        if os.environ.get('TEST_GUARD') != '1':
            subs.append(('2830 IFTIME MOD10<>9THEN=0', '2830 =0'))
        for a, b in subs:
            assert a in text, a
            text = text.replace(a, b)
        progs[1] = ('LGAME', text)
    tokenise(bbc, img, out, progs)
    put = [str(out / 'L.BBC'), str(out / 'LGAME.BBC')] + sorted(str(f) for f in out.glob('*.DAT'))
    subprocess.run(['cpmdw', '-q', 'put', str(img)] + put + ['0:'], check=True)
    print(subprocess.run(['cpmdw', 'ls', str(img)], capture_output=True, text=True).stdout)


def make_disc(sysdisk, img, put):
    shutil.copyfile(sysdisk, img)
    img.chmod(0o644)
    keep = {'CCP.SPR', 'PIP.COM', 'STAT.COM'}
    have = subprocess.run(['cpmdw', 'ls', str(img)], capture_output=True, text=True).stdout.splitlines()[1:]
    names = [l.split()[0] for l in have if l.strip()]
    # the disc's label file has no extension (e.g. D130984A): keep it too
    gone = [n for n in names if n.split(':', 1)[1] not in keep and '.' in n.split(':', 1)[1]]
    if gone:
        subprocess.run(['cpmdw', '-q', 'rm', '--force', str(img)] + gone, check=True)
    subprocess.run(['cpmdw', '-q', 'put', str(img)] + put + ['0:'], check=True)


def tokenise(bbc, img, out, progs):
    """Type each (name, text) into BBCBASIC in MAME with *EXEC and SAVE it; copy NAME.BBC to out."""
    lines = []
    for name, text in progs:
        lines += ['NEW'] + [l for l in text.splitlines() if l.strip()] + [f'SAVE "{name}"']
    lines.append('*BYE')
    work = out / 'tok'
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    (work / 'MK.TXT').write_bytes(('\r'.join(lines) + '\r').encode('latin1'))
    disc = work / 'mk.imd'
    shutil.copyfile(img, disc)
    subprocess.run(['cpmdw', '-q', 'put', str(disc), str(work / 'MK.TXT'), '0:'], check=True)
    secs = 40 + len(lines) // 2
    subprocess.run([sys.executable, str(bbc / 'tools' / 'mame480z.py'), str(disc), str(work / 'run'),
                    '--seconds', str(secs), '--type', 'bbcbasic\\n', '--at', '13',
                    '--type', '*EXEC MK.TXT\\n', '--at', '28', '--snap', str(secs - 1)],
                   check=True, cwd=bbc, capture_output=True)
    fixed = work / 'fixed.imd'
    subprocess.run([sys.executable, str(bbc / 'tools' / 'imdfix.py'), str(work / 'run' / 'a.imd'), str(fixed)],
                   check=True)
    for name, _ in progs:
        subprocess.run(['cpmdw', '-q', 'get', '--replace', str(fixed), f'0:{name}.BBC', str(work)], check=True)
        data = (work / f'{name.lower()}.bbc').read_bytes()
        end = 0                         # lines: length byte, line number, tokens, CR; then 0, FFFFh
        while data[end] != 0:
            if data[end + data[end] - 1] != 13:
                raise SystemExit(f'{name}.BBC: bad line at {end}')
            end += data[end]
        if data[end:end + 3] != b'\x00\xff\xff':
            raise SystemExit(f'{name}.BBC: no end marker')
        (out / f'{name}.BBC').write_bytes(data[:end + 3])
        print(f'{name}.BBC {end + 3} bytes')

if __name__ == '__main__':
    main()
