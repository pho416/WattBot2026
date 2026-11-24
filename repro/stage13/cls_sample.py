"""Freeze an independent supplementary classification sample (CLS01..CLS40) from RASTER_INVENTORY.json.

Uniform random sample (seed 20261124) over all 557 inventoried raster images, excluding the q511 image and every
benchmark image (same doc+xref). Images are extracted losslessly by xref; labelling grids are written for the
analyst. Labels are added afterwards to RASTER_CLASSIFICATION_SET.json (before any VLM run).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import sys

import fitz
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
N, SEED = 40, 20261124


def main(out):
    out = Path(out)
    inv = json.loads((out / 'RASTER_INVENTORY.json').read_text(encoding='utf-8'))
    sel = json.loads((out / 'figures/benchmark/_selection.json').read_text(encoding='utf-8'))
    used = {(v['doc'], v['xref']) for v in sel.values()} | {('patterson2021', 75)}
    pool = [x for x in inv if (x['doc'], x['xref']) not in used]
    pool.sort(key=lambda x: (x['doc'], x['page'], x['xref']))
    sample = random.Random(SEED).sample(pool, N)
    d = out / 'figures/cls'
    d.mkdir(parents=True, exist_ok=True)
    items = {}
    for i, x in enumerate(sample, 1):
        cid = f'CLS{i:02d}'
        pdf = ROOT / 'data/papers' / f"{x['doc']}.pdf"
        doc = fitz.open(pdf)
        pix = fitz.Pixmap(doc, x['xref'])
        if pix.n - pix.alpha >= 4:
            pix = fitz.Pixmap(fitz.csRGB, pix)
        f = d / f"{cid}_{x['doc']}_p{x['page']}_x{x['xref']}.png"
        pix.save(f)
        doc.close()
        items[cid] = {**x, 'file': f.name, 'image_sha256': hashlib.sha256(f.read_bytes()).hexdigest(),
                      'pdf_sha256': hashlib.sha256(pdf.read_bytes()).hexdigest()}
    (d / '_sample.json').write_text(json.dumps({'seed': SEED, 'pool': len(pool), 'items': items}, indent=1), encoding='utf-8')
    ids = list(items)
    for g in range(0, N, 10):
        grid = Image.new('RGB', (5 * 420, 2 * 360), 'white')
        dr = ImageDraw.Draw(grid)
        for j, cid in enumerate(ids[g:g + 10]):
            im = Image.open(d / items[cid]['file']).convert('RGB')
            im.thumbnail((410, 330))
            x0, y0 = (j % 5) * 420 + 5, (j // 5) * 360 + 25
            grid.paste(im, (x0, y0))
            dr.text((x0, y0 - 20), cid, fill='red')
        grid.save(d / f'_grid_{g // 10}.png')
    print(len(pool), ids)


if __name__ == '__main__':
    main(sys.argv[1])
