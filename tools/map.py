#!/usr/bin/env python3
"""Draw a map of L - A Mathemagical Adventure as a PNG, from the BBC disc.

usage: map.py SSD OUT.png

The rooms and exits come from ATM's room rules (L.THREE): a rule with a direction word (N, E, ... SW,
UP, DOWN, IN, OUT) and J<room> is an exit; one that also has W (room state) or H (object held) is
drawn dashed, as it only opens once something has happened. The rooms are placed by hand on a
compass grid in five areas (AREAS below); their short names and the puzzle notes are written here too.
Needs pycairo. Like the rest of the build, the map is made from the disc, so it is not in the repository.
"""
import math
import re
import sys
from pathlib import Path

import cairo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import dfs_files, bbc_items, sections, plain  # noqa: E402

DIRS = {1: 'N', 2: 'E', 3: 'S', 4: 'W', 5: 'U', 6: 'D', 7: 'L', 8: 'R', 9: 'IN', 10: 'OUT', 11: 'NE',
        12: 'NW', 13: 'SE', 14: 'SW'}


def room_exits(ssd):
    """Every J (jump) rule of every room: {'edges': [{from, to, dirs, other, cond, rule}]}."""
    rooms = sections(bbc_items(dfs_files(ssd)['L.THREE']))
    out = {'edges': []}
    for n, rules in sorted(rooms.items()):
        if n >= 999:
            continue
        for r in (plain(x).strip() for x in rules):
            toks = re.findall(r'([A-Z])(-?\d*)', r)
            js = [int(v) for k, v in toks if k == 'J']
            if not js:
                continue
            dirs = sorted({int(v) for k, v in toks if k in 'EFS' and v and 1 <= int(v) <= 14})
            other = [k + v for k, v in toks
                     if k in 'EFRSN' and not (k in 'EFS' and v and 1 <= int(v) <= 14)]
            cond = [k + v for k, v in toks if k in 'WH']
            out['edges'].append({'from': n, 'to': js[0], 'dirs': [DIRS[x] for x in dirs], 'other': other,
                                 'cond': cond, 'rule': r})
    return out


SSD, OUT = sys.argv[1:3]
d = room_exits(SSD)

NAME = {1: 'Outside the palace', 2: 'Hall way', 3: 'Old kitchen', 4: 'Store room', 5: 'Telephone room',
        6: 'Beyond the great door', 7: 'Narrow passage, N end', 8: 'Narrow passage', 9: 'Narrow passage, S end',
        10: 'Large cupboard', 11: 'Workshop', 12: 'Creeper room', 13: 'Tiny attic room', 14: 'Attic passage',
        15: 'Green room', 16: 'Cellar, by the ladder', 17: 'Foot of the stone steps', 30: 'L-shaped room',
        31: 'Boiler room', 32: 'Top of spiral staircase', 33: 'Pool room', 34: 'Swimming pool',
        35: 'Turtle courtyard', 36: 'Orange lobby', 37: 'Old music room', 38: 'Top of the tunnel',
        39: 'Bottom of the tunnel', 40: 'Top of wooden stairs', 41: 'Foot of wooden stairs',
        42: 'Circular room', 43: 'Bat room', 44: 'Ante-room', 45: 'Code room', 46: 'Blue room',
        47: 'Top shelf', 48: 'Granite passage', 49: 'Safe room', 50: 'Broom cupboard',
        51: 'Soft passage, S end', 52: 'Spider room', 53: 'Solarium', 54: 'Balcony', 55: 'Walled garden',
        56: 'Lawn by the river', 57: 'North bank', 58: 'Soft passage, N end', 59: 'Narrow passage',
        60: 'Poster room', 61: 'Cell', 62: 'Orchard', 63: 'Tiled passage, W end', 64: 'Tiled passage, E end',
        65: 'Oak door room', 66: 'Panelled room', 67: 'Garden, SW corner', 68: 'Oriental room',
        69: 'Snooker room', 70: 'Stone staircase', 71: 'Great kitchen', 72: 'Six-walled room',
        73: 'Top of stone staircase', 74: 'Computer room', 75: "Electrician's box",
        76: 'Half-decorated room', 77: 'Foot of metal ladder', 78: 'Top of metal ladder'}
for n in range(18, 30):
    NAME[n] = 'Cellar maze'
NOTE = {1: 'start', 4: 'the abbot', 37: 'piano', 75: 'four lamps', 71: 'the cook', 65: 'file the key',
        62: 'plant the trees', 57: 'the ape', 50: 'calculator', 35: 'the turtle', 43: 'the bat',
        74: 'levels of reality', 52: 'the spider', 49: 'the safe', 15: 'the pig', 13: 'the jail',
        60: 'Drogo guards', 56: 'the bath', 61: 'Runia'}

# area: (title, colour, origin x, origin y in cells, {room: (x, y)})
AREAS = [
    ('Ground floor and garden', '#f3e9d2', 0, 0.4, {
        7: (0, 5), 5: (1, 5), 10: (2, 5), 30: (3, 5), 31: (4, 5), 63: (5, 5), 64: (6, 5), 65: (7, 5), 66: (8, 5),
        8: (0, 6), 11: (2, 6), 3: (3, 6), 4: (4, 6), 47: (5.4, 6),
        9: (0, 7), 12: (2, 7), 2: (3, 7), 1: (3, 8),
        67: (8.4, 4), 55: (8.4, 3), 56: (8.4, 2), 57: (8.4, 1), 62: (9.4, 0)}),
    ('Upper floor', '#dde9f5', 0, 0.4, {
        32: (0, 1), 33: (1, 1), 36: (2, 1), 37: (3, 1), 53: (4, 1), 69: (5, 1), 70: (6, 1), 54: (4, 0),
        68: (3, 2), 45: (4, 2), 44: (5, 2), 34: (1, 2.1), 71: (6, 2.1), 73: (6, 0), 75: (7, 0)}),
    ('The domed wing', '#e0efe2', 11.2, 0.4, {
        38: (0, 1), 39: (0, 2), 48: (0, 3), 41: (0, 4), 78: (2, 1), 77: (2, 2), 6: (1, 3), 76: (2, 3),
        50: (3, 3), 49: (4, 3), 40: (2, 4), 42: (3, 4), 72: (4, 4), 74: (2, 5), 59: (3, 5), 43: (4, 5),
        61: (2, 6), 60: (3, 6), 46: (4, 6), 51: (4, 2), 58: (4, 1), 52: (4, 0)}),
    ('Cellars', '#e4e0d8', 11.2, 8.25, {
        16: (0, 2), 18: (0, 1), 19: (1, 1), 20: (1, 2), 21: (2, 1), 22: (2, 2), 23: (3, 1), 24: (3, 0),
        26: (3, 2), 25: (3, 3), 29: (3, 4), 27: (4, 3), 28: (4, 2), 17: (4, 1), 35: (5.35, 1)}),
    ('Attic', '#efe0ec', 16.6, 0.4, {13: (0, 0), 14: (1, 0), 15: (2, 0)}),
]
COLS, ROWS = 19.9, 13.6

pos, area_of = {}, {}
for i, (t, c, ox, oy, rooms) in enumerate(AREAS):
    for r, (x, y) in rooms.items():
        pos[r] = (ox + x, oy + y)
        area_of[r] = i
assert sorted(pos) == list(range(1, 79)), set(range(1, 79)) - set(pos)

COMPASS = {'N', 'S', 'E', 'W', 'NE', 'NW', 'SE', 'SW'}
PORT = {'N': 'n', 'S': 's', 'E': 'e', 'W': 'w', 'NE': 'ne', 'NW': 'nw', 'SE': 'se', 'SW': 'sw'}
OPP = {'N': 'S', 'S': 'N', 'E': 'W', 'W': 'E', 'NE': 'SW', 'SW': 'NE', 'NW': 'SE', 'SE': 'NW', 'U': 'D', 'D': 'U',
       'IN': 'OUT', 'OUT': 'IN', 'L': 'R', 'R': 'L'}
WORD = {39: 'NEUMANN', 61: 'WOODS', 60: 'CROWTHER', 19: 'FOLLOW', 54: 'CLIMB', 62: 'STAIRS', 130: 'CRAWL',
        127: 'TRAPDOOR', 49: 'HOLE', 76: 'POOL', 40: 'DOOR', 122: 'BATH', 124: 'ROW', 71: 'CROSS'}

# merge the rules into one record per pair of rooms
pairs = {}
for e in d['edges']:
    a, b = e['from'], e['to']
    if a == b or (a == 1 and b == 2 and 'E' in e['dirs']):
        continue                     # room 1: every other direction "goes" to 2 with a message
    k = (min(a, b), max(a, b))
    p = pairs.setdefault(k, {'fwd': [], 'back': [], 'cond': True})
    dirs = e['dirs'] or [WORD.get(int(o[1:]), o) for o in e['other'] if o[0] in 'EF' and int(o[1:]) in WORD][:1]
    (p['fwd'] if a == k[0] else p['back']).append(dirs)
    if not e['cond']:
        p['cond'] = False


SX, SY = 200, 104            # pixels per grid cell
BW, BH = 168, 66             # room box
TOP = 150                    # title band
LEFTPAD = 70
W = int(COLS * SX + LEFTPAD)
H = int(ROWS * SY + TOP + 40)
FONT = 'DejaVu Sans'

surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
cr = cairo.Context(surf)


def rgb(h, a=1.0):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def centre(r):
    x, y = pos[r]
    return LEFTPAD + x * SX + SX / 2, TOP + y * SY + SY / 2


def rrect(x, y, w, h, rad):
    cr.new_sub_path()
    cr.arc(x + w - rad, y + rad, rad, -math.pi / 2, 0)
    cr.arc(x + w - rad, y + h - rad, rad, 0, math.pi / 2)
    cr.arc(x + rad, y + h - rad, rad, math.pi / 2, math.pi)
    cr.arc(x + rad, y + rad, rad, math.pi, 3 * math.pi / 2)
    cr.close_path()


def text(s, x, y, size, bold=False, italic=False, colour='#222222', align='left'):
    cr.select_font_face(FONT, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                        cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    e = cr.text_extents(s)
    if align == 'centre':
        x -= e.x_advance / 2
    elif align == 'right':
        x -= e.x_advance
    cr.set_source_rgba(*rgb(colour))
    cr.move_to(x, y)
    cr.show_text(s)
    return e.x_advance


def width(s, size, bold=False):
    cr.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    return cr.text_extents(s).x_advance


def wrap(s, size, maxw, bold=True):
    words, lines, cur = s.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if width(t, size, bold) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    return lines + [cur]


# ---- background
cr.set_source_rgba(*rgb('#fbf8f1'))
cr.paint()
text('L — A Mathemagical Adventure', LEFTPAD, 70, 46, bold=True, colour='#2b2b2b')
text('Map of the palace, drawn from the room rules in ATM’s data (L.THREE). '
     'Association of Teachers of Mathematics, 1984.', LEFTPAD, 110, 19, colour='#555555')

# ---- area panels
def panel_rect(x0, y0, x1, y1):
    return (LEFTPAD + x0 * SX + 4, TOP + y0 * SY - 30, LEFTPAD + x1 * SX - 4, TOP + y1 * SY + 2)


for title, colour, ox, oy, rooms in AREAS:
    xs = [pos[r][0] for r in rooms]
    ys = [pos[r][1] for r in rooms]
    if title.startswith('Ground'):
        # an L: the main floor, and the garden going up on the right
        main = [r for r in rooms if r not in (67, 55, 56, 57, 62)]
        rects = [panel_rect(min(pos[r][0] for r in main), min(pos[r][1] for r in main),
                            max(pos[r][0] for r in main) + 1, max(pos[r][1] for r in main) + 1),
                 panel_rect(pos[57][0] - 0.12, pos[62][1], max(xs) + 1, pos[66][1])]
        tx, ty = rects[0][0], rects[0][3] - 40
    else:
        rects = [panel_rect(min(xs), min(ys), max(xs) + 1, max(ys) + 1)]
        tx, ty = rects[0][0], rects[0][1]
    for x0, y0, x1, y1 in rects:
        rrect(x0, y0, x1 - x0, y1 - y0, 22)
        cr.set_source_rgba(*rgb(colour))
        cr.fill()
    text(title.upper(), tx + 18, ty + 26, 17, bold=True, colour='#6b5d45')

# ---- exits
PORTV = {'n': (0, -1), 's': (0, 1), 'e': (1, 0), 'w': (-1, 0), 'ne': (1, -1), 'nw': (-1, -1), 'se': (1, 1),
         'sw': (-1, 1)}


def port(r, p):
    cx, cy = centre(r)
    dx, dy = PORTV[p]
    return cx + dx * BW / 2, cy + dy * BH / 2


def facing(a, b):
    ax, ay = centre(a)
    bx, by = centre(b)
    dx, dy = bx - ax, by - ay
    if abs(dx) * BH > abs(dy) * BW:
        return 'e' if dx > 0 else 'w'
    return 's' if dy > 0 else 'n'


def points_at(a, b, p):
    ax, ay = centre(a)
    bx, by = centre(b)
    vx, vy = PORTV[p]
    ang = math.atan2(by - ay, bx - ax) - math.atan2(vy * BH, vx * BW)
    return math.cos(ang) > math.cos(math.radians(55))


def arrow(x, y, ang, colour):
    cr.save()
    cr.translate(x, y)
    cr.rotate(ang)
    cr.move_to(0, 0)
    cr.line_to(-15, -7)
    cr.line_to(-15, 7)
    cr.close_path()
    cr.set_source_rgba(*rgb(colour))
    cr.fill()
    cr.restore()


def pill(s, x, y, size=13, fg='#1d4f91', bg='#ffffff'):
    w = width(s, size, True) + 14
    rrect(x - w / 2, y - size + 1, w, size + 9, 8)
    cr.set_source_rgba(*rgb(bg, 0.95))
    cr.fill_preserve()
    cr.set_source_rgba(*rgb(fg, 0.5))
    cr.set_line_width(1)
    cr.stroke()
    text(s, x, y + 3, size, bold=True, colour=fg, align='centre')


labels = []
for (a, b), p in sorted(pairs.items()):
    if area_of[a] != area_of[b]:
        continue
    fwd = sum(p['fwd'], [])
    back = sum(p['back'], [])
    da = next((x for x in fwd if x in PORT), None)
    db = next((x for x in back if x in PORT), None)
    pa = PORT[da] if da else (PORT[OPP[db]] if db else facing(a, b))
    pb = PORT[db] if db else (PORT[OPP[da]] if da else facing(b, a))
    if not points_at(a, b, pa):
        pa = facing(a, b)
    if not points_at(b, a, pb):
        pb = facing(b, a)
    x0, y0 = port(a, pa)
    x1, y1 = port(b, pb)
    dist = math.hypot(x1 - x0, y1 - y0)
    k = max(30, min(dist * 0.45, 140))
    va, vb = PORTV[pa], PORTV[pb]
    na, nb = math.hypot(*va), math.hypot(*vb)
    c0 = (x0 + va[0] / na * k, y0 + va[1] / na * k)
    c1 = (x1 + vb[0] / nb * k, y1 + vb[1] / nb * k)
    colour = '#3b3b3b'
    cr.set_source_rgba(*rgb(colour))
    cr.set_line_width(3)
    cr.set_dash([10, 7] if p['cond'] else [])
    cr.move_to(x0, y0)
    cr.curve_to(*c0, *c1, x1, y1)
    cr.stroke()
    cr.set_dash([])
    if fwd and not back:
        arrow(x1, y1, math.atan2(y1 - c1[1], x1 - c1[0]), colour)
    elif back and not fwd:
        arrow(x0, y0, math.atan2(y0 - c0[1], x0 - c0[0]), colour)
    # label exits that are not compass moves (up, down, in, out, words)
    non = [x for x in dict.fromkeys(fwd + back) if x not in COMPASS]
    if non and not any(x in COMPASS for x in fwd + back):
        t = 0.5
        mx = (1 - t) ** 3 * x0 + 3 * (1 - t) ** 2 * t * c0[0] + 3 * (1 - t) * t ** 2 * c1[0] + t ** 3 * x1
        my = (1 - t) ** 3 * y0 + 3 * (1 - t) ** 2 * t * c0[1] + 3 * (1 - t) * t ** 2 * c1[1] + t ** 3 * y1
        nice = {'U': 'up', 'D': 'down', 'IN': 'in', 'OUT': 'out'}
        labels.append((' / '.join(nice.get(x, x) for x in non), mx, my))

# ---- links between areas: a tag beside each end
STUB = {  # (room, other): (dx, dy) offset of the tag centre from the room centre, text
    (31, 32): (40, -50, '\u2191 up to 32 (upper floor)'), (32, 31): (0, 50, '\u2193 down to 31 (boiler room)'),
    (5, 16): (0, -50, '\u2193 down to 16 (cellars)'), (16, 5): (0, 50, '\u2191 up to 5 (telephone room)'),
    (54, 55): (0, -50, '\u2193 N / down to 55 (garden)'), (55, 54): (-175, 0, 'up to 54 (balcony) \u2190'),
    (78, 14): (0, -50, '\u2191 up the trapdoor to 14 (attic)'), (14, 78): (0, 50, '\u2193 down to 78 (metal ladder)'),
    (34, 38): (0, 50, 'IN when small \u2192 38 (tunnel)'), (38, 34): (0, -50, 'S / out \u2192 34 (pool)'),
    (3, 15): (200, 92, 'say NEUMANN \u2192 15 (attic)'), (15, 3): (0, -50, 'say NEUMANN \u2192 3 (old kitchen)'),
    (3, 72): (200, 120, 'say WOODS \u2192 72 (six walls)'), (72, 3): (0, -52, 'say CROWTHER \u2192 3 (old kitchen)'),
}
for (a, b), (dx, dy, s) in STUB.items():
    cx, cy = centre(a)
    labels.append((s, cx + dx, cy + dy, '#7a3e00', '#fff1dc'))

# ---- rooms
for r in sorted(pos):
    cx, cy = centre(r)
    x, y = cx - BW / 2, cy - BH / 2
    fill, edge, lw = '#ffffff', '#555555', 2
    if r in NOTE:
        fill, edge = '#fff6dc', '#b26a00'
    if 18 <= r <= 29:
        fill, edge = '#f4f1ea', '#8a8a8a'
    if r == 1:
        fill, edge, lw = '#d9f2d2', '#2e7d32', 3.5
    rrect(x, y, BW, BH, 11)
    cr.set_source_rgba(*rgb(fill))
    cr.fill_preserve()
    cr.set_source_rgba(*rgb(edge))
    cr.set_line_width(lw)
    cr.stroke()
    text(str(r), x + 8, y + 16, 12, bold=True, colour='#8a8a8a')
    note = NOTE.get(r)
    name = wrap(NAME[r], 15, BW - 16)
    n = len(name) + (1 if note else 0)
    ty = cy - (n - 1) * 8.5 + 8
    for i, line in enumerate(name):
        text(line, cx, ty + i * 17, 15, bold=True, colour='#222222', align='centre')
    if note:
        text(note, cx, ty + len(name) * 17, 13, italic=True, colour='#9a5b00', align='centre')

for lab in labels:
    if len(lab) == 3:
        pill(lab[0], lab[1], lab[2])
    else:
        pill(lab[0], lab[1], lab[2], 13, lab[3], lab[4])

# ---- key
kx, ky = LEFTPAD + 0.0 * SX + 4, TOP + 10.15 * SY
rrect(kx, ky - 40, 7.0 * SX, 2.75 * SY, 22)
cr.set_source_rgba(*rgb('#ffffff'))
cr.fill_preserve()
cr.set_source_rgba(0, 0, 0, 0.15)
cr.set_line_width(1.5)
cr.stroke()
text('KEY', kx + 24, ky - 8, 20, bold=True, colour='#6b5d45')
y = ky + 34
cr.set_source_rgba(*rgb('#3b3b3b'))
cr.set_line_width(3)
cr.move_to(kx + 30, y - 6); cr.line_to(kx + 120, y - 6); cr.stroke()
text('an exit both ways (it leaves and arrives on the compass side it names)', kx + 140, y, 16)
y += 34
cr.set_dash([10, 7]); cr.move_to(kx + 30, y - 6); cr.line_to(kx + 120, y - 6); cr.stroke(); cr.set_dash([])
text('only open once something has happened (a puzzle solved, an object carried)', kx + 140, y, 16)
y += 34
cr.move_to(kx + 30, y - 6); cr.line_to(kx + 110, y - 6); cr.stroke(); arrow(kx + 122, y - 6, 0, '#3b3b3b')
text('one way only', kx + 140, y, 16)
y += 34
pill('up', kx + 75, y - 6)
text('exits that are not compass directions: up, down, in, out, or a word', kx + 140, y, 16)
y += 34
pill('↑ up to 32', kx + 75, y - 6, 13, '#7a3e00', '#fff1dc')
text('the way to another part of the map (room numbers match)', kx + 140, y, 16)
y += 34
rrect(kx + 30, y - 24, 90, 30, 8); cr.set_source_rgba(*rgb('#fff6dc')); cr.fill_preserve()
cr.set_source_rgba(*rgb('#b26a00')); cr.set_line_width(2); cr.stroke()
text('a room with a puzzle or a character (in brown)', kx + 140, y, 16)
y = ky + 34
kx2 = kx + 4.4 * SX
for s in ['The cellar maze (18-29) is twelve rooms with',
          'the same description.',
          'A Drogo guard may challenge you with a square',
          'number: answer with its root, or be taken to',
          'the jail (13). In the micro room (74) you can go',
          'up and down "levels of reality".']:
    text(s, kx2, y, 15, colour='#444444')
    y += 26

surf.write_to_png(OUT)
print(f'{OUT}: {W} x {H}')
