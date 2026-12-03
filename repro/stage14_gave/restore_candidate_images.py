"""Rebuild unfrozen candidate-search PNGs from authenticated source PDFs."""
import argparse,hashlib,json
from pathlib import Path
import fitz
ROOT=Path(__file__).resolve().parents[2]
MANIFEST=ROOT/'outputs/research/stage14_raster_visual_understanding/evidence_reasoning_20261126/experiments/new_holdout_candidate_search/CANDIDATES.json'
def digest(b): return hashlib.sha256(b).hexdigest()
def render(item):
    pdf=ROOT/'data/papers'/f"{item['doc']}.pdf"
    if digest(pdf.read_bytes())!=item['pdf_sha256']:raise ValueError('PDF hash mismatch')
    with fitz.open(pdf) as doc:
        pix=fitz.Pixmap(doc,item['xref'])
        if pix.alpha or pix.n!=3:pix=fitz.Pixmap(fitz.csRGB,pix)
        data=pix.tobytes('png')
    if digest(data)!=item['image_sha256']:raise ValueError('Image hash mismatch')
    return data
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--verify-only',action='store_true');a=p.parse_args()
    for item in json.loads(MANIFEST.read_text())['items']:
        data=render(item); path=ROOT/item['file']
        if path.exists() and digest(path.read_bytes())!=item['image_sha256']:raise ValueError('Existing image changed')
        if not a.verify_only and not path.exists():path.write_bytes(data)
    print('Candidate images verified against source PDFs')
