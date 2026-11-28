"""Render teletext rows to a PNG (for checking the interpreter)."""
import sys
from PIL import Image, ImageDraw
sys.path.insert(0, __import__('os').path.dirname(__file__))
from teletext import render, sixels
PAL = [(0,0,0),(255,0,0),(0,255,0),(255,255,0),(0,0,255),(255,0,255),(0,255,255),(255,255,255)]

def png(rows, path, scale=2):
    cells = render(rows)
    im = Image.new('RGB', (40*12*scale//2, len(cells)*20*scale//2))
    d = ImageDraw.Draw(im)
    cw, ch = 6*scale, 10*scale
    for r, row in enumerate(cells):
        for c, (k, v, fg, bg, sep) in enumerate(row):
            x, y = c*cw, r*ch
            d.rectangle([x, y, x+cw-1, y+ch-1], fill=PAL[bg])
            if k == 'mosaic':
                for sx, sy in sixels(v):
                    h = [3, 4, 3][sy]*scale; yo = [0, 3, 7][sy]*scale
                    g = scale if sep else 0
                    d.rectangle([x+sx*cw//2, y+yo, x+(sx+1)*cw//2-1-g, y+yo+h-1-g], fill=PAL[fg])
            elif k == 'char':
                d.text((x, y), v, fill=PAL[fg])
    im.save(path)
