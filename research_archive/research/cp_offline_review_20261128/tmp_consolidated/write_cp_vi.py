import json,re,collections,sys,gzip,io,contextlib
from pathlib import Path
import pandas as pd
ROOT=Path.cwd();sys.path.insert(0,str(ROOT));import Score as sc
D=json.load(open('/tmp/cp_vn_report_data.json'));gold=D['gold'];obs=D['observations'];P=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127';res=json.loads((P/'CP_60Q_WAFER_COMPAT_RESULTS.json').read_text());pairs=res['pairs'];man=json.loads((P/'CP_60Q_WAFER_COMPAT_RUN_MANIFEST.json').read_text());selected=next(x for x in man['rows'] if x['question_id']=='q004' and x['arm']=='cp')
req=None
with gzip.open(P/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt') as f:
 for l in f:
  o=json.loads(l)
  if o['effective_sha256']==selected['effective_sha256']:req=o['request'];break
assert req is not None

def esc(v):return str(v).replace('|','\\|').replace('\n','<br>').replace('\r','')
def f1(q,x):return sc.ref_prf(gold[q]['ref_id'],x['ref_id'])[2]
def per(q,x):
 g=gold[q]; sub={'answer_value':x['answer_value'],'answer_unit':g['answer_unit'],'ref_id':x['ref_id']}; b=sc.row_bits(g,sub);return .75*float(b['val'])+.2*f1(q,x)+.05*float(b['na'])
sol=pd.DataFrame([gold[r['question_id']] for r in pairs]);actual={}
for arm in ['baseline','cp']:
 sub=pd.DataFrame([{'id':r['question_id'],'answer_value':r[arm]['answer_value'],'answer_unit':gold[r['question_id']]['answer_unit'],'ref_id':r[arm]['ref_id'],'explanation':'provided'} for r in pairs])
 with contextlib.redirect_stdout(io.StringIO()):v=sc.score(sol.copy(),sub.copy(),'id')
 assert abs(v-sum(per(r['question_id'],r[arm]) for r in pairs)/60)<1e-12;actual[arm]=v

def kind(g):
 s=g['answer_value'].strip();q=g['question'].lower().lstrip()
 if sc.is_blank(s):return 'NA'
 if q.startswith('true or false') and s in ('0','1'):return 'boolean (1/0)'
 x=sc.listish_kind(s)
 if x=='range':
  a=sc.parse_listish(s)
  return 'range [a,b]' if len(a)==2 and all(isinstance(v,(float,int)) for v in a) else 'danh sách vuông khác'
 if x=='list':return 'danh sách (a,b)'
 if x=='set':return 'tập {a,b}'
 try:float(s);return 'số scalar'
 except ValueError:return 'category / văn bản'
kinds=collections.Counter(kind(g) for g in gold.values()); refs=collections.Counter(0 if sc.is_blank(g['ref_id']) else len(set(sc.canon_refs(g['ref_id']))) for g in gold.values());wins=collections.Counter('CP thắng' if per(r['question_id'],r['cp'])>per(r['question_id'],r['baseline'])+1e-12 else 'CP thua' if per(r['question_id'],r['cp'])<per(r['question_id'],r['baseline'])-1e-12 else 'hòa' for r in pairs)
L=[];add=L.append
add('# Scorer, bảng 60 câu, Citation Mapping và prompt M1 của CP')
add('')
add('Tài liệu gộp từ artifact đã lưu; chỉ gồm 60 câu phát triển đã lộ và 43 lượt native CP lặp lại trên 12 câu trong tập đó. Không có request mới, không mở nội dung 15 câu zero-touch. Mỗi response raw bên dưới được chép nguyên văn `raw_content`; prediction trong bảng là sau D1 và grounding. Các đường dẫn nguồn nằm trong workspace WattBot2026.')
add('')
add('## 1. Điểm quan trọng: F1 chính thức khác điểm Jaccard đã lưu')
add('')
add(f"Trong [Score.py](../../../Score.py), `REF_SCORE = 'f1'` và `score()` dùng **F1** ở mức document. Chạy lại **chỉ phép tính offline trên 120 prediction đã lưu**, không gọi model: comparator **{actual['baseline']:.4f}**, CP **{actual['cp']:.4f}**, delta **{actual['cp']-actual['baseline']:+.4f}**; {wins['CP thắng']} câu CP thắng, {wins['CP thua']} câu thua, {wins['hòa']} câu hòa theo điểm F1 từng câu.")
add('')
add('Báo cáo lịch sử ghi comparator **0.9184**, CP **0.9234**: script [score_cp_wafer_compatible.py](../../../repro/post_oracle/score_cp_wafer_compatible.py) tính `.20 * bits["ref"]`; `row_bits` thực tế trả **Jaccard**, dù script đồng thời tính citation F1. Vì vậy 0.9234 là điểm Jaccard đã công bố trong artifact, không phải giá trị do `Score.score()` với F1 mặc định trả về. Bảng giữ cả hai, không thay đổi artifact lịch sử. Hai con số này là đánh giá phát triển có tái sử dụng response, không phải zero-touch hay kết quả production. q004 vẫn là guard lịch sử chưa được waive.')
add('')
add('### Trọng số và so sánh')
add('')
add('- Với mỗi dòng: `0.75 * value_ok + 0.20 * ref_F1 + 0.05 * na_ok`; `answer_unit` có kiểm tra chẩn đoán nhưng trọng số 0. `answer` và `explanation` không được so nội dung; submission vẫn bắt buộc explanation không rỗng. `score()` tính trung bình theo câu, từ chối ID thiếu hoặc trùng; extra ID được cho phép.')
add('- Citation: `canon_refs` lower-case, trim, parse chuỗi danh sách, đổi thành **set document ID** nên trùng bị loại; precision = |gold ∩ pred|/|pred|, recall = |gold ∩ pred|/|gold|, F1 = 2PR/(P+R). Đây không phải chấm passage/span hay semantic entailment. Jaccard = |giao|/|hợp| chỉ là diagnostic/mode cũ. Cẩn thận: `canon_refs("is_blank")` trả literal `is_blank`, không tự đổi thành set rỗng; hai literal giống nhau được F1=1, còn literal so với chuỗi rỗng có thể khác 0. Kết quả chính đã tính đúng bằng code.')
add('- Scalar số: `math.isclose` với **rel_tol=0.001 và abs_tol=0.001**, không phải làm tròn mặc định. Range gold `[lo,hi]` cho phép một scalar trong [lo−0.001, hi+0.001]; nếu cả hai là list/range thì so các phần tử sau khi sort, độ dài bằng nhau, cùng tolerance. Gold `(a,b)` là danh sách bắt buộc đủ phần tử, không nhận scalar; các list/set so không xét thứ tự. Code hiện tại cũng nhận scalar trong khoảng cho gold dạng `{a,b}` nếu parse ra đúng hai số — cần xem implementation thay vì giả định cú pháp có nghĩa toán học cố định.')
add('- Category/văn bản: `canon_text` lower-case, thay dấu câu bằng khoảng trắng, gộp whitespace và bỏ mạo từ đầu `the/a/an`; vẫn cần đúng từ và thứ tự. Chỉ có bước thử bỏ **các token chữ của answer_unit kỳ vọng** khỏi hai bên để cứu so sánh số, không tự do cắt mọi văn bản thừa, không chuyển đổi đơn vị/scale. Ví dụ `43 percent` có thể match `43` khi unit là `percent`; `43 kWh (estimated)` không tự được chấp nhận. D1 trước scorer còn chuẩn hóa có điều kiện 1/0, ký hiệu `%`/`x` ở số scalar và một số hình dạng số/danh sách; bảng dùng kết quả D1, raw ở phần sau.')
add('- Gold NA được nhận biết qua `"", na, n/a, is_blank` hoặc prefix câu fallback trong scorer. `value_ok` chỉ đúng nếu pred cũng blank; ở `row_bits`, `na_ok` yêu cầu các trường `answer_value/ref_id/ref_url/supporting_materials` **nếu có trong input** đều blank. Riêng `score()` hiện join và truyền vào `row_bits` chỉ `answer_value`, `answer_unit`, `ref_id`: vì vậy phép gọi chính thức thực tế chỉ kiểm tra hai evidence field còn lại nếu chúng được truyền trực tiếp vào `row_bits`, không phải trong nhánh `score()` hiện tại. Với câu answerable, `na_ok=True` mặc định, kể cả false abstention; lỗi nằm ở value/ref.')
add('')
add('## 2. Gold và prediction cho 60 câu matched')
add('')
add('`B` = comparator PRV + R_v2_tbl trong matched evaluation; `CP` = child descent + placement. `F` = điểm tính lại bằng F1; `J` = điểm từng câu đã lưu theo Jaccard, làm tròn 4 chữ số. Gold/pred refs là document IDs; không có span gold trong scorer này. Cột pred là sau D1 + visible-source/metadata grounding, không nhất thiết nguyên văn JSON của M1. Raw ở mục 5. Nhãn reuse và hash ở mục raw giúp phân biệt exact SHA với reuse có điều kiện.')
add('')
add('| qid | Gold value | Gold refs | B value | B refs | B F | B J | CP value | CP refs | CP F | CP J |')
add('|---|---|---|---|---|---:|---:|---|---|---:|---:|')
for r in pairs:
 q=r['question_id'];g=gold[q];b=r['baseline'];c=r['cp'];add(f"| {q} | {esc(g['answer_value'])} | {esc(g['ref_id'])} | {esc(b['answer_value'])} | {esc(b['ref_id'])} | {per(q,b):.4f} | {b['score']:.4f} | {esc(c['answer_value'])} | {esc(c['ref_id'])} | {per(q,c):.4f} | {c['score']:.4f} |")
add('')
add('## 3. Logic Citation Mapping / provenance')
add('')
add('Ở matched scorer, `parse_native_answer` lấy `ref_id` từ JSON do M1 sinh; `parse_ref_id_list` chấp nhận list, chuỗi list hoặc ID đơn, loại trùng theo thứ tự. `validate_and_ground_citations` chỉ giữ ID **được M1 cite** mà hợp lệ trong metadata và xuất hiện trong tập `visible_refs` trích từ request M1; URL/title được map từ `metadata.csv`. Các ID chỉ có trong evidence bổ sung không tự được thêm vào prediction. Nếu answer NA, D1/grounding blank `ref_id`, `ref_url`, `supporting_materials`. Không thấy cap số citation ở bước parse/grounding; các cap retrieval/packing/recovery giới hạn evidence, không phải số ref cuối.')
add('')
add('B5/C2, RAFR visual, R_v2_tbl/child-descent và evidence bổ sung sau placement đều có thể cung cấp `[ref_id=...]` trong cùng context M1; nếu M1 cite ID đó, bước grounding xét như mọi visible document ID khác. `relocate_post_cue_evidence` chỉ chuyển block có source tag từ sau cue lên trước cue; không tạo citation. Child descent là một trigger trong selective recovery; `max_recovered_spans=3`, `recovery_byte_budget=4500` là giới hạn evidence của bước đó, không phải giới hạn citation. Bằng chứng source ID xuất hiện không chứng minh passage thực sự support claim; F1 scorer chỉ kiểm tra ID.')
add('')
add('Hạn chế kỹ thuật: trong [submit_pipeline.py](../../../repro/stage17/submit_pipeline.py), nhánh `if visible_refs and ...` không lọc theo visibility nếu set rỗng/None; không nên hiểu đây là fail-closed. Đây là audit của code, không thay đổi pipeline. Các ID cite được dedupe trước; `Score.py` cũng chuyển refs thành set.')
add('')
add('## 4. Prompt M1 cuối và output schema')
add('')
add('Dưới đây là **system message nguyên văn** của request CP q004 đã pin; user template được chép nguyên phần chỉ dẫn và câu q004, còn evidence ở giữa được thay bằng placeholder để file này không nhân bản toàn bộ corpus. Nội dung evidence thực tế thay đổi theo câu; ví dụ q004 có các block bổ sung sau phần chỉ dẫn JSON và trước `JSON Answer:`. Full effective request SHA-256 của ví dụ: `'+selected['effective_sha256']+'`. Model `deepseek/deepseek-v4.1-flash-1017`, temperature 0, reasoning effort medium, max_tokens 8192; wafer/us được pin, fallback false. Routing là metadata của request, không phải nội dung M1 đọc.')
add('')
add('**System:**');add('');add('```text');add(req['messages'][0]['content']);add('```');add('')
msg=req['messages'][1]['content']; prefix=msg.split('Context:',1)[0]+'Context:'; contract=msg[msg.rfind('Return STRICT JSON'):].split('[ref_id=',1)[0].strip();add('**User — phần khung, với evidence được lược hiển thị:**');add('');add('```text');add(prefix);add('[... evidence gốc và các khối bổ sung, có source ID ...]');add('');add(contract);add('[... các block bổ sung được Placement Correction chuyển lên đây nếu có ...]');add('');add('JSON Answer:');add('```');add('')
add('Schema native theo prompt: `explanation` (1–3 câu hoặc `is_blank`), `answer` (câu ngắn), `answer_value` (chuỗi chỉ chứa giá trị theo unit hoặc `is_blank`), `ref_id` (list document ID từ context hoặc `is_blank`). Prompt yêu cầu evidence dùng để trả lời, **không ấn định một số citation tối đa**. `answer_unit`, `ref_url`, `supporting_materials` được serializer/grounding đưa vào submission, không nằm trong 4 key JSON M1 trên. D1 không đồng nhất với `Score.py` và không phải sửa số/rounding toàn cục.')
add('')
add('## 5. Gold convention trong 60 câu phát triển')
add('')
add('CSV `train_QA` có các cột `id`, `question`, `answer`, `answer_value`, `answer_unit`, `ref_id`, `ref_url`, `supporting_materials`, `explanation` và cờ evidence. Chỉ phân tích 60 ID đã lộ; các số sau **không** mô tả toàn bộ train_QA. Phân loại là heuristic theo hình dạng gold và tiền tố câu hỏi, không phải cột type chính thức:')
add('')
for k,v in sorted(kinds.items()):add(f'- {k}: {v} câu.')
add('')
add('Số document ref gold (coi literal NA là 0 để thống kê con người; scorer vẫn xử lý literal như mô tả ở trên): '+', '.join(f'{n} ref: {c} câu' for n,c in sorted(refs.items()))+'.')
add('')
add('## 6. Raw M1 responses của matched 60 câu (120 response được chọn)')
add('')
add('Mỗi ô dưới đây là `raw_content` nguyên văn đã lưu; `effective_sha` là request đầy đủ đã pin dùng cho phép so sánh, còn `response_sha` là SHA request thực sự sinh response. Hai SHA khác nhau là tái sử dụng tương thích có điều kiện, không phải exact-SHA. Một response có thể được dùng cho cả hai arm khi request giống nhau.')
for r in pairs:
 q=r['question_id'];add('');add('### '+q)
 for arm,label in [('baseline','B'),('cp','CP')]:
  x=r[arm];add('');add(f"**{label}** — reuse `{x['reuse_class']}`; effective_sha `{x['effective_sha256']}`; response_sha `{x['response_sha256']}`; source `{x['response_store']}`; finish `{x.get('finish_reason')}`.");add('');add('~~~~text');add(x['raw_content']);add('~~~~')
add('')
add('## 7. 43 raw native CP responses lặp theo exact request body')
add('')
add('Đây là 43 quan sát `request_kind=pinned` của 12 câu stability; mỗi câu được so theo phân phối response, không chọn response thuận lợi. 19 lượt historical được xác minh source line, qid và request SHA; 24 lượt mới được xác minh qid, replicate và SHA. Bỏ các lượt chỉ model-visible match nhưng routing khác. `official_score` trong artifact stability có thể theo scorer script của study đó; mục đích phần này là raw/citation variability, không dùng lại số đó để thay score F1 ở mục 1.')
for idx,(q,o,raw,src) in enumerate(obs,1):
 add('');add(f"### {idx:02d}. {q} — {o['provenance']}");add('');add(f"Request SHA `{o['request_sha256']}`; nguồn `{src}`; answer_value đã parse `{esc(o['answer_value'])}`; refs đã parse `{esc(o['citations'])}`.");add('');add('~~~~text');add(raw);add('~~~~')
add('');add('## Nguồn và giới hạn');add('');add('- `Score.py` và `data/raw/Score.py` có cùng SHA-256 `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`. Kết quả F1 ở mục 1 được kiểm tra bằng `Score.score()` trên đúng 60 cặp đã lưu.');add('- Dữ liệu matched: `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_RESULTS.json` và manifest tương ứng. Lịch sử 43 response: `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_EXPERIMENT_RESULTS.json`. Không có lời gọi trả phí, không thay Score.py hay artifact đóng băng.');add('- File này trình bày gold và raw outputs của tập phát triển đã lộ; không dùng làm evaluation độc lập hay bằng chứng passage support. Bốn ngoại lệ displacement đã được chấp nhận trước đó vẫn giữ nguyên phạm vi.')
out=ROOT/'outputs/research/CP_SCORER_60Q_CITATION_M1_REPORT_VI.md';out.write_text('\n'.join(L)+'\n',encoding='utf8');print('wrote',out,'bytes',out.stat().st_size,'f1',actual,'wins',dict(wins),'types',dict(kinds),'refs',dict(sorted(refs.items())),'obs',len(obs))
