"""Experimental, source-linked structural helpers; no model or provider calls.

Detections are hints, not semantic facts. Unchecked bindings remain unresolved.
"""
from __future__ import annotations
import copy, hashlib, json, re
from pathlib import Path
from repro.stage14_gave.binding import center, words, intersection
from wattbot.figure_vector_extractor import figure_regions
from repro.stage15.raster_evidence_context import append_raster_evidence

_WORD = re.compile(r'[a-z0-9]+')
_STOP = set('the a an of in on for and or to from by with is are what which how does figure fig'.split())
def _tokens(s): return set(_WORD.findall(s.lower())) - _STOP

def rank_figures(question, retrieved, root, limit=3):
    """Inspect only retrieved source pages; return bounded candidates and audits.

    retrieved: iterable of {document_id, page, text}; page is 1-based. Figure
    locations and captions are derived from the authenticated local PDF.
    """
    import fitz
    query=_tokens(question); explicit=set(re.findall(r'(?i)\bfig(?:ure)?\.?\s*(\d+)',question))
    candidates=[]; seen=set()
    for item in retrieved:
        doc=item['document_id']; page_no=int(item['page']); key=(doc,page_no)
        if not re.fullmatch(r'[A-Za-z0-9_.-]+', doc) or doc in {'.', '..'}: raise ValueError('Invalid document id')
        if key in seen: continue
        seen.add(key)
        path=Path(root)/'data/papers'/f'{doc}.pdf'
        if not path.is_file(): continue
        with fitz.open(path) as pdf:
            if not 1 <= page_no <= len(pdf): continue
            page=pdf[page_no-1]; blocks=page.get_text('blocks')
            for reg in figure_regions(page):
                if not reg['drawing_clusters']: continue
                label=reg['label']; num=re.search(r'\d+',label)
                if explicit and (not num or num.group() not in explicit): continue
                caption=next((b[4].strip() for b in blocks if b[4].strip().lower().startswith(label.lower())), '')
                # Native PDF text inside vector figures is useful retrieval
                # metadata (e.g. plot metric, legend entities, tick labels).
                # Restrict it geometrically to this figure region so labels
                # from neighboring panels do not leak into the candidate.
                rect=fitz.Rect(reg['region']) & page.rect
                local=[]
                for block in blocks:
                    br=fitz.Rect(block[:4])
                    if not (br & rect).is_empty and not block[4].strip().lower().startswith(label.lower()):
                        local.append(block[4].strip())
                visual_text=' '.join(local)
                caption_overlap=query & _tokens(caption)
                region_overlap=query & _tokens(visual_text)
                # Never use references collected across all snippets for a
                # document: that made one cited figure number boost every
                # figure on every retrieved page. Only a figure explicitly
                # asked for by the question receives this bonus.
                reference=bool(num and num.group() in explicit)
                overlap=caption_overlap | region_overlap
                if not overlap and not reference and not explicit: continue
                score=(2*len(caption_overlap)+len(region_overlap)+
                       4*reference+4*bool(explicit))
                candidates.append({'document_id':doc,'page':page_no,'figure':label,'region':list(reg['region']), 'caption':caption,'region_text':visual_text,'caption_overlap':sorted(caption_overlap),'region_overlap':sorted(region_overlap),'retrieved_text_reference':reference,'score':score})
    return sorted(candidates,key=lambda x:(-x['score'],x['document_id'],x['page'],x['figure']))[:limit]

def structure(detections, ocr):
    """Assign deterministic candidate IDs; retain untrusted detector scores."""
    candidates=[]
    for prefix, records in [('det',detections),('text',ocr)]:
        ordered=sorted(records,key=lambda x:(str(x.get('kind','')),tuple(x.get('bbox',[])),str(x.get('text',''))))
        for i, record in enumerate(ordered,1): candidates.append({'id':f'{prefix}_{i}',**record})
    return {'schema':'gave-structure-v1','candidates':candidates,'note':'Locations and labels are uncertain observations, not verified bindings.'}

def scale_coordinates(observations, original_size, input_size):
    """Return observations whose pixel boxes use the actual supplied image frame.

    OCR/detectors run at source resolution, while Qwen may receive a bounded
    resize. Keeping source-pixel boxes in a prompt alongside the resized image
    creates a systematic spatial-binding error. Scale only explicit bbox/region
    fields and retain both dimensions for an auditable mapping.
    """
    ow,oh=map(float,original_size); iw,ih=map(float,input_size)
    if min(ow,oh,iw,ih)<=0: raise ValueError('Image dimensions must be positive')
    sx,sy=iw/ow,ih/oh
    result=copy.deepcopy(observations)
    def visit(value):
        if isinstance(value,dict):
            for key,item in value.items():
                if key in ('bbox','region') and isinstance(item,list) and len(item)==4 and all(isinstance(x,(int,float)) for x in item):
                    value[key]=[round(item[0]*sx,2),round(item[1]*sy,2),round(item[2]*sx,2),round(item[3]*sy,2)]
                else: visit(item)
        elif isinstance(value,list):
            for item in value: visit(item)
    visit(result)
    result['coordinate_reference']={'frame':'Qwen input image pixels','source_size':[int(ow),int(oh)],'input_size':[int(iw),int(ih)],'scale_xy':[sx,sy]}
    return result

def structural_crop_box(detections, image_size):
    """Find a conservative chart/legend/axis crop from specialist geometry.

    The crop removes page margins and unrelated text while retaining the plot,
    tick labels, legend, and panel labels. If the detector offers no usable
    chart geometry, the caller should use the full image.
    """
    W,H=map(int,image_size)
    kinds={'plot_area','x_axis_area','y_axis_area','legend_area','x_title','y_title'}
    boxes=[]
    for d in detections:
        b=d.get('bbox',[])
        if d.get('kind') in kinds and len(b)==4 and all(isinstance(v,(int,float)) for v in b):
            x0,y0,x1,y1=map(float,b); x0=max(0,x0);y0=max(0,y0);x1=min(W,x1);y1=min(H,y1)
            if x1>x0 and y1>y0: boxes.append((x0,y0,x1,y1))
    if not boxes:return None
    x0=min(b[0] for b in boxes);y0=min(b[1] for b in boxes);x1=max(b[2] for b in boxes);y1=max(b[3] for b in boxes)
    # An outlying axis title can make a legitimate chart crop touch most image
    # edges. Keep that crop when a nontrivial plot region corroborates it; fail
    # closed only when the detector's plot itself is nearly the full image.
    if (x1-x0)>.97*W or (y1-y0)>.97*H:
        plots=[d.get('bbox',[]) for d in detections if d.get('kind')=='plot_area' and len(d.get('bbox',[]))==4]
        if not plots or all((b[2]-b[0])>.95*W or (b[3]-b[1])>.95*H for b in plots):return None
    px=max(4,.025*W);py=max(4,.025*H)
    crop=[max(0,int(x0-px)),max(0,int(y0-py)),min(W,int(x1+px)),min(H,int(y1+py))]
    if crop[2]-crop[0]<.12*W or crop[3]-crop[1]<.08*H:return None
    return crop

def crop_records(records, crop_box):
    """Filter and shift detector/OCR bbox records into the crop coordinate frame."""
    if crop_box is None:return copy.deepcopy(records)
    x0,y0,x1,y1=map(float,crop_box);out=[]
    for row in records:
        b=row.get('bbox')
        if not b or len(b)!=4: continue
        a,c,d,e=map(float,b)
        l=max(a,x0);t=max(c,y0);r=min(d,x1);bt=min(e,y1)
        if r<=l or bt<=t: continue
        item=copy.deepcopy(row);item['bbox']=[round(l-x0,2),round(t-y0,2),round(r-x0,2),round(bt-y0,2)];out.append(item)
    return out

def entity_panel_crop_box(detections, ocr_observations, question, image_size):
    """Select one x-axis panel using question-matched OCR labels when available."""
    W,H=map(int,image_size)
    labels=[d.get('bbox') for d in detections if d.get('kind')=='xlabel' and len(d.get('bbox',[]))==4]
    if len(labels)<4:return None
    labels=sorted((list(map(float,b)) for b in labels),key=lambda b:(b[1]+b[3])/2)
    groups=[]
    for b in labels:
        cy=(b[1]+b[3])/2
        group=next((g for g in groups if abs(cy-g['cy'])<=max(5,.055*H)),None)
        if group is None: group={'boxes':[],'cy':cy};groups.append(group)
        group['boxes'].append(b);group['cy']=sum((x[1]+x[3])/2 for x in group['boxes'])/len(group['boxes'])
    groups=[g for g in groups if len(g['boxes'])>=3]
    if len(groups)<2:return None
    generic=set('the a an of in on for and or to from by with is are what which how does figure fig total value time seconds second year batch size gpu nvidia dense sparse bsz'.split())
    qterms={t for t in words(question) if t not in generic and not t.isdigit()}
    candidates=[]
    for o in ocr_observations:
        text=o.get('text',''); terms=words(text)-generic; overlap=terms&qterms
        if not overlap:continue
        b=o.get('bbox')
        if not b: continue
        cx,cy=center(b)
        for i,g in enumerate(groups):
            gb=g['boxes']; gx0=min(x[0] for x in gb);gx1=max(x[2] for x in gb)
            # Require local vertical proximity to the panel's x labels. This
            # excludes page headings and entity labels belonging to a distant
            # subplot while allowing OCR boxes between plot and axis.
            if 0<g['cy']-cy<=.28*H and gx0-.18*W<=cx<=gx1+.18*W:
                candidates.append((len(overlap),float(o.get('score',0)),i,o))
    if not candidates:return None
    candidates.sort(key=lambda x:(-x[0],-x[1],abs(groups[x[2]]['cy']-center(x[3]['bbox'])[1])))
    best=candidates[0]
    tied={x[2] for x in candidates if x[:2]==best[:2] and abs(groups[x[2]]['cy']-center(x[3]['bbox'])[1])-abs(groups[best[2]]['cy']-center(best[3]['bbox'])[1])<max(4,.01*H)}
    if len(tied)>1:return None
    g=groups[best[2]];gb=g['boxes'];x0=min(x[0] for x in gb);x1=max(x[2] for x in gb);y1=max(x[3] for x in gb)
    entity_y=center(best[3]['bbox'])[1]
    # Recover nearby left tick labels even when the detector missed the first
    # x tick or axis box. Use visible numeric OCR aligned with this panel.
    left_ticks=[]
    for o in ocr_observations:
        if re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)',o.get('text','').strip().replace(',','')):
            b=o.get('bbox',[])
            if len(b)==4:
                cx,cy=center(b)
                if cx<x0 and entity_y-8<=cy<=g['cy']+8:left_ticks.append(b[0])
    if left_ticks:x0=min(x0,min(left_ticks))
    legend=[d['bbox'] for d in detections if d.get('kind')=='legend_area' and len(d.get('bbox',[]))==4]
    nearby=[b for b in legend if b[1]<g['cy'] and b[2]>=x0-.08*W and b[0]<=x1+.08*W]
    if nearby:y0=min(b[1] for b in nearby)
    else:
        ticks=[]
        for o in ocr_observations:
            if re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)',o.get('text','').strip()):
                b=o.get('bbox',[]);cx,cy=center(b) if b else (0,0)
                if cx<x0 and cy<g['cy']:ticks.append(cy)
        y0=min(ticks) if ticks else max(0,g['cy']-.18*H)
    px=max(6,.02*W);py=max(4,.02*H)
    return [max(0,int(x0-px)),max(0,int(y0-py)),min(W,int(x1+px)),min(H,int(y1+py))]

def prompt(question, requirement, structural, e0_template):
    base=e0_template.format(question=question)
    return base+'\n\nLocalized evidence requirement: '+requirement+'\nStructural observations (may be wrong; inspect the supplied image and preserve ambiguity): '+json.dumps(structural,ensure_ascii=False,separators=(',',':'))

def compact_ocr(observations, question, limit=24):
    """Keep query-relevant text and numeric anchors, with compact coordinates."""
    q=words(question); numeric=re.compile(r'[+-]?(?:\d+\.?\d*|\.\d+)')
    rows=[]
    for o in observations:
        text=' '.join(o.get('text','').split()); b=o.get('bbox')
        if not text or not b: continue
        terms=words(text); is_number=bool(numeric.fullmatch(text.replace(',','')))
        if not is_number and not (terms&q): continue
        rows.append({'t':text[:80],'b':[round(v) for v in b]})
    rows.sort(key=lambda x:(x['b'][1],x['b'][0],x['t']))
    return rows[:limit]

def subplot_associations(detections, ocr_observations, image_size):
    """Associate plot boxes with nearby subcaptions; discard union-box duplicates."""
    W,H=map(int,image_size)
    plots=[list(map(float,d['bbox'])) for d in detections if d.get('kind')=='plot_area' and len(d.get('bbox',[]))==4]
    keep=[]
    for i,b in enumerate(plots):
        contained=[]
        for j,c in enumerate(plots):
            if i!=j and c[0]>=b[0]-2 and c[1]>=b[1]-2 and c[2]<=b[2]+2 and c[3]<=b[3]+2:
                contained.append(c)
        # A single plot box that encloses multiple detector boxes is usually
        # the union of adjacent subplots, not a third independent panel.
        if len(contained)>=2:continue
        if not any(max(abs(b[k]-z[k]) for k in range(4))<2 for z in keep):keep.append(b)
    keep.sort(key=lambda b:(b[0],b[1]))
    panels=[]
    for i,b in enumerate(keep,1):
        x0,y0,x1,y1=b; captions=[]
        for o in ocr_observations:
            text=' '.join(o.get('text','').split()); ob=o.get('bbox')
            if not text or not ob:continue
            cx,cy=center(ob); overlap=max(0,min(x1,ob[2])-max(x0,ob[0]))
            if y1-5<=cy<=y1+.28*H and overlap>=.45*(ob[2]-ob[0]) and (ob[2]-ob[0])>=.22*(x1-x0):
                captions.append({'text':text,'bbox':list(map(float,ob)),'score':float(o.get('score',0))})
        captions.sort(key=lambda z:(z['bbox'][1],-z['score']))
        panels.append({'panel_id':f'panel_{i}','bbox':b,'subcaptions':captions[:3]})
    return panels

def subplot_crop_box(detections, panels, image_size):
    """Crop to sibling plots, x-axis labels and their subcaptions."""
    if len(panels)<2:return None
    W,H=map(int,image_size); boxes=[p['bbox'] for p in panels]
    boxes.extend(x['bbox'] for p in panels for x in p['subcaptions'])
    # Keep detected x-axis labels attached, even when their boxes extend below
    # the data rectangle into rotated text.
    for d in detections:
        if d.get('kind') in {'x_axis_area','x_title'} and len(d.get('bbox',[]))==4:
            b=d['bbox']
            if any(intersection(b,p['bbox'])>0 or (b[1]>=p['bbox'][3] and b[1]-p['bbox'][3]<.18*H) for p in panels):boxes.append(b)
    px=max(5,.025*W);py=max(5,.025*H)
    x0=min(b[0] for b in boxes);y0=min(b[1] for b in boxes);x1=max(b[2] for b in boxes);y1=max(b[3] for b in boxes)
    return [max(0,int(x0-px)),max(0,int(y0-py)),min(W,int(x1+px)),min(H,int(y1+py))]

def check_binding(binding, structural):
    """Validate candidate identity and explicit text match only, not axis semantics."""
    by_id={x['id']:x for x in structural['candidates']}; checks=[]
    for field in ('plot_id','axis_id','series_id','candidate_id'):
        if binding.get(field):
            exists=binding[field] in by_id
            checks.append({'check':'candidate_exists','field':field,'result':'pass' if exists else 'fail'})
    label=binding.get('entity'); candidate=by_id.get(binding.get('legend_label_id'))
    if label and candidate and candidate.get('text'):
        checks.append({'check':'legend_label_text_match','result':'pass' if label.casefold().strip()==candidate['text'].casefold().strip() else 'conflict'})
    return {'checks':checks,'semantic_axis_binding':'unverified','subplot_binding':'unverified','stacked_scope':'unverified'}

def attach(body, source, evidence, checks):
    required=('document_id','page','figure','image_sha256','method')
    if any(not source.get(k) for k in required): raise ValueError('Incomplete visual source')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',source['document_id']) or source['document_id'] in {'.', '..'}: raise ValueError('Invalid document id')
    h=source['image_sha256']
    if not re.fullmatch(r'[a-fA-F0-9]{64}',h): raise ValueError('Invalid image hash')
    if any(k in evidence for k in ('answer','answerable','answer_unit','selected_answer','final_answer')): raise ValueError('Final answer prohibited')
    payload={'source':source,'evidence':evidence,'validation':checks}
    snippet=(f"[ref_id={source['document_id']}; source_type=raster_figure; page={source['page']}; figure={source['figure']}; image_sha256={h}]\n"
             'Machine-generated visual evidence; it may be incomplete or wrong. Reconcile it with other source evidence.\n'
             +json.dumps(payload,ensure_ascii=False,separators=(',',':'))+f"\n[/ref_id={source['document_id']}]")
    return append_raster_evidence(body,snippet)
