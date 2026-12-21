import fitz
import json
from pathlib import Path

pdf_path = Path("data/papers/xia2024.pdf")
doc = fitz.open(pdf_path)
page = doc[4] # page 5

drawings = page.get_drawings()
fig5_drawings = [d for d in drawings if d["rect"].y1 < 220 and d["rect"].y0 > 50]

print(f"Total drawings in page 5: {len(drawings)}")
print(f"Total drawings in Fig 5 zone: {len(fig5_drawings)}")

# Print details of each drawing
for idx, d in enumerate(fig5_drawings):
    r = d["rect"]
    fill = d.get("fill")
    color = d.get("color")
    fill_hex = "#{:02x}{:02x}{:02x}".format(int(fill[0]*255), int(fill[1]*255), int(fill[2]*255)) if fill else "None"
    color_hex = "#{:02x}{:02x}{:02x}".format(int(color[0]*255), int(color[1]*255), int(color[2]*255)) if color else "None"
    w = d.get("width")
    items = d.get("items", [])
    item_types = [it[0] for it in items]
    print(f"[{idx:02d}] rect=({r.x0:.3f}, {r.y0:.3f}, {r.x1:.3f}, {r.y1:.3f}) w={r.width:.3f} h={r.height:.3f} fill={fill_hex} color={color_hex} line_w={w} items={item_types}")

# Also inspect text elements in Fig 5 area
print("\n--- TEXT IN FIG 5 AREA ---")
words = page.get_text("words")
fig5_words = [w for w in words if w[3] < 220 and w[1] > 50]
fig5_words.sort(key=lambda w: (w[1], w[0]))
for w in fig5_words:
    print(f"Text: {w[4]:<20} bbox=({w[0]:.2f}, {w[1]:.2f}, {w[2]:.2f}, {w[3]:.2f})")
