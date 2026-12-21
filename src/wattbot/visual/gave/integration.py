"""Opt-in offline integration for already-built BD_C2_V requests; no dispatch."""
from __future__ import annotations
import hashlib,re
from pathlib import Path
from wattbot.evidence.c2_requests import REF_ID, QUESTION_RE, visible_pages_from_node_ids, load_authenticated_corpus, request_bytes
from wattbot.visual.gave.structural import rank_figures, attach

def source_candidates(body,node_ids,root,limit=3):
    text=body['messages'][1]['content']; match=QUESTION_RE.search(text)
    if not match: raise ValueError('Missing native question')
    question=match.group(1).strip(); docs=set(REF_ID.findall(text)); pages=visible_pages_from_node_ids(node_ids)
    parsed,sources=load_authenticated_corpus(Path(root),docs & pages.keys()); retrieved=[]
    for doc in sorted(docs & pages.keys()):
        src=sources.get(doc); document=parsed.get(doc); pdf=Path(root)/'data/papers'/f'{doc}.pdf'
        if not src or not document or src.get('status')!='ok' or src.get('source_sha256')!=document.get('source_sha256') or not pdf.is_file():continue
        if hashlib.sha256(pdf.read_bytes()).hexdigest()!=src['source_sha256']:raise ValueError('PDF source hash mismatch')
        chunks=re.findall(r'\[ref_id='+re.escape(doc)+r'\]([^\[]*?)(?=\n---|\Z)',text,re.S)
        for page in sorted(pages[doc]):retrieved.append({'document_id':doc,'page':page,'text':'\n'.join(chunks)})
    result=rank_figures(question,retrieved,root,limit)
    for item in result:item['source_sha256']=sources[item['document_id']]['source_sha256']
    return result

def figure_bytes(selected,root,dpi=144):
    import fitz
    pdf=Path(root)/'data/papers'/f"{selected['document_id']}.pdf"
    if hashlib.sha256(pdf.read_bytes()).hexdigest()!=selected['source_sha256']:raise ValueError('PDF source hash mismatch')
    with fitz.open(pdf) as doc:
        page=doc[selected['page']-1]; rect=fitz.Rect(selected['region']) & page.rect
        if rect.is_empty:raise ValueError('Empty figure region')
        return page.get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72),clip=rect,alpha=False).tobytes('png')

def render_figure(selected,root,image_path,dpi=144):
    raw=figure_bytes(selected,root,dpi);path=Path(image_path);path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()

def enrich(body,selected,evidence,validation,image_path,method,*,root,dpi=144,max_request_bytes=256000):
    if selected['document_id'] not in set(REF_ID.findall(body['messages'][1]['content'])):raise ValueError('Figure source not in native context')
    if validation.get('status')=='conflict':raise ValueError('Conflicting evidence must not be injected')
    digest=hashlib.sha256(Path(image_path).read_bytes()).hexdigest()
    if digest!=hashlib.sha256(figure_bytes(selected,root,dpi)).hexdigest():raise ValueError('Image does not match authenticated PDF region')
    source={k:selected[k] for k in ('document_id','page','figure','source_sha256')};source.update(image_sha256=digest,region=selected['region'],method=method)
    result=attach(body,source,evidence,validation)
    if request_bytes(result)>max_request_bytes:raise ValueError('Native request size limit exceeded')
    return result

def auto_enrich(body,node_ids,root,receipt,image_path,*,limit=3,dpi=144,max_request_bytes=256000):
    """Select and attach authenticated visual evidence to an exact native request.

    This prepares a local comparison artifact only; it never dispatches a
    provider call. Selection is restricted to documents/pages already visible
    in the serialized native request and retrieved node metadata.
    """
    if receipt.get('status')!='ok' or receipt.get('evidence_json') is None:
        raise ValueError('A successful parsed visual evidence receipt is required')
    candidates=source_candidates(body,node_ids,root,limit)
    if not candidates:raise ValueError('No relevant authenticated figure candidate')
    selected=candidates[0]
    evidence=receipt.get('reconciled_evidence') or receipt['evidence_json']
    validation={'status':'unverified','method':'structural-first-independent-review','candidate_count':len(candidates),
                'receipt_prompt_sha256':receipt.get('prompt_sha256'),'model_revision':receipt.get('model_revision'),
                'image_sha256':receipt.get('image_sha256')}
    # enrich() also verifies that the caller's raster is the authenticated PDF
    # render and that the source document is present in native request context.
    result=enrich(body,selected,evidence,validation,image_path,
                  'Qwen visual observations plus question-independent structural checks',
                  root=root,dpi=dpi,max_request_bytes=max_request_bytes)
    return {'body':result,'selected':selected,'candidate_figures':candidates,
            'request_bytes':request_bytes(result),'source_visible_in_request':True,
            'dispatch_performed':False}
