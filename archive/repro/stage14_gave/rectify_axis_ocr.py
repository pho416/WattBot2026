"""Recover rotated axis titles and small x ticks from cached figure OCR.

CPU-only; reuses the configured PP-OCRv5 cache. The raw OCR record is left
unchanged and the output is a separate enriched JSON receipt.
"""
from __future__ import annotations
import argparse, json, os
from pathlib import Path
from PIL import Image
import numpy as np
from wattbot.visual.gave.storage import configure

def _box(poly):
    return [min(p[0] for p in poly),min(p[1] for p in poly),max(p[0] for p in poly),max(p[1] for p in poly)]

def _predict(model, image):
    rows=[]
    for page in model.predict(np.asarray(image)):
        d=page.json['res']
        rows.extend({'text':str(t).strip(),'score':float(s),'polygon':np.asarray(poly).tolist()}
                    for t,s,poly in zip(d['rec_texts'],d['rec_scores'],d['rec_polys']) if str(t).strip())
    return rows

def _map_right_angle(rows, crop_box, source_crop_size, scale, angle):
    x0,y0,_,_=crop_box; cw,ch=source_crop_size; mapped=[]
    for row in rows:
        points=[]
        for u,v in row['polygon']:
            u,v=float(u)/scale,float(v)/scale
            if angle==270: x,y=v,ch-u
            elif angle==90: x,y=cw-v,u
            else: x,y=u,v
            points.append([round(x0+x,2),round(y0+y,2)])
        mapped.append({**row,'polygon':points,'rectified':True,'rotation_degrees':angle})
    return mapped

def rectify(image_path, raw_ocr, detections, model):
    image=Image.open(image_path).convert('RGB'); W,H=image.size
    dlist=detections.get('detections',[])
    plot=next((d['bbox'] for d in dlist if d.get('kind')=='plot_area'),[W*.18,H*.1,W*.92,H*.85])
    new=[]; receipts=[]
    # Prefer detector y-title regions; use elongated OCR boxes if the detector
    # missed the title. Compare both reading directions, retaining raw output.
    title_boxes=[d['bbox'] for d in dlist if d.get('kind')=='y_title']
    tall=[]
    for o in raw_ocr.get('observations',[]):
        b=_box(o['polygon']); w=max(1,b[2]-b[0]); h=b[3]-b[1]
        if h/w>=2 and h>=45: tall.append((b,float(o.get('score',0))))
    targets=title_boxes or [b for b,_ in tall]
    for i,b in enumerate(targets):
        x0,y0,x1,y1=map(float,b); cx=(x0+x1)/2; cy=(y0+y1)/2; bh=y1-y0; bw=x1-x0
        rw=max(bw*1.25,bh*.21,48); rh=bh*1.06
        crop_box=(max(0,int(cx-rw/2)),max(0,int(cy-rh/2)),min(W,int(cx+rw/2)),min(H,int(cy+rh/2)))
        crop=image.crop(crop_box); cw,ch=crop.size; rows_by_angle={}
        for angle in (90,270):
            rows=_predict(model,crop.rotate(angle,expand=True))
            rows_by_angle[angle]=_map_right_angle(rows,crop_box,(cw,ch),1,angle)
        def quality(rows):
            text=' '.join(r['text'] for r in rows)
            return (sum(ch.isalpha() for ch in text)*sum(r['score'] for r in rows)/max(1,len(rows)),sum(r['score'] for r in rows)/max(1,len(rows)))
        angle=max(rows_by_angle,key=lambda a:quality(rows_by_angle[a]))
        chosen=rows_by_angle[angle]
        if chosen and quality(chosen)[1]>=.75:
            new.extend(chosen)
        receipts.append({'region':'y_axis_title','bbox':list(crop_box),'scores':{str(a):quality(rows_by_angle[a]) for a in rows_by_angle},'selected_rotation':angle,'texts':[r['text'] for r in chosen]})
    # Upscale the x-axis band, where small or angled category ticks often evade
    # page-level OCR. Native detector coordinates keep this crop question-free.
    xareas=[d['bbox'] for d in dlist if d.get('kind')=='x_axis_area']
    candidates=[b for b in xareas if b[1]>=plot[3]-20]
    if candidates:
        b=min(candidates,key=lambda z:abs(z[1]-plot[3])); x0,y0,x1,y1=map(float,b)
        crop_box=(max(0,int(x0-4)),max(0,int(y0-4)),min(W,int(x1+4)),min(H,int(y1+4)))
        crop=image.crop(crop_box); cw,ch=crop.size; scale=min(3.0,max(2.0,1800/max(1,cw)))
        enlarged=crop.resize((round(cw*scale),round(ch*scale)),Image.Resampling.BICUBIC)
        rows=_predict(model,enlarged)
        mapped=[]
        for row in rows:
            poly=[[round(crop_box[0]+p[0]/scale,2),round(crop_box[1]+p[1]/scale,2)] for p in row['polygon']]
            mapped.append({**row,'polygon':poly,'rectified':True,'rotation_degrees':0,'upscale':scale})
        def year_count(items): return sum(1 for r in items if __import__('re').fullmatch(r'19\d{2}|20\d{2}',r['text']))
        if mapped: new.extend(mapped)
        receipts.append({'region':'x_axis_ticks','bbox':list(crop_box),'upscale':scale,'year_count':year_count(mapped),'texts':[r['text'] for r in mapped]})
    # A successful rectification supersedes an unreadable tall OCR line. Keep
    # all other raw observations byte-for-byte in the separate enriched record.
    base=[]
    for o in raw_ocr.get('observations',[]):
        b=_box(o['polygon']); w=max(1,b[2]-b[0]); h=b[3]-b[1]
        if h/w>=2 and h>=45 and any(r['region']=='y_axis_title' and r.get('texts') for r in receipts): continue
        base.append(o)
    return {**raw_ocr,'rectified_observations':base+new,'rectification':receipts}

def main():
    p=argparse.ArgumentParser();p.add_argument('--image',required=True);p.add_argument('--ocr',required=True);p.add_argument('--detections',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    configure();os.environ['PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK']='True'
    from paddleocr import PaddleOCR
    model=PaddleOCR(ocr_version='PP-OCRv5',lang='en',device='cpu',use_doc_orientation_classify=False,use_doc_unwarping=False,use_textline_orientation=False)
    raw=json.loads(Path(a.ocr).read_text());det=json.loads(Path(a.detections).read_text())
    result=rectify(a.image,raw,det,model);Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result['rectification'],ensure_ascii=False))

if __name__=='__main__': main()
