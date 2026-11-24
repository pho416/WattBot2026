"""Stage 13B Family 1 baseline: deterministic raster line-series digitisation (numpy + Pillow, no model, no OCR).

Capabilities (and hard limits):
* plot-frame detection from long dark axis runs;
* chromatic series segmentation by (hue, value) bins, excluding light fills (confidence bands) and greys;
* per-colour curve tracking (longest continuous track; tall vertical runs rejected as annotations);
* outputs pixel-space trends and pairwise vertical ordering ONLY. Without OCR there is no axis calibration,
  no legend reading and no axis-orientation check: orientation is ASSUMED increasing upward and reported as such.
* series names come only from colour words stated in the caption ("blue line ... represent X"); otherwise unnamed.
"""
from __future__ import annotations

import hashlib
import re

import numpy as np
from PIL import Image

COLOR_HUES = {'red': [(0, 12), (240, 256)], 'orange': [(12, 28)], 'yellow': [(28, 50)], 'green': [(50, 120)],
              'cyan': [(120, 140)], 'blue': [(140, 185)], 'purple': [(185, 215)], 'magenta': [(215, 240)]}
CAPTION_RE = re.compile(r'(?i)\b(red|orange|yellow|green|cyan|blue|purple|magenta)\s+(?:dashed\s+|solid\s+)?'
                        r'(?:line|curve|dots|markers|bars?)\s+represents?\s+(.+?)(?:[,.;]| while )')


def _hue_name(h):
    return next((name for name, ranges in COLOR_HUES.items() if any(a <= h < b for a, b in ranges)), 'unknown')


def plot_frame(rgb):
    # Anti-aliased axis strokes render as mid greys: low saturation and max channel < 150.
    dark = (rgb.max(axis=2) < 150) & ((rgb.max(axis=2) - rgb.min(axis=2)) < 30)
    H, W = dark.shape
    rows = dark.sum(axis=1)
    cols = dark.sum(axis=0)
    bottom = int(np.argmax(rows[H // 2:])) + H // 2
    left = int(np.argmax(cols[:W // 2]))
    if rows[bottom] < 0.4 * W or cols[left] < 0.4 * H:
        return None
    top_candidates = [r for r in range(0, bottom - 20) if rows[r] >= 0.4 * W]
    right_candidates = [c for c in range(left + 20, W) if cols[c] >= 0.4 * H]
    return {'left': left + 3, 'right': (right_candidates[-1] - 3) if right_candidates else W - 1,
            'top': (top_candidates[0] + 3) if top_candidates else 0, 'bottom': bottom - 3}


def caption_series(caption):
    return {m.group(1).lower(): m.group(2).strip() for m in CAPTION_RE.finditer(caption or '')}


def _tracks(mask, max_jump):
    H, W = mask.shape
    runs = []
    for x in range(W):
        ys = np.flatnonzero(mask[:, x])
        col = []
        if ys.size:
            splits = np.split(ys, np.flatnonzero(np.diff(ys) > 1) + 1)
            col = [(int(s[0]), int(s[-1])) for s in splits]
        runs.append(col)
    best = []
    used = set()
    for x0 in range(W):
        for r in runs[x0]:
            if (x0, r) in used:
                continue
            track, y, gap = [(x0, (r[0] + r[1]) / 2)], (r[0] + r[1]) / 2, 0
            used.add((x0, r))
            for x in range(x0 + 1, W):
                cands = [c for c in runs[x] if abs((c[0] + c[1]) / 2 - y) <= max_jump and (c[1] - c[0]) <= max_jump * 2]
                if not cands:
                    gap += 1
                    if gap > 12:
                        break
                    continue
                c = min(cands, key=lambda c: abs((c[0] + c[1]) / 2 - y))
                used.add((x, c))
                y, gap = (c[0] + c[1]) / 2, 0
                track.append((x, y))
            if len(track) > len(best):
                best = track
    return best


def digitize(path, caption=''):
    img = Image.open(path).convert('RGB')
    rgb = np.asarray(img).astype(int)
    hsv = np.asarray(img.convert('HSV')).astype(int)
    frame = plot_frame(rgb)
    out = {'image_sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest(), 'method': 'classical_hue_tracking_v1',
           'axis_calibration': 'UNAVAILABLE (no OCR)', 'orientation': 'ASSUMED_INCREASING_UPWARD', 'frame': frame}
    if frame is None:
        out.update(status='NO_PLOT_FRAME', series=[])
        return out
    crop = (slice(frame['top'], frame['bottom']), slice(frame['left'], frame['right']))
    h, s, v = hsv[..., 0][crop], hsv[..., 1][crop], hsv[..., 2][crop]
    chroma = (s >= 115) & (v >= 60) & (v <= 245)
    Hh, Ww = chroma.shape
    if chroma.sum() < 0.002 * chroma.size:
        out.update(status='NO_CHROMATIC_SERIES', series=[])
        return out
    keys = (h // 8) * 4 + (v // 64)
    counts = np.bincount(keys[chroma], minlength=32 * 4)
    named = caption_series(caption)
    series = []
    for key in np.flatnonzero(counts >= max(40, 0.04 * chroma.sum())):
        mask = chroma & (keys == key)
        tall = [x for x in range(Ww) if mask[:, x].sum() > 0.25 * Hh]  # vertical annotation lines / bars
        if len(tall) > 0.3 * Ww:
            series.append({'color_key': int(key), 'kind': 'BAR_LIKE_OR_FILL', 'status': 'UNSUPPORTED_BY_LINE_TRACKER'})
            continue
        mask[:, tall] = False
        track = _tracks(mask, max_jump=max(4, Hh // 40))
        if len(track) < 0.15 * Ww:
            continue
        xs = np.array([p[0] for p in track], float)
        ys = np.array([p[1] for p in track], float)
        k = max(3, len(ys) // 10)
        dy = ys[:k].mean() - ys[-k:].mean()  # positive => end is higher on the image
        slope_sign = np.sign(np.diff(ys))
        hue = int(np.median(h[mask]))
        cname = _hue_name(hue)
        series.append({'color_key': int(key), 'color_name': cname, 'mean_rgb': [int(c) for c in rgb[crop][mask].mean(axis=0)],
                       'name_from_caption': named.get(cname), 'x_pixels': [int(xs[0]), int(xs[-1])],
                       'track_points': len(track), 'pixel_rise': round(float(dy), 1),
                       'trend': 'INCREASING' if dy > 0.03 * Hh else ('DECREASING' if dy < -0.03 * Hh else 'FLAT'),
                       'monotone_fraction': round(float(max((slope_sign <= 0).mean(), (slope_sign >= 0).mean())), 3),
                       'ys': ys.tolist(), 'xs': xs.tolist()})
    lines = [s_ for s_ in series if 'ys' in s_]
    rel = []
    for i, a in enumerate(lines):
        for b in lines[i + 1:]:
            ya, yb = dict(zip(a['xs'], a['ys'])), dict(zip(b['xs'], b['ys']))
            shared = sorted(set(ya) & set(yb))
            if len(shared) < 10:
                continue
            above = np.mean([ya[x] < yb[x] for x in shared])
            rel.append({'a': a.get('name_from_caption') or a['color_name'], 'b': b.get('name_from_caption') or b['color_name'],
                        'shared_columns': len(shared), 'fraction_a_above_b': round(float(above), 3),
                        'crossings': int(np.sum(np.diff(np.sign([ya[x] - yb[x] for x in shared])) != 0))})
    for s_ in series:
        s_.pop('ys', None)
        s_.pop('xs', None)
    out.update(status='SERIES_FOUND' if lines else 'NO_LINE_SERIES', series=series, pairwise=rel,
               caption_color_map=named)
    return out
