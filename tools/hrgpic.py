"""Turn rendered teletext cells into HRG FILL rectangles for RML BASIC.

Cells sit on the 480Z text grid (40x24). In HR2 (320x192) a cell is 8x8 pixels and the
three sixel rows are 3, 2 and 3 pixels tall; in MR4 (160x96) a cell is 4x4 and they are
1, 2 and 1 tall; MR5 lines cells up with the text rows (4x5; sixel rows 2, 1, 2). HRG y counts up from the bottom of the screen.
"""
from teletext import sixels

GEOM = {  # cell w, h, sixel row offsets and heights, screen height
    'HR2': (8, 8, (0, 3, 5), (3, 2, 3), 192),
    'MR4': (4, 4, (0, 1, 3), (1, 2, 1), 96),
    # The HRG picture is 192 lines and the text screen 240, so a text row is 5 MR pixels tall.
    'MR5': (4, 5, (0, 2, 3), (2, 1, 2), 96),
}


def pixmap(cells, mode, colour, top_row=0, left_col=0):
    """Return {(x, y_from_top): logical colour} for every pixel the cells cover."""
    cw, ch, offs, hts, _ = GEOM[mode]
    px = {}
    for r, row in enumerate(cells):
        for c, (kind, val, fg, bg, sep) in enumerate(row):
            x0, y0 = (left_col + c) * cw, (top_row + r) * ch
            for y in range(ch):
                for x in range(cw):
                    px[(x0 + x, y0 + y)] = colour[bg]
            if kind == 'mosaic':
                sw = cw // 2
                for sx, sy in sixels(val):
                    w, h = sw, hts[sy]
                    if sep:  # separated graphics: leave a gap on the right and bottom
                        w, h = max(1, w - max(1, sw // 4)), max(1, h - 1) if h > 1 else h
                    for y in range(h):
                        for x in range(w):
                            px[(x0 + sx * sw + x, y0 + offs[sy] + y)] = colour[fg]
    return px


def rectangles(px, skip):
    """Cover all pixels whose colour is not `skip` with rectangles of one colour each.

    Returns [(colour, x1, ytop1, x2, ytop2)] with inclusive corners, y counted from the top.
    """
    left = {p: c for p, c in px.items() if c != skip}
    out = []
    while left:
        (x, y), c = min(left.items(), key=lambda kv: (kv[0][1], kv[0][0]))
        x2 = x
        while left.get((x2 + 1, y)) == c:
            x2 += 1
        y2 = y
        while all(left.get((i, y2 + 1)) == c for i in range(x, x2 + 1)):
            y2 += 1
        for j in range(y, y2 + 1):
            for i in range(x, x2 + 1):
                del left[(i, j)]
        out.append((c, x, y, x2, y2))
    return out


def texts(cells, top_row=0, left_col=0):
    """[(col, row, fg, bg, string)] for runs of alphanumeric characters."""
    out = []
    for r, row in enumerate(cells):
        run = None
        for c, (kind, val, fg, bg, sep) in enumerate(row + [('space', 0, 0, 0, 0)]):
            if kind == 'char' and run and run[2] == fg:
                run[4] += val
            else:
                if run:
                    out.append(tuple(run))
                run = [left_col + c, top_row + r, fg, bg, val] if kind == 'char' else None
    return out


def basic_y(mode, ytop):
    return GEOM[mode][4] - 1 - ytop
