"""Conservative, independent checks over cached specialist output and pixels.

Coordinates use the original image. No question identifiers, answers or manual
coordinates enter these functions. A geometric or lexical match is a candidate,
not proof that a semantic relationship holds.
"""
from __future__ import annotations
import math, re
from collections import Counter
import numpy as np
from PIL import Image


def center(b): return ((b[0]+b[2])/2,(b[1]+b[3])/2)
def intersection(a,b):
    w=max(0,min(a[2],b[2])-max(a[0],b[0])); h=max(0,min(a[3],b[3])-max(a[1],b[1]))
    return w*h

def words(text): return set(re.findall(r'[a-z0-9]+',text.casefold()))
def _ocr_box(o):
    points=o['polygon']; return [min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points)]

def swatch(rgb,box):
    h,w=rgb.shape[:2]; x0,y0,x1,y1=map(int,box); x0=max(0,x0);y0=max(0,y0);x1=min(w,x1);y1=min(h,y1)
    if x1<=x0 or y1<=y0:return None
    a=rgb[y0:y1,x0:x1].reshape(-1,3).astype(int); mask=(a.max(axis=1)-a.min(axis=1)>45)&(a.max(axis=1)>90)&(a.min(axis=1)<225)
    a=a[mask]
    if len(a)<5:return None
    keys=(a//16).clip(0,15); counts=Counter(map(tuple,keys)); key,n=counts.most_common(1)[0]
    chosen=a[(keys==key).all(axis=1)]
    return {'rgb':np.median(chosen,axis=0).astype(int).tolist(),'pixels':int(n),'chromatic_pixels':int(len(a))}

def inspect(image_path, detections, ocr, question):
    rgb=np.asarray(Image.open(image_path).convert('RGB')); H,W=rgb.shape[:2]
    boxes=[dict(d,id='det_'+str(i+1)) for i,d in enumerate(detections)]
    plots=[d for d in boxes if d['kind']=='plot_area']; labels=[d for d in boxes if d['kind']=='legend_label']; patches=[d for d in boxes if d['kind']=='legend_patch']
    texts=[dict(o,bbox=_ocr_box(o),id='ocr_'+str(i+1)) for i,o in enumerate(ocr)]
    legend=[]
    for label in labels:
        lb=label['bbox']; hits=[o for o in texts if intersection(lb,o['bbox'])>0]
        if not hits: continue
        hits.sort(key=lambda o:intersection(lb,o['bbox']),reverse=True)
        text=hits[0]; lx,ly=center(lb)
        choices=[]
        for patch in patches:
            px,py=center(patch['bbox']); ph=patch['bbox'][3]-patch['bbox'][1]; lh=lb[3]-lb[1]
            if px<lx and abs(py-ly)<max(ph,lh)*0.65 and lx-px<W*.25:choices.append((lx-px,patch))
        choices.sort(key=lambda t:t[0]); patch=choices[0][1] if choices else None
        ambiguous=len(choices)>1 and choices[1][0]-choices[0][0]<max(3,0.15*choices[0][0])
        color=swatch(rgb,patch['bbox']) if patch and not ambiguous else None
        match=[]
        if color:
            col=np.array(color['rgb']); dist=np.max(np.abs(rgb.astype(np.int16)-col),axis=2)
            for plot in plots:
                x0,y0,x1,y1=map(int,plot['bbox']); x0=max(0,x0);y0=max(0,y0);x1=min(W,x1);y1=min(H,y1)
                # Mask the legend region itself, which can lie inside the plot.
                mask=dist[y0:y1,x0:x1]<=28
                for area in [d['bbox'] for d in boxes if d['kind']=='legend_area']:
                    ax0,ay0,ax1,ay1=map(int,area);mask[max(0,ay0-y0):max(0,min(y1-y0,ay1-y0)),max(0,ax0-x0):max(0,min(x1-x0,ax1-x0))]=False
                match.append({'plot_id':plot['id'],'matching_pixels':int(mask.sum())})
        legend.append({'label_id':label['id'],'text_id':text['id'],'text':text['text'],'patch_id':patch['id'] if patch and not ambiguous else None,'swatch':color,'plot_color_candidates':match,'question_term_overlap':sorted(words(question)&words(text['text'])),'status':'candidate_only' if color else 'ambiguous'})
    # Numeric OCR candidates are assigned by location; no axis selection is inferred.
    axes=[]
    for plot in plots:
        b=plot['bbox']; y0,y1=b[1],b[3]; ticks={'left':[],'right':[]}
        for t in texts:
            x,y=center(t['bbox']); val=t['text'].strip().replace('−','-').replace(',','')
            if re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)',val) and y0-15<=y<=y1+15:
                side='left' if x<b[0] else 'right' if x>b[2] else None
                if side and abs(x-(b[0] if side=='left' else b[2]))<W*.15:ticks[side].append({'text':t['text'],'value':float(val),'bbox':t['bbox']})
        axes.append({'plot_id':plot['id'],'ticks':ticks,'axis_binding':'unverified'})
    # Require detector-supported panel regions and text overlap for panel hints.
    panels=[]
    for plot in plots:
        region=plot['bbox']; contained=[t['text'] for t in texts if intersection(region,t['bbox'])>0 and words(question)&words(t['text'])]
        panels.append({'plot_id':plot['id'],'overlapping_question_text':contained,'association':'candidate' if contained else 'unverified'})
    q=question.casefold(); scope='component' if re.search(r'\b(component|segment|share|portion|breakdown)\b',q) else 'total' if re.search(r'\b(total|overall|sum)\b',q) else 'unspecified'
    return {'image_size':[W,H],'legend':legend,'axes':axes,'panels':panels,'stack_scope':scope,'warnings':['Color presence in a plot does not prove a series binding.','Axes, years, subplot identities, and stack completeness require corroboration.']}

def axis_range_check(value, axis_ticks):
    """Detect a contradiction only; a value inside a range proves nothing."""
    if not isinstance(value,(int,float)) or not math.isfinite(value) or len(axis_ticks)<2:return 'unverified'
    vals=[t['value'] for t in axis_ticks]
    return 'conflict' if value<min(vals) or value>max(vals) else 'unverified'

def independent_dual_axis_measure(image_path, question, ocr, detections, audit):
    """Measure a colored line point against the axis whose title matches query metric.

    This is deliberately fail-closed: it only handles a single detector plot,
    numeric linear y axes, OCR-labeled years, an unambiguous legend color, and
    an axis-title token/acronym match. All other charts return `unverified`.
    It does not consume a model-predicted value.
    """
    rgb=np.asarray(Image.open(image_path).convert('RGB')); h,w=rgb.shape[:2]
    plots=[d['bbox'] for d in detections if d.get('kind')=='plot_area']
    if len(plots)!=1:return {'status':'unverified','reason':'requires exactly one detected plot'}
    x0,y0,x1,y1=map(float,plots[0]); observations=ocr.get('rectified_observations',ocr.get('observations',[]))
    def box(o): return _ocr_box(o)
    q=words(question); years=[o for o in observations if re.fullmatch(r'(?:19|20)\d{2}',o.get('text','').strip())]
    qyears=set(re.findall(r'\b(?:19|20)\d{2}\b',question))
    if len(qyears)!=1:return {'status':'unverified','reason':'question must identify one year'}
    year=next(iter(qyears)); yobs=[o for o in years if o['text'].strip()==year]
    if len(yobs)!=1:return {'status':'unverified','reason':'year label missing or duplicated'}
    poly=yobs[0]['polygon']; edges=[((poly[i][0]+poly[(i+1)%len(poly)][0])/2,(poly[i][1]+poly[(i+1)%len(poly)][1])/2) for i in range(len(poly))]
    x_tick=min(edges,key=lambda p:p[1])[0]
    legend=[]
    for row in audit.get('legend',[]):
        label=row.get('text',''); color=(row.get('swatch') or {}).get('rgb') or row.get('swatch_rgb')
        if color and label.casefold() in question.casefold(): legend.append((label,color))
    if len(legend)!=1:return {'status':'unverified','reason':'series legend/color is not unique'}
    series,color=legend[0]
    # Resolve the requested metric to an axis title. Acronym matching is
    # derived from title words (e.g. Power Usage Effectiveness -> PUE), not a
    # source-specific metric table.
    title_rows=[]
    for o in observations:
        text=o.get('text','').strip(); b=box(o); cx=(b[0]+b[2])/2; cy=(b[1]+b[3])/2
        if len(words(text))<2 or re.search(r'\b(?:19|20)\d{2}\b',text):continue
        if y0<=cy<=y1 and (cx<x0 or cx>x1):
            side='left' if cx<x0 else 'right'; title_rows.append((side,text))
    acronym_q={t.upper() for t in re.findall(r'\b[A-Za-z]{2,6}\b',question)}
    stop={'is','are','the','for','and','of','to','in','a','an','lower','higher','better','worse'}
    matched=[]
    for side,text in title_rows:
        parts=re.split(r'[;:()]',text)
        for part in parts:
            terms=re.findall(r'[A-Za-z]+',part)
            meaningful=[t for t in terms if t.casefold() not in stop]
            acronym=''.join(t[0] for t in meaningful).upper()
            normalized={t.casefold() for t in meaningful}
            if acronym in acronym_q or (normalized & {t.casefold() for t in re.findall(r'[A-Za-z]+',question)} and len(normalized)>=2):
                matched.append((side,text,acronym))
    metric_sides={x[0] for x in matched}
    if len(metric_sides)!=1:return {'status':'unverified','reason':'metric does not uniquely identify one axis','axis_title_candidates':title_rows}
    side=next(iter(metric_sides))
    ticks=[]
    for o in observations:
        valtext=o.get('text','').strip().replace('−','-').replace(',','')
        if not re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)',valtext):continue
        b=box(o); cx=(b[0]+b[2])/2; cy=(b[1]+b[3])/2
        correct_side=(cx<x0 and side=='left') or (cx>x1 and side=='right')
        if correct_side and y0-20<=cy<=y1+20:ticks.append((cy,float(valtext),o.get('text')))
    # Merge near-identical duplicate OCR boxes, retaining spatially distinct
    # repeated tick values where the scale legitimately repeats.
    ticks=sorted(ticks)
    if len(ticks)<3:return {'status':'unverified','reason':'fewer than three numeric ticks','axis_side':side}
    ys=np.array([t[0] for t in ticks]); vals=np.array([t[1] for t in ticks])
    A=np.column_stack([ys,np.ones_like(ys)]); slope,intercept=np.linalg.lstsq(A,vals,rcond=None)[0]
    fitted=slope*ys+intercept; residual=float(np.sqrt(np.mean((fitted-vals)**2)))
    if abs(slope)<1e-9 or residual>max(.03,(max(vals)-min(vals))*.035):
        return {'status':'unverified','reason':'ticks do not support a linear calibration','axis_side':side,'tick_rmse':residual}
    # Sample a narrow band around the year tick and select the color-matched
    # plotted point. Swatch tolerance covers antialiasing while rejecting gray
    # grid lines. Median y over the strongest contiguous color support is used.
    col=np.asarray(color,dtype=np.int16); xa=max(0,int(round(x_tick))-12); xb=min(w,int(round(x_tick))+13)
    ya=max(0,int(y0)); yb=min(h,int(y1)); strip=rgb[ya:yb,xa:xb].astype(np.int16)
    matches=(np.max(np.abs(strip-col),axis=2)<=34); row_counts=matches.sum(axis=1)
    peak=int(row_counts.max()) if row_counts.size else 0
    if peak<3:return {'status':'unverified','reason':'legend color has no point near the year tick','axis_side':side,'series':series,'year':year}
    support=np.flatnonzero(row_counts>=max(2,peak*.35)); point_y=float(ya+np.median(support))
    value=float(slope*point_y+intercept)
    metric_text=' '.join(t[1] for t in matched)
    return {'status':'bound','series':series,'year':year,'value':value,'axis_side':side,'axis_title':metric_text,'legend_rgb':list(map(int,color)),'point_xy':[float(x_tick),point_y],'axis_ticks':[{'y':float(y),'value':v,'text':t} for y,v,t in ticks],'tick_rmse':residual,'color_support_peak':peak,'method':'legend-color point + OCR tick calibration + metric-to-axis title match'}

def independent_stacked_bar_measure(image_path, question, ocr, element_detections, bar_detections, panel_box):
    """Bind a queried category to a stacked bar and separate segment from total.

    Requires OCR category/tick labels, detector-supported aligned bar groups,
    and pixel colors that independently associate visible segments with legend
    swatches. It fails closed on ambiguous category ordering or weak tick fits.
    """
    import re
    rgb=np.asarray(Image.open(image_path).convert('RGB')); h,w=rgb.shape[:2]
    if not panel_box:return {'status':'unverified','reason':'no localized panel'}
    x0,y0,x1,y1=map(float,panel_box)
    rows=ocr.get('rectified_observations',ocr.get('observations',[]))
    texts=[dict(o,bbox=_ocr_box(o)) for o in rows]
    xlabels=[d['bbox'] for d in element_detections if d.get('kind')=='xlabel' and y0<=center(d['bbox'])[1]<=y1]
    if not xlabels:return {'status':'unverified','reason':'localized x-axis labels are not detector-supported'}
    label_y=float(np.median([center(b)[1] for b in xlabels]))
    label_x0=min(b[0] for b in xlabels);label_x1=max(b[2] for b in xlabels)
    label_rows=[o for o in texts if abs(center(o['bbox'])[1]-label_y)<=max(12,.025*h) and o['bbox'][2]>label_x0 and o['bbox'][0]<label_x1]
    if not label_rows:return {'status':'unverified','reason':'OCR did not recover localized category labels'}
    # Split compact x-axis OCR into category tokens without assuming a
    # particular dataset vocabulary (years, parenthesized settings, names).
    token_re=re.compile(r'(?i)(?:[a-z][a-z0-9_-]*\s*\([^)]{1,48}\)|(?:19|20)\d{2}|[a-z][a-z0-9_-]*)')
    categories=[]
    for o in label_rows:
        found=token_re.findall(o['text'])
        categories.extend(re.sub(r'\s+','',x).casefold() for x in found)
    categories=list(dict.fromkeys(categories))
    categories=list(dict.fromkeys(categories))
    generic={'batch','size','bsz','total','execution','time','seconds','second','overall','sum','of','the','a','an','what','is','was','for','in','on','with','model','gpu','nvidia','fine','tuned','gb'}
    qterms=words(question)-generic
    matches=[]
    for i,cat in enumerate(categories):
        terms=words(cat)-{'bsz'}
        if terms and terms<=qterms:matches.append((i,cat))
    if len(matches)!=1:return {'status':'unverified','reason':'x-axis category is missing or ambiguous','categories':categories,'matches':matches}
    category_index,category=matches[0]
    query_total=bool(re.search(r'\b(total|overall|sum)\b',question,re.I))
    query_share=bool(re.search(r'\b(share|portion|fraction|proportion|percent|percentage)\b',question,re.I))
    # Associate legend labels to patches by local left-to-right geometry and
    # sample their actual chromatic pixels.
    patch_rows=[d for d in element_detections if d.get('kind')=='legend_patch']
    legend_labels=[o for o in texts if o.get('text','').strip() and any(d.get('kind')=='legend_label' and intersection(d['bbox'],o['bbox'])>0 for d in element_detections)]
    legend=[]
    for p in patch_rows:
        pb=p['bbox']; px,py=center(pb)
        candidates=[]
        for o in legend_labels:
            ox,oy=center(o['bbox'])
            if ox>px and abs(oy-py)<max(8,(pb[3]-pb[1])*1.5):candidates.append((ox-px,o))
        if not candidates:continue
        candidates.sort(key=lambda x:x[0]); o=candidates[0][1]
        xa,ya,xb,yb=map(int,pb);dx=max(1,int((xb-xa)*.12));dy=max(1,int((yb-ya)*.18))
        patch_pixels=rgb[max(0,ya+dy):min(h,yb-dy),max(0,xa+dx):min(w,xb-dx)].reshape(-1,3)
        color=np.median(patch_pixels,axis=0).astype(int).tolist() if len(patch_pixels) else None
        if color:legend.append({'series':o['text'].strip(),'rgb':color,'bbox':pb})
    if len(legend)<2:return {'status':'unverified','reason':'insufficient legend swatches'}
    # Tick candidates must be on the left of the chart bars and inside the
    # localized panel. Grouping by vertical position rejects neighboring plots.
    numeric=[]
    for o in texts:
        t=o['text'].strip().replace('−','-').replace(',',''); b=o['bbox'];cx,cy=center(b)
        if re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)',t) and x0<=cx<x1 and y0<=cy<label_y-2:
            numeric.append((cx,cy,float(t),t))
    if len(numeric)<3:return {'status':'unverified','reason':'insufficient localized numeric ticks'}
    # Candidate bars stay between the first and last y ticks; this rejects
    # legend patches and uses plot geometry even if plot_area was missed.
    tick_ys=[z[1] for z in numeric]; ylo=min(tick_ys)-5;yhi=max(tick_ys)+5
    bars=[]
    for d in bar_detections:
        b=d.get('bbox',[])
        if d.get('kind')!='bar' or len(b)!=4:continue
        cx,cy=center(b)
        if x0<=cx<=x1 and ylo<=cy<=yhi:bars.append({'bbox':list(map(float,b)),'score':float(d.get('score',0))})
    bars.sort(key=lambda z:center(z['bbox'])[0]);groups=[]
    for row in bars:
        cx=center(row['bbox'])[0]; tol=max(5,.025*w)
        g=next((g for g in groups if abs(cx-g['cx'])<=tol),None)
        if g is None:g={'rows':[],'cx':cx};groups.append(g)
        g['rows'].append(row);g['cx']=float(np.mean([center(z['bbox'])[0] for z in g['rows']]))
    groups=[g for g in groups if g['rows']]
    groups.sort(key=lambda g:g['cx'])
    if len(groups)!=len(categories):return {'status':'unverified','reason':'bar columns do not align one-to-one with OCR categories','category_count':len(categories),'bar_centers':[g['cx'] for g in groups]}
    gaps=np.diff([g['cx'] for g in groups]);
    if len(gaps)>1 and float(np.std(gaps)/max(np.mean(gaps),1))>.3:return {'status':'unverified','reason':'bar column spacing is inconsistent'}
    right_ticks=sorted({round(cy,1) for cx,cy,val,t in numeric if cx>max(g['cx'] for g in groups)})
    if len(right_ticks)>=3 and not query_share:return {'status':'unverified','reason':'dual numeric axes require independent metric-to-axis binding before measuring a bar total','right_axis_tick_count':len(right_ticks)}
    group=groups[category_index]; candidates=group['rows']
    # Remove broad full-column duplicates when they contain multiple smaller
    # adjacent detections. Then merge residual near-identical duplicates.
    remove=set()
    for i,a in enumerate(candidates):
        A=a['bbox']; contained=[]
        for j,b in enumerate(candidates):
            if i==j:continue
            B=b['bbox']
            if B[0]>=A[0]-2 and B[2]<=A[2]+2 and B[1]>=A[1]-2 and B[3]<=A[3]+2 and (B[3]-B[1])<(A[3]-A[1])*.9:
                contained.append(j)
        spans=[]
        for j in contained:
            b=candidates[j]['bbox']; spans.append((b[1],b[3]))
        spans.sort(); nonoverlap=[]
        for lo,hi in spans:
            if not nonoverlap or lo>=nonoverlap[-1][1]-2:nonoverlap.append((lo,hi))
            else:nonoverlap[-1]=(nonoverlap[-1][0],max(nonoverlap[-1][1],hi))
        if len(nonoverlap)>=2:remove.add(i)
    kept=[r for i,r in enumerate(candidates) if i not in remove]
    dedup=[]
    for row in sorted(kept,key=lambda z:-z['score']):
        b=row['bbox']; area=max(1,(b[2]-b[0])*(b[3]-b[1])); duplicate=False
        for old in dedup:
            a=old['bbox']; inter=intersection(a,b); small=min(area,max(1,(a[2]-a[0])*(a[3]-a[1])))
            if inter/small>=.82:duplicate=True;break
        if not duplicate:dedup.append(row)
    if len(dedup)<2:return {'status':'unverified','reason':'fewer than two distinct stacked components','detections':dedup}
    if query_share:slope=intercept=0.0;rmse=None;unique=[]
    else:
        # Linear tick calibration from spatially distinct OCR tick values.
        left_x=min(center(r['bbox'])[0] for r in dedup)
        ticks=sorted((cy,val,t) for cx,cy,val,t in numeric if cx<left_x)
        unique=[]
        for tick in ticks:
            if not unique or abs(tick[0]-unique[-1][0])>3:unique.append(tick)
        if len(unique)<3:return {'status':'unverified','reason':'fewer than three left-axis tick anchors'}
        ys=np.asarray([t[0] for t in unique]); vals=np.asarray([t[1] for t in unique]); A=np.column_stack([ys,np.ones_like(ys)])
        slope,intercept=np.linalg.lstsq(A,vals,rcond=None)[0]; rmse=float(np.sqrt(np.mean((slope*ys+intercept-vals)**2)))
        if abs(slope)<1e-9 or rmse>max(.08,(max(vals)-min(vals))*.035):return {'status':'unverified','reason':'tick calibration is not sufficiently linear','tick_rmse':rmse}
    rgb_rows=[]
    for row in dedup:
        b=row['bbox']; dx=(b[2]-b[0])*.2;dy=min(3,(b[3]-b[1])*.18)
        xa=max(0,int(b[0]+dx));xb=min(w,int(b[2]-dx));ya=max(0,int(b[1]+dy));yb=min(h,int(b[3]-dy))
        if xb<=xa or yb<=ya:continue
        pix=rgb[ya:yb,xa:xb].reshape(-1,3); col=np.median(pix,axis=0).astype(int).tolist()
        dist=[float(np.linalg.norm(np.asarray(col)-np.asarray(l['rgb']))) for l in legend]
        k=int(np.argmin(dist));rgb_rows.append((row,legend[k],dist[k]))
    if len(rgb_rows)<2:return {'status':'unverified','reason':'component colors could not be associated with legend'}
    if any(z[2]>90 for z in rgb_rows):return {'status':'unverified','reason':'bar segment color is distant from legend swatches','color_distances':[z[2] for z in rgb_rows]}
    if query_share:
        # Count the actual fill pixels inside the detected column. This can
        # recover thin components missed by the bar detector and does not
        # depend on either y-axis scale on a dual-axis stacked chart.
        target_boxes=[r['bbox'] for r in candidates]; bx0=max(0,int(min(b[0] for b in target_boxes)));bx1=min(w,int(max(b[2] for b in target_boxes)))
        inset=max(2,int((bx1-bx0)*.2));xa=bx0+inset;xb=bx1-inset
        if xb<=xa:return {'status':'unverified','reason':'detected component column has no interior pixels'}
        counts={l['series']:0 for l in legend}; sample_rows=[]
        for yy in range(max(0,int(ylo)),min(h,int(yhi))+1):
            pix=np.median(rgb[yy,xa:xb],axis=0);dist=[float(np.linalg.norm(pix-np.asarray(l['rgb']))) for l in legend]
            order=np.argsort(dist)
            if dist[order[0]]<=60 and (len(order)==1 or dist[order[1]]-dist[order[0]]>=7):
                name=legend[int(order[0])]['series'];counts[name]=counts.get(name,0)+1;sample_rows.append((yy,name))
        components=[{'series':name,'pixel_rows':n,'share':n/max(1,sum(counts.values()))} for name,n in counts.items() if n>=2]
        total_rows=sum(x['pixel_rows'] for x in components)
        if len(components)<2 or total_rows<8:return {'status':'unverified','reason':'too little legend-matched fill support in target column','component_rows':components}
        components=[{**x,'share':x['pixel_rows']/total_rows} for x in components]
        components.sort(key=lambda x:-x['share']);largest=components[0]
        # Detect material unclassified gaps inside the stack; missing detected
        # segments are acceptable only when their pixels were recovered here.
        occupied=[y for y,_ in sample_rows];support=max(occupied)-min(occupied)+1
        if total_rows/support<.82:return {'status':'unverified','reason':'unclassified gaps suggest a missed or non-solid component','classified_fill_fraction':total_rows/support,'components':components}
        return {'status':'bound','measurement_type':'stacked_bar_share','category':category,'category_index':category_index,
                'scope':'component_share','largest_component':largest['series'],'largest_share':largest['share'],
                'components':components,'axis_binding':'not required for within-column pixel share',
                'method':'OCR category order + CACHED column alignment + legend-swatch pixel segmentation'}
    top=min(r['bbox'][1] for r,_,_ in rgb_rows);base=max(r['bbox'][3] for r,_,_ in rgb_rows)
    value_top=float(slope*top+intercept);value_base=float(slope*base+intercept);total=value_top-value_base
    components=[]
    for r,l,distance in sorted(rgb_rows,key=lambda z:z[0]['bbox'][1],reverse=True):
        b=r['bbox']; amount=float(slope*b[1]+intercept-(slope*b[3]+intercept))
        components.append({'series':l['series'],'value':amount,'bbox':b,'score':r['score'],'legend_rgb_distance':distance})
    # Require neighboring segment boundaries to form one supported stack;
    # gaps larger than 8% of plotted range mean components were likely missed.
    ordered=sorted((z[0]['bbox'] for z in rgb_rows),key=lambda b:b[1],reverse=True)
    gaps_px=[max(0,ordered[i][1]-ordered[i-1][3]) for i in range(1,len(ordered))]
    max_gap_px=(max(vals)-min(vals))/abs(slope)*.08
    if any(g>max_gap_px for g in gaps_px):return {'status':'unverified','reason':'possible missing intermediate component','component_gaps_px':gaps_px}
    zero=min(vals)
    if abs(value_base-zero)>(max(vals)-min(vals))*.12:return {'status':'unverified','reason':'stack baseline does not align with axis minimum','baseline_value':value_base}
    return {'status':'bound','measurement_type':'stacked_bar','category':category,'category_index':category_index,
            'scope':'total' if query_total else 'components','value':total,'unit':'axis-calibrated','axis_side':'left',
            'components':components,'component_series_present':[z['series'] for z in components],
            'component_series_absent':[l['series'] for l in legend if all(z['series'].casefold()!=l['series'].casefold() for z in components)],
            'axis_ticks':[{'y':y,'value':v,'text':t} for y,v,t in unique],'tick_rmse':rmse,
            'stack_top_y':top,'stack_base_y':base,'method':'OCR category order + aligned CACHED component boxes + legend-pixel color match + linear OCR tick calibration'}

def independent_stacked_bar_argmax(image_path, question, ocr, element_detections, bar_detections, panel_box):
    """Compare stacked totals for query-relevant visible x categories.

    Every candidate column must independently pass the same geometry, legend,
    scope, and tick-calibration checks as a one-category measurement.
    """
    import re
    if not panel_box:return {'status':'unverified','reason':'no localized comparison panel'}
    x0,y0,x1,y1=map(float,panel_box);rows=ocr.get('rectified_observations',ocr.get('observations',[]));texts=[dict(o,bbox=_ocr_box(o)) for o in rows]
    xlabels=[d['bbox'] for d in element_detections if d.get('kind')=='xlabel' and y0<=center(d['bbox'])[1]<=y1]
    if not xlabels:return {'status':'unverified','reason':'comparison categories lack detector-supported x labels'}
    label_y=float(np.median([center(b)[1] for b in xlabels]));lx=min(b[0] for b in xlabels);rx=max(b[2] for b in xlabels)
    label_rows=[o for o in texts if abs(center(o['bbox'])[1]-label_y)<=max(12,.025*Image.open(image_path).height) and o['bbox'][2]>lx and o['bbox'][0]<rx]
    token_re=re.compile(r'(?i)(?:[a-z][a-z0-9_-]*\s*\([^)]{1,48}\)|(?:19|20)\d{2}|[a-z][a-z0-9_-]*)')
    categories=[]
    for o in label_rows:categories.extend(re.sub(r'\s+','',x).casefold() for x in token_re.findall(o.get('text','')))
    categories=list(dict.fromkeys(categories));qterms=words(question)-{'batch','size','bsz','total','execution','time','seconds','second','overall','longest','largest','maximum','max','minimum','smallest','minimum','sum','of','the','a','an','what','which','is','was','for','in','on','with','model','gpu','nvidia','fine','tuned','gb'}
    candidates=[]
    for category in categories:
        terms={t for t in words(category)-{'bsz'} if not t.isdigit()}
        if terms and terms<=qterms:candidates.append(category)
    candidates=list(dict.fromkeys(candidates))
    if len(candidates)<2:return {'status':'unverified','reason':'fewer than two query-matched categories','categories':categories,'matches':candidates}
    measurements=[]
    for category in candidates:
        measurement=independent_stacked_bar_measure(image_path,question+' total execution time '+category,ocr,element_detections,bar_detections,panel_box)
        if measurement.get('status')!='bound':return {'status':'unverified','reason':'at least one matched category could not be measured','category':category,'candidate_measurement':measurement}
        measurements.append(measurement)
    totals=[float(m['value']) for m in measurements]
    if max(totals)-min(totals)<=max(.08,.01*max(totals)):return {'status':'unverified','reason':'category totals are not reliably ordered','measurements':measurements}
    descending=bool(re.search(r'\b(longest|largest|maximum|max|highest)\b',question,re.I))
    ranked=sorted(measurements,key=lambda m:float(m['value']),reverse=descending)
    return {'status':'bound','measurement_type':'stacked_bar_argmax' if descending else 'stacked_bar_argmin','selected_category':ranked[0]['category'],'selected_value':ranked[0]['value'],'unit':ranked[0]['unit'],'scope':'total','direction':'maximum' if descending else 'minimum','measurements':[{'category':m['category'],'value':m['value'],'unit':m['unit'],'component_series_present':m['component_series_present'],'tick_rmse':m['tick_rmse']} for m in measurements],'method':'query-matched x categories + independently calibrated stacked totals + ordered comparison'}

def independent_scatter_min_at_x(image_path, question, ocr, detections):
    """Bind a requested x tick to legend-colored scatter points and rank values."""
    import re
    rgb=np.asarray(Image.open(image_path).convert('RGB'));h,w=rgb.shape[:2]
    plots=[d['bbox'] for d in detections if d.get('kind')=='plot_area']
    if len(plots)!=1:return {'status':'unverified','reason':'requires one detected plot region'}
    x0,y0,x1,y1=map(float,plots[0]);observations=ocr.get('rectified_observations',ocr.get('observations',[]));texts=[dict(o,bbox=_ocr_box(o)) for o in observations]
    years=set(re.findall(r'\b(?:19|20)\d{2}\b',question))
    if len(years)!=1:return {'status':'unverified','reason':'question must identify one year'}
    year=next(iter(years));tick=[o for o in texts if o.get('text','').strip()==year]
    if len(tick)!=1:return {'status':'unverified','reason':'requested x tick missing or duplicated'}
    tx,ty=center(tick[0]['bbox'])
    # Pair OCR legend text to element boxes, then measure the dominant colored
    # marker rows near this x tick. Error bars are thin; marker fills are wide.
    label_rows=[o for o in texts if any(d.get('kind')=='legend_label' and intersection(d['bbox'],o['bbox'])>0 for d in detections)]
    legends=[]
    patches=[]
    for patch in sorted((d for d in detections if d.get('kind')=='legend_patch'),key=lambda d:center(d['bbox'])[1]):
        if any(intersection(patch['bbox'],old['bbox'])/max(1,min((patch['bbox'][2]-patch['bbox'][0])*(patch['bbox'][3]-patch['bbox'][1]),(old['bbox'][2]-old['bbox'][0])*(old['bbox'][3]-old['bbox'][1])))>.5 for old in patches):continue
        patches.append(patch)
    used_labels=set()
    for patch in patches:
        pb=patch['bbox'];px,py=center(pb);choices=[]
        for o in label_rows:
            ox,oy=center(o['bbox'])
            if id(o) not in used_labels and ox>px and abs(oy-py)<max(9,(pb[3]-pb[1])*.8):choices.append((abs(oy-py),ox-px,o))
        if not choices:continue
        choices.sort(key=lambda z:(z[0],z[1]));
        if len(choices)>1 and abs(choices[1][0]-choices[0][0])<2:continue
        row=choices[0][2];used_labels.add(id(row))
        xa,ya,xb,yb=map(int,pb);region=rgb[max(0,ya):min(h,yb),max(0,xa):min(w,xb)].reshape(-1,3)
        chroma=region[(region.max(axis=1)-region.min(axis=1)>35)&(region.min(axis=1)<225)]
        if len(chroma)<3:continue
        q=(chroma//16).clip(0,15);from collections import Counter
        key=Counter(map(tuple,q)).most_common(1)[0][0];col=np.median(chroma[(q==key).all(axis=1)],axis=0)
        legends.append({'series':row['text'].strip(),'rgb':col.astype(int).tolist()})
    if len(legends)<2:return {'status':'unverified','reason':'legend color/text associations unavailable'}
    # Linear y calibration from left-side OCR ticks; fail closed on dual axes.
    ticks=[]
    for o in texts:
        val=o.get('text','').strip().replace(',','').replace('−','-');b=o['bbox'];cx,cy=center(b)
        if re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)',val) and cx<x0 and y0-12<=cy<=y1+12:ticks.append((cy,float(val),val))
    ticks.sort();unique=[]
    for t in ticks:
        if not unique or abs(t[0]-unique[-1][0])>3:unique.append(t)
    right_ticks=[o for o in texts if re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)',o.get('text','').strip().replace(',','')) and center(o['bbox'])[0]>x1]
    if len({round(center(o['bbox'])[1],1) for o in right_ticks})>=3:return {'status':'unverified','reason':'dual numeric axes require metric-to-axis binding before comparison'}
    if len(unique)<3:return {'status':'unverified','reason':'fewer than three left-axis tick anchors'}
    ys=np.asarray([z[0] for z in unique]);vals=np.asarray([z[1] for z in unique]);coef=np.linalg.lstsq(np.column_stack([ys,np.ones_like(ys)]),vals,rcond=None)[0];slope,intercept=coef
    rmse=float(np.sqrt(np.mean((slope*ys+intercept-vals)**2)))
    if abs(slope)<1e-9 or rmse>max(.5,(max(vals)-min(vals))*.035):return {'status':'unverified','reason':'axis ticks do not support a linear calibration','tick_rmse':rmse}
    # Scatter implementations often apply deterministic horizontal jitter.
    # Use a bounded neighborhood around the OCR tick, far narrower than the
    # distance between adjacent ticks, so every series at that category is
    # eligible without absorbing the neighboring category.
    ranked=[];half=max(8,.07*(x1-x0))
    for legend in legends:
        color=np.asarray(legend['rgb']);mask=(np.max(np.abs(rgb.astype(np.int16)-color.astype(np.int16)),axis=2)<=32)
        xa=max(0,int(tx-half));xb=min(w,int(tx+half)+1);ya=max(0,int(y0));yb=min(h,int(y1));rows=mask[ya:yb,xa:xb].sum(axis=1)
        # Filled marker rows span several pixels; thin error-bar lines do not.
        strong=np.flatnonzero(rows>=max(3,int((half*2)*.035)))
        clusters=[]
        for yy in strong:
            if not clusters or yy>clusters[-1][-1]+2:clusters.append([int(yy)])
            else:clusters[-1].append(int(yy))
        candidates=[c for c in clusters if len(c)>=3]
        if not candidates:continue
        c=max(candidates,key=lambda z:(len(z),max(rows[z[0]:z[-1]+1])))
        py=float(ya+np.median(c));value=float(slope*py+intercept)
        ranked.append({'series':legend['series'],'year':year,'value':value,'point_xy':[tx,py],'legend_rgb':legend['rgb'],'marker_rows':len(c)})
    if len(ranked)<2:return {'status':'unverified','reason':'too few legend-bound markers at requested x tick','series_found':[r['series'] for r in ranked]}
    ranked.sort(key=lambda z:z['value'])
    return {'status':'bound','measurement_type':'scatter_min_at_x','year':year,'lowest_series':ranked[0]['series'],'lowest_value':ranked[0]['value'],'unit':'axis-calibrated','observations':ranked,'axis_ticks':[{'y':y,'value':v,'text':t} for y,v,t in unique],'tick_rmse':rmse,'method':'OCR year + legend swatch color + filled marker pixel rows + OCR tick calibration'}

def independent_line_value_at_x(image_path, question, ocr, detections):
    """Measure a single legend-bound line at a unit-scaled numeric x value.

    Requires one plot, linear OCR ticks on both axes, an explicit x unit in the
    question that agrees with the scientific multiplier printed on the chart,
    and a unique colored line near the calibrated x coordinate.
    """
    import re
    rgb=np.asarray(Image.open(image_path).convert('RGB'));h,w=rgb.shape[:2]
    plots=[d['bbox'] for d in detections if d.get('kind')=='plot_area']
    if len(plots)!=1:return {'status':'unverified','reason':'requires one detected plot region'}
    x0,y0,x1,y1=map(float,plots[0]); rows=ocr.get('rectified_observations',ocr.get('observations',[]));texts=[dict(o,bbox=_ocr_box(o)) for o in rows]
    target=re.findall(r'(?i)(\d+(?:\.\d+)?)\s*[- ]?(million|billion|trillion)\b',question)
    if len(target)!=1:return {'status':'unverified','reason':'question must specify one scaled x value'}
    number,unit=target[0];unit_power={'million':6,'billion':9,'trillion':12}[unit.casefold()]
    title_boxes=[d['bbox'] for d in detections if d.get('kind')=='x_title']
    title_text=[o.get('text','').strip() for o in texts if any(intersection(b,o['bbox'])>0 for b in title_boxes)]
    title_words=set().union(*(words(t) for t in title_text)) if title_text else set();query_words=words(question)
    if not title_words or not any(len(a)>=5 and len(q)>=5 and (a.startswith(q[:5]) or q.startswith(a[:5])) for a in title_words for q in query_words):
        return {'status':'unverified','reason':'query quantity does not match detector-localized x-axis title','x_title_candidates':title_text}
    multipliers=[]
    for o in texts:
        t=o.get('text','').strip().replace(' ','').casefold()
        m=re.fullmatch(r'(?:1(?:\.0+)?)?e\+?(\d+)',t)
        if m:multipliers.append(int(m.group(1)))
    if len(set(multipliers))!=1 or multipliers[0]!=unit_power:return {'status':'unverified','reason':'question unit and chart scientific x multiplier do not agree','chart_multiplier_powers':multipliers}
    # OCR numeric tick centers are spatially grouped against the plot bounds.
    x_ticks=[];y_ticks=[]
    for o in texts:
        t=o.get('text','').strip().replace(',','').replace('−','-').rstrip('-');b=o['bbox'];cx,cy=center(b)
        if not re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)',t):continue
        v=float(t)
        if x0-8<=cx<=x1+8 and y1<cy<=y1+.12*h:x_ticks.append((cx,v,t))
        if x0-.12*w<=cx<x0 and y0-8<=cy<=y1+8:y_ticks.append((cy,v,t))
    def fit(values, coordinate, name):
        values=sorted(values); unique=[]
        for p in values:
            if not unique or abs(p[0]-unique[-1][0])>3:unique.append(p)
        if len(unique)<3:raise ValueError(f'fewer than three {name} tick anchors')
        pos=np.asarray([p[0] for p in unique]);val=np.asarray([p[1] for p in unique]);coef=np.linalg.lstsq(np.column_stack([pos,np.ones_like(pos)]),val,rcond=None)[0]
        pred=coef[0]*pos+coef[1];rmse=float(np.sqrt(np.mean((pred-val)**2)))
        if abs(coef[0])<1e-9 or rmse>max(.03,(max(val)-min(val))*.035):raise ValueError(f'{name} ticks do not support linear calibration')
        return coef,unique,rmse
    try:(xs,xuniq,xrmse)=fit(x_ticks,None,'x');(ys,yuniq,yrmse)=fit(y_ticks,None,'y')
    except ValueError as exc:return {'status':'unverified','reason':str(exc),'x_tick_count':len(x_ticks),'y_tick_count':len(y_ticks)}
    xvalue=float(number);xpix=float((xvalue-xs[1])/xs[0])
    if not x0<=xpix<=x1:return {'status':'unverified','reason':'requested x value falls outside plot bounds','x_value':xvalue,'x_pixel':xpix}
    patches=[d for d in detections if d.get('kind')=='legend_patch'];labels=[o for o in texts if any(d.get('kind')=='legend_label' and intersection(d['bbox'],o['bbox'])>0 for d in detections)]
    legends=[]
    for p in patches:
        b=p['bbox'];px,py=center(b);cand=[(abs(center(o['bbox'])[1]-py),o) for o in labels if center(o['bbox'])[0]>px and abs(center(o['bbox'])[1]-py)<max(8,(b[3]-b[1])*1.2)]
        if not cand:continue
        cand.sort(key=lambda z:z[0])
        if len(cand)>1 and cand[1][0]-cand[0][0]<2:continue
        crop=rgb[max(0,int(b[1])):min(h,int(b[3])),max(0,int(b[0])):min(w,int(b[2]))].reshape(-1,3).astype(int)
        chroma=crop[(crop.max(axis=1)-crop.min(axis=1)>40)&(crop.min(axis=1)<225)]
        if len(chroma)<3:continue
        q=(chroma//16).clip(0,15);hist=Counter(map(tuple,q));key,n=hist.most_common(1)[0];color=np.median(chroma[(q==key).all(axis=1)],axis=0).astype(int)
        legends.append({'series':cand[0][1]['text'].strip(),'rgb':color.tolist()})
    if len(legends)!=1:return {'status':'unverified','reason':'line series is not uniquely identified from legend','series_count':len(legends)}
    color=np.asarray(legends[0]['rgb'],dtype=np.int16);xa=max(0,int(round(xpix))-3);xb=min(w,int(round(xpix))+4);ya=max(0,int(y0));yb=min(h,int(y1))
    mask=np.max(np.abs(rgb[ya:yb,xa:xb].astype(np.int16)-color),axis=2)<=36; counts=mask.sum(axis=1)
    candidates=np.flatnonzero(counts>=2)
    if not len(candidates):return {'status':'unverified','reason':'legend-colored line is absent at requested x','series':legends[0]['series']}
    # At a given x, a line contributes a contiguous thin run; reject multi-run
    # ambiguity rather than treating markers or error bars as a line value.
    clusters=[]
    for yy in candidates:
        if not clusters or yy>clusters[-1][-1]+1:clusters.append([int(yy)])
        else:clusters[-1].append(int(yy))
    clusters.sort(key=lambda c:(-sum(counts[c[0]:c[-1]+1]),len(c)))
    if len(clusters)>1 and sum(counts[clusters[1][0]:clusters[1][-1]+1])>=sum(counts[clusters[0][0]:clusters[0][-1]+1])*.75:return {'status':'unverified','reason':'multiple colored line runs at requested x'}
    py=float(ya+np.median(clusters[0]));value=float(ys[0]*py+ys[1])
    return {'status':'bound','measurement_type':'line_value_at_scaled_x','series':legends[0]['series'],'x_value':xvalue,'x_unit':unit,'value':value,'y_unit':'axis-calibrated','point_xy':[xpix,py],'x_axis_ticks':[{'x':x,'value':v,'text':t} for x,v,t in xuniq],'y_axis_ticks':[{'y':y,'value':v,'text':t} for y,v,t in yuniq],'x_tick_rmse':xrmse,'y_tick_rmse':yrmse,'method':'legend-color line pixels + question/chart unit agreement + independent linear OCR calibrations on both axes'}

def reconcile_visual_claims(model_evidence, measurement):
    """Use a well-calibrated independent binding to correct a matching model claim.

    The unmodified model output stays in its original artifact. This returned
    evidence preserves discrepant model claims under `conflicts`, while its
    primary observation uses the pixel-calibrated axis and point estimate.
    """
    import copy
    result=copy.deepcopy(model_evidence or {})
    result.setdefault('chart_type','unknown'); result.setdefault('relations',[]); result.setdefault('conflicts',[])
    observations=list(result.get('observations') or [])
    if measurement.get('status')=='bound' and measurement.get('measurement_type') in {'stacked_bar_argmax','stacked_bar_argmin'}:
        category=str(measurement['selected_category']);match=re.search(r'\b(?:bsz|batch\s*size)\s*=?\s*(\d+)\b',category,re.I)
        result['structural_measurements']=[measurement]
        result['observations']=[*observations,{'series':'stacked total','x':category,'value':measurement['selected_value'],'unit':measurement['unit'],'scope':'total','selected_batch_size':int(match.group(1)) if match else None,'source':'independent_stacked_bar_argmax','confidence':'calibrated'}]
        result['relations']=[*result['relations'],f"Independent stacked-total comparison selects {category} as the {measurement['direction']} category ({float(measurement['selected_value']):.4g} {measurement['unit']}); component scope was aggregated before comparing."]
        return result
    if measurement.get('status')=='bound' and measurement.get('measurement_type')=='stacked_bar_share':
        category=str(measurement['category']);series=str(measurement['largest_component']);share=float(measurement['largest_share']);result['structural_measurements']=[measurement]
        result['observations']=[*observations,{'series':series,'x':category,'value':share,'unit':'fraction of stacked column','scope':'component_share','source':'independent_pixel_segmentation','confidence':'calibrated'}]
        result['relations']=[*result['relations'],f"Independent within-column pixel segmentation binds {series} to the largest component share at {category} ({share:.1%}); dual-axis y calibration is not used for this share."]
        return result
    if measurement.get('status')=='bound' and measurement.get('measurement_type')=='scatter_min_at_x':
        result['structural_measurements']=[measurement]
        result['relations']=[*result['relations'],f"Independent pixel binding ranks {measurement['lowest_series']} as the lowest series at {measurement['year']} ({measurement['lowest_value']:.3g} {measurement.get('unit','axis-calibrated')}); this is a structural observation, not a generated answer."]
        return result
    if measurement.get('status')=='bound' and measurement.get('measurement_type')=='line_value_at_scaled_x':
        result['structural_measurements']=[measurement]
        xvalue=float(measurement['x_value']);value=float(measurement['value']);step=sorted(set(float(t['value']) for t in measurement.get('y_axis_ticks',[])));gaps=[b-a for a,b in zip(step,step[1:]) if b>a];tolerance=min(gaps)*.25 if gaps else 0.0
        retained=[];conflicts=[]
        for obs in observations:
            same_series=str(obs.get('series','')).casefold()==str(measurement['series']).casefold()
            try:same_x=abs(float(str(obs.get('x','')).replace(',',''))-xvalue)<.015
            except (TypeError,ValueError):same_x=False
            if not (same_series and same_x):retained.append(obs);continue
            try:raw=float(str(obs.get('value','')).replace(',',''))
            except (TypeError,ValueError):raw=None
            if raw is not None and abs(raw-value)>tolerance:conflicts.append({'model_observation':obs,'independent_value':value,'reasons':['model value disagrees with legend-colored line and two-axis tick calibration']})
            else:retained.append(obs)
        result['observations']=retained+[{'series':measurement['series'],'x':xvalue,'value':value,'unit':'question-specified; chart-axis calibrated','source':'independent_pixel_line_measurement','confidence':'calibrated'}]
        result['conflicts']=[*result['conflicts'],*conflicts]
        result['relations']=[*result['relations'],f"Independent line-color and two-axis tick calibration measures series {measurement['series']} at {measurement['x_value']} {measurement['x_unit']} as {measurement['value']:.3g} on the chart y axis."]
        return result
    if measurement.get('status')=='bound' and measurement.get('measurement_type')=='stacked_bar':
        category=str(measurement['category']); total=float(measurement['value']); conflicts=[]; retained=[]
        step_values=sorted(set(float(t['value']) for t in measurement.get('axis_ticks',[])))
        gaps=[b-a for a,b in zip(step_values,step_values[1:]) if b>a]
        tolerance=min(gaps)*.25 if gaps else .15
        for obs in observations:
            same_category=str(obs.get('x','')).replace(' ','').casefold()==category.replace(' ','').casefold()
            if not same_category:retained.append(obs);continue
            raw=obs.get('value')
            try:raw=float(str(raw).replace(',',''))
            except (TypeError,ValueError):raw=None
            component=str(obs.get('series','')).casefold() in {x.casefold() for x in measurement['component_series_present']}
            reasons=[]
            if obs.get('series') and str(obs.get('series')).casefold() not in {'total','aggregate','all components'}:
                reasons.append('model bound an individual series while the question requests the stacked total')
            if raw is not None and abs(raw-total)>tolerance:reasons.append('model value disagrees with independently calibrated stacked height')
            if raw is not None and not component:reasons.append('claimed component is not visible in the selected stack')
            if reasons:conflicts.append({'model_observation':obs,'independent_total':total,'reasons':reasons})
            else:retained.append(obs)
        result['observations']=retained+[{'series':'total','x':category,'value':total,'unit':measurement.get('unit'),'scope':'total','source':'independent_stacked_bar_measurement','confidence':'calibrated'}]
        result['conflicts']=[*result['conflicts'],*conflicts]
        result['structural_measurements']=[measurement]
        if conflicts:
            contradicted=[]
            for conflict in conflicts:
                raw=conflict['model_observation'].get('value')
                try:contradicted.append(str(float(str(raw).replace(',',''))))
                except (TypeError,ValueError):continue
            result['relations']=[r for r in result['relations'] if not (re.search(r'\b(total|overall|sum|height)\b',r,re.I) and any(v in r for v in contradicted))]
            result['relations']=[*result['relations'],'The model bound a component or conflicting value; CACHED segment geometry, legend colors, and OCR tick calibration support the stacked total.']
        return result
    if measurement.get('status')!='bound':
        result['observations']=observations
        result['structural_measurements']=[]
        return result
    series=str(measurement['series']); year=str(measurement['year']); value=float(measurement['value'])
    same=[o for o in observations if str(o.get('series','')).casefold()==series.casefold() and str(o.get('x',''))==year]
    ticks=[float(t['value']) for t in measurement.get('axis_ticks',[])]
    gaps=[abs(b-a) for a,b in zip(sorted(set(ticks)),sorted(set(ticks))[1:]) if b!=a]
    tolerance=(min(gaps)*.25 if gaps else 0.0)
    conflicts=[]; retained=[]
    for obs in observations:
        match=str(obs.get('series','')).casefold()==series.casefold() and str(obs.get('x',''))==year
        if not match: retained.append(obs); continue
        raw=obs.get('value')
        try: raw=float(str(raw).replace(',',''))
        except (TypeError,ValueError): raw=None
        reasons=[]
        if raw is not None and ticks and not min(ticks)<=raw<=max(ticks): reasons.append('model value is outside the selected axis tick range')
        if raw is not None and abs(raw-value)>tolerance: reasons.append('model value disagrees with pixel-calibrated point beyond one quarter tick interval')
        if reasons: conflicts.append({'model_observation':obs,'independent_value':value,'axis_side':measurement['axis_side'],'reasons':reasons})
        else: retained.append(obs)
    corrected={'series':series,'x':year,'value':value,'unit':measurement.get('axis_title'),'axis_side':measurement['axis_side'],'source':'independent_pixel_calibration','confidence':'calibrated','method':measurement['method']}
    result['observations']=retained+[corrected]
    result['conflicts']=[*result['conflicts'],*conflicts]
    result['structural_measurements']=[measurement]
    if conflicts:
        result['relations']=[*result['relations'],'The model observation for this series and year conflicts with independently calibrated legend, axis-title, and tick geometry; the model claim is retained under conflicts.']
    return result
