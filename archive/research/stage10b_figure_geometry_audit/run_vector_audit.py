import fitz
import numpy as np
import json
import csv
from pathlib import Path

# Load xia2024.pdf
doc = fitz.open("data/papers/xia2024.pdf")
page = doc[4] # Page 5

drawings = page.get_drawings()
words = page.get_text("words")

print(f"=== PAGE 5 VECTOR DRAWINGS AUDIT ===")
print(f"Total drawings: {len(drawings)}")

# Filter Fig 5 area (y: 75 to 205)
fig5_drawings = [d for d in drawings if 75 <= d["rect"].y0 and d["rect"].y1 <= 205]
print(f"Fig 5 drawings: {len(fig5_drawings)}")

# Let's inspect ticks for Panel 1 (Mixtral)
# Y-ticks in Fig 5 Panel 1: text labels 0.0, 1.0, 2.0, 3.0, 4.0, 5.0
p1_tick_labels = [w for w in words if 75 <= w[1] <= 135 and w[0] < 78 and w[4] in ["0.0", "1.0", "2.0", "3.0", "4.0", "5.0"]]
p1_tick_labels.sort(key=lambda w: float(w[4]))
print("\nPanel 1 Y-tick labels:")
for w in p1_tick_labels:
    print(f"  val={w[4]} bbox=({w[0]:.2f}, {w[1]:.2f}, {w[2]:.2f}, {w[3]:.2f}) center_y={(w[1]+w[3])/2:.2f}")

# Find tick line marks on Y-axis (around x ~ 76.7 to 77.5)
p1_tick_marks = []
for d in fig5_drawings:
    r = d["rect"]
    if 76.0 <= r.x0 <= 77.0 and 77.0 <= r.x1 <= 78.0 and r.height < 0.01:
        p1_tick_marks.append(r.y0)
p1_tick_marks.sort(reverse=True) # bottom to top
print(f"\nPanel 1 Y-tick mark y-coords (bottom to top): {p1_tick_marks}")

# Compute tick differences
if len(p1_tick_marks) == 6:
    deltas = [p1_tick_marks[i] - p1_tick_marks[i+1] for i in range(5)]
    print(f"Tick mark deltas (pt/sec): {deltas}, mean={np.mean(deltas):.4f}, std={np.std(deltas):.6f}")

y_base_p1 = p1_tick_marks[0] if p1_tick_marks else 128.437
scale_p1 = np.mean(deltas) if len(p1_tick_marks) == 6 else 8.2168

# Group bars in Panel 1 by X-coordinate
p1_rects = [d for d in fig5_drawings if d.get("fill") and d["rect"].y1 <= 128.5 and d["rect"].y0 >= 85 and d["rect"].width > 10 and d["rect"].width < 25]
print(f"\nPanel 1 colored bar rects: {len(p1_rects)}")

# Find distinct x0 coordinates
x_groups = {}
for d in p1_rects:
    x_key = round(d["rect"].x0, 1)
    x_groups.setdefault(x_key, []).append(d)

print(f"Detected {len(x_groups)} distinct bar columns:")
categories_p1 = ["Dense(bsz=1)", "Dense(bsz=10)", "Sparse(bsz=1)", "Sparse(bsz=10)", "Sparse(bsz=32)"]

# Legend mapping
legend_map = {
    "#b2182b": "Input normalization",
    "#f4a582": "Attention",
    "#d1e5f0": "Post attention norm.",
    "#4393c3": "MoE",
}

bar_measurements = []

for idx, (x_key, rect_list) in enumerate(sorted(x_groups.items())):
    cat = categories_p1[idx] if idx < len(categories_p1) else f"Col_{idx}"
    rect_list.sort(key=lambda d: d["rect"].y1, reverse=True) # bottom to top
    print(f"\n--- Column {idx}: {cat} (x0 ~ {x_key}) ---")
    bar_x0 = rect_list[0]["rect"].x0
    bar_x1 = rect_list[0]["rect"].x1
    bar_width = bar_x1 - bar_x0
    
    total_height_pt = y_base_p1 - min(d["rect"].y0 for d in rect_list)
    total_val = total_height_pt / scale_p1
    
    comp_sum_val = 0.0
    for seg_idx, d in enumerate(rect_list):
        r = d["rect"]
        fill_hex = "#{:02x}{:02x}{:02x}".format(int(d["fill"][0]*255), int(d["fill"][1]*255), int(d["fill"][2]*255))
        seg_name = legend_map.get(fill_hex, fill_hex)
        h_pt = r.height
        val_sec = h_pt / scale_p1
        comp_sum_val += val_sec
        print(f"  Segment {seg_idx} ({seg_name}): y=({r.y0:.3f}, {r.y1:.3f}), h={h_pt:.3f} pt, val={val_sec:.5f} s, color={fill_hex}")
        bar_measurements.append({
            "panel": "Mixtral (upper)",
            "category": cat,
            "segment": seg_name,
            "x0_pt": bar_x0,
            "x1_pt": bar_x1,
            "y0_pt": r.y0,
            "y1_pt": r.y1,
            "height_pt": h_pt,
            "value_seconds": val_sec,
            "color_hex": fill_hex
        })
    print(f"  TOTAL BAR: height={total_height_pt:.3f} pt, value={total_val:.5f} s, sum_components={comp_sum_val:.5f} s")

