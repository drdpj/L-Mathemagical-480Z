"""Minimal BBC Mode 7 (SAA5050) interpreter: rows of bytes -> per-cell content.

render(rows) returns a list of rows; each row is a list of 40 cells
  (kind, value, fg, bg, separated) where kind is 'mosaic' (value = sixel bits 1,2,4,8,16,64),
  'char' (value = printable character) or 'space'. Colours are 0-7 teletext numbers:
  0 black 1 red 2 green 3 yellow 4 blue 5 magenta 6 cyan 7 white.
"""

MOSAIC_BITS = (1, 2, 4, 8, 16, 64)   # TL TR ML MR BL BR
# The BBC MOS swaps these as it writes them to Mode 7 screen memory.
MOS_SWAP = {35: 95, 95: 96, 96: 35}


def render(rows, width=40):
    out = []
    for row in rows:
        fg, bg, graphics, sep, hold, held = 7, 0, False, False, False, None
        cells = []
        for col in range(width):
            b = row[col] if col < len(row) else 32
            b = MOS_SWAP.get(b, b)
            c = b & 0x7F
            if c < 32:  # control code: set-after for most, set-at for some
                pre = (graphics, fg, sep)
                if c == 0x1D:
                    bg = fg
                elif c == 0x1C:
                    bg = 0
                elif c == 0x19:
                    sep = False
                elif c == 0x1A:
                    sep = True
                elif c == 0x1E:
                    hold = True
                if hold and held is not None and pre[0]:
                    cells.append(('mosaic', held[0], pre[1], bg, held[1]))
                else:
                    cells.append(('space', 0, fg, bg, sep))
                if 1 <= c <= 7:
                    fg, graphics, held = c, False, None
                elif 0x11 <= c <= 0x17:
                    fg, graphics = c - 0x10, True
                elif c == 0x1F:
                    hold = False
                continue
            if graphics and not (0x40 <= c <= 0x5F):
                m = c - 32
                mask = m & 0x5F
                cells.append(('mosaic', mask, fg, bg, sep))
                held = (mask, sep)
            elif c == 32:
                cells.append(('space', 0, fg, bg, sep))
            else:
                ch = chr(c)
                ch = {'#': '£', '_': '#', '`': '-', '{': '¼', '}': '¾', '~': '÷', '\\': '½', '[': '←', ']': '→', '^': '↑'}.get(ch, ch)
                cells.append(('char', ch, fg, bg, sep))
        out.append(cells)
    return out


def sixels(mask):
    """Yield (sx, sy) for each lit sixel: sx 0..1, sy 0..2 from the top."""
    for i, bit in enumerate(MOSAIC_BITS):
        if mask & bit:
            yield i % 2, i // 2
