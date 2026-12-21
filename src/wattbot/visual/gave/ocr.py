"""Run PP-OCRv5 in its isolated environment; output figure-level JSON."""
import argparse, hashlib, json, os, time
from pathlib import Path
from wattbot.visual.gave.gpu_guard import check_gpus
from wattbot.visual.gave.storage import configure
configure()

def main():
    p=argparse.ArgumentParser(); p.add_argument('images',nargs='+'); p.add_argument('--output',required=True); p.add_argument('--device',default='gpu:0'); args=p.parse_args()
    visible=os.environ.get('CUDA_VISIBLE_DEVICES','').split(',')
    if args.device.startswith('gpu'):
        if len(visible)!=1 or not visible[0].startswith('GPU-'): raise ValueError('Set one full GPU UUID')
        idle=check_gpus()
    else: idle=None
    import paddle
    from paddleocr import PaddleOCR
    import paddleocr
    import numpy as np
    if args.device.startswith('gpu'):
        paddle.set_device('gpu:0')
        x=paddle.ones([16,16]); value=float(paddle.matmul(x,x)[0,0])
        if value != 16: raise RuntimeError('Paddle GPU computation failed')
    model=PaddleOCR(ocr_version='PP-OCRv5',lang='en',device=args.device,use_doc_orientation_classify=False,use_doc_unwarping=False,use_textline_orientation=False)
    out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    for name in args.images:
        path=Path(name); sha=hashlib.sha256(path.read_bytes()).hexdigest(); started=time.monotonic()
        result=list(model.predict(str(path)))
        rows=[]
        for page in result:
            d=page.json['res']
            for text,score,poly in zip(d['rec_texts'],d['rec_scores'],d['rec_polys']):
                coords=np.asarray(poly).tolist(); rows.append({'text':text,'score':float(score),'polygon':coords})
        record={'image_sha256':sha,'image':str(path),'model':'PP-OCRv5 en','paddle':paddle.__version__,'paddleocr':paddleocr.__version__,'device':args.device,'gpu_start':idle,'seconds':time.monotonic()-started,'observations':rows}
        (out/(sha+'.json')).write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n')
        print(json.dumps({'image':str(path),'count':len(rows),'seconds':record['seconds']}),flush=True)
if __name__=='__main__': main()
