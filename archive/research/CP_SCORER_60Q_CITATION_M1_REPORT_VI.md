# Scorer, bảng 60 câu, Citation Mapping và prompt M1 của CP

Tài liệu gộp từ artifact đã lưu; chỉ gồm 60 câu phát triển đã lộ và 43 lượt native CP lặp lại trên 12 câu trong tập đó. Không có request mới, không mở nội dung 15 câu zero-touch. Mỗi response raw bên dưới được chép nguyên văn `raw_content`; prediction trong bảng là sau D1 và grounding. Các đường dẫn nguồn nằm trong workspace WattBot2026.

## 1. Điểm quan trọng: F1 chính thức khác điểm Jaccard đã lưu

Trong [Score.py](../../Score.py), `REF_SCORE = 'f1'` và `score()` dùng **F1** ở mức document. Chạy lại **chỉ phép tính offline trên 120 prediction đã lưu**, không gọi model: comparator **0.9222**, CP **0.9278**, delta **+0.0056**; 2 câu CP thắng, 2 câu thua, 56 câu hòa theo điểm F1 từng câu.

Báo cáo lịch sử ghi comparator **0.9184**, CP **0.9234**: script [score_cp_wafer_compatible.py](../../repro/post_oracle/score_cp_wafer_compatible.py) tính `.20 * bits["ref"]`; `row_bits` thực tế trả **Jaccard**, dù script đồng thời tính citation F1. Vì vậy 0.9234 là điểm Jaccard đã công bố trong artifact, không phải giá trị do `Score.score()` với F1 mặc định trả về. Bảng giữ cả hai, không thay đổi artifact lịch sử. Hai con số này là đánh giá phát triển có tái sử dụng response, không phải zero-touch hay kết quả production. q004 vẫn là guard lịch sử chưa được waive.

### Trọng số và so sánh

- Với mỗi dòng: `0.75 * value_ok + 0.20 * ref_F1 + 0.05 * na_ok`; `answer_unit` có kiểm tra chẩn đoán nhưng trọng số 0. `answer` và `explanation` không được so nội dung; submission vẫn bắt buộc explanation không rỗng. `score()` tính trung bình theo câu, từ chối ID thiếu hoặc trùng; extra ID được cho phép.
- Citation: `canon_refs` lower-case, trim, parse chuỗi danh sách, đổi thành **set document ID** nên trùng bị loại; precision = |gold ∩ pred|/|pred|, recall = |gold ∩ pred|/|gold|, F1 = 2PR/(P+R). Đây không phải chấm passage/span hay semantic entailment. Jaccard = |giao|/|hợp| chỉ là diagnostic/mode cũ. Cẩn thận: `canon_refs("is_blank")` trả literal `is_blank`, không tự đổi thành set rỗng; hai literal giống nhau được F1=1, còn literal so với chuỗi rỗng có thể khác 0. Kết quả chính đã tính đúng bằng code.
- Scalar số: `math.isclose` với **rel_tol=0.001 và abs_tol=0.001**, không phải làm tròn mặc định. Range gold `[lo,hi]` cho phép một scalar trong [lo−0.001, hi+0.001]; nếu cả hai là list/range thì so các phần tử sau khi sort, độ dài bằng nhau, cùng tolerance. Gold `(a,b)` là danh sách bắt buộc đủ phần tử, không nhận scalar; các list/set so không xét thứ tự. Code hiện tại cũng nhận scalar trong khoảng cho gold dạng `{a,b}` nếu parse ra đúng hai số — cần xem implementation thay vì giả định cú pháp có nghĩa toán học cố định.
- Category/văn bản: `canon_text` lower-case, thay dấu câu bằng khoảng trắng, gộp whitespace và bỏ mạo từ đầu `the/a/an`; vẫn cần đúng từ và thứ tự. Chỉ có bước thử bỏ **các token chữ của answer_unit kỳ vọng** khỏi hai bên để cứu so sánh số, không tự do cắt mọi văn bản thừa, không chuyển đổi đơn vị/scale. Ví dụ `43 percent` có thể match `43` khi unit là `percent`; `43 kWh (estimated)` không tự được chấp nhận. D1 trước scorer còn chuẩn hóa có điều kiện 1/0, ký hiệu `%`/`x` ở số scalar và một số hình dạng số/danh sách; bảng dùng kết quả D1, raw ở phần sau.
- Gold NA được nhận biết qua `"", na, n/a, is_blank` hoặc prefix câu fallback trong scorer. `value_ok` chỉ đúng nếu pred cũng blank; ở `row_bits`, `na_ok` yêu cầu các trường `answer_value/ref_id/ref_url/supporting_materials` **nếu có trong input** đều blank. Riêng `score()` hiện join và truyền vào `row_bits` chỉ `answer_value`, `answer_unit`, `ref_id`: vì vậy phép gọi chính thức thực tế chỉ kiểm tra hai evidence field còn lại nếu chúng được truyền trực tiếp vào `row_bits`, không phải trong nhánh `score()` hiện tại. Với câu answerable, `na_ok=True` mặc định, kể cả false abstention; lỗi nằm ở value/ref.

## 2. Gold và prediction cho 60 câu matched

`B` = comparator PRV + R_v2_tbl trong matched evaluation; `CP` = child descent + placement. `F` = điểm tính lại bằng F1; `J` = điểm từng câu đã lưu theo Jaccard, làm tròn 4 chữ số. Gold/pred refs là document IDs; không có span gold trong scorer này. Cột pred là sau D1 + visible-source/metadata grounding, không nhất thiết nguyên văn JSON của M1. Raw ở mục 5. Nhãn reuse và hash ở mục raw giúp phân biệt exact SHA với reuse có điều kiện.

| qid | Gold value | Gold refs | B value | B refs | B F | B J | CP value | CP refs | CP F | CP J |
|---|---|---|---|---|---:|---:|---|---|---:|---:|
| q004 | 40 | ['luccioni2025c'] | 40 | ['luccioni2025c'] | 1.0000 | 1.0000 | 40 | ['luccioni2025c'] | 1.0000 | 1.0000 |
| q008 | 0 | ['jegham2025'] | 0 | ['jegham2025'] | 1.0000 | 1.0000 | 0 | ['jegham2025'] | 1.0000 | 1.0000 |
| q009 | [116.9,121.7] | ['patterson2021', 'jegham2025'] | 123 | ['chen2025grid', 'shehabi2024'] | 0.0500 | 0.0500 | 123 | ['chen2025grid', 'shehabi2024'] | 0.0500 | 0.0500 |
| q015 | 40000000 | ['agl2025'] | 40000000 | ['agl2025'] | 1.0000 | 1.0000 | 40000000 | ['agl2025'] | 1.0000 | 1.0000 |
| q023 | [32.7,34] | ['luccioni2024'] | 33.33 | ['luccioni2024'] | 1.0000 | 1.0000 | 33.33 | ['luccioni2024'] | 1.0000 | 1.0000 |
| q025 | 30 | ['luccioni2025a'] | 30 | ['luccioni2025a', 'wu2021b'] | 0.9333 | 0.9000 | 30 | ['luccioni2025a', 'wu2021b'] | 0.9333 | 0.9000 |
| q027 | 0 | ['luccioni2024'] | 0 | ['luccioni2024'] | 1.0000 | 1.0000 | 0 | ['luccioni2024'] | 1.0000 | 1.0000 |
| q029 | [16.9,17.6] | ['li2025b', 'amazon2023'] | 10 | ['talukder2026', 'amazon2023'] | 0.1500 | 0.1167 | 10 | ['talukder2026', 'amazon2023'] | 0.1500 | 0.1167 |
| q032 | [10,50] | ['li2025b'] | [10,50] | ['li2025b'] | 1.0000 | 1.0000 | [10,50] | ['li2025b'] | 1.0000 | 1.0000 |
| q052 | 2.9 | ['luccioni2024'] | 2.9 | ['luccioni2024'] | 1.0000 | 1.0000 | 2.907 | ['luccioni2024'] | 0.2500 | 0.2500 |
| q056 | 1 | ['mlperfpower2024', 'tokenpowerbench2025'] | 1 | ['mlperfpower2024', 'tokenpowerbench2025'] | 1.0000 | 1.0000 | 1 | ['mlperfpower2024', 'tokenpowerbench2025'] | 1.0000 | 1.0000 |
| q057 | 0 | ['tokenpowerbench2025'] | 0 | ['tokens2watthours2026', 'caravaca2025', 'husom2024'] | 0.8000 | 0.8000 | 0 | ['tokens2watthours2026', 'caravaca2025', 'husom2024'] | 0.8000 | 0.8000 |
| q061 | is_blank | is_blank | is_blank | is_blank | 1.0000 | 1.0000 | is_blank | is_blank | 1.0000 | 1.0000 |
| q086 | 0 | ['wpf2026', 'shehabi2024'] | 0 | ['guidiburden2024', 'gao2025'] | 0.8000 | 0.8000 | 0 | ['guidiburden2024', 'gao2025'] | 0.8000 | 0.8000 |
| q097 | 5600000000 | ['han2024'] | 5600000000 | ['han2024'] | 1.0000 | 1.0000 | 5600000000 | ['han2024'] | 1.0000 | 1.0000 |
| q104 | 1.33 | ['khan2025'] | 1.33 | ['khan2025'] | 1.0000 | 1.0000 | 1.33 | ['khan2025'] | 1.0000 | 1.0000 |
| q108 | 74 | ['wu2021a'] | 74 | ['wu2021a'] | 1.0000 | 1.0000 | 74 | ['wu2021a'] | 1.0000 | 1.0000 |
| q112 | is_blank | is_blank | is_blank | is_blank | 1.0000 | 1.0000 | is_blank | is_blank | 1.0000 | 1.0000 |
| q134 | [6,7] | ['luccioni2025c', 'vanderbauwhede2024'] | [6,7] | ['vanderbauwhede2024', 'luccioni2025c'] | 1.0000 | 1.0000 | [6,7] | ['vanderbauwhede2024', 'luccioni2025c'] | 1.0000 | 1.0000 |
| q137 | [13.85,14.41] | ['li2025b'] | 14 | ['li2025b'] | 1.0000 | 1.0000 | 14.1 | ['li2025b'] | 1.0000 | 1.0000 |
| q138 | electricity generation | ['li2025b', 'shehabi2024', 'bolaoszuiga2026'] | electricity generation | ['morrison2025', 'guidi2026', 'li2025b'] | 0.8667 | 0.8400 | electricity generation | ['morrison2025', 'guidi2026', 'li2025b'] | 0.8667 | 0.8400 |
| q149 | [7.0,7.29] | ['luccioni2025c', 'jegham2025'] | 7.14 | ['luccioni2025c', 'jegham2025'] | 1.0000 | 1.0000 | 7.14 | ['luccioni2025c', 'jegham2025'] | 1.0000 | 1.0000 |
| q150 | [304,360] | ['jegham2025', 'patterson2021'] | [304,360] | ['jegham2025', 'hybridcluster2024'] | 0.9000 | 0.8667 | [304,360] | ['jegham2025', 'hybridcluster2024'] | 0.9000 | 0.8667 |
| q153 | 15 | ['iea2025'] | 15 | ['iea2025'] | 1.0000 | 1.0000 | 15 | ['iea2025'] | 1.0000 | 1.0000 |
| q156 | [1.408,1.465] | ['strubell2019', 'patterson2021'] | 1.45 | ['dodge2022', 'patterson2021'] | 0.9000 | 0.8667 | 1.45 | ['dodge2022', 'patterson2021'] | 0.9000 | 0.8667 |
| q171 | 100000 | ['agl2025'] | 100000 | ['agl2025', 'glc2025'] | 0.9333 | 0.9000 | 100000 | ['agl2025', 'glc2025'] | 0.9333 | 0.9000 |
| q175 | 0.1 | ['patterson2021'] | 0.10 | ['patterson2021'] | 1.0000 | 1.0000 | 0.10 | ['patterson2021'] | 1.0000 | 1.0000 |
| q176 | transparency and accountability | ['ebert2024'] | estimation of AI energy consumption and informed energy-efficiency choices | ['iea2025'] | 0.0500 | 0.0500 | transparency and accountability | ['ebert2024'] | 1.0000 | 1.0000 |
| q183 | 2.907 | ['luccioni2024'] | 2.907 | ['luccioni2024'] | 1.0000 | 1.0000 | 2.9 | ['luccioni2024'] | 0.2500 | 0.2500 |
| q189 | 1.59 | ['patterson2021'] | 1.59 | ['patterson2021'] | 1.0000 | 1.0000 | 1.59 | ['patterson2021'] | 1.0000 | 1.0000 |
| q190 | CodeCarbon | ['zschache2025', 'luccioni2024'] | CodeCarbon | ['zschache2025', 'morrison2025'] | 0.9000 | 0.8667 | CodeCarbon | ['zschache2025', 'morrison2025'] | 0.9000 | 0.8667 |
| q191 | Edward J. Markey | ['ebert2024'] | Edward J. Markey | ['ebert2024'] | 1.0000 | 1.0000 | Edward J. Markey | ['ebert2024'] | 1.0000 | 1.0000 |
| q193 | 0.42 | ['jegham2025'] | 0.42 | ['jegham2025'] | 1.0000 | 1.0000 | 0.42 | ['jegham2025'] | 1.0000 | 1.0000 |
| q219 | 3 | ['luccioni2025c'] | 3 | ['luccioni2025c'] | 1.0000 | 1.0000 | 3 | ['luccioni2025c'] | 1.0000 | 1.0000 |
| q221 | 86.8 | ['luccioni2025c', 'gao2025'] | 86.8 | ['luccioni2025c', 'gao2025'] | 1.0000 | 1.0000 | 86.8 | ['luccioni2025c', 'gao2025'] | 1.0000 | 1.0000 |
| q249 | 178.97 | ['luccioni2024'] | 178.97 | ['luccioni2024'] | 1.0000 | 1.0000 | 178.97 | ['luccioni2024'] | 1.0000 | 1.0000 |
| q252 | 4 | ['gao2025'] | is_blank | is_blank | 0.0500 | 0.0500 | 4 | ['gao2025', 'morrison2025'] | 0.9333 | 0.9000 |
| q264 | 4 | ['wpf2026'] | 4 | ['wpf2026'] | 1.0000 | 1.0000 | 4 | ['wpf2026'] | 1.0000 | 1.0000 |
| q266 | 1.5 | ['wpf2026'] | 1.5 | ['wpf2026'] | 1.0000 | 1.0000 | 1.5 | ['wpf2026'] | 1.0000 | 1.0000 |
| q272 | 95 | ['luccioni2023'] | 95 | ['luccioni2023'] | 1.0000 | 1.0000 | 95 | ['luccioni2023'] | 1.0000 | 1.0000 |
| q293 | real income effect | ['luccioni2025a'] | real income effect | ['luccioni2025a'] | 1.0000 | 1.0000 | real income effect | ['luccioni2025a'] | 1.0000 | 1.0000 |
| q324 | 1 | ['wu2021b'] | 1 | ['wu2021b'] | 1.0000 | 1.0000 | 1 | ['wu2021b'] | 1.0000 | 1.0000 |
| q326 | [1.2,4] | ['cottier2024'] | [1.2,4] | ['cottier2024'] | 1.0000 | 1.0000 | [1.2,4] | ['cottier2024'] | 1.0000 | 1.0000 |
| q334 | 1 | ['erben2023'] | 1 | ['erben2023'] | 1.0000 | 1.0000 | 1 | ['erben2023'] | 1.0000 | 1.0000 |
| q390 | 6.7 | ['wu2021a'] | 6.7 | ['wu2021a'] | 1.0000 | 1.0000 | 6.7 | ['wu2021a'] | 1.0000 | 1.0000 |
| q392 | 1 | ['wu2021b'] | 1 | ['wu2021b'] | 1.0000 | 1.0000 | 1 | ['wu2021b'] | 1.0000 | 1.0000 |
| q410 | 2007 | ['wpf2026'] | 2007 | ['wpf2026'] | 1.0000 | 1.0000 | 2007 | ['wpf2026'] | 1.0000 | 1.0000 |
| q415 | 75 | ['chen2025grid'] | 75 | ['chen2025grid'] | 1.0000 | 1.0000 | 75 | ['chen2025grid'] | 1.0000 | 1.0000 |
| q416 | 0.002 | ['luccioni2024'] | 0.002 | ['luccioni2024'] | 1.0000 | 1.0000 | 0.002 | ['luccioni2024'] | 1.0000 | 1.0000 |
| q425 | John Hennessy | ['luccioni2025c'] | John Hennessy | ['luccioni2025c'] | 1.0000 | 1.0000 | John Hennessy | ['luccioni2025c'] | 1.0000 | 1.0000 |
| q444 | 90 | ['argerich2026'] | 90 | ['argerich2026'] | 1.0000 | 1.0000 | 90 | ['argerich2026'] | 1.0000 | 1.0000 |
| q451 | node and system | ['tokenpowerbench2025'] | node and system | ['tokenpowerbench2025'] | 1.0000 | 1.0000 | node and system | ['tokenpowerbench2025'] | 1.0000 | 1.0000 |
| q471 | 1.3 | ['amazon2023'] | 1.3 | ['amazon2023'] | 1.0000 | 1.0000 | 1.3 | ['amazon2023'] | 1.0000 | 1.0000 |
| q474 | (29,49) | ['cottier2024'] | [29,49] | ['cottier2024'] | 1.0000 | 1.0000 | [29,49] | ['cottier2024'] | 1.0000 | 1.0000 |
| q499 | 7 | ['zschache2025'] | 7 | ['zschache2025'] | 1.0000 | 1.0000 | 7 | ['zschache2025'] | 1.0000 | 1.0000 |
| q515 | (15,14.6) | ['wpf2026'] | (15,14.6) | ['wpf2026'] | 1.0000 | 1.0000 | (15,14.6) | ['wpf2026'] | 1.0000 | 1.0000 |
| q529 | 1 | ['argerich2026'] | 1 | ['argerich2026'] | 1.0000 | 1.0000 | 1 | ['argerich2026'] | 1.0000 | 1.0000 |
| q541 | 8 | ['shen2024'] | 8 | ['shen2024'] | 1.0000 | 1.0000 | 8 | ['shen2024'] | 1.0000 | 1.0000 |
| q555 | 2 | ['samsi2024'] | 2 | ['samsi2024'] | 1.0000 | 1.0000 | 2 | ['samsi2024'] | 1.0000 | 1.0000 |
| q574 | 1 | ['patterson2021'] | 1 | ['patterson2021'] | 1.0000 | 1.0000 | 1 | ['patterson2021'] | 1.0000 | 1.0000 |

## 3. Logic Citation Mapping / provenance

Ở matched scorer, `parse_native_answer` lấy `ref_id` từ JSON do M1 sinh; `parse_ref_id_list` chấp nhận list, chuỗi list hoặc ID đơn, loại trùng theo thứ tự. `validate_and_ground_citations` chỉ giữ ID **được M1 cite** mà hợp lệ trong metadata và xuất hiện trong tập `visible_refs` trích từ request M1; URL/title được map từ `metadata.csv`. Các ID chỉ có trong evidence bổ sung không tự được thêm vào prediction. Nếu answer NA, D1/grounding blank `ref_id`, `ref_url`, `supporting_materials`. Không thấy cap số citation ở bước parse/grounding; các cap retrieval/packing/recovery giới hạn evidence, không phải số ref cuối.

B5/C2, RAFR visual, R_v2_tbl/child-descent và evidence bổ sung sau placement đều có thể cung cấp `[ref_id=...]` trong cùng context M1; nếu M1 cite ID đó, bước grounding xét như mọi visible document ID khác. `relocate_post_cue_evidence` chỉ chuyển block có source tag từ sau cue lên trước cue; không tạo citation. Child descent là một trigger trong selective recovery; `max_recovered_spans=3`, `recovery_byte_budget=4500` là giới hạn evidence của bước đó, không phải giới hạn citation. Bằng chứng source ID xuất hiện không chứng minh passage thực sự support claim; F1 scorer chỉ kiểm tra ID.

Hạn chế kỹ thuật: trong [submit_pipeline.py](../../repro/stage17/submit_pipeline.py), nhánh `if visible_refs and ...` không lọc theo visibility nếu set rỗng/None; không nên hiểu đây là fail-closed. Đây là audit của code, không thay đổi pipeline. Các ID cite được dedupe trước; `Score.py` cũng chuyển refs thành set.

## 4. Prompt M1 cuối và output schema

Dưới đây là **system message nguyên văn** của request CP q004 đã pin; user template được chép nguyên phần chỉ dẫn và câu q004, còn evidence ở giữa được thay bằng placeholder để file này không nhân bản toàn bộ corpus. Nội dung evidence thực tế thay đổi theo câu; ví dụ q004 có các block bổ sung sau phần chỉ dẫn JSON và trước `JSON Answer:`. Full effective request SHA-256 của ví dụ: `379a614afe380ecbec53b2249c14d3e3902da53be2c2007f0072621a1eafe3d9`. Model `deepseek/deepseek-v4.1-flash-1017`, temperature 0, reasoning effort medium, max_tokens 8192; wafer/us được pin, fallback false. Routing là metadata của request, không phải nội dung M1 đọc.

**System:**

```text
You must answer strictly based on the provided context snippets.
Do NOT use external knowledge or assumptions.
If the context does not clearly support an answer, you must output the literal string "is_blank" for both answer_value and ref_id.
The additional info JSON contains an "answer_unit" field indicating the unit for the final answer_value.
You MUST reason about this unit explicitly in your explanation (e.g., what the unit means and how it is applied or converted) and ensure answer_value is expressed in that unit with no unit name included.

Task serialization contract: Answer-field contract: answer_unit specifies a measurement unit only. If it is "is_blank", no unit applies: do not treat this as abstention or explain/convert a unit. Give a supported unitless answer in answer_value. Use answer_value="is_blank" only when the substantive answer is unsupported by the provided context.
```

**User — phần khung, với evidence được lược hiển thị:**

```text
You will be given a question and context snippets taken from documents.
You must follow these rules:
- Use only the provided context; do not rely on external knowledge.
- If the context does not clearly support an answer, use "is_blank".
- The additional info JSON contains an "answer_unit" field; you MUST interpret what this unit means and explain how you apply it in your reasoning.
- Express answer_value in that unit and do NOT include the unit name in answer_value.
- If the answer is a numeric range, format it as [lower,upper] using the requested unit.

Additional info (JSON): {"answer_unit": "multiplier"}

Question: The "five cars" training-emissions figure from 2019 was later shown to be a large overestimate for the search it described. Meta's reported emissions for training the Llama 3 model family are how many times larger than the basis of that estimate?

Context:
[... evidence gốc và các khối bổ sung, có source ID ...]

Return STRICT JSON with the following keys, in this order:
- explanation          (1–3 sentences explaining how the context supports the answer AND how you use the answer_unit; or "is_blank")
- answer               (short sentence in natural language)
- answer_value         (string with ONLY the numeric or categorical value in the requested unit, or "is_blank")
- ref_id               (list of document ids from the context used as evidence; or "is_blank")
[... các block bổ sung được Placement Correction chuyển lên đây nếu có ...]

JSON Answer:
```

Schema native theo prompt: `explanation` (1–3 câu hoặc `is_blank`), `answer` (câu ngắn), `answer_value` (chuỗi chỉ chứa giá trị theo unit hoặc `is_blank`), `ref_id` (list document ID từ context hoặc `is_blank`). Prompt yêu cầu evidence dùng để trả lời, **không ấn định một số citation tối đa**. `answer_unit`, `ref_url`, `supporting_materials` được serializer/grounding đưa vào submission, không nằm trong 4 key JSON M1 trên. D1 không đồng nhất với `Score.py` và không phải sửa số/rounding toàn cục.

## 5. Gold convention trong 60 câu phát triển

CSV `train_QA` có các cột `id`, `question`, `answer`, `answer_value`, `answer_unit`, `ref_id`, `ref_url`, `supporting_materials`, `explanation` và cờ evidence. Chỉ phân tích 60 ID đã lộ; các số sau **không** mô tả toàn bộ train_QA. Phân loại là heuristic theo hình dạng gold và tiền tố câu hỏi, không phải cột type chính thức:

- NA: 2 câu.
- boolean (1/0): 10 câu.
- category / văn bản: 7 câu.
- danh sách (a,b): 2 câu.
- range [a,b]: 10 câu.
- số scalar: 29 câu.

Số document ref gold (coi literal NA là 0 để thống kê con người; scorer vẫn xử lý literal như mô tả ở trên): 0 ref: 2 câu, 1 ref: 47 câu, 2 ref: 10 câu, 3 ref: 1 câu.

## 6. Raw M1 responses của matched 60 câu (120 response được chọn)

Mỗi ô dưới đây là `raw_content` nguyên văn đã lưu; `effective_sha` là request đầy đủ đã pin dùng cho phép so sánh, còn `response_sha` là SHA request thực sự sinh response. Hai SHA khác nhau là tái sử dụng tương thích có điều kiện, không phải exact-SHA. Một response có thể được dùng cho cả hai arm khi request giống nhau.

### q004

**B** — reuse `exact_pinned_sha`; effective_sha `82b7edd9e9ee020edf22cd6d2e7ee584175d8553bfa4c645da5c30d78636959a`; response_sha `82b7edd9e9ee020edf22cd6d2e7ee584175d8553bfa4c645da5c30d78636959a`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that Meta reported the Llama 3 family emitted 11,390 tons CO2e, which is 'over 40x' the 'five cars' estimate whose basis was 284 metric tons CO2e. The answer_unit is 'multiplier', so the answer is expressed as the ratio/factor 40, without including the unit name.",
  "answer": "Meta's reported Llama 3 family training emissions are over 40 times larger than the basis of the 'five cars' estimate.",
  "answer_value": "40",
  "ref_id": ["luccioni2025c"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `379a614afe380ecbec53b2249c14d3e3902da53be2c2007f0072621a1eafe3d9`; response_sha `379a614afe380ecbec53b2249c14d3e3902da53be2c2007f0072621a1eafe3d9`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The answer_unit is a multiplier, meaning a dimensionless ratio between Meta's Llama 3 training emissions and the basis of the 'five cars' estimate. The context directly states that Meta's Llama 3 family emitted 11,390 tons CO2e, or over 40x the 'five cars' estimate, so the multiplier is 40.",
  "answer": "Meta's reported Llama 3 family training emissions are over 40 times larger than the basis of the 'five cars' estimate.",
  "answer_value": "40",
  "ref_id": ["luccioni2025c"]
}
~~~~

### q008

**B** — reuse `exact_pinned_sha`; effective_sha `d262d819839d7a626ca086002786d82ddd2729017bf83e56d28dd9ba82e7efcf`; response_sha `d262d819839d7a626ca086002786d82ddd2729017bf83e56d28dd9ba82e7efcf`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that GPT-4o mini, despite being smaller, consumes slightly more energy per query than GPT-4o because it is deployed on less efficient A100 hardware; the table also shows higher per-query energy for GPT-4o mini at medium and long prompt sizes. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "False: GPT-4o mini does not consume less energy per query than GPT-4o; it consumes slightly more in the provided comparison.",
  "answer_value": "False",
  "ref_id": ["jegham2025"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `f88aad4e6574bf1d19ccfd37e549e007f4f11d6990666657606f1824dba18300`; response_sha `f88aad4e6574bf1d19ccfd37e549e007f4f11d6990666657606f1824dba18300`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that GPT-4o mini, despite being smaller, consumes slightly more energy per query than GPT-4o because it is deployed on less efficient A100 hardware. The table also shows higher per-query energy for GPT-4o mini at medium and long prompt sizes. The answer_unit is \"is_blank\", so no measurement unit applies; the answer is a categorical true/false value.",
  "answer": "False. GPT-4o mini does not consume less energy per query than GPT-4o; the context says it consumes slightly more.",
  "answer_value": "False",
  "ref_id": ["jegham2025"]
}
~~~~

### q009

**B** — reuse `exact_pinned_sha`; effective_sha `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48`; response_sha `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states GPT-3 training consumed 1.29 GWh of electricity, and it also provides a U.S. household benchmark: 70 billion kWh is comparable to about 6.7 million average U.S. households, implying roughly 10,447 kWh per household-year. Dividing 1.29 GWh by that annual household use gives about 123 household-years, so the answer_unit 'household-years' is applied by converting total training electricity into equivalent years of average U.S. household electricity consumption.",
  "answer": "Training GPT-3 consumes approximately 123 U.S. household-years of electricity.",
  "answer_value": "123",
  "ref_id": ["chen2025grid", "shehabi2024"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48`; response_sha `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states GPT-3 training consumed 1.29 GWh of electricity, and it also provides a U.S. household benchmark: 70 billion kWh is comparable to about 6.7 million average U.S. households, implying roughly 10,447 kWh per household-year. Dividing 1.29 GWh by that annual household use gives about 123 household-years, so the answer_unit 'household-years' is applied by converting total training electricity into equivalent years of average U.S. household electricity consumption.",
  "answer": "Training GPT-3 consumes approximately 123 U.S. household-years of electricity.",
  "answer_value": "123",
  "ref_id": ["chen2025grid", "shehabi2024"]
}
~~~~

### q015

**B** — reuse `exact_pinned_sha`; effective_sha `653692ca454bd5633e68d90c23898a6897ad127d6ea396e87aaa015961ab75b9`; response_sha `653692ca454bd5633e68d90c23898a6897ad127d6ea396e87aaa015961ab75b9`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that up to 40 million Great Lakes Basin residents rely on the Lakes for their drinking water. The answer_unit is people, so the value is expressed as a count of residents, 40,000,000, without including the unit name in answer_value.",
  "answer": "Up to 40 million Great Lakes Basin residents rely on the Lakes for drinking water.",
  "answer_value": "40000000",
  "ref_id": ["agl2025"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `653692ca454bd5633e68d90c23898a6897ad127d6ea396e87aaa015961ab75b9`; response_sha `653692ca454bd5633e68d90c23898a6897ad127d6ea396e87aaa015961ab75b9`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that up to 40 million Great Lakes Basin residents rely on the Lakes for their drinking water. The answer_unit is people, so the value is expressed as a count of residents, 40,000,000, without including the unit name in answer_value.",
  "answer": "Up to 40 million Great Lakes Basin residents rely on the Lakes for drinking water.",
  "answer_value": "40000000",
  "ref_id": ["agl2025"]
}
~~~~

### q023

**B** — reuse `exact_pinned_sha`; effective_sha `69465ec7d75d7222295e6c9753a0e85d6ca4af2370ffc458aaa78ddefd9d4082`; response_sha `69465ec7d75d7222295e6c9753a0e85d6ca4af2370ffc458aaa78ddefd9d4082`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the most efficient task-specific models emit 0.3g CO2eq per 1,000 inferences for extractive question answering on SciQ, while multi-purpose models emit 10g for the same task. The answer_unit is a multiplier, so I compute the ratio 10 / 0.3 = 33.33, meaning emissions increase by a factor of about 33.33.",
  "answer": "Emissions per 1,000 inferences increase by a factor of about 33.33.",
  "answer_value": "33.33",
  "ref_id": ["luccioni2024"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `69465ec7d75d7222295e6c9753a0e85d6ca4af2370ffc458aaa78ddefd9d4082`; response_sha `69465ec7d75d7222295e6c9753a0e85d6ca4af2370ffc458aaa78ddefd9d4082`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the most efficient task-specific models emit 0.3g CO2eq per 1,000 inferences for extractive question answering on SciQ, while multi-purpose models emit 10g for the same task. The answer_unit is a multiplier, so I compute the ratio 10 / 0.3 = 33.33, meaning emissions increase by a factor of about 33.33.",
  "answer": "Emissions per 1,000 inferences increase by a factor of about 33.33.",
  "answer_value": "33.33",
  "ref_id": ["luccioni2024"]
}
~~~~

### q025

**B** — reuse `exact_pinned_sha`; effective_sha `c76705178f8fda6a0934a1a7a8fa2b70d0ba5178589ec4323059fa2a214f26ec`; response_sha `c76705178f8fda6a0934a1a7a8fa2b70d0ba5178589ec4323059fa2a214f26ec`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that in 2020 Amazon, Microsoft, Meta, and Google alone accounted for almost 30% of all PPAs purchased by corporations worldwide. The answer_unit is percent, so the value is expressed as a percentage without including the unit name.",
  "answer": "They accounted for almost 30% of all corporate PPAs worldwide in 2020.",
  "answer_value": "30",
  "ref_id": ["luccioni2025a", "wu2021b"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `c76705178f8fda6a0934a1a7a8fa2b70d0ba5178589ec4323059fa2a214f26ec`; response_sha `c76705178f8fda6a0934a1a7a8fa2b70d0ba5178589ec4323059fa2a214f26ec`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that in 2020 Amazon, Microsoft, Meta, and Google alone accounted for almost 30% of all PPAs purchased by corporations worldwide. The answer_unit is percent, so the value is expressed as a percentage without including the unit name.",
  "answer": "They accounted for almost 30% of all corporate PPAs worldwide in 2020.",
  "answer_value": "30",
  "ref_id": ["luccioni2025a", "wu2021b"]
}
~~~~

### q027

**B** — reuse `exact_pinned_sha`; effective_sha `d483c6bf584a1c34af3728eee55024e9253ab076024ed2ebce05813714534e6c`; response_sha `d483c6bf584a1c34af3728eee55024e9253ab076024ed2ebce05813714534e6c`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context's Table 3 shows that among multi-purpose models, Flan-T5-XXL has the largest parameter count (11B) but emits 11.48 g CO2eq per 1,000 inferences, while the smaller BLOOMz-7B emits 14.46 g. Thus the largest model does not emit the most. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "False: the largest multi-purpose model by parameter count does not emit the most carbon per 1,000 inferences.",
  "answer_value": "False",
  "ref_id": ["luccioni2024"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `d483c6bf584a1c34af3728eee55024e9253ab076024ed2ebce05813714534e6c`; response_sha `d483c6bf584a1c34af3728eee55024e9253ab076024ed2ebce05813714534e6c`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context's Table 3 shows that among multi-purpose models, Flan-T5-XXL has the largest parameter count (11B) but emits 11.48 g CO2eq per 1,000 inferences, while the smaller BLOOMz-7B emits 14.46 g. Thus the largest model does not emit the most. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "False: the largest multi-purpose model by parameter count does not emit the most carbon per 1,000 inferences.",
  "answer_value": "False",
  "ref_id": ["luccioni2024"]
}
~~~~

### q029

**B** — reuse `exact_pinned_sha`; effective_sha `8bbab3ddae853dd4c255e0204c6c6240339f81d2291ce5a8aa01c93320e7af4a`; response_sha `8bbab3ddae853dd4c255e0204c6c6240339f81d2291ce5a8aa01c93320e7af4a`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context reports U.S. electricity generation water consumption as high as 1.8 L/kWh and AWS data center WUE as 0.18 L/kWh. Dividing 1.8 by 0.18 gives 10, so the off-site electricity water use is 10 times the on-site data center water use; the requested unit is a dimensionless multiplier, so answer_value is expressed as 10 without a unit name.",
  "answer": "The electricity consumes about 10 times more water off-site than the AWS data center uses on-site.",
  "answer_value": "10",
  "ref_id": ["talukder2026", "amazon2023"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `998e40b3d921fde08db6f8d54a6d9c0d086384b73a6da50a57a2f838fa8c80b9`; response_sha `998e40b3d921fde08db6f8d54a6d9c0d086384b73a6da50a57a2f838fa8c80b9`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context reports U.S. electricity generation water consumption as up to 1.8 L/kWh (excluding hydroelectricity) and Amazon reports an AWS data center WUE of 0.18 L/kWh. Dividing 1.8 by 0.18 gives 10, so the off-site electricity water consumption is 10 times the on-site data center water use; the requested unit is a dimensionless multiplier.",
  "answer": "The electricity consumes about 10 times more water off-site than the AWS data center uses on-site.",
  "answer_value": "10",
  "ref_id": ["talukder2026", "amazon2023"]
}
~~~~

### q032

**B** — reuse `exact_pinned_sha`; effective_sha `5ca25a2a0f2e5a1aa148f145e4e7451acdfe5369e9a6d60936a286abb77f3208`; response_sha `5ca25a2a0f2e5a1aa148f145e4e7451acdfe5369e9a6d60936a286abb77f3208`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that GPT-3 consumes a 500 mL bottle of water for roughly 10–50 medium-length responses, depending on deployment time and location. The answer_unit is \"responses\", so the value is expressed as a count range of medium-length GPT-3 completions per 500 mL bottle, with no unit name included in answer_value.",
  "answer": "A single 500 mL bottle of water could support roughly 10 to 50 medium-length GPT-3 responses.",
  "answer_value": "[10,50]",
  "ref_id": ["li2025b"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `5ca25a2a0f2e5a1aa148f145e4e7451acdfe5369e9a6d60936a286abb77f3208`; response_sha `5ca25a2a0f2e5a1aa148f145e4e7451acdfe5369e9a6d60936a286abb77f3208`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that GPT-3 consumes a 500 mL bottle of water for roughly 10–50 medium-length responses, depending on deployment time and location. The answer_unit is \"responses\", so the value is expressed as a count range of medium-length GPT-3 completions per 500 mL bottle, with no unit name included in answer_value.",
  "answer": "A single 500 mL bottle of water could support roughly 10 to 50 medium-length GPT-3 responses.",
  "answer_value": "[10,50]",
  "ref_id": ["li2025b"]
}
~~~~

### q052

**B** — reuse `exact_pinned_sha`; effective_sha `8b860f41e9f936aff6a1035ad76f3abad5dcc2604800b633cc23b8dac15fcf61`; response_sha `8b860f41e9f936aff6a1035ad76f3abad5dcc2604800b633cc23b8dac15fcf61`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context from Luccioni et al. states that image generation is the most energy-intensive task and reports its mean consumption as 2.9 kWh per 1,000 inferences; Table 2 gives the corresponding mean as 2.907 kWh. The answer_unit is kWh, which applies directly to this per-1,000-inference energy value, so no conversion is needed.",
  "answer": "The top of the reported task range is image generation at 2.9 kWh per 1,000 inferences.",
  "answer_value": "2.9",
  "ref_id": ["luccioni2024"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `85261481664772d42fac6da30e4a66f94f9886c709f323dce200b90a29162206`; response_sha `85261481664772d42fac6da30e4a66f94f9886c709f323dce200b90a29162206`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that image generation is the most energy-intensive task, with a mean consumption of 2.9 kWh per 1,000 inferences, and Table 2 reports the mean as 2.907 kWh. The answer_unit is kWh, so the value is expressed in kWh per 1,000 inferences without including the unit name in answer_value.",
  "answer": "The average energy consumption at the top of the reported task range, reached by image generation, is 2.907 kWh per 1,000 inferences.",
  "answer_value": "2.907",
  "ref_id": ["luccioni2024"]
}
~~~~

### q056

**B** — reuse `exact_pinned_sha`; effective_sha `50a6fa5851abcf225929d53d4509f94f50607022a7cfa739cde57c5c64be573e`; response_sha `50a6fa5851abcf225929d53d4509f94f50607022a7cfa739cde57c5c64be573e`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that isolating component or accelerator power is insufficient and fails to capture dynamic system-level interactions, while system-level measurement provides a more comprehensive and realistic view. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "True: whole-system power measurement captures consumption that accelerator-only measurement leaves out.",
  "answer_value": "True",
  "ref_id": ["mlperfpower2024", "tokenpowerbench2025"]
}
~~~~

**CP** — reuse `exact_pinned_sha`; effective_sha `50a6fa5851abcf225929d53d4509f94f50607022a7cfa739cde57c5c64be573e`; response_sha `50a6fa5851abcf225929d53d4509f94f50607022a7cfa739cde57c5c64be573e`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that isolating component or accelerator power is insufficient and fails to capture dynamic system-level interactions, while system-level measurement provides a more comprehensive and realistic view. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "True: whole-system power measurement captures consumption that accelerator-only measurement leaves out.",
  "answer_value": "True",
  "ref_id": ["mlperfpower2024", "tokenpowerbench2025"]
}
~~~~

### q057

**B** — reuse `conditional_wafer_compatible`; effective_sha `20d0ca410e9c1b98cbd4acc5ff945d0b841c1d6a778e010a226739dc33000302`; response_sha `6da75bd16c1bda0b4ea002f05c47853e77bb6c806d4b1315dfd1122da26fa249`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context shows request energy is decomposed into prefill and decode components, and that prompt prefill and generated-output decoding have different energy behavior; a single aggregate per-request figure would not separate those drivers. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical True/False.",
  "answer": "False: a single per-request energy figure is not enough to distinguish whether long prompts or long generated answers dominate the energy bill.",
  "answer_value": "False",
  "ref_id": ["tokens2watthours2026", "caravaca2025", "husom2024"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `20d0ca410e9c1b98cbd4acc5ff945d0b841c1d6a778e010a226739dc33000302`; response_sha `6da75bd16c1bda0b4ea002f05c47853e77bb6c806d4b1315dfd1122da26fa249`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context shows request energy is decomposed into prefill and decode components, and that prompt prefill and generated-output decoding have different energy behavior; a single aggregate per-request figure would not separate those drivers. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical True/False.",
  "answer": "False: a single per-request energy figure is not enough to distinguish whether long prompts or long generated answers dominate the energy bill.",
  "answer_value": "False",
  "ref_id": ["tokens2watthours2026", "caravaca2025", "husom2024"]
}
~~~~

### q061

**B** — reuse `conditional_wafer_compatible`; effective_sha `94d504822a9b7bf5a0a98e80318167de007ecbdac967695b6211198a4674a0b5`; response_sha `8b3c6ae107604742b4d83299c45b21a21dce1d5db414195e16dd7b1655aa0487`; source `outputs/research/post_oracle_rv2_s_20261127/rv2_matched_screening_20261127/RV2_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context provides 2023 PUE figures for data centers generally (e.g., global average 1.43 or 1.58 depending on source) and for hyperscale/colocation/enterprise categories, but it does not clearly report a global average PUE specifically for AI-dedicated data centers in 2023. Because the requested PUE value for that specific facility class is not supported, the answer is blank; no PUE unit can be applied to an unsupported value.",
  "answer": "is_blank",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `e92d8ac378b685044303febabd823681e10ccb2a33a0e3ec10f2c23c4618a552`; response_sha `2fc29084c04c429550fe6c90f09dc0cd8cf207aebeba609685aec87293700409`; source `outputs/research/post_oracle_placement_20261127/factorial_fresh_responses.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The requested unit is PUE, a ratio of total facility electricity to IT electricity, but the context does not provide a global average PUE specifically for AI-dedicated data centers in 2023. Available 2023 PUE figures refer to all data centers or to hyperscale/colocation facilities, not AI-dedicated data centers, so the substantive answer is unsupported.",
  "answer": "The context does not provide a global average PUE specifically for AI-dedicated data centers in 2023.",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

### q086

**B** — reuse `conditional_wafer_compatible`; effective_sha `6731f7d8e73c7b6b114b5378cf1109b929de313bc2e8c990770ed2deeb341cbc`; response_sha `808038cf837b796da73711d78135639fe4093798a17f51d96592b755056b3734`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context shows data center power capacity varies widely, from 0.04 to 325 MW in one sample, and new data centers may require 100 to 1000 MW. This does not support the claim that most data centers use roughly comparable amounts of power. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "False; data center power use varies widely, so most are not roughly comparable.",
  "answer_value": "False",
  "ref_id": ["guidiburden2024", "gao2025"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `6731f7d8e73c7b6b114b5378cf1109b929de313bc2e8c990770ed2deeb341cbc`; response_sha `808038cf837b796da73711d78135639fe4093798a17f51d96592b755056b3734`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context shows data center power capacity varies widely, from 0.04 to 325 MW in one sample, and new data centers may require 100 to 1000 MW. This does not support the claim that most data centers use roughly comparable amounts of power. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "False; data center power use varies widely, so most are not roughly comparable.",
  "answer_value": "False",
  "ref_id": ["guidiburden2024", "gao2025"]
}
~~~~

### q097

**B** — reuse `conditional_wafer_compatible`; effective_sha `d38605ec9447535e8006712a0a2acfc38318239bd27b5aa3ac6010f58a001d1f`; response_sha `b726ae71df21cf404660fe260f6adfbe0a436e1af2b7f3278b22e44f53274b2c`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that under the average attribution method, the total public health cost of U.S. data centers in 2023 was about $5.6 billion, and Table 1 lists the average health cost as 5.6 (4.2, 7.0) billion dollars. The answer_unit is USD, so I convert $5.6 billion to 5,600,000,000 USD and report the numeric value without the unit name.",
  "answer": "The total public health cost was about $5.6 billion under the average attribution method.",
  "answer_value": "5600000000",
  "ref_id": ["han2024"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `a7e9c7cca5fba07882f582e85e05ec06094bb64fe1ee72a82b8970bba46c82e5`; response_sha `2a6e406bd1da2f747b714bad0b2848a973ef9fe2b21a7504db3933f7ed4cdcf6`; source `outputs/research/post_oracle_placement_20261127/factorial_fresh_responses.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that under the average attribution method, U.S. data centers had a total public health cost of about $5.6 billion in 2023, and Table 1 lists the average health cost as 5.6 (4.2, 7.0) billion dollars. Since the answer_unit is USD, I express the $5.6 billion figure in dollars as 5,600,000,000 without including the unit name.",
  "answer": "The total public health cost of U.S. data centers in 2023 under the average attribution method was about $5.6 billion.",
  "answer_value": "5600000000",
  "ref_id": ["han2024"]
}
~~~~

### q104

**B** — reuse `conditional_wafer_compatible`; effective_sha `127739a8949df8cd3e7bf8ad5c28dcdcf176e3a2c2f061bb8ae67b69bc88d9e0`; response_sha `6df4816112cf9f37def18b5f70d14de4e233208c886e9cb8d301101135a152e3`; source `outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_RESPONSES.jsonl`; finish `stop`.

~~~~text
{"explanation":"The khan2025 table reports Mistral-small CO2 emissions of 0.020 kg before optimization and 0.015 kg after optimization for the financial sentiment classification task. The requested unit is a multiplier, so I compute the before-to-after ratio: 0.020 / 0.015 = 1.333..., meaning emissions decreased by a factor of about 1.33.","answer":"Mistral-small's emissions decreased by a factor of about 1.33 after optimization.","answer_value":"1.33","ref_id":["khan2025"]}
~~~~

**CP** — reuse `fresh_required`; effective_sha `3e8703650479e8c708075f0af2c7666c4e2c3c1d7908c6b8d54350fb85b69c2d`; response_sha `3e8703650479e8c708075f0af2c7666c4e2c3c1d7908c6b8d54350fb85b69c2d`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The khan2025 table reports Mistral-small CO2 emissions as 0.020 kg before optimization and 0.015 kg after optimization for the financial sentiment classification task. The answer_unit is 'multiplier', so I compute the decrease factor as the before/after ratio: 0.020 / 0.015 = 1.333..., meaning emissions were reduced by a factor of about 1.33.",
  "answer": "Mistral-small's emissions decreased by a factor of about 1.33 after optimization.",
  "answer_value": "1.33",
  "ref_id": ["khan2025"]
}
~~~~

### q108

**B** — reuse `conditional_wafer_compatible`; effective_sha `1e5bc1bb72dcec607a85105956118e247a3081a804fdbbf212057436104c34c5`; response_sha `2c307bdb645143e9a1b86910acb75cb8f8fff1a510fd26fcc4e5d30d8d44516a`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that manufacturing carbon cost accounts for 74% of the total footprint of client devices. The answer_unit is percent, so the value is expressed as 74 without including the unit name.",
  "answer": "Manufacturing accounts for 74% of a client device's total carbon footprint.",
  "answer_value": "74",
  "ref_id": ["wu2021a"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `7238caf349f545cfc924e7479855ff3d6388a15aa985555cf90c5d2aa45f9b74`; response_sha `7238caf349f545cfc924e7479855ff3d6388a15aa985555cf90c5d2aa45f9b74`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that manufacturing carbon cost accounts for 74% of the total footprint of client devices. The answer_unit is percent, so the numeric value is expressed as 74 without including the unit name.",
  "answer": "Manufacturing accounts for 74% of a client device's total carbon footprint.",
  "answer_value": "74",
  "ref_id": ["wu2021a"]
}
~~~~

### q112

**B** — reuse `conditional_wafer_compatible`; effective_sha `47dcff28cae96fc444fd5e03e04a93e9370e3f56c05cff86b33e309488537236`; response_sha `e957c3dfe79623843416acf46a3adcd14c26d7f9d393b78ecf7f22fa66447499`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The provided context discusses AI energy use, data centers, and carbon emissions, but it does not contain any information about an elephant's weight. The answer_unit is lbs, which would be the unit for a weight measurement, but no supported value is present in the context.",
  "answer": "The context does not provide an elephant's weight.",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `47dcff28cae96fc444fd5e03e04a93e9370e3f56c05cff86b33e309488537236`; response_sha `e957c3dfe79623843416acf46a3adcd14c26d7f9d393b78ecf7f22fa66447499`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The provided context discusses AI energy use, data centers, and carbon emissions, but it does not contain any information about an elephant's weight. The answer_unit is lbs, which would be the unit for a weight measurement, but no supported value is present in the context.",
  "answer": "The context does not provide an elephant's weight.",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

### q134

**B** — reuse `conditional_wafer_compatible`; effective_sha `63b1483b5a2606997ed04823b1f4b4d687123fd8c6aa1d800d71dbdb07af2dfb`; response_sha `ad7dfa094fdd6d8c581913bc366193ae9faf5603dac0a212d22157bc5e89184e`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The independent analysis estimates that full AI augmentation raises search energy demand by 60–70×, while the popular claim is 10×. The answer_unit is a multiplier, so I compute the ratio of the independent estimate to the popular claim: 60–70 divided by 10 gives 6–7.",
  "answer": "The independent estimate is 6 to 7 times as large as the popular ten-times claim.",
  "answer_value": "[6,7]",
  "ref_id": ["vanderbauwhede2024", "luccioni2025c"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `1896d0f74bbb6b90fb178c32baa161f46671f2a088d9e46a5b3b0802885cda10`; response_sha `1896d0f74bbb6b90fb178c32baa161f46671f2a088d9e46a5b3b0802885cda10`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The independent analysis estimates that full AI augmentation of search would increase energy demand by 60–70×, while the popular claim is that an AI chat query uses about 10× the energy of a conventional search. The answer_unit is a multiplier, so I compute the ratio of the independent estimate to the popular claim: 60/10 to 70/10, giving 6 to 7.",
  "answer": "The independent estimate is 6 to 7 times larger than the popular ten-times claim.",
  "answer_value": "[6,7]",
  "ref_id": ["vanderbauwhede2024", "luccioni2025c"]
}
~~~~

### q137

**B** — reuse `conditional_wafer_compatible`; effective_sha `f1da085e08930d7f1626cd41eee5b9e8db11e042abcb5645b3cd4d8d3230f02a`; response_sha `169f948dcfd11568c28c365c7d54822417173099186e79056e3eacd1048d4c30`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context gives U.S. average electricity water withdrawal as about 43.8 L/kWh and water consumption as about 3.1 L/kWh. The requested unit is a multiplier, so I compute the dimensionless ratio 43.8 / 3.1 ≈ 14.1, meaning withdrawal is about 14 times consumption.",
  "answer": "Average water withdrawn per kWh is about 14 times larger than average water consumed per kWh.",
  "answer_value": "14",
  "ref_id": ["li2025b"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `85300c33473f98fd147008186a4817f0afb22734f485af180265bd9b523f610a`; response_sha `85300c33473f98fd147008186a4817f0afb22734f485af180265bd9b523f610a`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states U.S. national average electricity water withdrawal is about 43.8 L/kWh and water consumption is about 3.1 L/kWh. Dividing withdrawal by consumption gives about 14.1; the answer_unit is a multiplier, so the result is a dimensionless ratio expressed without units.",
  "answer": "Average water withdrawal per kWh is about 14.1 times larger than average water consumption per kWh for U.S. electricity generation.",
  "answer_value": "14.1",
  "ref_id": ["li2025b"]
}
~~~~

### q138

**B** — reuse `conditional_wafer_compatible`; effective_sha `87220edc6369b69332461e3e6c3ffae14946e4b001daaf97da1ab96586c9384f`; response_sha `3c8c2beffe3403dfec62c6afdc66eb15482e6d4779b17973e56a108555edb426`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that a closed-loop cooling system can have zero on-site water use, while the remaining water footprint is off-site water consumed in the power system that generates electricity. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is a unitless noun phrase.",
  "answer": "The remaining water footprint comes mostly from water consumed in electricity generation.",
  "answer_value": "electricity generation",
  "ref_id": ["morrison2025", "guidi2026", "li2025b"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `87220edc6369b69332461e3e6c3ffae14946e4b001daaf97da1ab96586c9384f`; response_sha `3c8c2beffe3403dfec62c6afdc66eb15482e6d4779b17973e56a108555edb426`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that a closed-loop cooling system can have zero on-site water use, while the remaining water footprint is off-site water consumed in the power system that generates electricity. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is a unitless noun phrase.",
  "answer": "The remaining water footprint comes mostly from water consumed in electricity generation.",
  "answer_value": "electricity generation",
  "ref_id": ["morrison2025", "guidi2026", "li2025b"]
}
~~~~

### q149

**B** — reuse `conditional_wafer_compatible`; effective_sha `cb61cbb4176f9b6ad9fdf1a7bb9f82658bf9c718b6a1b35d1af72691bf9cc01e`; response_sha `cee599e1c8f801bd7424412545bbbf8af01537054a970c6f959d8278e79f0ff1`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states the widely repeated estimate is approximately 3 Wh per ChatGPT request, while the benchmark reports a short GPT-4o query at 0.42 Wh. The requested answer_unit is 'multiplier', meaning a dimensionless ratio; dividing 3 Wh by 0.42 Wh cancels the Wh units and gives the multiplier.",
  "answer": "The widely repeated 3 Wh estimate is about 7.14 times larger than the benchmarked 0.42 Wh short GPT-4o query.",
  "answer_value": "7.14",
  "ref_id": ["luccioni2025c", "jegham2025"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `050ab9aad0bae2185d6b0989b4058cdbf72621fde35c26b3e9381d2169f3fa6a`; response_sha `050ab9aad0bae2185d6b0989b4058cdbf72621fde35c26b3e9381d2169f3fa6a`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states the widely repeated estimate is approximately 3 Wh per ChatGPT request, while the benchmark reports a short GPT-4o query at 0.42 Wh. The answer_unit is 'multiplier', meaning a dimensionless ratio; dividing 3 Wh by 0.42 Wh cancels the Wh units and gives about 7.14.",
  "answer": "The widely repeated 3 Wh figure is about 7.14 times larger than the benchmarked 0.42 Wh short GPT-4o query.",
  "answer_value": "7.14",
  "ref_id": ["luccioni2025c", "jegham2025"]
}
~~~~

### q150

**B** — reuse `conditional_wafer_compatible`; effective_sha `40d3d9bc2fcde5268f16553a937bc870e688ce048cfeb0aa98b2600ea61d6bb3`; response_sha `cc2f08b03d16505e7f9a2c672ccff29b061909a8b6a3e0cfca833158db49a36c`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context gives GPT-4o's projected 2025 inference energy as 391,509–463,269 MWh/year and GPT-3's training energy as 1,287 MWh. Dividing the GPT-4o values by 1,287 MWh cancels the energy units, so the answer_unit 'multiplier' is a dimensionless ratio: about 304× to 360×.",
  "answer": "GPT-4o's projected 2025 inference energy is roughly 304 to 360 times GPT-3's training energy.",
  "answer_value": "[304,360]",
  "ref_id": ["jegham2025", "hybridcluster2024"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `4dd0eca1bbc8503274d64b10f6b6b00ad4bfc06a95d51d6236be75d5a5ddf56a`; response_sha `4dd0eca1bbc8503274d64b10f6b6b00ad4bfc06a95d51d6236be75d5a5ddf56a`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context gives GPT-4o's projected 2025 inference energy as 391,509–463,269 MWh/year and GPT-3's training energy as 1,287 MWh. The answer_unit is a multiplier, so I compute the dimensionless ratio by dividing GPT-4o annual inference energy by GPT-3 training energy, yielding about 304–360 times.",
  "answer": "GPT-4o's projected 2025 inference energy is roughly 304 to 360 times the energy used to train GPT-3.",
  "answer_value": "[304,360]",
  "ref_id": ["jegham2025", "hybridcluster2024"]
}
~~~~

### q153

**B** — reuse `conditional_wafer_compatible`; effective_sha `e094aa1bc475e9dcbd5a5f2a045e04bc690ed1cadf0ae73da4da8477eef84763`; response_sha `7dd8159af288bc0f4512cfc6c19229bc6c8b5c993ff1dcc01f645cee699941f8`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that for AI-driven emissions reductions to match total data centre emissions in the Base Case, existing AI applications would need to be scaled up to around 15% of other light industries. The answer_unit is percent, so the value is expressed as 15 without including the unit name.",
  "answer": "Roughly 15% of other light industries.",
  "answer_value": "15",
  "ref_id": ["iea2025"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `e094aa1bc475e9dcbd5a5f2a045e04bc690ed1cadf0ae73da4da8477eef84763`; response_sha `7dd8159af288bc0f4512cfc6c19229bc6c8b5c993ff1dcc01f645cee699941f8`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that for AI-driven emissions reductions to match total data centre emissions in the Base Case, existing AI applications would need to be scaled up to around 15% of other light industries. The answer_unit is percent, so the value is expressed as 15 without including the unit name.",
  "answer": "Roughly 15% of other light industries.",
  "answer_value": "15",
  "ref_id": ["iea2025"]
}
~~~~

### q156

**B** — reuse `conditional_wafer_compatible`; effective_sha `d922e78e070a5c57aeadd5b3138fa34d2b8279546716a188a24b41835c0f0890`; response_sha `e800d30fdb5b3f3fe9505e555e38010ee8b7345e97f8d5503b4c58649a63febc`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The global-average PUE overhead is given as 1.59, while the measured PUE for the datacenter where GPT-3 was trained is 1.10. The requested unit is a multiplier, so I divide 1.59 by 1.10, giving about 1.45 times larger.",
  "answer": "The global-average PUE figure is about 1.45 times larger than the measured GPT-3 datacenter PUE.",
  "answer_value": "1.45",
  "ref_id": ["dodge2022", "patterson2021"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `01d9c26da2c2d8d7620580b60ade92c7a380d6e6fe0f7ecbb08a2b1373137c81`; response_sha `01d9c26da2c2d8d7620580b60ade92c7a380d6e6fe0f7ecbb08a2b1373137c81`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context gives a global-average PUE of 1.59 and reports the GPT-3 training datacenter PUE as 1.10. Since PUE is a dimensionless overhead multiplier, the requested factor is 1.59 / 1.10 = 1.45.",
  "answer": "The global-average PUE is about 1.45 times the measured GPT-3 datacenter PUE.",
  "answer_value": "1.45",
  "ref_id": ["dodge2022", "patterson2021"]
}
~~~~

### q171

**B** — reuse `conditional_wafer_compatible`; effective_sha `e2cb1a7d9b29165f51232338db1842dd33572fd39f6a13e2663fa03fe788830b`; response_sha `62c03f45bdeddd33d9ebc610758af2738070ae1bfc42f34940d4869f83932ff9`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that, at minimum, every Great Lakes state requires any person with the capacity to withdraw 100,000 gallons per day or more to register with the state. The answer_unit is gallons per day, so the threshold is expressed as 100000 without including the unit name in answer_value.",
  "answer": "A water user must register with the state above a daily withdrawal capacity of 100,000 gallons per day.",
  "answer_value": "100000",
  "ref_id": ["agl2025", "glc2025"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4`; response_sha `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that, at minimum, every Great Lakes state requires any person with the capacity to withdraw 100,000 gallons per day or more to register with the state. The answer_unit is gallons per day, so the threshold is expressed as 100000 in that unit.",
  "answer": "A water user must register with the state above a daily withdrawal capacity of 100,000 gallons per day.",
  "answer_value": "100000",
  "ref_id": ["agl2025", "glc2025"]
}
~~~~

### q175

**B** — reuse `conditional_wafer_compatible`; effective_sha `54ea50d6e39abfcd139de6ade071766dfa42182cce639554071ef930ade7ebea`; response_sha `861a004d100d95f06b28226923041e87dcd44e258a473274d42eb8c784032a39`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the Switch Transformer has 1500B parameters and that only 0.1% are activated per token; Table 4 also lists 0.10% for the Switch Transformer. The requested unit is percent, so the value is expressed directly as a percentage without including the unit name.",
  "answer": "The Switch Transformer activates 0.10% of its 1500 billion parameters per token.",
  "answer_value": "0.10",
  "ref_id": ["patterson2021"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `54ea50d6e39abfcd139de6ade071766dfa42182cce639554071ef930ade7ebea`; response_sha `861a004d100d95f06b28226923041e87dcd44e258a473274d42eb8c784032a39`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the Switch Transformer has 1500B parameters and that only 0.1% are activated per token; Table 4 also lists 0.10% for the Switch Transformer. The requested unit is percent, so the value is expressed directly as a percentage without including the unit name.",
  "answer": "The Switch Transformer activates 0.10% of its 1500 billion parameters per token.",
  "answer_value": "0.10",
  "ref_id": ["patterson2021"]
}
~~~~

### q176

**B** — reuse `conditional_wafer_compatible`; effective_sha `6c638a5b59c95a06d58234f72bc152d849bdc874678fdab6c5868eaaa819014f`; response_sha `7b25553add782e3933f8ed493953f17d2f7f15fea098faa0c82d717bdfd85f8d`; source `outputs/research/stage18f2_20261127/STAGE18F2_RESPONSES_12Q.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The IEA context states that a lack of transparency and data makes it hard to estimate energy consumption for AI as a whole and for users and companies to make informed energy-efficiency choices. Since answer_unit is \"is_blank\", no measurement unit applies, so the answer is given as a unitless qualitative value.",
  "answer": "Limited energy-reporting data weakens the ability to estimate AI energy consumption and to make informed energy-efficiency choices.",
  "answer_value": "estimation of AI energy consumption and informed energy-efficiency choices",
  "ref_id": ["iea2025"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a`; response_sha `457378d635af27062e8dd68d27416e93d5a2e4a1c1a2af1a646ba1e8c364fa9c`; source `outputs/research/post_oracle_placement_20261127/factorial_fresh_responses.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that limited availability of energy-reporting data reduces transparency and accountability, thereby weakening public oversight and market responses. The answer_unit is \"is_blank\", so no measurement unit applies; the answer is a categorical description rather than a numeric value.",
  "answer": "Limited availability of energy-reporting data weakens transparency and accountability, and the potential for public oversight and market responses.",
  "answer_value": "transparency and accountability",
  "ref_id": ["ebert2024"]
}
~~~~

### q183

**B** — reuse `conditional_wafer_compatible`; effective_sha `95de93444f0287b3cef44bdf8cd229499ca65cc2a08c5f25597d61da151bf720`; response_sha `5d2f2e73ca693a2b42e6b77f27091ff671c9652dd6ca7df7a07801334e1a45dd`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context reports image generation mean energy consumption as 2.907 kWh per 1,000 queries in Table 2, and also summarizes it as 2.9 kWh. The answer_unit is kWh, so the value is expressed directly in kWh without including the unit name.",
  "answer": "The average energy consumption for 1,000 image generation inferences is 2.907 kWh.",
  "answer_value": "2.907",
  "ref_id": ["luccioni2024"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `98e7238f6fb48099ad18b1b444eec8b9eb594e9c6fd6220b1434bc91ee262896`; response_sha `98e7238f6fb48099ad18b1b444eec8b9eb594e9c6fd6220b1434bc91ee262896`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that image generation has a mean energy consumption of 2.9 kWh per 1,000 inferences, and the table reports a mean of 2.907 kWh for image generation per 1,000 queries. The requested answer_unit is kWh, which is the unit already used for this per-1,000-inference average, so no conversion is needed.",
  "answer": "The average energy consumption for 1,000 image generation inferences is about 2.9 kWh.",
  "answer_value": "2.9",
  "ref_id": ["luccioni2024"]
}
~~~~

### q189

**B** — reuse `conditional_wafer_compatible`; effective_sha `c00bc3ecd7d344ddc39eeafca84681792f484e5a9322e5798d6f1c4e76c0d9a7`; response_sha `5634501a28d62903a94c85153d754abed9a298cde1087fb2cdf6677f2c0ddc8e`; source `outputs/research/post_oracle_rv2_s_20261127/rv2_matched_screening_20261127/RV2_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context from patterson2021 includes a table row labeled “Datacenter PUE (Latest quarter 2020)” with a “Datacenter US Average” column value of 1.59. PUE is a dimensionless efficiency ratio, so the answer_value is expressed directly as 1.59 in PUE units without including the unit name.",
  "answer": "The US national datacenter average PUE in 2020 was 1.59.",
  "answer_value": "1.59",
  "ref_id": ["patterson2021"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `13efbaa93dbbd861cae59d9af91114523babfec5a5c02e24a0c32ea3445afc20`; response_sha `eb38cab95c4fcd31d7e3c4d6e9e0cc54603425065a5155d1a559e2a6912aa7b3`; source `outputs/research/post_oracle_placement_20261127/factorial_fresh_responses.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context from patterson2021 lists a row for “Datacenter PUE (Latest quarter 2020)” under the “Datacenter US Average” column with value 1.59. PUE is a unitless efficiency ratio, so the answer_value is expressed simply as 1.59 in the requested PUE unit.",
  "answer": "The US national datacenter average PUE in 2020 was 1.59.",
  "answer_value": "1.59",
  "ref_id": ["patterson2021"]
}
~~~~

### q190

**B** — reuse `conditional_wafer_compatible`; effective_sha `6d7332cafce87d1b2e7ba469898ff6b5ee77f5b9957cdd1fad6318e6cdf7e994`; response_sha `757cd66d8b14afd15f668b1a8cd20230b1a8840d7ee3e9daf302cadba150db87`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that the energy consumption and runtime of the inference phase were measured using the CodeCarbon package, and another snippet also says cumulative inference energy was measured using CodeCarbon tracking. The answer_unit is \"is_blank\", so no measurement unit applies; the answer is a categorical software package name.",
  "answer": "CodeCarbon was used to measure energy consumption during inference runs.",
  "answer_value": "CodeCarbon",
  "ref_id": ["zschache2025", "morrison2025"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `330a1626a78034c74ee4664204a0b30e08d9771f59d7f6e43239f4da8d127aed`; response_sha `93eb0f5504337b15a6aeafd8b798d5551c86d79b50a6c1e5685b0644ce8a4f4a`; source `outputs/research/post_oracle_placement_20261127/factorial_fresh_responses.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the energy consumption and runtime of the inference phase were measured using the CodeCarbon package. The answer_unit is \"is_blank\", so no measurement unit applies; the answer is a categorical software package name.",
  "answer": "CodeCarbon was used to measure energy consumption during inference runs.",
  "answer_value": "CodeCarbon",
  "ref_id": ["zschache2025", "morrison2025"]
}
~~~~

### q191

**B** — reuse `conditional_wafer_compatible`; effective_sha `14d8b93456bba0b59efacaa0bedde76c7eface15f3a5c97a79024e01fff72ed5`; response_sha `81ff67378c790244b74c2a1072d763fc204c84d79b2bb1618672d86d4f04d1f7`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that the AI Environmental Impacts Act bill was introduced in the U.S. Senate by Senator Edward J. Markey (D-MA) on 1 Feb 2024. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is given as a categorical name.",
  "answer": "Senator Edward J. Markey introduced the AI Environmental Impacts Act bill in February 2024.",
  "answer_value": "Edward J. Markey",
  "ref_id": ["ebert2024"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `55d9543e38b88e8433ece5647d0660f3fb965e4e71619d0b6ba4bce6bbfc24ce`; response_sha `55d9543e38b88e8433ece5647d0660f3fb965e4e71619d0b6ba4bce6bbfc24ce`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the AI Environmental Impacts Act bill was introduced in the U.S. Senate by Senator Edward J. Markey (D-MA) on 1 Feb 2024. The answer_unit is \"is_blank\", so no measurement unit applies; the answer is a categorical name.",
  "answer": "Senator Edward J. Markey (D-MA) introduced the bill.",
  "answer_value": "Edward J. Markey",
  "ref_id": ["ebert2024"]
}
~~~~

### q193

**B** — reuse `conditional_wafer_compatible`; effective_sha `3bf52e79f3bd8f0a88ea698c20ee18eb445626ac5b39e699e59cc013b2ad805b`; response_sha `88b5d3a5bc914e66dbbef31973673a60f33d30f11923cf2f71ef3fb66f71bfab`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that a single short GPT-4o query consumes 0.42 Wh, and the table reports GPT-4o short-prompt energy as 0.421 ± 0.127 Wh. The answer_unit is Wh (watt-hours), so the numeric value is expressed directly in Wh without including the unit name.",
  "answer": "A single short GPT-4o query consumes 0.42 Wh.",
  "answer_value": "0.42",
  "ref_id": ["jegham2025"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `650de2ad1ddd61e594eff70aad299ebe106c8bbd53921717a0473f31d3b83f34`; response_sha `650de2ad1ddd61e594eff70aad299ebe106c8bbd53921717a0473f31d3b83f34`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that a single short GPT-4o query consumes 0.42 Wh, and the table reports GPT-4o (Mar ’25) short-prompt energy as 0.421 ± 0.127 Wh. The answer_unit is Wh (watt-hours), so the numeric value is expressed in Wh without including the unit name.",
  "answer": "A single short GPT-4o query consumes approximately 0.42 Wh.",
  "answer_value": "0.42",
  "ref_id": ["jegham2025"]
}
~~~~

### q219

**B** — reuse `conditional_wafer_compatible`; effective_sha `fc912f87a106789b9e292caa3e867442f7267973c61b5587a79844d33e141746`; response_sha `6fab6d05efef73c0bd8bdee7a3b3fdbb6d55f631ddbffa3d2bec0d4f97a6e4fe`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that an estimate published in October 2023 put ChatGPT/LLM interaction energy at approximately 3 Wh, based on a secondhand remark rather than a direct measurement. The requested unit is Wh, so the numeric value is expressed as 3 without including the unit name.",
  "answer": "The widely repeated October 2023 estimate was approximately 3 Wh per ChatGPT/LLM interaction.",
  "answer_value": "3",
  "ref_id": ["luccioni2025c"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `5e174e683262c600f131e61c1fc8e496922481074b21f6d2876d52b4898c9b03`; response_sha `5e174e683262c600f131e61c1fc8e496922481074b21f6d2876d52b4898c9b03`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that an October 2023 estimate of “approximately 3 Wh per LLM interaction” was based on a secondhand remark from John Hennessy rather than a direct measurement. The requested unit is Wh, so the value is expressed directly as 3.",
  "answer": "The widely repeated October 2023 estimate was approximately 3 Wh per ChatGPT/LLM interaction.",
  "answer_value": "3",
  "ref_id": ["luccioni2025c"]
}
~~~~

### q221

**B** — reuse `conditional_wafer_compatible`; effective_sha `81e7f3975e69fe89151acdf0e2d249b14211e3602050a2b1a91ecebdd302f670`; response_sha `32e059dba87105a819ca2d183b62cacdae125a973f156c5ea2da8e444c979fbd`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context gives BLOOM pre-training energy as 520 MWh in luccioni2025c and 433.2 MWh in gao2025. The requested unit is MWh, so I subtract the two reported values directly: 520 - 433.2 = 86.8 MWh.",
  "answer": "The reported BLOOM pre-training energy figures differ by 86.8 MWh.",
  "answer_value": "86.8",
  "ref_id": ["luccioni2025c", "gao2025"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `88bf31104c8d60f14cde1421dc602865aaaca5337ce65397f5a519a92917ee3d`; response_sha `198d9cef556f9f4cf15dca3f0b111f7e08a96e0897abd1e585c0ec07eb0e4df2`; source `outputs/research/post_oracle_placement_20261127/factorial_fresh_responses.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context gives BLOOM pre-training energy as 520 MWh in luccioni2025c and 433.2 MWh in gao2025. Since both values are already in the requested unit MWh, the difference is 520 - 433.2 = 86.8 MWh.",
  "answer": "The reported BLOOM pre-training energy figures differ by 86.8 MWh.",
  "answer_value": "86.8",
  "ref_id": ["luccioni2025c", "gao2025"]
}
~~~~

### q249

**B** — reuse `conditional_wafer_compatible`; effective_sha `fb1e2cc65bc8821cf24ee2f36205c6f1836e09fb81205e9a93e1be9f26ba721d`; response_sha `88f7772698a48003d85165469a9e413ccb905d29368d6dd63ec4450176e8c753`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that for all model experimentation and evaluation, the study used 754.66 kWh of energy and emitted 178.97 kg of CO2eq. The requested answer_unit is kg CO2eq, and the value is already expressed in that unit, so no conversion is needed.",
  "answer": "The total CO2 equivalent emitted was 178.97 kg CO2eq.",
  "answer_value": "178.97",
  "ref_id": ["luccioni2024"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `fb1e2cc65bc8821cf24ee2f36205c6f1836e09fb81205e9a93e1be9f26ba721d`; response_sha `88f7772698a48003d85165469a9e413ccb905d29368d6dd63ec4450176e8c753`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that for all model experimentation and evaluation, the study used 754.66 kWh of energy and emitted 178.97 kg of CO2eq. The requested answer_unit is kg CO2eq, and the value is already expressed in that unit, so no conversion is needed.",
  "answer": "The total CO2 equivalent emitted was 178.97 kg CO2eq.",
  "answer_value": "178.97",
  "ref_id": ["luccioni2024"]
}
~~~~

### q252

**B** — reuse `conditional_wafer_compatible`; effective_sha `491913d01ea31be6f7eb00424bec293733254eced24f6ffb7de28f3940d26a5b`; response_sha `681e5cf7e7767656e8317fdadb8e4382db89cb9986bacfd4e39cee1615e6d08a`; source `outputs/research/post_oracle_rv2_s_20261127/rv2_tbl_60q_prep/RV2_TBL_60Q_FRESH_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context provides server lifetime assumptions (5.7 years by 2023) and separate statements that a GPU lifetime is 4 years or theoretically about 5 years, but it does not clearly state an estimated average GPU lifetime before retirement in AI data centers specifically for 2024. Because the requested value in years is not supported by the provided context, the answer is blank.",
  "answer": "is_blank",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `1d99cb90651ae80cb1f86353e9fcf2aa21dad3fcc13bed8f26c40d84beb9f506`; response_sha `09e49225bf36431f844733cf5e570e3eba96c6ff9d966076f2020fbac92fc2d2`; source `outputs/research/post_oracle_placement_20261127/factorial_fresh_responses.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that an industry expert estimates a GPU lifetime of 4 years, and another source assumes a 4-year GPU lifespan; the answer_unit is years, so the numeric value is expressed as 4 without including the unit name.",
  "answer": "The estimated GPU lifetime is 4 years.",
  "answer_value": "4",
  "ref_id": ["gao2025", "morrison2025"]
}
~~~~

### q264

**B** — reuse `conditional_wafer_compatible`; effective_sha `956e8fde3dc844a51f85b93ed822bad95ca50a0033b72433a635e14c84ea6c8d`; response_sha `9c7617a8a30d775de9f0e985c3bfe067168db670bad1ffc6b11556ae9bdb7fc3`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{"explanation":"The provided visual evidence for the Wisconsin data-center map states that the legend contains four distinct project-status categories: Cancelled, Paused, Planned, and Running. The answer_unit is 'categories', so the answer_value is the count of those distinct legend categories, expressed as 4 without including the unit name.","answer":"The legend shows 4 distinct project-status categories.","answer_value":"4","ref_id":["wpf2026"]}
~~~~

**CP** — reuse `fresh_required`; effective_sha `a1d000c2f5bbf017fd6c636186c06761453ee5a3c4ff9021affe251d72b6b89d`; response_sha `a1d000c2f5bbf017fd6c636186c06761453ee5a3c4ff9021affe251d72b6b89d`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The visual evidence for the Wisconsin data center map states that the legend contains four distinct project-status categories: Cancelled, Paused, Planned, and Running. The answer_unit is 'categories', so the answer_value is the count of those distinct legend categories, expressed as 4 without the unit name.",
  "answer": "The legend shows 4 distinct project-status categories.",
  "answer_value": "4",
  "ref_id": ["wpf2026"]
}
~~~~

### q266

**B** — reuse `conditional_wafer_compatible`; effective_sha `de011750a8f3668a21d0a090b08f50ded26b97bf964f7e995a24537b7e238a6a`; response_sha `4768dc5a8e73301ea531deab0c2aceb53112c8f9315b0f7237bc6cac7d976ae6`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that each individual hyperscale facility would use about 1.5% of the total energy being produced in Wisconsin. The requested answer_unit is percent, so the numeric value is expressed directly as 1.5 without including the unit name.",
  "answer": "A single new hyperscale data center would use about 1.5% of the total energy produced in Wisconsin.",
  "answer_value": "1.5",
  "ref_id": ["wpf2026"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `450f5e1f0d54b1a5855787d870314bf66bee164a91a4f95c7b508cb5481934d3`; response_sha `450f5e1f0d54b1a5855787d870314bf66bee164a91a4f95c7b508cb5481934d3`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The Wisconsin context states that each individual hyperscale facility would use about 1.5% of the total energy being produced in the state. The requested answer_unit is percent, so the numeric value is expressed directly as 1.5 without including the unit name.",
  "answer": "A single new hyperscale data center would use about 1.5% of the total energy produced in Wisconsin.",
  "answer_value": "1.5",
  "ref_id": ["wpf2026"]
}
~~~~

### q272

**B** — reuse `conditional_wafer_compatible`; effective_sha `98f37fe3ef8602d1711c7d106c26997688f09f38ffb80a5caef9b4a8f25612b5`; response_sha `29de19447be7a92067c8fe629f0dc08fca1fc0f5c285a9e2e1b3c97cd1acd8d5`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that the study presents a survey of the carbon emissions of 95 ML models. The answer_unit is \"models\", so the answer_value is the count of models, expressed as 95 without including the unit name.",
  "answer": "The Counting Carbon survey analyzed 95 machine learning models.",
  "answer_value": "95",
  "ref_id": ["luccioni2023"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `603f68f14e215e5f944913a506278436a606cedebf4d8362e2c7fd1ff25f5bdf`; response_sha `603f68f14e215e5f944913a506278436a606cedebf4d8362e2c7fd1ff25f5bdf`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the Counting Carbon survey presents a survey of the carbon emissions of 95 ML models. The answer_unit is 'models', meaning the answer should be the count of machine learning models, so the numeric value is expressed as 95 without including the unit name.",
  "answer": "The survey analyzed 95 machine learning models.",
  "answer_value": "95",
  "ref_id": ["luccioni2023"]
}
~~~~

### q293

**B** — reuse `conditional_wafer_compatible`; effective_sha `8eff75e7af706861e4262c098f40e6804bfdb44b241cb76aa49cdfcee706f71a`; response_sha `f93c93504833b5f531e0b2cee38ff2a3457c551f3896643b1c4c48e706c376d9`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that this indirect economic rebound effect is also known as a real income effect because the reduced price of one product leaves consumers with more income to spend on other products and services. The answer_unit is \"is_blank\", so no measurement unit applies and no unit conversion is needed.",
  "answer": "It is also known as the real income effect.",
  "answer_value": "real income effect",
  "ref_id": ["luccioni2025a"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `8eff75e7af706861e4262c098f40e6804bfdb44b241cb76aa49cdfcee706f71a`; response_sha `f93c93504833b5f531e0b2cee38ff2a3457c551f3896643b1c4c48e706c376d9`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that this indirect economic rebound effect is also known as a real income effect because the reduced price of one product leaves consumers with more income to spend on other products and services. The answer_unit is \"is_blank\", so no measurement unit applies and no unit conversion is needed.",
  "answer": "It is also known as the real income effect.",
  "answer_value": "real income effect",
  "ref_id": ["luccioni2025a"]
}
~~~~

### q324

**B** — reuse `conditional_wafer_compatible`; effective_sha `efcae64ff9b8347e59cde8af17686a89951446e0266588f67ce129fcd83f0f54`; response_sha `927a288ee02089f4a350d1539af19d628846e082d2a97d5ea7ff84c117bb4dd7`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that approximately 770 million people, or about 1 out of 10 people worldwide, do not have access to a stable supply of electricity. The answer_unit is \"is_blank\", so no measurement unit applies and the categorical answer is given without a unit.",
  "answer": "True.",
  "answer_value": "True",
  "ref_id": ["wu2021b"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `efcae64ff9b8347e59cde8af17686a89951446e0266588f67ce129fcd83f0f54`; response_sha `927a288ee02089f4a350d1539af19d628846e082d2a97d5ea7ff84c117bb4dd7`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that approximately 770 million people, or about 1 out of 10 people worldwide, do not have access to a stable supply of electricity. The answer_unit is \"is_blank\", so no measurement unit applies and the categorical answer is given without a unit.",
  "answer": "True.",
  "answer_value": "True",
  "ref_id": ["wu2021b"]
}
~~~~

### q326

**B** — reuse `conditional_wafer_compatible`; effective_sha `8b3d1fda70d1815204a79c7243f7e9e74bfd473859fd5bf636ff9ba940745524`; response_sha `082ca25de284380caa0d423ce1cb85aa11bbf4052b1252061207e77ab51f3ffe`; source `outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_RESPONSES.jsonl`; finish `stop`.

~~~~text
{"explanation":"The context states that the ratio of total compute to final training run compute ranges from 1.2x to 4x, with a median of 2.2x. The answer_unit is 'multiplier', so the ratio is expressed as a unitless multiplier range [1.2,4] without including the unit name.","answer":"Total compute for model development is 1.2 to 4 times the compute for the final training run alone, with a median of 2.2 times.","answer_value":"[1.2,4]","ref_id":["cottier2024"]}
~~~~

**CP** — reuse `fresh_required`; effective_sha `9ec44341e6b328b74d69f4dea578f390cf9207f1ea6fed71dbd94072c88f7b8d`; response_sha `9ec44341e6b328b74d69f4dea578f390cf9207f1ea6fed71dbd94072c88f7b8d`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the ratio of total compute for model development to final training run compute ranges from 1.2x to 4x, with a median of 2.2x. The answer_unit is 'multiplier', meaning the answer is a dimensionless ratio factor, so I express the supported range as [1.2,4] without including the unit name.",
  "answer": "Total compute for model development is estimated to be 1.2 to 4 times larger than the final training run alone, with a median of 2.2 times.",
  "answer_value": "[1.2,4]",
  "ref_id": ["cottier2024"]
}
~~~~

### q334

**B** — reuse `conditional_wafer_compatible`; effective_sha `7280856f46b91b476b1c9815fca4d5b2112cce592246601ad8dd274ce874b27c`; response_sha `bad9aa4838887781ca1894aea547340cd7c6d337e13953f87857b2d2ddcfe508`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{"explanation":"The context states that for high-granularity CV tasks, distributing VMs over four continents only slows performance by 7% compared to the fully local experiment. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.","answer":"True.","answer_value":"True","ref_id":["erben2023"]}
~~~~

**CP** — reuse `fresh_required`; effective_sha `b171862b055f8c221276590a30bea48d2c26e65d99ca5bdea85ff47e4461aa90`; response_sha `b171862b055f8c221276590a30bea48d2c26e65d99ca5bdea85ff47e4461aa90`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that for high-granularity CV tasks, distributing VMs over four continents only slows performance by 7% compared to the fully local experiment. The answer_unit is \"is_blank\", so no measurement unit applies; the answer is a categorical true/false value.",
  "answer": "True.",
  "answer_value": "True",
  "ref_id": ["erben2023"]
}
~~~~

### q390

**B** — reuse `conditional_wafer_compatible`; effective_sha `0884282f6914339e9ef16978c3785f9618b66d7e78ecb420c9d23e387532d3c2`; response_sha `f9e6dfc1d1e1813a07a45b4642449dd50b853b56366e826985e9687cca55b5e3`; source `outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that, starting from a CPU server baseline, platform-level/application-level caching improves power efficiency by 6.7×. The answer_unit is 'multiplier', so the value is expressed as the factor 6.7 without including the unit name.",
  "answer": "Platform-level caching improved power efficiency by a factor of 6.7.",
  "answer_value": "6.7",
  "ref_id": ["wu2021a"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `f0866bbb67607bc0ab0c5a8f00ce8ec2f0b4ac9ee6e88a185186f88d0209e850`; response_sha `f0866bbb67607bc0ab0c5a8f00ce8ec2f0b4ac9ee6e88a185186f88d0209e850`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that, starting from a CPU server baseline, platform-level/application-level caching improves power efficiency by 6.7× for the cross-lingual Transformer LM workload. The answer_unit is 'multiplier', so the value is expressed as the factor 6.7 without including the unit name.",
  "answer": "Platform-level caching improved power efficiency by a factor of 6.7×.",
  "answer_value": "6.7",
  "ref_id": ["wu2021a"]
}
~~~~

### q392

**B** — reuse `conditional_wafer_compatible`; effective_sha `662479f7d08534acbe79b1395cb7db9b7fec70e41802043f82fd4a3a2c144cce`; response_sha `9c94bbc56ba46da070211654eb5a6ee31773cc553223d05baf1f15b4ee1bf1e2`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that current average lifetimes for cell phones are less than 3 years and discusses reducing electronic waste through longer device lifetimes. The answer_unit is \"is_blank\", so no measurement unit applies and the categorical answer is given without unit conversion.",
  "answer": "True, the context supports that cell phones average less than 3 years of lifetime and that this relates to e-waste concerns.",
  "answer_value": "True",
  "ref_id": ["wu2021b"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `662479f7d08534acbe79b1395cb7db9b7fec70e41802043f82fd4a3a2c144cce`; response_sha `9c94bbc56ba46da070211654eb5a6ee31773cc553223d05baf1f15b4ee1bf1e2`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that current average lifetimes for cell phones are less than 3 years and discusses reducing electronic waste through longer device lifetimes. The answer_unit is \"is_blank\", so no measurement unit applies and the categorical answer is given without unit conversion.",
  "answer": "True, the context supports that cell phones average less than 3 years of lifetime and that this relates to e-waste concerns.",
  "answer_value": "True",
  "ref_id": ["wu2021b"]
}
~~~~

### q410

**B** — reuse `conditional_wafer_compatible`; effective_sha `cb3542a787a5f79d10dbae2f0b6070398ce051ca01f0e36e7a432dbf60f8d94f`; response_sha `089a0db6123d793bee31f7541df05ff083f06729ef5f43f554b4dd2badfa5f27`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{"explanation":"The visual extraction of the Wisconsin utilities chart reports total annual electricity sales by year from 2005 through 2024, with the highest total at approximately 71.0M megawatt-hours in 2007. The answer_unit is \"year,\" so the answer_value is expressed as the calendar year only, without including the unit name.","answer":"The highest total annual electricity sales occurred in 2007.","answer_value":"2007","ref_id":["wpf2026"]}
~~~~

**CP** — reuse `fresh_required`; effective_sha `b33bfd5effb44b41063f4f6bb3a003237b870637198fb95f086edb81dfb19568`; response_sha `b33bfd5effb44b41063f4f6bb3a003237b870637198fb95f086edb81dfb19568`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The visual extraction of the Wisconsin utilities electricity sales chart shows total annual sales peaking in 2007 at approximately 71.0M megawatt hours, higher than all other visible years from 2005–2024. The answer_unit is \"year,\" so the answer_value is the calendar year itself, expressed without the unit name.",
  "answer": "The year with the highest total annual electricity sales was 2007.",
  "answer_value": "2007",
  "ref_id": ["wpf2026"]
}
~~~~

### q415

**B** — reuse `conditional_wafer_compatible`; effective_sha `44c20389178a9fada51e99bc91948a58da483cebe49981223c5da6de08bda785`; response_sha `df1d2b9a93f0365f75ead7f5e8dbf89f3f6326a948ab0420d480a62b41c68565`; source `outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_RESPONSES.jsonl`; finish `stop`.

~~~~text
{"explanation":"The context states that Texas Senate Bill 6 redefines the ERCOT interconnection process for large electrical loads, such as data centers exceeding 75 MW. The answer_unit is MW, so the threshold is expressed as 75 in megawatts without including the unit name.","answer":"Large electrical loads must follow the redefined ERCOT interconnection process if they exceed 75 MW.","answer_value":"75","ref_id":["chen2025grid"]}
~~~~

**CP** — reuse `fresh_required`; effective_sha `fdee3071f622c72e5d3590bb8c27ce01c535a45f29b9060c42468fc0fce8b5c1`; response_sha `fdee3071f622c72e5d3590bb8c27ce01c535a45f29b9060c42468fc0fce8b5c1`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that Texas Senate Bill 6 redefines the ERCOT interconnection process for large electrical loads such as data centers exceeding 75 MW. The answer_unit is MW, meaning megawatts, so the threshold is expressed as 75 without including the unit name in answer_value.",
  "answer": "Large electrical loads must follow the redefined ERCOT interconnection process if they exceed 75 MW.",
  "answer_value": "75",
  "ref_id": ["chen2025grid"]
}
~~~~

### q416

**B** — reuse `conditional_wafer_compatible`; effective_sha `3f716ec5c12e65a9c99807ea5c14fa551760f0e57f80b827139f96ece01dd1e4`; response_sha `61f2af06d596cbc502a0c21d6b97c223235e48b3bcca4eb745ef77a2ccbe7317`; source `outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_RESPONSES.jsonl`; finish `stop`.

~~~~text
{"explanation":"The context reports that text classification, including sentiment analysis as a binary classification task, has a mean inference energy of 0.002 kWh per 1,000 inferences. Since the requested answer_unit is kWh, the value is expressed directly as 0.002 for labeling 1,000 short passages.","answer":"Labeling the sentiment of 1,000 short passages takes about 0.002 kWh.","answer_value":"0.002","ref_id":["luccioni2024"]}
~~~~

**CP** — reuse `fresh_required`; effective_sha `3c9c95c87d7a207662127f7a95285fa97d3a457c1fddc833c4d2841dbdb35f25`; response_sha `3c9c95c87d7a207662127f7a95285fa97d3a457c1fddc833c4d2841dbdb35f25`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context reports text classification energy consumption as a mean of 0.002 kWh per 1,000 inferences, and sentiment analysis is described as a binary text classification task. The answer_unit is kWh, so the value is expressed directly in kilowatt-hours without including the unit name.",
  "answer": "Labeling sentiment for a thousand short passages takes about 0.002 kWh on average for text classification.",
  "answer_value": "0.002",
  "ref_id": ["luccioni2024"]
}
~~~~

### q425

**B** — reuse `conditional_wafer_compatible`; effective_sha `b662892c3aba7a76befa51e90e33adb817f928794426c9d1d7f8b5adc07bf60f`; response_sha `5b2f7b3316cdcfee2544dfca551b34412611335bd5ffff1c0f8da3bfbbb0b50c`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the widely cited estimate of about 3 Wh per ChatGPT request traces back to an offhand remark by Alphabet Chairman John Hennessy comparing LLM interactions to standard keyword searches. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is a categorical name.",
  "answer": "The figure traces back to an offhand comparison by John Hennessy.",
  "answer_value": "John Hennessy",
  "ref_id": ["luccioni2025c"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `b662892c3aba7a76befa51e90e33adb817f928794426c9d1d7f8b5adc07bf60f`; response_sha `5b2f7b3316cdcfee2544dfca551b34412611335bd5ffff1c0f8da3bfbbb0b50c`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the widely cited estimate of about 3 Wh per ChatGPT request traces back to an offhand remark by Alphabet Chairman John Hennessy comparing LLM interactions to standard keyword searches. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is a categorical name.",
  "answer": "The figure traces back to an offhand comparison by John Hennessy.",
  "answer_value": "John Hennessy",
  "ref_id": ["luccioni2025c"]
}
~~~~

### q444

**B** — reuse `conditional_wafer_compatible`; effective_sha `d0a426b9ce57d86bd6a99f76cf253748621c97210a728771ee2ceade41a6b949`; response_sha `36b9fe48719aa4e5c8a60d9c30f67f5d87376e5aba1abe8e93331a55a1a4d2fe`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that in the batch scenario, the H100 achieves the lowest energy per token in 90% of cases/models. The requested unit is percent, so the answer_value is expressed as 90 without including the unit name.",
  "answer": "The H100 is the most energy-efficient choice for 90% of the language models tested in batch mode.",
  "answer_value": "90",
  "ref_id": ["argerich2026"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `fc1db4b212de4337c1110d319bcebc7049ae9c8f72ddc943047c780d94896d57`; response_sha `fc1db4b212de4337c1110d319bcebc7049ae9c8f72ddc943047c780d94896d57`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that in the batch scenario the H100 achieves the lowest energy per token in 90% of cases, and Table 3 shows 45 first-place rankings out of 50 models. The requested unit is percent, so the value is expressed as 90 without including the unit name.",
  "answer": "The H100 is the most energy-efficient accelerator for 90% of the language models tested in batch mode.",
  "answer_value": "90",
  "ref_id": ["argerich2026"]
}
~~~~

### q451

**B** — reuse `conditional_wafer_compatible`; effective_sha `ee5fe98e10c8b75a046084fa199b4111d89bcf46e1fb711e3d120d96832614e9`; response_sha `61ad96a8327993e53ebb543793a8036e7f4ef5dddfe7c47df64a82b916ebedbd`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that TokenPowerBench's measurement layer captures GPU-, node-, and system-level power, so besides the GPU the two additional levels are node and system. The answer_unit is \"is_blank\", meaning no measurement unit applies; the answer is categorical and should be given without a unit.",
  "answer": "The two additional levels are node and system.",
  "answer_value": "node and system",
  "ref_id": ["tokenpowerbench2025"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `ee5fe98e10c8b75a046084fa199b4111d89bcf46e1fb711e3d120d96832614e9`; response_sha `61ad96a8327993e53ebb543793a8036e7f4ef5dddfe7c47df64a82b916ebedbd`; source `outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that TokenPowerBench's measurement layer captures GPU-, node-, and system-level power, so besides the GPU the two additional levels are node and system. The answer_unit is \"is_blank\", meaning no measurement unit applies; the answer is categorical and should be given without a unit.",
  "answer": "The two additional levels are node and system.",
  "answer_value": "node and system",
  "ref_id": ["tokenpowerbench2025"]
}
~~~~

### q471

**B** — reuse `conditional_wafer_compatible`; effective_sha `f3b980262962cd37f287fa2be334ac70468ae7031ec3884e0d9de8328cf333a4`; response_sha `cba410b8d979d9e24a0894928455fc008c5f4b2b0c18d415189874d5a5d9f561`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The Amazon 2023 report states that Amazon now holds 1.3 GW of storage capacity, up from 445 MW in 2022. The requested answer_unit is GW (gigawatts), and the reported value is already expressed in GW, so no conversion is needed.",
  "answer": "As of 2023, Amazon reports holding 1.3 GW of energy storage capacity.",
  "answer_value": "1.3",
  "ref_id": ["amazon2023"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `a8ff7e80385528d3af72f89fddaecd9e68f42335fdc37d79bb2cb53ddeb5453a`; response_sha `16e7ccaa498758aa188eb04dd5f1720166768b70ee942d124b09d784429867bf`; source `outputs/research/post_oracle_placement_20261127/factorial_fresh_responses.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The Amazon 2023 report states that Amazon holds 1.3 GW of storage capacity, up from 445 MW in 2022. The requested answer_unit is GW, so the reported value is expressed directly as 1.3 without including the unit name in answer_value.",
  "answer": "As of 2023, Amazon reports holding 1.3 GW of energy storage capacity.",
  "answer_value": "1.3",
  "ref_id": ["amazon2023"]
}
~~~~

### q474

**B** — reuse `conditional_wafer_compatible`; effective_sha `e1f4daf7bf1c2af3638fb3d8ee1c3c44bd81eb27199782c986238662d05bd507`; response_sha `5c4285c9444cf34beb9d152902bd5cabef336c7e7cb55748018ce6f3257dc4d7`; source `outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that for the four notable models studied in depth, R&D staff costs including equity are between 29% and 49% of the total amortized cost. The answer_unit is percent, so the range is expressed as percentage values without including the unit name in answer_value.",
  "answer": "R&D staff costs including equity accounted for 29% to 49% of the total amortized cost.",
  "answer_value": "[29,49]",
  "ref_id": ["cottier2024"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `499d8c0578f4f8323c2fa06a1dd6dc252378ecc271e03ac8a710e551a04dc863`; response_sha `499d8c0578f4f8323c2fa06a1dd6dc252378ecc271e03ac8a710e551a04dc863`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that for the four notable models studied in depth, R&D staff costs including equity are between 29% and 49% of the total amortized cost. The answer_unit is percent, so the range is expressed as [29,49] without including the unit name.",
  "answer": "R&D staff costs including equity accounted for 29% to 49% of the total amortized cost.",
  "answer_value": "[29,49]",
  "ref_id": ["cottier2024"]
}
~~~~

### q499

**B** — reuse `conditional_wafer_compatible`; effective_sha `2d5a2d0f265142b98f5d936045867964bf5ba9857bbbf9c735d3f3b14e72c7f8`; response_sha `1a92f7759c4228706dd1e6bf471d5a9260bb2ef5b632e6063e0d487fe3b1a882`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that the best small model (Qwen 2.5 7B) consumes seven times less energy than the most accurate model (Qwen 2.5 72B), with only a 0.07-point accuracy reduction. The answer_unit is 'multiplier', so the energy ratio is expressed as the factor 7 without including the unit name.",
  "answer": "It consumed seven times less energy.",
  "answer_value": "7",
  "ref_id": ["zschache2025"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `6a87897e6ff3e8f8b557b85628107fc7915df9963270471b7f3c9c7f72d0b181`; response_sha `6a87897e6ff3e8f8b557b85628107fc7915df9963270471b7f3c9c7f72d0b181`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that Qwen 2.5 7B consumes seven times less energy than Qwen 2.5 72B while having only a 0.07-point accuracy reduction. The answer_unit is 'multiplier', so the value is expressed as the factor 7 without including the unit name.",
  "answer": "The best small LLM consumed seven times less energy.",
  "answer_value": "7",
  "ref_id": ["zschache2025"]
}
~~~~

### q515

**B** — reuse `conditional_wafer_compatible`; effective_sha `856c443194d35a7d84a57fd7eb6a3c154357dc4a859ff4556941ea467108d3aa`; response_sha `1e9b32a9caabd4208d61f681c536d9eba0b06b0a7abff536bbaaa20d574840c5`; source `outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{"explanation":"The context states peak demand was 15 gigawatts in 2006 and 14.6 gigawatts in 2024. The requested answer_unit is GW, and both values are already expressed in gigawatts, so no conversion is needed.","answer":"The 2006 peak demand was 15 GW and the 2024 value was 14.6 GW.","answer_value":"15,14.6","ref_id":["wpf2026"]}
~~~~

**CP** — reuse `fresh_required`; effective_sha `5b64fdf32986a8830d2d30fd3cc5fe48235763907fa72135e8e1cf1a150be527`; response_sha `5b64fdf32986a8830d2d30fd3cc5fe48235763907fa72135e8e1cf1a150be527`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that Wisconsin utilities' peak demand decreased from a high of 15 gigawatts in 2006 to 14.6 gigawatts in 2024. The requested answer_unit is GW, so both values are expressed directly in gigawatts without including the unit name in answer_value.",
  "answer": "Peak demand was 15 GW in 2006 and 14.6 GW in 2024.",
  "answer_value": "15,14.6",
  "ref_id": ["wpf2026"]
}
~~~~

### q529

**B** — reuse `conditional_wafer_compatible`; effective_sha `77dd92f8595cc0c1a62372b063024daf5f89ed81d5acd7029565b5ed97fa92f6`; response_sha `ea34ddc91fdbd5747594907a8d37d50f766ef70ccd4d6e72ac13a9902efc75f9`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that in batch scenarios energy per token is the appropriate metric because it jointly captures both throughput and power draw, rather than either dimension alone. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "True: the context defends energy per token as appropriate in batch scenarios because it jointly captures throughput and power draw.",
  "answer_value": "True",
  "ref_id": ["argerich2026"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `77dd92f8595cc0c1a62372b063024daf5f89ed81d5acd7029565b5ed97fa92f6`; response_sha `ea34ddc91fdbd5747594907a8d37d50f766ef70ccd4d6e72ac13a9902efc75f9`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that in batch scenarios energy per token is the appropriate metric because it jointly captures both throughput and power draw, rather than either dimension alone. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "True: the context defends energy per token as appropriate in batch scenarios because it jointly captures throughput and power draw.",
  "answer_value": "True",
  "ref_id": ["argerich2026"]
}
~~~~

### q541

**B** — reuse `conditional_wafer_compatible`; effective_sha `2a94024c63ac4306064b52ec4bed4a540c323babe8c40c395bc03c212204cc66`; response_sha `14a18701e633d8382e8a9a3e5a2f4d3cb833749b176722d0a6b9f9b73965ed90`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that JetMoE-8B sets the same number of experts to 8 for every layer, and Table 1 lists Nexperts as 8. The answer_unit 'experts' means the count of experts per MoE layer, so the value is expressed as 8 without including the unit name.",
  "answer": "JetMoE-8B includes 8 experts in each MoE layer.",
  "answer_value": "8",
  "ref_id": ["shen2024"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `6ee14fec51445d4620736bae55aac74c4b8e1561fae557311e2ac83933e55f14`; response_sha `6ee14fec51445d4620736bae55aac74c4b8e1561fae557311e2ac83933e55f14`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context states that JetMoE-8B sets the same number of experts to 8 for every layer, and Table 1 lists Nexperts as 8. The answer_unit is 'experts', so the answer_value is the count per MoE layer expressed as 8 without including the unit name.",
  "answer": "JetMoE-8B includes 8 experts in each MoE layer.",
  "answer_value": "8",
  "ref_id": ["shen2024"]
}
~~~~

### q555

**B** — reuse `conditional_wafer_compatible`; effective_sha `c806cd2ee887c6721890ea7b0ff8d0f5097e1e71d1f335a7a13cec465f049324`; response_sha `30c836f8af55d7675d9f1dfd8c47ae489b9917916c2447e353548c290d85e183`; source `outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context's Table II lists the bare minimum hardware for LLaMA 13B as 2 V100 32GB GPUs, and the text also states that 13B was run on two GPUs. The answer_unit is V100_32GB_GPUs, so the answer_value is the GPU count only, without the unit name.",
  "answer": "The bare minimum is 2 NVIDIA V100 32GB GPUs.",
  "answer_value": "2",
  "ref_id": ["samsi2024"]
}
~~~~

**CP** — reuse `fresh_required`; effective_sha `d761e72e69d7a288e7bd0326c87d8f914cfd9f8e5bf12fb630da71b2a269cc3e`; response_sha `d761e72e69d7a288e7bd0326c87d8f914cfd9f8e5bf12fb630da71b2a269cc3e`; source `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context's Table II lists the bare minimum hardware for LLaMA 13B as 2 V100 32GB GPUs, and the text states 13B was run on two GPUs. The answer_unit is V100_32GB_GPUs, so the value is expressed as the count of such GPUs without including the unit name.",
  "answer": "The bare minimum is 2 NVIDIA V100 32GB GPUs.",
  "answer_value": "2",
  "ref_id": ["samsi2024"]
}
~~~~

### q574

**B** — reuse `conditional_wafer_compatible`; effective_sha `d66756bdbf56da639ccc1b5dd33bd8f44b387628d88064a3ce94918d3f38c68d`; response_sha `aebf0682e1eff76b7a96f0f35160aca15f811ab7bc7d260ee48d7562807ed2b8`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that Strubell et al. assumed the NAS search used full-size tasks, while So et al. actually used a smaller proxy configuration, causing the original estimate to be about 18.7× too high. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "True: the original search-emissions estimate was too high because it assumed full-size training tasks rather than the smaller proxy task actually used.",
  "answer_value": "True",
  "ref_id": ["patterson2021"]
}
~~~~

**CP** — reuse `conditional_wafer_compatible`; effective_sha `d66756bdbf56da639ccc1b5dd33bd8f44b387628d88064a3ce94918d3f38c68d`; response_sha `aebf0682e1eff76b7a96f0f35160aca15f811ab7bc7d260ee48d7562807ed2b8`; source `outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl`; finish `stop`.

~~~~text
{
  "explanation": "The context explicitly states that Strubell et al. assumed the NAS search used full-size tasks, while So et al. actually used a smaller proxy configuration, causing the original estimate to be about 18.7× too high. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is categorical.",
  "answer": "True: the original search-emissions estimate was too high because it assumed full-size training tasks rather than the smaller proxy task actually used.",
  "answer_value": "True",
  "ref_id": ["patterson2021"]
}
~~~~

## 7. 43 raw native CP responses lặp theo exact request body

Đây là 43 quan sát `request_kind=pinned` của 12 câu stability; mỗi câu được so theo phân phối response, không chọn response thuận lợi. 19 lượt historical được xác minh source line, qid và request SHA; 24 lượt mới được xác minh qid, replicate và SHA. Bỏ các lượt chỉ model-visible match nhưng routing khác. `official_score` trong artifact stability có thể theo scorer script của study đó; mục đích phần này là raw/citation variability, không dùng lại số đó để thay score F1 ở mục 1.

### 01. q009 — historical_exact

Request SHA `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:1`; answer_value đã parse `123.5`; refs đã parse `['chen2025grid', 'shehabi2024']`.

~~~~text
{
  "explanation": "The context gives GPT-3 training electricity as 1.29 GWh (chen2025grid) and implies an average U.S. household uses about 70 billion kWh / 6.7 million ≈ 10,448 kWh per year (shehabi2024). Dividing 1,290,000 kWh by 10,448 kWh per household-year yields about 123.5 household-years, so the answer_unit is applied as the number of average U.S. households' annual electricity consumption.",
  "answer": "Training GPT-3 consumes about 123.5 U.S. household-years of electricity.",
  "answer_value": "123.5",
  "ref_id": ["chen2025grid", "shehabi2024"]
}
~~~~

### 02. q009 — historical_exact

Request SHA `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48`; nguồn `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl:5`; answer_value đã parse `123`; refs đã parse `['chen2025grid', 'shehabi2024']`.

~~~~text
{
  "explanation": "The context states GPT-3 training consumed 1.29 GWh of electricity, and it also provides a U.S. household benchmark: 70 billion kWh is comparable to about 6.7 million average U.S. households, implying roughly 10,447 kWh per household-year. Dividing 1.29 GWh by that annual household use gives about 123 household-years, so the answer_unit 'household-years' is applied by converting total training electricity into equivalent years of average U.S. household electricity consumption.",
  "answer": "Training GPT-3 consumes approximately 123 U.S. household-years of electricity.",
  "answer_value": "123",
  "ref_id": ["chen2025grid", "shehabi2024"]
}
~~~~

### 03. q009 — new_exact

Request SHA `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `[117,129]`; refs đã parse `['chen2025grid', 'wpf2026']`.

~~~~text
{
  "explanation": "The context states GPT-3 training consumed 1.29 GWh (1,290,000 kWh), and another snippet gives U.S. single-family homes using 10,000–11,000 kWh per year. Interpreting household-years as the annual electricity use of one U.S. household, dividing 1,290,000 kWh by 10,000–11,000 kWh/household-year gives about 117–129 household-years.",
  "answer": "Training GPT-3 consumed roughly 117–129 U.S. household-years of electricity.",
  "answer_value": "[117,129]",
  "ref_id": ["chen2025grid", "wpf2026"]
}
~~~~

### 04. q009 — new_exact

Request SHA `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `123`; refs đã parse `['chen2025grid', 'shehabi2024']`.

~~~~text
{
  "explanation": "The context states GPT-3 training consumed 1.29 GWh of electricity, and another snippet says 70 billion kWh is comparable to about 6.7 million average U.S. households, implying roughly 10,448 kWh per U.S. household-year. Dividing 1.29 GWh (1,290,000 kWh) by that household-year value gives about 123 household-years, so the answer_unit 'household-years' is applied by converting GPT-3's electricity use into equivalent annual U.S. household electricity consumption.",
  "answer": "Training GPT-3 consumes approximately 123 U.S. household-years of electricity.",
  "answer_value": "123",
  "ref_id": ["chen2025grid", "shehabi2024"]
}
~~~~

### 05. q029 — historical_exact

Request SHA `998e40b3d921fde08db6f8d54a6d9c0d086384b73a6da50a57a2f838fa8c80b9`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:5`; answer_value đã parse `10`; refs đã parse `['amazon2023', 'talukder2026']`.

~~~~text
{
  "explanation": "The context reports U.S. electricity generation water consumption as high as 1.8 L/kWh, and AWS reports a data center WUE of 0.18 L/kWh. Dividing 1.8 by 0.18 gives 10, so the off-site electricity water use is 10 times the on-site data center water use; the requested unit is a dimensionless multiplier, so the answer_value is expressed as 10 without a unit name.",
  "answer": "The electricity consumes about 10 times more water off-site than the AWS data center uses on-site.",
  "answer_value": "10",
  "ref_id": ["talukder2026", "amazon2023"]
}
~~~~

### 06. q029 — historical_exact

Request SHA `998e40b3d921fde08db6f8d54a6d9c0d086384b73a6da50a57a2f838fa8c80b9`; nguồn `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl:11`; answer_value đã parse `10`; refs đã parse `['amazon2023', 'talukder2026']`.

~~~~text
{
  "explanation": "The context reports U.S. electricity generation water consumption as up to 1.8 L/kWh (excluding hydroelectricity) and Amazon reports an AWS data center WUE of 0.18 L/kWh. Dividing 1.8 by 0.18 gives 10, so the off-site electricity water consumption is 10 times the on-site data center water use; the requested unit is a dimensionless multiplier.",
  "answer": "The electricity consumes about 10 times more water off-site than the AWS data center uses on-site.",
  "answer_value": "10",
  "ref_id": ["talukder2026", "amazon2023"]
}
~~~~

### 07. q029 — new_exact

Request SHA `998e40b3d921fde08db6f8d54a6d9c0d086384b73a6da50a57a2f838fa8c80b9`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `10`; refs đã parse `['amazon2023', 'talukder2026']`.

~~~~text
{
  "explanation": "The context reports U.S. electricity generation water consumption as high as 1.8 L/kWh and AWS data center WUE as 0.18 L/kWh. Dividing 1.8 by 0.18 gives 10; the answer_unit is a dimensionless multiplier, so the result is expressed as 10 without units.",
  "answer": "The off-site electricity water consumption is about 10 times the AWS data center on-site water use.",
  "answer_value": "10",
  "ref_id": ["talukder2026", "amazon2023"]
}
~~~~

### 08. q029 — new_exact

Request SHA `998e40b3d921fde08db6f8d54a6d9c0d086384b73a6da50a57a2f838fa8c80b9`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `10`; refs đã parse `['amazon2023', 'talukder2026']`.

~~~~text
{
  "explanation": "The context reports U.S. electricity generation water consumption as high as 1.8 L/kWh and AWS data center WUE as 0.18 L/kWh. Dividing 1.8 by 0.18 gives 10; the requested unit is a multiplier, meaning the off-site electricity water use is 10 times the on-site data center water use per kWh.",
  "answer": "Off-site electricity water consumption is 10 times AWS's reported on-site data center water use per kWh.",
  "answer_value": "10",
  "ref_id": ["talukder2026", "amazon2023"]
}
~~~~

### 09. q052 — historical_exact

Request SHA `85261481664772d42fac6da30e4a66f94f9886c709f323dce200b90a29162206`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:9`; answer_value đã parse `2.9`; refs đã parse `['luccioni2024']`.

~~~~text
{
  "explanation": "The context states that image generation is the most energy-intensive task, with a mean consumption of 2.9 kWh per 1,000 inferences, and Table 2 reports the image generation mean as 2.907 kWh per 1,000 queries. The requested answer_unit is kWh, so the value is expressed in kWh without including the unit name.",
  "answer": "The average energy consumption at the top of the reported task range, reached by image generation, is about 2.9 kWh per 1,000 inferences.",
  "answer_value": "2.9",
  "ref_id": ["luccioni2024"]
}
~~~~

### 10. q052 — historical_exact

Request SHA `85261481664772d42fac6da30e4a66f94f9886c709f323dce200b90a29162206`; nguồn `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl:14`; answer_value đã parse `2.907`; refs đã parse `['luccioni2024']`.

~~~~text
{
  "explanation": "The context states that image generation is the most energy-intensive task, with a mean consumption of 2.9 kWh per 1,000 inferences, and Table 2 reports the mean as 2.907 kWh. The answer_unit is kWh, so the value is expressed in kWh per 1,000 inferences without including the unit name in answer_value.",
  "answer": "The average energy consumption at the top of the reported task range, reached by image generation, is 2.907 kWh per 1,000 inferences.",
  "answer_value": "2.907",
  "ref_id": ["luccioni2024"]
}
~~~~

### 11. q052 — new_exact

Request SHA `85261481664772d42fac6da30e4a66f94f9886c709f323dce200b90a29162206`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `2.907`; refs đã parse `['luccioni2024']`.

~~~~text
{
  "explanation": "The context states that image generation is the most energy-intensive task, with a mean consumption of 2.9 kWh per 1,000 inferences, and Table 2 reports the mean as 2.907 kWh for 1,000 queries. The answer_unit is kWh, so the value is expressed in kWh per 1,000 inferences without including the unit name in answer_value.",
  "answer": "The average energy consumption at the top of the reported task range, reached by image generation, is 2.907 kWh per 1,000 inferences.",
  "answer_value": "2.907",
  "ref_id": ["luccioni2024"]
}
~~~~

### 12. q052 — new_exact

Request SHA `85261481664772d42fac6da30e4a66f94f9886c709f323dce200b90a29162206`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `2.907`; refs đã parse `['luccioni2024']`.

~~~~text
{
  "explanation": "The context states that image generation is the most energy-intensive task, with a mean consumption of 2.9 kWh per 1,000 inferences in the prose and 2.907 kWh in Table 2. The answer_unit is kWh, so the value is expressed in kWh without including the unit name.",
  "answer": "The average energy consumption at the top of the reported task range, reached by image generation, is 2.907 kWh per 1,000 inferences.",
  "answer_value": "2.907",
  "ref_id": ["luccioni2024"]
}
~~~~

### 13. q183 — historical_exact

Request SHA `98e7238f6fb48099ad18b1b444eec8b9eb594e9c6fd6220b1434bc91ee262896`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:13`; answer_value đã parse `2.907`; refs đã parse `['luccioni2024']`.

~~~~text
{
  "explanation": "The context reports image generation as the most energy-intensive task, with a mean consumption of 2.9 kWh per 1,000 inferences, and the table gives the mean as 2.907 kWh for 1,000 queries. The requested answer_unit is kWh, which is the unit already used for this per-1,000-inference average, so no conversion is needed.",
  "answer": "The average energy consumption for 1,000 image generation inferences is about 2.907 kWh.",
  "answer_value": "2.907",
  "ref_id": ["luccioni2024"]
}
~~~~

### 14. q183 — historical_exact

Request SHA `98e7238f6fb48099ad18b1b444eec8b9eb594e9c6fd6220b1434bc91ee262896`; nguồn `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl:9`; answer_value đã parse `2.9`; refs đã parse `['luccioni2024']`.

~~~~text
{
  "explanation": "The context states that image generation has a mean energy consumption of 2.9 kWh per 1,000 inferences, and the table reports a mean of 2.907 kWh for image generation per 1,000 queries. The requested answer_unit is kWh, which is the unit already used for this per-1,000-inference average, so no conversion is needed.",
  "answer": "The average energy consumption for 1,000 image generation inferences is about 2.9 kWh.",
  "answer_value": "2.9",
  "ref_id": ["luccioni2024"]
}
~~~~

### 15. q183 — new_exact

Request SHA `98e7238f6fb48099ad18b1b444eec8b9eb594e9c6fd6220b1434bc91ee262896`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `2.907`; refs đã parse `['luccioni2024']`.

~~~~text
{
  "explanation": "The context states that image generation has a mean energy consumption of 2.9 kWh per 1,000 inferences, and Table 2 reports the mean as 2.907 kWh for 1,000 queries. The answer_unit is kWh, and the value is already expressed per 1,000 image generation inferences, so no unit conversion is needed.",
  "answer": "The average energy consumption for 1,000 image generation inferences is about 2.907 kWh.",
  "answer_value": "2.907",
  "ref_id": ["luccioni2024"]
}
~~~~

### 16. q183 — new_exact

Request SHA `98e7238f6fb48099ad18b1b444eec8b9eb594e9c6fd6220b1434bc91ee262896`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `2.907`; refs đã parse `['luccioni2024']`.

~~~~text
{
  "explanation": "The context reports image generation energy per 1,000 queries as a mean of 2.907 kWh in Table 2, and also states the mean consumption is 2.9 kWh per 1,000 inferences. The answer_unit is kWh, and the value is already expressed per 1,000 image generation inferences, so no conversion is needed.",
  "answer": "The average energy consumption for 1,000 image generation inferences is 2.907 kWh.",
  "answer_value": "2.907",
  "ref_id": ["luccioni2024"]
}
~~~~

### 17. q176 — historical_exact

Request SHA `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:21`; answer_value đã parse `transparency and accountability, and the potential for public oversight and market responses`; refs đã parse `['ebert2024']`.

~~~~text
{
  "explanation": "The context states that limited availability of energy-reporting data reduces transparency and accountability, thereby weakening public oversight and market responses. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is given as a categorical phrase.",
  "answer": "Limited availability of energy-reporting data weakens transparency and accountability, and the potential for public oversight and market responses.",
  "answer_value": "transparency and accountability, and the potential for public oversight and market responses",
  "ref_id": ["ebert2024"]
}
~~~~

### 18. q176 — new_exact

Request SHA `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `transparency and accountability`; refs đã parse `['ebert2024']`.

~~~~text
{
  "explanation": "The ebert2024 passage states that limited availability of energy-reporting data significantly reduces transparency and accountability, thereby weakening the potential for public oversight and market responses. The answer_unit is \"is_blank\", so no measurement unit applies and the answer_value is a unitless categorical phrase.",
  "answer": "Limited availability of energy-reporting data weakens transparency and accountability, and thereby the potential for public oversight and market responses.",
  "answer_value": "transparency and accountability",
  "ref_id": ["ebert2024"]
}
~~~~

### 19. q176 — new_exact

Request SHA `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `public oversight and market responses`; refs đã parse `['ebert2024']`.

~~~~text
{
  "explanation": "The context states that limited availability of energy-reporting data reduces transparency and accountability, thereby weakening public oversight and market responses. The answer_unit is \"is_blank\", so no measurement unit applies and no unit conversion is needed.",
  "answer": "It weakens public oversight and market responses.",
  "answer_value": "public oversight and market responses",
  "ref_id": ["ebert2024"]
}
~~~~

### 20. q190 — historical_exact

Request SHA `330a1626a78034c74ee4664204a0b30e08d9771f59d7f6e43239f4da8d127aed`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:69`; answer_value đã parse `CodeCarbon`; refs đã parse `['zschache2025']`.

~~~~text
{
  "explanation": "The context explicitly states that the energy consumption and runtime of the inference phase were measured using the CodeCarbon package. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is a categorical software name.",
  "answer": "CodeCarbon was used to measure energy consumption during inference runs.",
  "answer_value": "CodeCarbon",
  "ref_id": ["zschache2025"]
}
~~~~

### 21. q190 — new_exact

Request SHA `330a1626a78034c74ee4664204a0b30e08d9771f59d7f6e43239f4da8d127aed`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `CodeCarbon`; refs đã parse `['morrison2025', 'zschache2025']`.

~~~~text
{
  "explanation": "The context explicitly states that the CodeCarbon package was used to measure energy consumption and runtime during the inference phase. The answer_unit is \"is_blank\", so no measurement unit applies; the answer is a categorical software package name.",
  "answer": "CodeCarbon was used to measure energy consumption during inference runs.",
  "answer_value": "CodeCarbon",
  "ref_id": ["zschache2025", "morrison2025"]
}
~~~~

### 22. q190 — new_exact

Request SHA `330a1626a78034c74ee4664204a0b30e08d9771f59d7f6e43239f4da8d127aed`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `CodeCarbon`; refs đã parse `['morrison2025', 'zschache2025']`.

~~~~text
{
  "explanation": "The context explicitly states that the energy consumption and runtime of the inference phase were measured using the CodeCarbon package, and another snippet says cumulative inference energy was measured using CodeCarbon tracking. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is a categorical software-package name.",
  "answer": "CodeCarbon was used to measure energy consumption during inference runs.",
  "answer_value": "CodeCarbon",
  "ref_id": ["zschache2025", "morrison2025"]
}
~~~~

### 23. q004 — historical_exact

Request SHA `379a614afe380ecbec53b2249c14d3e3902da53be2c2007f0072621a1eafe3d9`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:17`; answer_value đã parse `40`; refs đã parse `['luccioni2025c']`.

~~~~text
{
  "explanation": "The context states that Meta's Llama 3 family emitted 11,390 tons CO2e, which is 'over 40x' the 'five cars' estimate. The answer_unit is a multiplier, i.e. a dimensionless ratio, so I report the ratio as 40 (over 40) without including the unit name.",
  "answer": "Meta's reported Llama 3 family training emissions are over 40 times the basis of the 'five cars' estimate.",
  "answer_value": "40",
  "ref_id": ["luccioni2025c"]
}
~~~~

### 24. q004 — historical_exact

Request SHA `379a614afe380ecbec53b2249c14d3e3902da53be2c2007f0072621a1eafe3d9`; nguồn `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl:2`; answer_value đã parse `40`; refs đã parse `['luccioni2025c']`.

~~~~text
{
  "explanation": "The answer_unit is a multiplier, meaning a dimensionless ratio between Meta's Llama 3 training emissions and the basis of the 'five cars' estimate. The context directly states that Meta's Llama 3 family emitted 11,390 tons CO2e, or over 40x the 'five cars' estimate, so the multiplier is 40.",
  "answer": "Meta's reported Llama 3 family training emissions are over 40 times larger than the basis of the 'five cars' estimate.",
  "answer_value": "40",
  "ref_id": ["luccioni2025c"]
}
~~~~

### 25. q004 — new_exact

Request SHA `379a614afe380ecbec53b2249c14d3e3902da53be2c2007f0072621a1eafe3d9`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `40`; refs đã parse `['luccioni2025c']`.

~~~~text
{
  "explanation": "The context states that Meta reported the Llama 3 family emitted 11,390 tons CO2e, which is 'over 40x' the 'five cars' estimate. The requested unit is a multiplier, i.e., a dimensionless ratio, so the answer is expressed as 40 without including the unit name.",
  "answer": "Meta's reported Llama 3 family emissions are over 40 times the basis of the 'five cars' estimate.",
  "answer_value": "40",
  "ref_id": ["luccioni2025c"]
}
~~~~

### 26. q004 — new_exact

Request SHA `379a614afe380ecbec53b2249c14d3e3902da53be2c2007f0072621a1eafe3d9`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `40`; refs đã parse `['luccioni2025c']`.

~~~~text
{
  "explanation": "The context states that Meta reported the Llama 3 family emitted 11,390 tons CO2e, which is 'over 40x' the 'five cars' estimate. The answer_unit is 'multiplier', a dimensionless factor, so the value is expressed as 40 (meaning over 40 times larger).",
  "answer": "Meta's reported Llama 3 family training emissions are over 40 times larger than the basis of the 'five cars' estimate.",
  "answer_value": "40",
  "ref_id": ["luccioni2025c"]
}
~~~~

### 27. q061 — historical_exact

Request SHA `e92d8ac378b685044303febabd823681e10ccb2a33a0e3ec10f2c23c4618a552`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:49`; answer_value đã parse `is_blank`; refs đã parse `is_blank`.

~~~~text
{
  "explanation": "The context provides PUE values for data centers generally (e.g., global PUE 1.43 in 2023 in the IEA table, or 1.58 globally in another source), but it does not clearly report a global average PUE specifically for AI-dedicated data centers in 2023. PUE is a dimensionless ratio, so no unit conversion applies; because the requested specific value is unsupported, the answer is blank.",
  "answer": "The context does not clearly support a global average PUE specifically for AI-dedicated data centers in 2023.",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

### 28. q061 — new_exact

Request SHA `e92d8ac378b685044303febabd823681e10ccb2a33a0e3ec10f2c23c4618a552`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `is_blank`; refs đã parse `is_blank`.

~~~~text
{
  "explanation": "The context reports global average PUE values for data centers generally (e.g., 1.43 in 2023 in the IEA table, or 1.58 globally in another source) and for hyperscale/colocation facilities, but it does not clearly provide a global average PUE specifically for AI-dedicated data centers in 2023. PUE is a dimensionless efficiency ratio, so no unit conversion applies; because the requested specific value is unsupported, the answer is blank.",
  "answer": "The context does not provide a global average PUE specifically for AI-dedicated data centers in 2023.",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

### 29. q061 — new_exact

Request SHA `e92d8ac378b685044303febabd823681e10ccb2a33a0e3ec10f2c23c4618a552`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `is_blank`; refs đã parse `is_blank`.

~~~~text
{
  "explanation": "The context provides PUE values for data centers generally (e.g., global PUE 1.43 in 2023 in the IEA table, and 1.58 globally in another source), but it does not clearly report a global average PUE specifically for AI-dedicated data centers in 2023. PUE is a dimensionless efficiency ratio, so the requested unit would apply directly if a supported value existed; however, the substantive answer is unsupported.",
  "answer": "The context does not provide a global average PUE specifically for AI-dedicated data centers in 2023.",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

### 30. q112 — historical_exact

Request SHA `47dcff28cae96fc444fd5e03e04a93e9370e3f56c05cff86b33e309488537236`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:53`; answer_value đã parse `is_blank`; refs đã parse `is_blank`.

~~~~text
{
  "explanation": "The provided context discusses AI model growth, data center energy, and carbon emissions, and contains no information about an elephant's weight. Although the requested answer_unit is lbs, no weight value in pounds or any convertible measurement is provided, so the substantive answer is unsupported.",
  "answer": "The provided context does not state an elephant's weight.",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

### 31. q112 — new_exact

Request SHA `47dcff28cae96fc444fd5e03e04a93e9370e3f56c05cff86b33e309488537236`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `is_blank`; refs đã parse `is_blank`.

~~~~text
{
  "explanation": "The provided context discusses AI energy use, data centers, and carbon emissions, but it does not contain any information about an elephant's weight. Therefore, the requested answer in pounds (lbs) cannot be supported or calculated from the context.",
  "answer": "The provided context does not state how much an elephant weighs.",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

### 32. q112 — new_exact

Request SHA `47dcff28cae96fc444fd5e03e04a93e9370e3f56c05cff86b33e309488537236`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `is_blank`; refs đã parse `is_blank`.

~~~~text
{
  "explanation": "The provided context discusses AI energy use, data centers, and carbon emissions, but it does not contain any information about an elephant's weight. Therefore, the requested value in lbs is unsupported, and the answer is blank.",
  "answer": "The context does not provide an elephant's weight.",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

### 33. q150 — historical_exact

Request SHA `4dd0eca1bbc8503274d64b10f6b6b00ad4bfc06a95d51d6236be75d5a5ddf56a`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:65`; answer_value đã parse `[304,360]`; refs đã parse `['hybridcluster2024', 'jegham2025']`.

~~~~text
{
  "explanation": "The context gives GPT-4o's projected 2025 annual inference energy as 391,509–463,269 MWh and GPT-3's training energy as 1,287 MWh. The answer_unit is a multiplier, so I compute the dimensionless ratio by dividing GPT-4o's annual inference MWh by GPT-3's training MWh, yielding about 304–360 times.",
  "answer": "GPT-4o's projected 2025 inference energy is roughly 304 to 360 times the energy used to train GPT-3.",
  "answer_value": "[304,360]",
  "ref_id": ["jegham2025", "hybridcluster2024"]
}
~~~~

### 34. q150 — historical_exact

Request SHA `4dd0eca1bbc8503274d64b10f6b6b00ad4bfc06a95d51d6236be75d5a5ddf56a`; nguồn `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl:6`; answer_value đã parse `[304,360]`; refs đã parse `['hybridcluster2024', 'jegham2025']`.

~~~~text
{
  "explanation": "The context gives GPT-4o's projected 2025 inference energy as 391,509–463,269 MWh/year and GPT-3's training energy as 1,287 MWh. The answer_unit is a multiplier, so I compute the dimensionless ratio by dividing GPT-4o annual inference energy by GPT-3 training energy, yielding about 304–360 times.",
  "answer": "GPT-4o's projected 2025 inference energy is roughly 304 to 360 times the energy used to train GPT-3.",
  "answer_value": "[304,360]",
  "ref_id": ["jegham2025", "hybridcluster2024"]
}
~~~~

### 35. q150 — new_exact

Request SHA `4dd0eca1bbc8503274d64b10f6b6b00ad4bfc06a95d51d6236be75d5a5ddf56a`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `[304,360]`; refs đã parse `['chen2025grid', 'hybridcluster2024', 'jegham2025', 'li2025b', 'patterson2021']`.

~~~~text
{
  "explanation": "The context gives GPT-4o's projected 2025 inference energy as 391,509–463,269 MWh/year and GPT-3's training energy as 1,287 MWh. The answer_unit is 'multiplier', so I compute the dimensionless ratio by dividing GPT-4o annual inference energy by GPT-3 training energy: 391,509/1,287 ≈ 304 and 463,269/1,287 ≈ 360.",
  "answer": "GPT-4o's projected 2025 inference energy is roughly 304 to 360 times the energy used to train GPT-3.",
  "answer_value": "[304,360]",
  "ref_id": ["jegham2025", "li2025b", "hybridcluster2024", "patterson2021", "chen2025grid"]
}
~~~~

### 36. q150 — new_exact

Request SHA `4dd0eca1bbc8503274d64b10f6b6b00ad4bfc06a95d51d6236be75d5a5ddf56a`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `[304,360]`; refs đã parse `['jegham2025', 'li2025b']`.

~~~~text
{
  "explanation": "The context gives GPT-4o's projected 2025 annual inference energy as 391,509–463,269 MWh and GPT-3's training energy as 1,287 MWh. The answer_unit is 'multiplier', so I compute the dimensionless ratio of GPT-4o inference energy to GPT-3 training energy: 391,509/1,287 ≈ 304 and 463,269/1,287 ≈ 360.",
  "answer": "GPT-4o's projected 2025 inference energy is roughly 304 to 360 times the energy used to train GPT-3.",
  "answer_value": "[304,360]",
  "ref_id": ["jegham2025", "li2025b"]
}
~~~~

### 37. q264 — historical_exact

Request SHA `a1d000c2f5bbf017fd6c636186c06761453ee5a3c4ff9021affe251d72b6b89d`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:37`; answer_value đã parse `4`; refs đã parse `['wpf2026']`.

~~~~text
{
  "explanation": "The visual evidence for the Wisconsin data center map states that the legend contains four distinct project-status categories: Cancelled, Paused, Planned, and Running. The answer_unit is 'categories', so the answer_value is the count of those distinct legend categories, expressed as 4 without including the unit name.",
  "answer": "The legend shows 4 distinct project-status categories.",
  "answer_value": "4",
  "ref_id": ["wpf2026"]
}
~~~~

### 38. q264 — historical_exact

Request SHA `a1d000c2f5bbf017fd6c636186c06761453ee5a3c4ff9021affe251d72b6b89d`; nguồn `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl:13`; answer_value đã parse `4`; refs đã parse `['wpf2026']`.

~~~~text
{
  "explanation": "The visual evidence for the Wisconsin data center map states that the legend contains four distinct project-status categories: Cancelled, Paused, Planned, and Running. The answer_unit is 'categories', so the answer_value is the count of those distinct legend categories, expressed as 4 without the unit name.",
  "answer": "The legend shows 4 distinct project-status categories.",
  "answer_value": "4",
  "ref_id": ["wpf2026"]
}
~~~~

### 39. q264 — new_exact

Request SHA `a1d000c2f5bbf017fd6c636186c06761453ee5a3c4ff9021affe251d72b6b89d`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `4`; refs đã parse `['wpf2026']`.

~~~~text
{
  "explanation": "The visual evidence for the Wisconsin data center map states that the legend contains four distinct project-status categories: Cancelled, Paused, Planned, and Running. The answer_unit is 'categories', so the answer_value is the count of those distinct legend categories, expressed as 4 without the unit name.",
  "answer": "The legend shows 4 distinct project-status categories.",
  "answer_value": "4",
  "ref_id": ["wpf2026"]
}
~~~~

### 40. q264 — new_exact

Request SHA `a1d000c2f5bbf017fd6c636186c06761453ee5a3c4ff9021affe251d72b6b89d`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `4`; refs đã parse `['wpf2026']`.

~~~~text
{
  "explanation": "The provided visual evidence for the Wisconsin data center map states that the legend contains four distinct project-status categories: Cancelled, Paused, Planned, and Running. The answer_unit is \"categories,\" so I count the distinct legend categories and report the count as 4 without including the unit name.",
  "answer": "The legend shows 4 distinct project-status categories.",
  "answer_value": "4",
  "ref_id": ["wpf2026"]
}
~~~~

### 41. q252 — historical_exact

Request SHA `1d99cb90651ae80cb1f86353e9fcf2aa21dad3fcc13bed8f26c40d84beb9f506`; nguồn `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESPONSES.jsonl:33`; answer_value đã parse `4`; refs đã parse `['gao2025', 'morrison2025']`.

~~~~text
{
  "explanation": "The context states that one industry expert gives the lifetime of a GPU as 4 years, and another source says the authors assume a 4-year lifespan for their GPUs. The answer_unit is years, so the supported value is expressed as 4 in that unit without including the unit name in answer_value.",
  "answer": "The estimated GPU lifetime supported by the context is 4 years.",
  "answer_value": "4",
  "ref_id": ["gao2025", "morrison2025"]
}
~~~~

### 42. q252 — new_exact

Request SHA `1d99cb90651ae80cb1f86353e9fcf2aa21dad3fcc13bed8f26c40d84beb9f506`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=1`; answer_value đã parse `is_blank`; refs đã parse `is_blank`.

~~~~text
{
  "explanation": "The context does not clearly provide an estimated average GPU lifetime before retirement specifically for AI data centers in 2024. It contains conflicting or indirect figures—4 years for GPU lifetime, about 5 years theoretical GPU life, and 5.7-year server lifetime assumptions by 2023—so the requested value in years is not clearly supported.",
  "answer": "is_blank",
  "answer_value": "is_blank",
  "ref_id": "is_blank"
}
~~~~

### 43. q252 — new_exact

Request SHA `1d99cb90651ae80cb1f86353e9fcf2aa21dad3fcc13bed8f26c40d84beb9f506`; nguồn `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate=2`; answer_value đã parse `4`; refs đã parse `['gao2025', 'morrison2025']`.

~~~~text
{
  "explanation": "The context states that, according to one industry expert, the lifetime of a GPU is 4 years, and another source says it assumes a 4-year lifespan for GPUs. The answer_unit is years, so the numeric value is expressed as 4 years without including the unit name in answer_value.",
  "answer": "The estimated GPU lifetime is 4 years.",
  "answer_value": "4",
  "ref_id": ["gao2025", "morrison2025"]
}
~~~~

## Nguồn và giới hạn

- `Score.py` và `data/raw/Score.py` có cùng SHA-256 `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`. Kết quả F1 ở mục 1 được kiểm tra bằng `Score.score()` trên đúng 60 cặp đã lưu.
- Dữ liệu matched: `outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_RESULTS.json` và manifest tương ứng. Lịch sử 43 response: `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_EXPERIMENT_RESULTS.json`. Không có lời gọi trả phí, không thay Score.py hay artifact đóng băng.
- File này trình bày gold và raw outputs của tập phát triển đã lộ; không dùng làm evaluation độc lập hay bằng chứng passage support. Bốn ngoại lệ displacement đã được chấp nhận trước đó vẫn giữ nguyên phạm vi.

## 8. Gold document trong context và thứ hạng

Phạm vi: 60 cặp matched đã lưu. CP có **11** câu F1 < 1; comparator có **12**, hợp hai arm **12** (q176 chỉ thiếu F1 ở comparator). CP có **4** câu value sai: q009, q029, q052, q183. Hợp của các nhóm này là **14 câu**, không phải 13 câu F1 thiếu ở riêng CP. Bảng dưới liệt kê đủ 14 để không bỏ q176, q052 hoặc q183.

Hạng là **vị trí 1-based theo lần xuất hiện đầu tiên của mỗi document ID khác nhau** trong các opening tag `[ref_id=...]` của hai message thuộc effective request đã pin; tag lặp cho cùng doc chỉ tính một lần. Đây là thứ tự xuất hiện trong prompt, không phải score/rank nội bộ của retriever và không đo vị trí token hay độ nổi bật; vì prompt có dense context, evidence B5/C2, RAFR và recovery cùng nhau, không thể gán hạng này cho một retrieval stage cụ thể. `—` = không tìm thấy opening tag của gold doc trong request. Với response reuse có điều kiện, đối chiếu effective request/model-visible content đã được dùng trong matched comparison, không khẳng định exact request SHA của response đó.

Document có mặt nhưng không cite là **bỏ sót gold ID ở bước output/attribution**, còn doc vắng là **thiếu gold document trong evidence được cung cấp**. Không thể kết luận doc có chứa passage phù hợp, M1 thực sự nhìn thấy/hiểu passage đó, hoặc lỗi gốc chắc chắn là retriever: có thể do retrieval, packing, recovery, quyền truy cập nguồn hay gold chưa exhaustive; non-gold cite cũng có thể hỗ trợ câu trả lời. Trường hợp cite thừa có thể làm F1 < 1 dù không bỏ gold.

| qid | Nhóm | Gold doc: hạng trong CP | CP refs đã cite | F1 CP | Value CP đúng? |
|---|---|---|---|---:|---|
| q009 | CP F1, CP value | jegham2025: 8, patterson2021: — | chen2025grid, shehabi2024 | 0.0000 | không |
| q025 | CP F1 | luccioni2025a: 1 | luccioni2025a, wu2021b | 0.6667 | có |
| q029 | CP F1, CP value | amazon2023: 2, li2025b: 9 | amazon2023, talukder2026 | 0.5000 | không |
| q052 | CP value | luccioni2024: 1 | luccioni2024 | 1.0000 | không |
| q057 | CP F1 | tokenpowerbench2025: — | caravaca2025, husom2024, tokens2watthours2026 | 0.0000 | có |
| q086 | CP F1 | shehabi2024: 3, wpf2026: 10 | gao2025, guidiburden2024 | 0.0000 | có |
| q138 | CP F1 | bolaoszuiga2026: —, li2025b: 2, shehabi2024: 8 | guidi2026, li2025b, morrison2025 | 0.3333 | có |
| q150 | CP F1 | jegham2025: 1, patterson2021: 13 | hybridcluster2024, jegham2025 | 0.5000 | có |
| q156 | CP F1 | patterson2021: 1, strubell2019: 32 | dodge2022, patterson2021 | 0.5000 | có |
| q171 | CP F1 | agl2025: 1 | agl2025, glc2025 | 0.6667 | có |
| q176 | B F1 | ebert2024: 2 | ebert2024 | 1.0000 | có |
| q183 | CP value | luccioni2024: 2 | luccioni2024 | 1.0000 | không |
| q190 | CP F1 | luccioni2024: —, zschache2025: 20 | morrison2025, zschache2025 | 0.5000 | có |
| q252 | CP F1 | gao2025: 4 | gao2025, morrison2025 | 0.6667 | có |

Trong 11 câu CP F1 < 1, **4 câu** có ít nhất một gold doc vắng: q009 (`patterson2021`), q057 (`tokenpowerbench2025`), q138 (`bolaoszuiga2026`), q190 (`luccioni2024`). **7 câu** có đủ mọi gold doc ID trong context: q025, q029, q086, q150, q156, q171, q252. Trong 7 câu đó, q025/q171/q252 cite đủ gold nhưng có citation thừa; q029/q086/q150/q156 bỏ ít nhất một gold ID. q009 và q138 vừa có gold vắng vừa bỏ một gold đang hiện diện. Passage-level sufficiency vẫn cần kiểm tra riêng.

**Toàn bộ document ID hiện diện trong context CP**, theo đúng thứ tự xuất hiện đầu tiên (không phải retriever rank):

- **q009** (21 doc): 1. chen2025grid; 2. iea2025; 3. abera2026; 4. liu2019; 5. haghshenas2024; 6. luccioni2023; 7. shehabi2024; 8. jegham2025; 9. jiang2019; 10. anthony2020; 11. wpf2026; 12. li2025b; 13. morrison2025; 14. meulemeester2022; 15. han2024; 16. bolaoszuiga2026; 17. hybridcluster2024; 18. rubei2025; 19. schwartz2019; 20. luccioni2025a; 21. han2026.
- **q025** (16 doc): 1. luccioni2025a; 2. iea2025; 3. amazon2023; 4. wu2021b; 5. strubell2019; 6. bolaoszuiga2026; 7. qiu2021; 8. gao2025; 9. luccioni2024; 10. schwartz2019; 11. patterson2021; 12. khan2025; 13. han2026; 14. hanafy2025; 15. luccioni2025c; 16. shehabi2024.
- **q029** (16 doc): 1. talukder2026; 2. amazon2023; 3. han2026; 4. shehabi2024; 5. bolaoszuiga2026; 6. gao2025; 7. shumba2024; 8. morrison2025; 9. li2025b; 10. agl2025; 11. jegham2025; 12. iea2025; 13. han2024; 14. guidi2026; 15. bisht2022; 16. ebert2024.
- **q052** (25 doc): 1. luccioni2024; 2. iea2025; 3. chen2025grid; 4. santos2022; 5. zhang2026; 6. fu2024; 7. rubei2025; 8. caravaca2025; 9. inoue2019; 10. chung2025; 11. zschache2025; 12. husom2024; 13. ebert2024; 14. pronk2025; 15. lin2023; 16. hassid2024; 17. johnson2026; 18. luccioni2025c; 19. luccioni2023; 20. tokenpowerbench2025; 21. sobhani2025; 22. mlperfpower2024; 23. eiadc2025; 24. dutt2025; 25. li2025b.
- **q057** (17 doc): 1. caravaca2025; 2. husom2024; 3. tokens2watthours2026; 4. ngoho2026; 5. rubei2025; 6. chung2025; 7. pronk2025; 8. argerich2026; 9. arafa2020; 10. fernandez2025; 11. mehlin2023; 12. bakhtiarifard2022; 13. amazon2023; 14. haghshenas2024; 15. lei2026; 16. wang2026; 17. iea2025.
- **q086** (19 doc): 1. gao2025; 2. dodge2022; 3. shehabi2024; 4. han2026; 5. ebert2024; 6. guidiburden2024; 7. chen2025grid; 8. bolaoszuiga2026; 9. li2025b; 10. wpf2026; 11. iea2025; 12. talukder2026; 13. lei2025server; 14. chung2025; 15. cottier2024; 16. han2024; 17. anthony2020; 18. patel2025; 19. guidi2026.
- **q138** (14 doc): 1. han2026; 2. li2025b; 3. luccioni2025a; 4. agl2025; 5. amazon2023; 6. chen2025grid; 7. gao2025; 8. shehabi2024; 9. talukder2026; 10. khalatbarisoltani2026; 11. guidi2026; 12. syed2026; 13. iea2025; 14. morrison2025.
- **q150** (22 doc): 1. jegham2025; 2. samsi2024; 3. fu2024; 4. iea2025; 5. hybridcluster2024; 6. xia2024; 7. li2025b; 8. greenserv2026; 9. shumba2024; 10. chen2025grid; 11. haase2025; 12. ngoho2026; 13. patterson2021; 14. johnson2026; 15. morrison2025; 16. ebert2024; 17. luccioni2024; 18. liang2026; 19. wattgpu2026; 20. eiadc2025; 21. dutt2025; 22. argerich2026.
- **q156** (34 doc): 1. patterson2021; 2. jegham2025; 3. han2026; 4. guidiburden2024; 5. shumba2024; 6. chen2025grid; 7. meulemeester2022; 8. dodge2022; 9. ebert2024; 10. iea2025; 11. li2025b; 12. tokens2watthours2026; 13. luccioni2023; 14. qiu2021; 15. wattgpu2026; 16. khalatbarisoltani2026; 17. morrison2025; 18. luccioni2025c; 19. cottier2024; 20. han2024; 21. shehabi2024; 22. liang2026; 23. syed2026; 24. mlperfpower2024; 25. selvam2021; 26. wu2021a; 27. luccioni2025b; 28. amazon2023; 29. chung2025; 30. anthony2020; 31. gao2025; 32. strubell2019; 33. bolaoszuiga2026; 34. johnson2026.
- **q171** (5 doc): 1. agl2025; 2. han2026; 3. glc2025; 4. talukder2026; 5. shumba2024.
- **q176** (11 doc): 1. iea2025; 2. ebert2024; 3. wattgpu2026; 4. tokens2watthours2026; 5. patel2025; 6. chen2025grid; 7. shehabi2024; 8. guidiburden2024; 9. liang2026; 10. lei2026; 11. han2024.
- **q183** (22 doc): 1. iea2025; 2. luccioni2024; 3. chen2025grid; 4. santos2022; 5. rubei2025; 6. husom2024; 7. fu2024; 8. mlperfpower2024; 9. tokenpowerbench2025; 10. chung2025; 11. caravaca2025; 12. ebert2024; 13. luccioni2023; 14. johnson2026; 15. claen2023; 16. inoue2019; 17. shumba2024; 18. haase2025; 19. shehabi2024; 20. lei2026; 21. ngoho2026; 22. lin2023.
- **q190** (31 doc): 1. caravaca2025; 2. hybridcluster2024; 3. fu2024; 4. yarally2023; 5. pronk2025; 6. tokens2watthours2026; 7. strubell2019; 8. mlperfpower2024; 9. chung2025; 10. lei2026; 11. ebert2024; 12. fernandez2025; 13. greenserv2026; 14. tokenpowerbench2025; 15. meulemeester2022; 16. husom2024; 17. bakhtiarifard2022; 18. rubei2025; 19. mehlin2023; 20. zschache2025; 21. morrison2025; 22. argerich2026; 23. ngoho2026; 24. johnson2026; 25. liang2026; 26. haase2025; 27. sobhani2025; 28. wattgpu2026; 29. santos2022; 30. anthony2020; 31. arafa2020.
- **q252** (22 doc): 1. morrison2025; 2. shehabi2024; 3. lei2026; 4. gao2025; 5. abera2026; 6. luccioni2025a; 7. liang2026; 8. chen2025grid; 9. argerich2026; 10. haghshenas2024; 11. han2026; 12. syed2026; 13. amazon2023; 14. samsi2024; 15. stone2022; 16. meulemeester2022; 17. iea2025; 18. cottier2024; 19. patterson2021; 20. ebert2024; 21. vanderbauwhede2024; 22. chung2025.

Các gold doc rank trong comparator cũng đã kiểm tra; ở 14 câu trên, hạng gold của comparator và CP giống nhau theo quy ước unique-first-document này. Điều đó không chứng minh các passage, thứ tự snippet hay evidence con giống nhau; riêng q176 target span chỉ xuất hiện sau child descent trong CP.

## 9. Nguyên văn câu hỏi và gold answer của năm câu

### q009

**Question:** Training GPT-3 consumes how many U.S. household-years of electricity?

**Gold answer:** ~119 household-years

**Gold answer_value:** `[116.9,121.7]`; **answer_unit:** `household-years`; **gold refs:** `['patterson2021', 'jegham2025']`.

### q029

**Question:** Using the reported per-kWh water consumed generating U.S. electricity and the water-use effectiveness Amazon reports for AWS data centers, how many times more water does the electricity consume off-site than the data center uses on-site?

**Gold answer:** About 17 times (3.1 vs 0.18 L/kWh)

**Gold answer_value:** `[16.9,17.6]`; **answer_unit:** `multiplier`; **gold refs:** `['li2025b', 'amazon2023']`.

### q052

**Question:** What is the average energy consumption, in kWh per 1,000 inferences, at the very top of the range reported across tasks, which is reached by image generation?

**Gold answer:** 2.9 kWh

**Gold answer_value:** `2.9`; **answer_unit:** `kWh`; **gold refs:** `['luccioni2024']`.

### q183

**Question:** What is the average energy consumption, in kWh, for performing 1,000 image generation inferences?

**Gold answer:** 2.907 kWh

**Gold answer_value:** `2.907`; **answer_unit:** `kWh`; **gold refs:** `['luccioni2024']`.

### q176

**Question:** What does limited availability of energy-reporting data weaken, in an analysis of AI regulation?

**Gold answer:** Transparency and accountability, and therefore public oversight and market responses

**Gold answer_value:** `transparency and accountability`; **answer_unit:** `is_blank`; **gold refs:** `['ebert2024']`.

Lưu ý q176: gold `answer_value` chỉ là `transparency and accountability`, trong khi gold `answer` có thêm hệ quả `public oversight and market responses`. Scorer so `answer_value`, không so nội dung câu `answer`; vì vậy ranh giới answer field có thể ảnh hưởng điểm. Hai giá trị q052 2.9 và q183 2.907 là gold khác nhau dù cùng nguồn; chênh lệch vượt tolerance số trong scorer.

## 10. Số câu effect/consequence trong phần train được phép dùng

Không mở hay duyệt toàn bộ `train_QA`: tập được phép dùng ở đây là **60 câu phát triển đã lộ**, không phải toàn bộ train. Phân loại thủ công theo wording của question, không nhìn prediction để gán nhãn; đây là một tập chọn lọc cho development, không đại diện prevalence của train.

- **Định nghĩa hẹp — câu qualitative yêu cầu nêu trực tiếp tác động/hệ quả của một yếu tố:** **1/60 (1.7%)**, q176. Câu này hỏi cái gì bị suy yếu, không yêu cầu nêu thêm toàn bộ hệ quả downstream.
- **Định nghĩa rộng — bao gồm câu định lượng tác động của can thiệp, kiểm tra tác dụng của phương pháp hoặc xác nhận lời giải thích nhân quả:** **6/60 (10%)**: q023 (thay model và mức tăng emission), q056 (whole-system measurement capture gì, True/False), q104 (tác động tối ưu hóa lên emission), q176 (thông tin hạn chế làm suy yếu gì), q390 (caching cải thiện hiệu suất bao nhiêu), q574 (True/False về nguyên nhân estimate sai). Năm câu ngoài q176 khác task type và không phải toàn bộ là qualitative answer-boundary.
- q293 hỏi **tên** một hiện tượng rebound đã mô tả, không yêu cầu liệt kê consequence, nên loại khỏi cả hai nhóm. q057 hỏi một chỉ số có đủ để chẩn đoán driver không; không tính là câu hỏi trực tiếp về effect.

Kết luận về phạm vi: 1 câu hẹp là tín hiệu để kiểm tra lỗi answer-boundary, nhưng quá ít và được chọn theo development để ước lượng nhu cầu toàn train hoặc biện minh tự động cho một component mới. Cần tiêu chí gán nhãn độc lập và mẫu được phép lớn hơn trước khi quyết định build. Không dùng 15 câu zero-touch.

## 11. Mục tiêu 0.96, test ẩn, tài nguyên còn lại

**0.96 chưa có metric và phạm vi được xác nhận.** Nếu dùng đúng `Score.py` mặc định, metric là điểm weighted có citation F1; trên 60 cặp đã lưu CP = 0.9278, comparator = 0.9222. Số CP 0.9234 và comparator 0.9184 là phép tổng hợp dùng citation Jaccard của script cũ. Không có bằng chứng trong task xác định 0.96 là mục tiêu cho dev 60, toàn train hay leaderboard ẩn; không thể hoán đổi các phạm vi này. Chỉ một evaluation được ủy quyền trên tập và metric định trước mới đo được mục tiêu đó.

Code docstring `repro/stage17/submit_pipeline.py` mô tả **317 Kaggle test questions**, nhưng đây là con số được ghi trong code chứ chưa được xác nhận độc lập là số hiện hành; không có phân phối loại câu, gold hay public/private split của test ẩn. Không mở test/holdout để suy đoán. Accounting snapshot lịch sử ghi 245 câu thuộc eligible population, 41 chưa lộ theo định nghĩa Stage 17 sau gate 3, nhưng audit nghiêm ngặt hơn xác định 26/41 đã từng bị chạm và còn **15 strict zero-touch**. 15 câu này đang được giữ cho Stage 19, không phải tập train tùy ý được phép sử dụng; số chưa lộ đủ điều kiện làm held-out bổ sung mà không dùng 15 câu này **chưa được xác định**. Các con số là snapshot của audit, không khẳng định cho toàn train mọi thời điểm.

## 12. Ràng buộc vận hành và dữ liệu lặp

- Multi-sample hoặc nhiều model: code/provider từng thực hiện nhiều lần và nhiều model trong các study được cho phép riêng, nhưng không có quy định cuộc thi hoặc production nào trong artifact xác nhận số mẫu/model được phép và ngân sách runtime cụ thể. Các experiment trước không phải authorization cho inference mới; selector, self-consistency và challenger đang HOLD.
- Không có budget/latency SLA mỗi câu được ấn định. Để tham khảo, 24 repeat native đã trả tổng **$0.017274508**, tức trung bình khoảng **$0.000720/lượt**, có prompt cache; tổng latency 98.25 giây, trung bình khoảng **4.09 giây/lượt**. Đây là đo ở một study/caching/provider cụ thể, không phải cam kết, giới hạn hay cost end-to-end (không bao gồm mọi retrieval/visual/planner). Pricing và routing phải kiểm tra lại trước khi gọi. Hard cap, ledger tuần tự, reservation an toàn và không retry request chưa rõ kết quả vẫn áp dụng. Reservation q057 **$0.008842312** giữ nguyên.
- Post-processing: frozen D1 đã có các quy tắc serialization có điều kiện được nêu ở mục 1; không có căn cứ khẳng định ban tổ chức cấm hoặc cho phép mọi rule khác. Session hiện giữ numerical canonicalization/global rounding trên HOLD; không tự thêm rule sửa answer_value hoặc gold-specific mapping.
- Không có thí nghiệm lặp native đầy đủ, đồng nhất trên toàn 60. Audit lịch sử tìm **11 nhóm exact-request lặp trên 9 câu**, mỗi nhóm 2 response; **19 câu** có so sánh model-visible match khác routing, yếu hơn exact. Sau đó thực hiện thêm 24 lượt trên 12 câu: **43 exact-body response tổng cộng** cho 12 câu. Mục 7 chứa đủ raw 43. Không được ngoại suy tính ổn định của 48 câu còn lại từ đó.

## 13. Điểm theo loại trên 60 câu đã dùng

Heuristic type từ cú pháp gold và câu True/False; không phải cột nhãn type độc lập. Điểm là **Score.py F1** tính lại, không dùng Jaccard cũ. Số nhỏ, chọn mẫu development; không đại diện toàn train hay test ẩn.

| Loại | n | B đúng value | B điểm F1 | CP đúng value | CP điểm F1 | CP citation F1 TB |
|---|---:|---:|---:|---:|---:|---:|
| số scalar | 29 | 28/29 | 0.9626 | 27/29 | 0.9414 | 0.9655 |
| boolean | 10 | 10/10 | 0.9600 | 10/10 | 0.9600 | 0.8000 |
| range | 10 | 8/10 | 0.8000 | 8/10 | 0.8000 | 0.7500 |
| category | 7 | 6/7 | 0.8310 | 7/7 | 0.9667 | 0.8333 |
| NA | 2 | 2/2 | 1.0000 | 2/2 | 1.0000 | 1.0000 |
| list | 2 | 2/2 | 1.0000 | 2/2 | 1.0000 | 1.0000 |

Theo cờ `CrossPaper=1` của chính gold trong 60 câu, có **9 câu**, CP đúng value 7/9, citation F1 trung bình 0.6111, điểm F1 0.7556. Giao với scalar/range/list có **7 câu** (q009, q029, q134, q149, q150, q156, q221), CP đúng value 5/7, citation F1 0.6429, điểm 0.7143. Hai lỗi value là q009/q029; các lỗi q052/q183 là scalar precision, không thuộc CrossPaper theo cờ này. Đây là phân tích mô tả mẫu rất nhỏ, không chứng minh nguyên nhân số học hay ưu thế một intervention.

## 14. Kiểm tra operands và context nguyên văn của bốn câu

**q009:** không tìm thấy literal `10,791` hay `10791` trong user prompt CP. Tuy nhiên context `jegham2025` nêu 377,685 MWh/năm cho 35,000 hộ; phép chia cho **10,791 kWh/hộ/năm**. Cùng context có 1,287 MWh để train GPT-3; từ hai thông tin đó có thể suy ra khoảng 119.3 household-years. Vì thế “literal vắng” không có nghĩa là không thể suy ra denominator. Gold doc `patterson2021` vắng, nhưng nguồn visible `jegham2025` cung cấp các số trên; cần phân biệt support thực tế với gold citation.

**q029:** literal `3.1 L/kWh` có trong context dưới `li2025b` (U.S. national average consumption); `3.14 L/kWh` cũng xuất hiện ở các passage khác; `0.18` L/kWh xuất hiện dưới `amazon2023`. Do đó cả operand gần gold 3.1 và denominator 0.18 đều được hiển thị, dù lỗi chọn scope/operand không thể quy nguyên nhân chỉ bằng sự hiện diện literal.

Bốn khối sau là **user message đầy đủ, nguyên văn** từ effective CP request đã pin; gồm question, toàn bộ evidence và answer cue, không lược context. System message chung nằm ở mục 4. Hash là SHA-256 canonical của full request, đã kiểm lại; routing khác response reuse được mô tả ở mục 6. Gold `supporting_materials` và `explanation` được chép nguyên văn từ đúng 60 câu đã lộ.

### q009 — gold và full user message

**Gold answer:** ~119 household-years

**Gold answer_value / unit:** `[116.9,121.7]` / `household-years`.

**Gold supporting_materials (nguyên văn):**

~~~~~~~~text
Patterson 2021: GPT-3 training = 1287 MWh. Jegham 2025: 35,000 U.S. households consume 377,685 MWh/yr (= 10.79 MWh per household-year).
~~~~~~~~

**Gold explanation (nguyên văn):**

~~~~~~~~text
Evidence: combination. 377,685 MWh / 35,000 = 10.79 MWh per household-year; 1287 MWh / 10.79 = ~119 household-years. Scored as a +-2% bracket around the exact derivation (119.2661) so the contestant's rounding path does not decide the score.
~~~~~~~~

**Full user message — request SHA `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48`:**

~~~~~~~~text
You will be given a question and context snippets taken from documents.
You must follow these rules:
- Use only the provided context; do not rely on external knowledge.
- If the context does not clearly support an answer, use "is_blank".
- The additional info JSON contains an "answer_unit" field; you MUST interpret what this unit means and explain how you apply it in your reasoning.
- Express answer_value in that unit and do NOT include the unit name in answer_value.
- If the answer is a numeric range, format it as [lower,upper] using the requested unit.

Additional info (JSON): {"answer_unit": "household-years"}

Question: Training GPT-3 consumes how many U.S. household-years of electricity?

Context:
[ref_id=chen2025grid] For example, training GPT-3 is estimated to have
consumed 1.29 GWh of electricity [5];
---
[ref_id=chen2025grid] 6
2024 Sustainability Report states an average PUE of 1.08
across its data centers [49]. It indicates that IT computing
dominates the electricity consumption of these data centers.
B. AI Computing Load Patterns at Different Stages
Since AI computing constitutes the dominant share of
electricity consumption in AI data centers, this subsection
analyzes its load patterns and characteristics across the four
main stages of AI model workflows: preparation, training,
fine-tuning, and inference [3], [50].
1) Preparation Stage: The preparation stage aims to pre-
pare the AI model architecture and data before formal training
begins [50]. It includes: (i) model preparation: designing or
selecting a base AI model, configuring model size, param-
eters, architecture, precision settings, and conducting early-
phase experimental testing; and (ii) data acquisition and
pre-processing: LLMs, which contain billions to hundreds
of billions of parameters, require massive training datasets
(often terabytes in size) that cover a broad range of content
and are collected from diverse sources such as Wikipedia
[51], CommonCrawl [52], BookCorpus [53], Reddit posts,
GitHub codes, and other text datasets [1]. These raw datasets
must be cleaned and preprocessed into training-ready formats
(e.g., tokenization, normalization, augmentation). The extract-
transform-load pipelines often rely on distributed computing
clusters that consume significant electricity during large-scale
pre-processing [54]. Well-designed AI models and carefully
processed data are critical to the model training efficiency. Em-
pirical results in [55] show that data-centric approaches, such
as removing redundant samples from datasets or performing
effective feature selection, can drastically reduce the energy
consumption of model training by more than 90%, underscor-
ing the importance of developing Green AI [55]. Nevertheless,
the preparation stage is flexible and widely dispersed, with
the workloads varying substantially depending on factors such
as the choice of data processing libraries and tools [56], the
deployment environment, and the workflow structure, making
its electricity consumption difficult to quantify precisely.
2) Training Stage: The training stage is the most electricity-
intensive phase of AI development, particularly for LLMs.
During this process, computing hardware operates at near-peak
capacity for extended periods, which often runs continuously
for days or weeks, resulting in a significant and sustained
power draw. For example, training GPT-3 is estimated to have
consumed 1.29 GWh of electricity [5]; this intensive process
involved approximately 14.8 days of continuous computation
on 10,000 NVIDIA V100 GPUs in a Microsoft data center
[5]. Furthermore, training GPT-4 required an estimated over 50
GWh of electricity, approximately 40 times more than GPT-3,
and equivalent to nearly 0.02% of California’s annual elec-
tricity consumption1 [6], [7]. Similar LLMs, such as Meta’s
LLaMA series and Google’s Gemini, require tens of thousands
of high-performance GPUs operating in parallel for training,
1OpenAI does not officially disclose the energy consumption data for
training its GPT models. The figures cited are estimates based on third-party
analysis and research.
resulting in exceptionally high electricity consumption, often
ranging from hundreds to thousands of MWh.
Typical electricity load patterns during the training stage
include: (i) Initial load ramp-up phase: at the beginning of
training, resource utilization gradually increases as datasets are
loaded into memory and distributed across computing nodes,
creating a short period of escalating demand [17]. (ii) Constant
high demand: computing hardware operates at near-maximum
utilization for prolonged periods with very high power load
throughout the training stage [20]. (iii) Rapid and large power
fluctuations: the alternation between a power-intensive com-
putation phase and a less power-demanding communication
phase in the training stage often leads to large power swings
[18]. Besides, tasks such as checkpointing, intermediate result
saving, and large-scale data transfers between nodes can
cause brief but pronounced spikes in electricity consumption;
additional transient surges may occur when training is paused
and resumed [17], [57]. (iv) High cooling load: sustained full-
power operation of GPUs and supporting equipment produces
substantial heat, requiring cooling systems to operate at ele-
vated capacity, which significantly increases total energy use.
Electricity consumption during the training stage is affected
by many factors, such as AI model architecture and train-
ing configuration choices, such as batch size and numerical
precision requirements. Several strategies have been proposed
to improve training efficiency. For example, reference [58]
showed that power-capping, which limits the maximum power
a GPU can consume, enables a 15% decrease in energy usage
with a marginal increase in overall computation time. Other
approaches include dynamically adjusting training parameters
based on convergence progress and implementing early stop-
ping when performance improvements plateau.
3) Fine-tuning Stage: The fine-tuning stage adapts a pre-
trained AI model to a specific downstream task [59], such as
legal text analysis, medical report summarization, or customer
service chatbots. Since the AI model has already undergone
extensive pre-training, fine-tuning typically requires substan-
tially less computation and electricity than training from
scratch. Empirical measurements in [60] show that pre-training
BERT consumes electricity equivalent to approximately 400
to 45,000 fine-tuning runs, depending on the dataset size and
task complexity. Nevertheless, as fine-tuning often involves
smaller datasets, frequent evaluation cycles, and hyperparam-
eter tuning, power use tends to be more variable. Rather than
maintaining a sustained high baseline, fine-tuning workloads
typically exhibit intermittent bursts of GPU utilization fol-
lowed by lower activity periods.
Typical electricity use patterns during fine-tuning include:
(i) moderate average demand, generally lower than full pre-
training but varying by model size and dataset; (ii) bursty
workloads, with short periods of high consumption during
forward/backward passes, validation, and hyperparameter ex-
ploration; and (iii) cooling demand variability, with cooling
loads fluctuating in step with computational bursts. Although
a single fine-tuning run consumes far less energy than pre-
training, its much higher frequency across numerous organi-
zations implies that fine-tuning can cumulatively represent a
non-negligible share of total lifecycle energy consumption, un-
---
[ref_id=iea2025] 50
 100
 150
 200
Max training 
power draw (MW)
 100
 200
 300
 400
Max training electricity
consumption (GWh)
 500
1 000
1 500
2 000
Cumulative training electricity
consumption, all large models (GWh)
Estimated
Modelled
Extrapolated
IEA.
---
[ref_id=iea2025] 42 International Energy Agency | Energy and AI 
 For models with data on maximum training power draw and estimated training duration, 
we computed the total training electricity consumption by multiplying these values by a
l
oad factor of 84%  (Shehabi, et al., 2024) . Calculated this way, the largest AI model in
this dataset had a maximum training power draw of around 154 MW4 and a training
electricity consumption of around 310 GWh.
 We then used this data to fit a statistical relationship between training compute
intensity and training electricity intensity. We use d this relationship to model the
electricity consumption of models in the EpochAI dataset for which compute intensity
estimates are available.
 Finally, we were left with the models in the EpochAI dataset for which neither compute 
intensity nor maximum training power draw and training duration data were available.
For these models, we extrapolated the training electricity consumption by assuming that 
these models have the average electricity  consumption of all models estimated and
modelled under the preceding two steps.
In the absence of better data, this gives us at least an order of magnitude for the total training 
electricity consumption of the large frontier AI models in the EpochAI dataset, which comes 
to around 1 700 GWh (1. 7 TWh). This is equivalent to around 0.001% of global electricity 
consumption during this period from all sources, or 0.1% of the global electricity 
consumption of data centres during these years. 
Figure 1.15 ⊳ Estimated training-related maximum power draw, electricity 
consumption and cumulative electricity consumption for a set of 
large AI models since 2020 
IEA. CC BY 4.0. 
Training the largest AI model today requires a power draw of around 154 MW; cumulative 
training consumption for large AI models collectively is estimated at around 1 700 GWh 
4 In practice, servers never hit their maximum designed power. 
 50
 100
 150
 200
Max training 
power draw (MW)
 100
 200
 300
 400
Max training electricity
consumption (GWh)
 500
1 000
1 500
2 000
Cumulative training electricity
consumption, all large models (GWh)
Estimated
Modelled
Extrapolated
IEA. CC BY 4.0.
---
[ref_id=abera2026] In particular, training the 175-billion-parameter GPT-3
would require approximately 1287 MWh of electricity and
emit 502 metric tons of CO2 [8].
---
[ref_id=abera2026] IEEE TRANSACTIONS ON CLOUD COMPUTING 1
Coordinated Cooling and Compute Management
for AI Datacenters
Nardos Belay Abera and Yize Chen, Member, IEEE
Abstract—The AI datacenters are currently being deployed
on a large scale to support the training and deployment of
power-intensive large-language models (LLMs). Extensive amount
of computation and cooling required in datacenters increase
concerns about the energy use and carbon emissions of AI
datacenters. Although current state-of-the-art has examined the
energy efficiency of LLM inference, most prior research focused on
optimizing compute-side scheduling without considering thermal
objectives or constraints. Since GPU-intensive inference generates
substantial heat that can degrade datacenter performance,
ignoring thermal effects can increase total energy consumption
and reduce the efficiency of LLM serving. To fill this gap, we
profile the characteristics of GPU servers under varying cooling
and AI jobs, and develop a joint cooling and computing modeling
approach for AI datacenters. Built upon such workload and
thermal dynamics models, a novel hierarchical control framework
is proposed to co-optimize computing and thermal management
by identifying the optimal GPU parallelism, frequency (DVFS),
and cooling control knobs. Using real Azure inference traces
and detailed GPU profiling, our model balances serving latency
and thermal constraints in AI datacenters while significantly
improving AI datacenters’ energy efficiency.
Index Terms—AI datacenters, DVFS, GPU profiling, hierarchi-
cal control, LLM, latency.
I. INTRODUCTION
A
RTIFICIAL intelligence (AI) datacenters are designed
to support computing-intensive tasks such as training
and serving of the large language model (LLM) and the
GenAI model. Due to AI’s rapid and widespread adoption,
hyper-scale inference clusters are now being deployed to
serve trillions of requests per day [1], [2]. To meet the
ever-increasing computational requirements of LLMs services,
various solutions, such as enhanced datacenter architectures,
scheduling algorithms, and accelerators, have been proposed
to increase the efficiency of inference [3]–[6]. Although
previous work primarily focused on performance aspects, one
critical factor is largely overlooked: the energy perspective
of large-scale AI datacenters [7]. This concern is amplified
by the substantial economic and environmental impacts of
the enormous amounts of energy consumed by modern AI
models. In particular, training the 175-billion-parameter GPT-3
would require approximately 1287 MWh of electricity and
emit 502 metric tons of CO2 [8]. LLM inference is even
gradually dominating the energy consumption landscape. In
N. B. Abera and Y. Chen are with the Department of Electrical and
Computer Engineering, University of Alberta, Edmonton, AB, Canada (e-
mail: nbelay@ualberta.ca; yize.chen@ualberta.ca). This work was supported
in part by the Natural Sciences and Engineering Research Council of Canada,
and in part by the Canada First Research Excellence Fund as part of the
University of Alberta’s Future Energy Systems Research Initiative.
fact, recent studies project that 80–90% of the total workload
and energy consumption of LLMs deployed in production
environments arise from inference rather than training [9], [10].
Although some previous work has aimed to reduce the energy
consumption of LLM inference [11], these studies explicitly
ignore the impact of thermal behavior and cooling systems [12].
Such energy-inefficient computing can be attributed to
suboptimal thermal conditions in datacenters, where intense and
dense heat generation leads to GPU performance degradation
due to thermal throttling [13]. Load and temperature imbalances
also cause sub-optimal scheduling and cooling in datacenters.
Therefore, neglecting thermal dynamics could result in cooling
units reacting only after temperature increases occur [14]. Not
only does such operation result in degradation in computing
performance, but the energy used for cooling is significant
and also contributes approximately 45-50% of the total energy
consumption in AI datacenters [15].
A major challenge in managing power and energy profile of
AI datacenters is the highly heterogeneous and time-varying
nature of LLM workload, which varies in context length,
output length, and model size. This creates irregular compute
demand and rapid heat generation patterns across GPU racks.
This heterogeneity breaks the assumption of the traditional
datacenter control system and overwhelms cooling systems,
whose slow response leads to temperature overshoots, local hot
spots, and inefficient use of cooling energy [16]. Existing data-
center management approaches often decouple computing and
cooling control as separate loops [17]. Although such methods
improve inference throughput or cooling efficiency in isolation,
they fail to capture the strong interdependence between
computational load, heat generation, and cooling dynamics.
This separation leads to suboptimal energy consumption and
unstable temperature regulation, especially under dynamic
LLM workloads, which ultimately affects the sustainability
and performance of datacenters [18].
To address this research gap in AI datacenters energy
management, this paper proposes the first hierarchical control
framework, which jointly coordinates and controls computing
and cooling resources to enable energy-efficient LLM inference.
Such a hierarchical framework helps reduce computational com-
plexity and disaggregates multiple control variables, allowing
coordinated control across multiple layers. As a foundation for
this design, we first model the power and energy characteristics
of the LLM workloads and key cooling control parameters.
LLM inference differs fundamentally from conventional CPU-
centric datacenter workloads [19]–[22].
Taking into account heterogeneous computational behaviors
of LLM inference, we develop the AI datacenter heat transfer
arXiv:2601.08113v1  [eess.SY]  13 Jan 2026
---
[ref_id=iea2025] 2 
Adding the power demand of additional IT equipment and the cooling equipment gives a 
total rated power of the equipment used to train GPT-4 of around 22 MW.
---
[ref_id=iea2025] Chapter 1 | The rise of AI and its nexus with energy 41 
1 
Model training 
Model training refers to the process of the model learning from data to identify relationships 
and patterns. Given a set of inputs, the model learns to generate an output, prediction or 
action that aligns with the patterns identified in the training data a nd with the model’s 
overarching objectives. In the last few years, the amount of data and calculations required 
to train state-of-the-art AI models has grown exponentially. For example, estimates put the 
training data for GPT-4 at around 4.9 trillion data points, and the training compute at around 
22 trillion trillion calculations (that is, 2.2e25).  
T
raining is a time -consuming and energy -intensive process. Training calculations are 
performed on specialised computer chips such as GPUs. A single GPU can have a maximum 
rated power consumption of 1 0 00 watts in the case of the latest and most powerful chip. 
This is about as much as the power draw of a toaster. Large, state -of-the-art models are 
trained on clusters of many GPUs. For example, GPT -4 was trained on 25 000 GPUs with a 
combined rated power of around 10 MW (EpochAI, 2024). Additional power demand comes 
from information technology ( IT) equipment operating alongside the GPUs in the servers 
used to train these models, such as CPUs, memory, networking equipment and switches. 2 
Adding the power demand of additional IT equipment and the cooling equipment gives a 
total rated power of the equipment used to train GPT-4 of around 22 MW. This is equivalent 
to the power draw of around 150 high-power electric vehicle charging stations. 
It is estimated that GPT- 4 was trained for around 14  weeks. Taking a load factor of 8 4% 
(Shehabi, et al., 2024), this results in a training energy demand of around 42.4 gigawatt hours 
(GWh), or around 0.4 3 GWh per day of training. This is equivalent to the daily electricity 
consumption of around 28 500 households in advanced economies, or 70 500 households in 
emerging market and developing economies. After training, models may undergo a process 
of fine tuning, which is much less computationally intensive than training and therefore less 
energy intensive as well. 
Energy consumption for training varies substantially depending on the model size  and 
complexity and the hardware configuration. Comprehensive training data are not available 
for all significant AI models. However, we have made an estimate of the energy consumption 
of all large AI models developed since 2020 (Figure 1.15), using the following methodology: 
 We took the dataset of 283 large AI models maintained by EpochAI (EpochAI, 2025b).3
G
iven that training energy consumption scales with the computational intensity of
training, an estimate based only on large AI models is likely to cover the bulk of training
energy consumption.
2 In the documentation to its dataset, EpochAI explains its methodology for calculating the total power draw 
from model training. It multiplies the GPU power draw by 2.03 to account for non -GPU server hardware 
(networking, switches and CPUs), based on the  specifications of NVIDIA DGX H100 servers, and by a further 
1.09 to account for non -IT load. See: https://epoch.ai/data/notable-ai-models-documentation#estimating-
power-draw 
3 Large AI models are defined as those with a training compute of 10 23 FLOP. The number of models in the 
database is as of 24 March 2025. 
IEA. CC BY 4.0.
---
[ref_id=liu2019] Figure 7 shows how power
consumption changes for three training steps.
---
[ref_id=liu2019] Fig. 6: Energy consumption of different models.
Fig. 7: Power usage of different models in three iterations.
from the domain of computer vision have the similar GPU
utilization, hence we show Inception V1 as a representative
of this domain. We choose other models including LSTM and
DCGAN to represent different application domains.
Observation 5: The GPU utilization varies on different
application domains. In Figure 4, we ﬁnd the LSTM model
(the domain of natural language processing) has a low GPU
utilization (only about 25%), while the models from the
domain of computer vision (e.g., ResNet) have higher GPU
utilization (95%). Those models from computer vision has
high GPU utilization, because they often employ convolution
which is easy to leverage SIMT (Single Instruction Multiple
Thread) on GPU and reach high GPU utilization. In LSTM,
operations often have dependency and there is lack of available
thread-level parallelism. The observation is consistent with the
existing work [53]–[55] that LSTM has lower utilization than
computer vision models.
Such an observation also exists in servers. Since the GPU
utilization is heavily impacted by the application domain,
Observation 5 is general and independent of hardware archi-
tectures [15].
Power and Energy Consumption
Figures 7 and 6 show power and energy consumption
of GPU, CPU, and memory. Figure 7 shows how power
consumption changes for three training steps. Figure 6 shows
energy consumption for one training step, when the batch
size changes. Energy consumption is calculated based on
Equation 4 with the time interval of 5ms.
Observation 6: GPU is a power-consuming hardware com-
ponent, but for some deep learning model, the memory con-
sumes more power than GPU. Figure 4 shows that for the
domain of computer vision, GPU is the most time-consuming
hardware component when we train deep learning models
(especially CNN models) such as ResNet50 and VGG16. In
those models, GPU consumes 4× and 2× of power con-
sumption of CPU and memory respectively. GPU consumption
can take up to 57.4% of the whole system power. Different
from the above examples, the memory is the most power-
7
---
[ref_id=iea2025] Page 41
---
[ref_id=chen2025grid] For
instance, training GPT-3 is estimated to have consumed 1.29
GWh of electricity [5], whereas the electricity consumption
for training the larger-scale GPT-4 rose dramatically to an
estimated over 50 GWh [6], [7], equivalent to nearly 0.1%
of New York City’s annual electricity use.
---
[ref_id=chen2025grid] 1
Electricity Demand and Grid Impacts of AI Data
Centers: Challenges and Prospects
Xin Chen, Xiaoyang Wang, Ana Colacelli, Matt Lee, Le Xie
Abstract—The rapid growth of artificial intelligence (AI) is
driving an unprecedented increase in the electricity demand of
AI data centers, raising emerging challenges for electric power
grids. Understanding the characteristics of AI data center loads
and their interactions with the grid is therefore critical for
ensuring both reliable power system operation and sustainable
AI development. This paper provides a comprehensive review
and vision of this evolving landscape. Specifically, this paper (i)
presents an overview of AI data center infrastructure and its key
components, (ii) examines the key characteristics and patterns
of electricity demand across the stages of model preparation,
training, fine-tuning, and inference, (iii) analyzes the critical
challenges that AI data center loads pose to power systems across
three interrelated timescales, including long-term planning and
interconnection, short-term operation and electricity markets,
and real-time dynamics and stability, and (iv) discusses potential
solutions from the perspectives of the grid, AI data centers,
and AI end-users to address these challenges. By synthesizing
current knowledge and outlining future directions, this review
aims to guide research and development in support of the joint
advancement of AI data centers and power systems toward
reliable, efficient, and sustainable operation.
Index Terms—AI data centers, electric load demand, grid
impact, emerging challenges, potential solutions.
I. INTRODUCTION
I
N recent years, the accelerated advancement of generative
artificial intelligence (AI), particularly large language mod-
els (LLMs) [1] such as GPT [2], LLaMA [3], and Gemini [4],
has fueled explosive growth in the AI industry. This surge is
driving the rapid expansion of data center infrastructure and
imposing unprecedented pressure on the power grid due to the
immense electricity demands of ultra-scale AI workloads. For
instance, training GPT-3 is estimated to have consumed 1.29
GWh of electricity [5], whereas the electricity consumption
for training the larger-scale GPT-4 rose dramatically to an
estimated over 50 GWh [6], [7], equivalent to nearly 0.1%
of New York City’s annual electricity use. According to a
recent International Energy Agency (IEA) report [8], global
data centers consumed around 415 TWh of electricity in 2024
(about 1.5% of total global demand), and their consumption is
projected to more than double by 2030 to around 945 TWh,
with AI identified as the primary driver of this growth.
X. Chen and X. Wang are with the Department of Electrical and Computer
Engineering, Texas A&M University, USA. A. Colacelli is with the Envi-
ronmental Engineering Department, Texas A&M University. M. Lee is with
the Texas A&M Energy Institute. L. Xie is with the John A. Paulson School
of Engineering and Applied Sciences, Harvard University. (Corresponding
author: Xin Chen, email: xin chen@tamu.edu)
The work was supported by the Consortium on AI and Large Flexible Load
(CALL) at Texas A&M University.
AI data centers are the computing facilities that are designed
and optimized to execute large-scale AI workloads, such as
the training and inference of LLMs, computer vision systems,
and other compute-intensive AI applications. In contrast to
traditional data centers, which primarily provide general-
purpose information technology (IT) services, AI data centers
are architected to deliver the extreme computational perfor-
mance required for advanced AI workloads (see Table I for
a detailed comparison). This capability is enabled by dense
configurations of high-performance computing hardware, such
as Graphics Processing Units (GPUs) [9] and Tensor Process-
ing Units (TPUs) [10], together with high-efficiency cooling
systems [11]. Modern hyperscale AI data centers typically
operate with power demand exceeding 100 MW [12], and
some new campuses are planned to scale to the gigawatt
(GW) level [13]. As a result, AI data centers are emerging as
prominent large electric loads in the power grid, with distinct
characteristics and demand patterns, including:
• High power density: Intensive AI workloads require
substantially more power than conventional IT services.
For instance, a ChatGPT query is estimated to consume
about 2.9 Wh, nearly ten times the 0.3 Wh of a regular
Google search [14]. In contrast to traditional server racks
typically operating at 7-10 kW, AI computing racks can
reach power densities of 30-100+ kW per rack [15]. Such
extreme power density places considerable strain on data
center architecture, cooling systems, and power grids.
• Fast and large variability: Across the training, fine-
tuning, and inference phases, AI workloads can be highly
variable and bursty [16], with power demand fluctuating
sharply over very short timescales and remaining difficult
to forecast [17]. For example, large-scale GPU clusters
can produce power fluctuations of hundreds of megawatts
within only seconds [18], [19], bringing significant chal-
lenges for system balancing and reliable grid operation.
• Grid interface via power electronics: AI data centers in-
terface with the power grid primarily through power elec-
tronic converters, which exhibit fundamentally different
dynamic behaviors from conventional electromechanical
loads, such as low inertia, fast response dynamics, and
harmonic distortions [20]. At scale, power electronics-
based AI computing loads can pose major threats to grid
stability and cause severe power quality issues [21].
• Geographic concentration: AI data centers tend to cluster
in regions with low electricity prices, ample land and wa-
ter resources, and favorable policy environments. In the
U.S., for example, fifteen states (most notably Virginia,
arXiv:2509.07218v4  [eess.SY]  26 Nov 2025
---
[ref_id=haghshenas2024] These
are sampled at regular intervals to capture the dynamic power
consumption during the training process.
---
[ref_id=haghshenas2024] ates during model training. Consequently, available memory
is computed based on the peak memory usage of the jobs
currently allocated to the GPU.
If the total available memory across the GPUs meets the
memory required for job j, the GPU set S is added to the list
of candidates. For multi-GPU jobs, resource management can
be handled differently, depending on the training approach
and data distribution technique, such as model parallelism
and data parallelism. This also affects memory usage across
GPUs. Here, Algorithm 2 assumes model parallelism, where
different GPUs are responsible for storing and processing
distinct portions of the DNN.
6 Evaluation
In this section, we first experimentally examine the energy
usage of computation for training various DNN models and
their various combinations when co-located. Then we evaluate
our proposed approach for large-scale clusters by simulations.
6.1 Results from Cluster Experiments
For our experiments, we used servers with 2x Intel Xeon Gold
6240 (36-cores total @2.60GHz) accompanied by 768GB
RAM and eight V100 GPUs. We use four known Computer
Vision (CV) models, AlexNet, ResNet-18, ResNet-50, and
VGG-16 trained with ImageNet dataset [10]. The models are
implemented in PyTorch and their code is freely available
and we have used them out-of-the-box [35]. All the models
have been trained in the experiments with batch size and the
number of epochs/steps reported in their original papers. We
train the models described with the default configuration and
measure the power and JCT of each job.
The power consumption of a DLT job is determined by
aggregating the power contributions of its hardware compo-
nents, including GPUs and server infrastructure. For GPU
power measurement, we use the nvidia − smi interface, which
provides real-time power draw metrics for each GPU. These
are sampled at regular intervals to capture the dynamic power
consumption during the training process. For the server’s
power consumption, we adopt a power model approach by
estimating it based on CPU utilization [11]. Finally, the power
of a DLT job at time t is calculated as follows [19]:
P( j,t) = P(server,t) +
g=n
∑
g=1
P(g,t) (5)
where P(g,t) and n stand for the power of gth GPU and the
number of GPUs used for the training, respectively.
The epoch time, JCT, average power, and total energy for
referenced models are presented in Table 1. In addition, Ta-
ble 2 summarizes the average and maximum memory and
GPU utilization across all GPUs employed during the model
training processes.
CPU and GPU utilization are the most indicative factors
influencing a job’s power consumption. The measurements
show significant variability in resource utilization, as well
as the corresponding power demands for training different
models. This highlights the energy and resource usage in-
efficiency associated with exclusive allocation strategies of
DLT jobs. It also underscores opportunities for optimizing
resource usage by co-allocating various jobs with distinct
resource requirements and usage patterns.
In subsequent experiments, we evaluate the impact of GPU
sharing. A part of the results, presented in Figure 1, demon-
strate that resource sharing reduces total energy by 30-44%
compared to exclusive allocation. Table 3 represents the av-
erage power, epoch time, and JCT, as well as total energy,
for running various job sets. Despite the efficiency of con-
text switching in GPUs, switching latency is not zero, and
even with having enough resources available, when multiple
DLT jobs run on the same set of GPUs, it imposes some de-
lay overheads. This delay leads to increased epoch time and
consequently JCT.
Sharing GPUs among two or three concurrent jobs resulted
in a performance decrease of 3 to 7.8 percent compared to
running each job exclusively on a dedicated GPU set. In these
tests, the program interchanges between jobs at each training
step, sequentially executing them. However, with four co-
allocated jobs, the program behavior changes, no longer fol-
lowing a strictly sequential switching pattern. Consequently,
certain jobs occupy the GPUs for extended durations, making
it unfeasible to record precise epoch times for each individual
job. Nevertheless, when evaluating the overall effect across all
co-allocated jobs, JCT increased by 19% relative to exclusive
access.
As depicted in Figure 1, running four jobs concurrently
reduces total energy consumption by 42 percent. Whether this
trade-off is acceptable or not depends on the performance re-
quirements and the SLO specifications, which may prioritize
energy efficiency or specific latency thresholds.
Finally, Table 4 presents the mean and maximum utilization
of memory and core resources across all employed GPUs dur-
ing various job combinations. When compared to the data in
Table 2- which details resource usage under exclusive alloca-
tion— both the mean and maximum memory utilization in the
Job Avg. Power (W) Tot.Energy (kWh) JCT (H) Avg.Epoch Time (H)
AlexNet 712 24.73 34.76 0.39
ResNet-18 959 33.69 35.13 0.39
ResNet-50 1330 47.87 36.01 0.4
VGG-16 1533 55.38 36.13 0.4
Table 1: Average power, total energy, epoch time, and JCT for
training different models.
9
---
[ref_id=luccioni2023] the overhead used for heating, cooling,
Internet etc.), as well as the real-time energy consumption of the hardware used for training.
---
[ref_id=luccioni2023] 12 Alexandra Sasha Luccioni and Alex Hernandez-Garcia
information with us. We also recognize that there are several factors that we are missing in order to be more precise in
our estimation the carbon footprint of ML models: for instance, we do not have the necessary information regarding the
Power Usage Effectiveness (PUE) of the data centers used for model training (i.e. the overhead used for heating, cooling,
Internet etc.), as well as the real-time energy consumption of the hardware used for training. We also do not account
for carbon offsets and power purchase agreements, which intend to bring computing centers closer to carbon neutrality
and which are often taken into account by providers of cloud compute in their carbon accounting [18]. Despite this, the
apples-to-apples carbon analysis that we carried out in the current study provides useful insights about the current
state of carbon emissions in our field, as well as how this has evolved over time in the last 9 years.
Furthermore, while this study and much of the related work in this field has focused on estimating the carbon
emissions of model training, there are many pieces of other overall carbon footprint of our field which are still missing:
for instance, the carbon emissions of tasks such as data processing, data transfer, and data storage [28], as well as the
carbon footprint of manufacturing and maintaining the hardware used for training ML models [19], We are also lacking
information regarding the carbon impact of model development and inference – given that a model that is trained a
single time can be deployed on-demand for millions of queries, this can ultimately add up to more emissions than those
produced by the initial model training [31]. These are all directions for future research, which we discuss in more detail
below.
5.3 Future Work
There is much interesting and exciting work to be done that would help us better understand the carbon emissions and
broader environmental implications of ML. This includes:
Additional empirical studies. There is still a lot of uncertainty around, for instance, the relative contribution of added
parameters of ML to their energy consumption and carbon footprint, as well as the proportion of energy used for
pre-training versus fine-tuning ML models for different tasks and architectures. Furthering this research can benefit the
field both from the perspective of sustainability and overall efficiency.
Widening the scope of ML life-cycle emissions. The overwhelming majority of work in carbon accounting for ML
models has been limited to model training. However, both the upstream emissions (i.e. those incurred by manufacturing
and transporting the required computing equipment) as well as the downstream ones (i.e. the emissions of model
deployment) warrant further exploration and better understanding.
Increased standardization and transparency in carbon emissions reporting. As stated in Section 5.2, we put in significant
efforts in contacting authors and gathering data to carry out our study, and were still lacking much of the necessary
information that we would have liked to have. While certain conferences such as NeurIPS are starting to include
compute information in submissions in submission checklists, there is still a lot of variability in carbon reporting, and
figures can vary widely depending on what factors are included. Having a more standardized approach, such as ISO
standards, to reporting the carbon emissions of ML can help better understand their evolution.
Considering the trade-off between sustainability and fairness. The environmental impacts of ML also come with
consequences in terms of fairness, given the interplay between fairness and sustainability, most recently discussed
by Hessenthaler et al. [21]. This includes, for instance, the consideration of the environmental impacts of ML approaches
when benchmarking models [58], but also, conversely, considering the impact on robustness and bias of model distilla-
tion techniques that improve model efficiency [23, 55]. Generally speaking, given that many advances in ML from last
Manuscript pending review
---
[ref_id=shehabi2024] This annual 
energy use also represents 6.7% to 12.0% of total U.S.
---
[ref_id=shehabi2024] With significant changes observed in the data center sector in recent years, owing to the rapid 
emergence of AI hardware, total data center energy use after 2023 is presented as a range to 
reflect various scenarios. These scenarios capture ranges of future equipment shipments and 
operational practices, as well as variations in cooling energy use. The equipment variations are 
based on the assumed number of GPUs shipped each year, which depends on the future GPU 
demand and the ability of manufacturers to meet those demands. Average operational 
practices for GPU-accelerated servers represent how much computational power, and how 
often AI hardware in the installed base is used, to meet AI workload demand. Cooling energy 
use variations are based on scenarios in cooling system selection type and efficiency of those 
cooling systems, such as shifting to liquid base cooling or moving away from evaporative 
cooling. Together, the scenario variations provide a range of total data center energy estimates, 
with the low and high end of roughly 325 and 580 TWh in 2028, as shown in Figure ES-1. 
Assuming an average capacity utilization rate of 50%, this annual energy use range would 
translate to a total power demand for data centers between 74 and 132 GW. This annual 
energy use also represents 6.7% to 12.0% of total U.S. electricity consumption forecasted for 
2028.
---
[ref_id=shehabi2024] The results presented here indicate that the electricity consumption of U.S.
---
[ref_id=shehabi2024] The results presented here indicate that the electricity consumption of U.S. data centers is 
currently growing at an accelerating rate. Figure ES-1 shows a compound annual growth rate of 
approximately 7% from 2014 to 2018, increasing to 18% between 2018 and 2023, and then 
ranging from 13% to 27% between 2023 and 2028. This surge in data center electricity 
demand, however, should be understood in the context of the much larger electricity demand 
that is expected to occur over the next few decades from a combination of electric vehicle 
adoption, onshoring of manufacturing, hydrogen utilization, and the electrification of industry 
and buildings. Research initiatives are needed not merely to identify strategies to meet data 
centers’ future energy needs, but also to help stakeholders use this relatively near-term 
electricity demand for data centers as an opportunity to develop the leadership and strategic 
foundation for an economy-wide expansion of electricity infrastructure.
---
[ref_id=shehabi2024] In 
order to estimate the energy footprint of U.S.
---
[ref_id=shehabi2024] The location of Bitcoin mining is another area of 
uncertainty. Historically, miners have sought 
inexpensive electricity and a permissive 
regulatory environment. In 2021, the Chinese 
government imposed a ban on crypto-mining. In 
order to estimate the energy footprint of U.S. 
crypto mining, it is necessary to estimate the 
share of global mining occurring in the United 
States. Geographic hashrate distribution data is 
sourced from the CBECI mining map, which 
provides monthly estimates of each country's 
share of the global hashrate. The CBECI mining 
map tracks Bitcoin's geographic hashrate 
distribution by collecting and aggregating IP 
address data from participating mining pools, 
which connect mining facility operators to pool 
servers, providing a sample that has historically 
represented 32–38% of total Bitcoin hashrate 
since the map's launch in September 2019. In 
this analysis, the U.S. share of global hashrate 
is assumed to be the mean of the monthly 
shares prior to May 2021 (5.98%) for months 
where the CBECI estimate is unavailable before 
that date. For missing months after May 2021, 
the mean of post-China-ban shares is used 
(34.82%). These pre- and post-ban U.S. 
hashrates share parameters that can be 
adjusted as needed. Lack of transparency in 
mining location remains a significant source of 
uncertainty in estimating cryptocurrency carbon 
emissions (de Vries et al. 2022). 
Based on this geographic share and global 
hashrate, we estimate the monthly hashrate in 
the United States. The monthly U.S. hashrate is 
then converted to an estimated monthly 
information technology (IT) energy consumption 
in terawatt-hours (TWh) using the CBECI 
hardware efficiency values. To account for the 
total network energy consumption, upper and 
lower bound estimates are calculated based on 
assumed power usage effectiveness (PUE) 
ratios of mining facilities. These estimates are 
obtained by multiplying the IT hardware energy 
consumption by PUE ratios of 1.1 and 1.2. 
These PUE assumptions align with analysis 
from Siddik, Amaya, and Marston (2023), who 
found typical PUE values for mining operations 
range from 1.05 to 1.20. For lower bounding 
scenarios, hardware is assumed to be only the 
most efficient models, operating with the lowest 
PUE. For upper bounding scenarios, the CBECI 
profitability threshold and upper bound PUE are 
used.
---
[ref_id=iea2025] Residential: Energy used by households including space heating and cooling, water heating, 
lighting, appliances, electronic devices and cooking.
---
[ref_id=iea2025] Passenger car:  A road motor vehicle, other than a moped or a motorcycle, intended to 
transport passengers. It includes vans designed and used primarily to transport passengers. 
Excluded are light commercial vehicles, motor coaches, urban buses and mini -buses/mini-
coaches. 
Power generation: Refers to electricity generation and heat production from all sources of 
electricity, including electricity -only power plants, heat plants , and co-generation (i.e. 
combined heat and power) plants. Both main activity producer plants and small plants that 
produce fuel for their own use (auto-producers) are included. 
Power usage effectiveness (PUE): The power usage effectiveness is the ratio of total facility 
electricity consumption to the electricity consumption of the IT equipment (PUE = total 
consumption/IT consumption). It is commonly used as a key  indicator of how efficiently a 
data centre uses energy. It focuses on the amount of energy used by computing equipment, 
rather than electricity consumption  by other facility infrastructure  (such as cooling and 
lighting). A low level of PUE indicates a high level of energy efficiency. 
Process emissions: CO2 emissions produced from industrial processes which chemically or 
physically transform materials. A notable example is cement production, in which CO 2 is 
emitted when calcium carbonate is transformed into lime, which in turn is used to produce 
clinker. 
Rare earth elements (REEs):  A group of seventeen chemical elements in the periodic table, 
specifically the fifteen lanthanides plus scandium and yttrium . REEs are key components in 
some clean energy technologies, including wind turbines, electric vehicle motors and 
electrolysers.  
Renewables: Include modern bioenergy, geothermal, hydropower, solar photovoltaics, 
concentrating solar power, wind, marine (tide and wave) energy, and renewable waste. 
Residential: Energy used by households including space heating and cooling, water heating, 
lighting, appliances, electronic devices and cooking. 
Road transport: This refers to all road vehicle types (passenger cars, two/three -wheelers, 
light commercial vehicles, buses and medium and heavy freight trucks). 
Services: A component of the buildings sector. It represents energy used in commercial 
facilities, e.g. offices, shops, hotels, restaurants and in institutional buildings, e.g. schools, 
hospitals, public offices . Energy use in services includes space heating and cooling, water 
heating, lighting, appliances, cooking and desalination. 
Solar: Includes solar photovoltaics (PV), concentrating solar power (CSP), and solar heating 
and cooling.  
Solar photovoltaics (PV): Electricity produced from solar photovoltaic cells including utility-
scale and small-scale installations. 
IEA. CC BY 4.0.
---
[ref_id=shehabi2024] Bottom-up models have historically shown more modest growth in data center energy use. In a 
2007 report to Congress (Brown et al. 2007), the U.S. data center sector was estimated to have 
consumed about 61 billion kilowatt hours (kWh) in 2006, equivalent to 1.5% of total U.S. 
electricity consumption, for a total electricity cost of about $4.5 billion (in 2006 dollars). In a 
follow-up report (Shehabi et al. 2016), the data center sector was estimated to have consumed 
about 70 billion kWh in 2014, equivalent to 1.8% of total U.S. electricity consumption. This 
estimated level of electricity consumption is comparable to the amount of electricity consumed 
by approximately 6.7 million average U.S. households.
---
[ref_id=shehabi2024] Page 11
---
[ref_id=jegham2025] (Top Right) Estimated total
annual energy usage of GPT-4o in 2025.
---
[ref_id=jegham2025] Figure 4: (Top Left) Per-query and daily energy consumption of GPT-4o. (Top Right) Estimated total
annual energy usage of GPT-4o in 2025. (Bottom Left) The estimated 2025 annual water consumption
of GPT-4o. (Bottom Right) The estimated 2025 annual carbon emissions of GPT-4o.
Within these queries, we conservatively assume an 80%/20% split between short and medium-length
prompts based on typical usage patterns. Scaling the per-query energy estimates accordingly, we find
that GPT-4o inference would require approximately 391,509 MWh annually at minimum and 463,269
MWh at maximum, as seen in Figure 4. These values exceed the total electricity consumption of
35,000 U.S. residential households (377,685 MWh), 50 inpatient hospitals (381,550 MWh), and even
325 universities (390,650 MWh) annually.
6.3 Estimated 2025 Annual Water Footprint of GPT-4o Inference
As showcased in Figure 4, we translate estimated cooling and infrastructure-related water usage into
real-world benchmarks. Based on scaled inference volumes, GPT-4o’s annual water consumption is
projected to be between 1,334,991 kiloliters (kL) and 1,579,680 kL. These quantities are roughly
equivalent to filling over 500 Olympic-sized swimming pools (1,250,000 kL). Importantly, this
consumption refers to evaporated freshwater permanently removed from local ecosystems rather than
recycled. GPT-4o alone is responsible for evaporating an amount of freshwater equivalent to the
annual drinking needs of almost 1.2 million people.
6.4 Estimated 2025 Annual Carbon Footprint of GPT-4o Inference
We further examine GPT-4o’s environmental footprint through estimated carbon emissions from
electricity usage, as seen in Figure 4. Our projections indicate annual emissions of approximately
138,125 tons of CO2e at minimum and 163,441 tons at maximum. These figures are comparable to the
annual emissions of 30,000 gasoline-powered cars or the cumulative emissions from approximately
2,300 transatlantic flights between Boston and London. In sequestration terms, offsetting GPT-4o’s
annual emissions would require over 138,000 acres of average U.S. forest, an area roughly equivalent
to the size of Chicago. These results showcase that the aggregation of hundreds of millions of requests
per day can already impose a substantial environmental burden. This burden is only expected to grow
as AI usage continues to scale.
7 Discussion and Policy Implications
7.1 The Critical Role of Infrastructure in AI Sustainability
Our findings indicate that infrastructure is a crucial determinant of AI inference sustainability. While
model design enhances theoretical efficiency, real-world outcomes can substantially diverge based
10
---
[ref_id=jiang2019] The dataset contains both house-level energy usage (aggregate readings)
and appliance-level energy usage (appliance readings) of more than 10 types of appliances.
---
[ref_id=jiang2019] 10 J. Jiang et al.
4.4.2 Classification Based Learning Framework. The classification based learning framework tackles
the problem of on/off detection by directly training a binary classifier. In concrete, it first binaries
the energy readings of a given appliance according to the on-power threshold of the appliance.
Thereafter, it trains a binary classifier using the aggregate energy readings as inputs and the
binarsied appliance readings as the target values. Finally, given a new sequence of aggregate energy
readings, the on/off state sequence of the appliance is predicated using the trained classifier.
For training a fast sequence-to-point binary classifier for a given appliance, the last layer of a
CNN/RNN/WaveNet is a fully connected layer followed by a sigmoid nonlinearity to represent the
probability that the appliance is in the on state. Assuming an output and the corresponding target
value are denoted as ˆz = (ˆzt + ⌊L/2⌋, ..., ˆzt + ⌊L/2⌋+r −1) and z = (zt + ⌊L/2⌋, ..., zt + ⌊L/2⌋+r −1) respectively,
the loss can then be calculated using the binary cross-entropy:
loss(ˆz, z) = − 1 r
⌊L/2⌋+r −1Õ
τ = ⌊L/2⌋
(zt +τ ln ˆzt +τ + (1 − zt +τ )ln(1 − ˆzt +τ )). (9)
Similarly, the loss function is calculated on mini-batch data. When the target filed size r equals 1,
Equation 9 degenerates to the conventional sequence-to-point model. After obtaining the loss, the
gradient can be calculated and used to update the parameters of the model.
5 EXPERIMENTS
5.1 Dataset
The dataset used in this paper is REFIT [21] which is a collection of energy consumption data
from 20 households in the UK. The readings were recorded around every 8 seconds and covers a
period of over 2 years. The dataset contains both house-level energy usage (aggregate readings)
and appliance-level energy usage (appliance readings) of more than 10 types of appliances. In this
paper we focus on the disaggregation of four types of appliances: kettle, microwave, dish washer
and washing machine which are used by most of the households.
5.2 Data Preprocessing
Firstly, we resampled the data with an interval of 10 seconds to mitigate the fluctuations of time
intervals between the original readings, which resulted in 93,976,578 data points. Secondly, following
[14], we filled the gaps in the data shorter than 3 minutes by forward-filling assuming that the gaps
are caused by RF issues and filled the gaps longer than 3 minutes with zeros assuming that the gaps
are caused by the appliance being switched off. Thirdly, for each type of appliance and the aggregate,
we normalised the data by subtracting the mean values and dividing by the corresponding standard
deviations.
Thereafter, for each household, we extracted all the possible segments of length (L + r − 1)
from the aggregate readings by a sliding window of step-size r , where L indicates the size of the
receptive field and r indicates the size of the target field. These segments of aggregate readings
are used as inputs for training and testing. For each of the aggregate segments, we obtained the
corresponding target sequence by extracting a segment of consecutive appliance readings of length
r such that the center of the two segments are aligned. Moreover, we remove any input sequence
and its corresponding target sequence where the target sequence contains an appliance reading
that is larger than the corresponding aggregate reading in the input sequence. Since not every
household has all the four appliances, we used the data from the last four households for testing
and the data from the rest of the households for training, as shown in Table 1.
, Vol. 1, No. 1, Article . Publication date: August 2019.
---
[ref_id=jegham2025] Training
GPT-3 is estimated to consume 1,287 megawatt-hours (MWh) of electricity and emit over 550 metric
tons of CO2e [12], while requiring more than 700 kiloliters (kL) of water for cooling alone [13],
enough to fill two-thirds of an Olympic-sized swimming pool.
---
[ref_id=jegham2025] How Hungry is AI? Benchmarking Energy, Water, and
Carbon Footprint of LLM Inference
Nidhal Jegham1 2 Marwan Abdelatti1 3 Lassad Elmoubarki2 Abdeltawab Hendawi1∗
1University of Rhode Island 2University of Tunis 3Providence College
{nidhal.jegham, hendawi}@uri.edu lassad.elmoubarki@tbs.rnu.tn mabdelat@providence.edu
Live Dashboard Link: Power BI Dashboard
Abstract
This paper introduces a novel infrastructure-aware benchmarking framework for
quantifying the environmental footprint of LLM inference across 30 state-of-the-art
models as deployed in commercial data centers. Our framework combines public
API performance data with region-specific environmental multipliers and statistical
inference of hardware configurations. We additionally utilize cross-efficiency
Data Envelopment Analysis (DEA) to rank models by performance relative to
environmental cost. Our results show that o3 and DeepSeek-R1 emerge as the
most energy-intensive models, consuming over 33 Wh per long prompt, more than
70 times the consumption of GPT-4.1 nano, and that Claude-3.7 Sonnet ranks
highest in eco-efficiency. While a single short GPT-4o query consumes 0.42 Wh,
scaling this to 700 million queries/day results in substantial annual environmental
impacts. These include electricity use comparable to 35,000 U.S. homes, freshwater
evaporation matching the annual drinking needs of 1.2 million people, and carbon
emissions requiring a Chicago-sized forest to offset. These findings illustrate a
growing paradox: Although AI is becoming cheaper and faster, its global adoption
drives disproportionate resource consumption. Our study provides a standardized,
empirically grounded methodology for benchmarking the sustainability of LLM
deployments, laying a foundation for future environmental accountability in AI
development and sustainability standards.
1 Introduction
Large language models (LLMs) have moved beyond research labs and are now embedded in search
engines, virtual assistants, education platforms, and enterprise tools [1, 2, 3, 4]. Models like GPT-4o
[5] and Claude-3.7 Sonnet [6] represent state-of-the-art systems, while open-source alternatives such
as LLaMA-3 [7] and DeepSeek-V3 [8] reflect growing accessibility and experimentation. On top of
that, the emergence of reasoning models such as DeepSeek-R1 [9], o1 [10], and o3-mini [11] marks
a shift toward multi-step logic and chain-of-thought reasoning.
However, the advancement of LLMs does involve shortcomings in environmental aspects. Training
GPT-3 is estimated to consume 1,287 megawatt-hours (MWh) of electricity and emit over 550 metric
tons of CO2e [12], while requiring more than 700 kiloliters (kL) of water for cooling alone [13],
enough to fill two-thirds of an Olympic-sized swimming pool. Yet while training has been the focus
of sustainability discussions, inference is emerging as the primary contributor to environmental costs.
In contrast to training, which is conducted once or at intervals, inference occurs consistently and on a
large scale. Recent estimates suggest inference can account for up to 90% of a model’s total lifecycle
energy use [14, 15].
∗Corresponding author.
arXiv:2505.09598v4  [cs.CY]  29 Sep 2025
---
[ref_id=iea2025] This is projected to grow to over 1 200 kWh per 
capita by the end of the decade, which is roughly as much as 10% of the annual electricity 
consumption of a US household.
---
[ref_id=iea2025] Chapter 2 | Energy for AI 65 
2 
the region, with South Africa showing strong growth and per-capita consumption more than 
15 times larger than the continental average in 2030 , with an intensity higher than 25 kWh 
per capita. By contrast, the United States has the highest per -capita data centre 
consumption, at around 540 kWh in 2024. This is projected to grow to over 1 200 kWh per 
capita by the end of the decade, which is roughly as much as 10% of the annual electricity 
consumption of a US household. This intensity is also  one order of magnitude higher than 
any other region in the world. 
An interesting trend is observed in China, where data centre consumption normalised per 
capita – at around 70 kWh in 2024 – is poised to overtake that of Europe ( slightly less than 
100 kWh). By 2030, per-capita consumption in China reaches around 200 kWh, slightly less 
than the level seen in Japan ( 270 kWh) but more than the level in  Europe ( 165 kWh). 
Per-capita consumption in India remains an order of magnitude lower, at around 15 kWh. 
Figure 2.12 ⊳ Data centre electricity consumption and data centre electricity 
consumption per capita by region in the Base Case, 2020-2030 
IEA. CC BY 4.0. 
The United States and China combined account for 80% 
of the growth in data centre consumption 
The growth of data centre consumption in the Base Case within the broader context 
Despite the strong increase, data centre electricity demand growth accounts for less than 
10% of global electricity demand growth between 2024 and 2030 in the Base Case 
(Figure 2.13). Other key drivers, such as industry output growth and electrification, the 
deployment of electric vehicles and the adoption of air conditioning, lead the way. However, 
while the absolute growth may appear smaller, data centres, unlike electric vehicles, tend to 
concentrate in specific locations ( see section 2.6.2), making their integration into the grid 
potentially more challenging. 
 250
 500
 750
1 000
2020 2024 2030
United States China Europe Asia excl. China Rest of world    Global average
TWh
Electricity consumption
 1
 10
 100
1 000
2020 2024 2030
kWh per capita
Electricity consumption per capita
IEA. CC BY 4.0.
---
[ref_id=jiang2019] Since not every
household has all the four appliances, we used the data from the last four households for testing
and the data from the rest of the households for training, as shown in Table 1.
---
[ref_id=jiang2019] 5 EXPERIMENTS
5.1 Dataset
The dataset used in this paper is REFIT [21] which is a collection of energy consumption data
from 20 households in the UK.
---
[ref_id=anthony2020] Estimating the
Energy and Carbon Footprint of GPT-3
Brown et al.
---
[ref_id=anthony2020] Carbontracker
Figure 7. Box plot of the performance impact (%) of using
carbontracker to monitor all training epochs shown as the
relative increase in epoch duration compared to a baseline
without carbontracker. The whiskers and outliers are obtained
from the Tukey method using 1.5 times IQR.
tion (Figure 7) are not caused by carbontracker. These
ﬂuctuations are also witnessed in the baseline runs.
D. Estimating the
Energy and Carbon Footprint of GPT-3
Brown et al. (2020) report that the GPT-3 model with
175 billion parameters used 3.14 · 1023 ﬂoating point
operations (FPOs) of compute to train using NVIDIA
V100 GPUs on a cluster provided by Microsoft. We
assume that these are the most powerful V100 GPUs,
the V100S PCIe model, with a tensor performance of
130 TFLOPS12 and that the Microsoft data center has
a PUE of 1.125, the average for new Microsoft data
centers in 201513. The compute time on a single GPU is
therefore
3.14·1023 FPOs
130·1012 FLOPS = 2415384615.38s = 27955.84d.
This is equivalent to about 310 GPUs running non-stop
for 90 days. If we use the thermal design power (TDP)
of the V100s and the PUE, we can estimate that this
used
250W·2415384615.38s·1.125 = 679326923075.63J
= 188701.92kWh.
12https://bit.ly/2zFsOK2
13http://download.microsoft.com/download/
8/2/9/8297f7c7-ae81-4e99-b1db-d65a01f7a8ef/
microsoft_cloud_infrastructure_datacenter_
and_network_fact_sheet.pdf
Carbon intensity
(gCO2eq/kWh)
13
819
Figure 8. Average carbon intensity (gCO2eq/kWh) of
EU-28 countries in 2016. The intensity is calculated as
the ratio of emissions from public electricity produc-
tion and gross electricity production. Data is provided
by the European Environment Agency (EEA). See
https://www.eea.europa.eu/ds_resolveuid/
3f6dc9e9e92b45b9b829152c4e0e7ade.
Using the average carbon intensity of USA in 2017 of
449.06 gCO2eq/kWh14, we see this may emit up to
449.06gCO2eq/kWh·188701.92kWh
= 84738484.20gCO2eq
= 84738.48kgCO2eq.
This is equivalent to
84738484.20gCO2eq
120.4gCO2eqkm−1 = 703808.01km
travelled by car using the average CO2eq emissions of
a newly registered car in the European Union in 201815.
14https://www.eia.gov/tools/faqs/faq.php?
id=74&t=11
15https://www.eea.europa.
eu/data-and-maps/indicators/
average-co2-emissions-from-motor-vehicles/
assessment-1
---
[ref_id=shehabi2024] Annual energy consumption estimates for U.S.
---
[ref_id=shehabi2024] 2024 United States Data Center Energy Usage Report 4 
Figure 5.2. Server annual electricity use by space type. ............................................................ 50 
Figure 5.3. Storage equipment annual electricity use by type. ................................................... 51 
Figure 5.4. Network electricity use by port speed, with InfiniBand switches. .............................. 51 
Figure 5.5. Total data center electricity use from 2014 through 2028. ........................................ 52 
Figure 5.6. Total data center electricity use from 2014 through 2028 by equipment type. .......... 53 
Figure 5.7. Total data center electricity use from 2014 through 2028 by space type. ................. 54 
Figure 5.8. Total electricity use for 2014–2020 as estimated in this report, compared to the 
“Current Trends” scenario from the 2016 report. ........................................................................ 55 
Figure 5.9. Direct water consumption by data center type. ......................................................... 56 
Figure 5.10. Water consumption and GHG emission intensity factors of electricity use  
by county. .................................................................................................................................... 57 
Figure 6.1. Annual energy consumption estimates for U.S. Bitcoin mining from 2016 to 2024. . 61 
Figure 6.2. Relationship between Bitcoin's price and estimated energy consumption from  
2020 to 2024, normalized to January 2016 price and best estimate energy use. ....................... 63 
Figure 6.3. Projected U.S. Bitcoin mining energy consumption under a moderate price  
growth scenario (2024–2028). .................................................................................................... 64 
Figure 6.4. Projected U.S. Bitcoin mining energy consumption under an aggressive price  
growth scenario (2024–2028). .................................................................................................... 65
---
[ref_id=shehabi2024] Figure 6.1.  Annual energy consumption estimates for U.S. Bitcoin mining from 2016 to 2024.  
The graph presents three CBECI-based estimates (best estimate, lower bound, and upper bound) showing the 
growth in energy usage over time. The EIA's 2023 bottom-up estimate of 70 TWh (marked with an X) falls between 
CBECI's best estimate and upper bound projections, providing independent validation of the estimation 
methodology.
---
[ref_id=wpf2026] communities of approving a center, though we plan to 
do further research on subject in the months to come.  
How Energy Use is measured 
Electric utilities that operate in Wisconsin must submit 
annual reports to the state Public Service Commission 
each year, detailing the amount of electricity sold, their 
revenue, the costs of providing service, capital 
investments, and numerous other aspects of their 
operations. These reports show changes over time in 
energy sales by the state’s utilities, which include both 
massive investor-owned companies with statewide 
footprints and municipal-owned utilities that serve little 
more than a single community. 
Typically, electrical energy is measured in kilowatt-hours 
(kWh), megawatt-hours (mWh) (1,000 kilowatt-hours), or 
gigawatt-hours (GWh) (1,000 megawatt-hours), which 
represent the total amount of energy used over a 
certain period of time. On average, single-family homes 
use between 10,000 and 11,000 kWh per year. Most 
utility customers are billed per kilowatt hour.  
This differs from a kilowatt, megawatt, or gigawatt of 
electricity generation or use capacity, which are terms 
often used to reference the size of new data centers. 
For example, “hyperscale data centers” often can use at 
least one gigawatt of electricity at once, which is similar 
to the amount of power-generating capacity that is 
added when a new powerplant is constructed. These 
terms refer to the total amount of power that can be 
generated by a utility – or used by a consumer – at one 
time. This measure is important because electricity use 
is not evenly spread throughout a day or year. Instead, it 
changes over time depending on many factors. For 
example, electricity consumption is often at its highest 
on hot summer afternoons when the use of air 
conditioning peaks.  
When energy companies make power plant investment 
decisions, they consider both total electricity use and 
peak demand. If available power plants cannot meet 
both of these needs, there can be negative 
consequences for customers such as brown-outs, where 
power to some users is shut down, or in extreme cases, 
blackouts. The massive power demand for data centers 
affects both overall and one-time power use, so both 
are important to consider. 
Long-Term Energy Sales Trends 
Electricity sales in Wisconsin in megawatt-hours have 
fallen by 9% over the past 20 years, led by a 10.6% 
drop by industrial and commercial users, as 
manufacturing operations have become more efficient 
and, in some cases, left the state. Among residential 
users, factors like modest population growth and 
increasing demand for summer cooling, which push 
electricity use up, have been more than offset by 
improving energy efficiency, resulting in a 1.0% decline 
in residential use since 2005. Falling sales by larger 
investor-owned utilities account for most of the overall 
drop, as Figure 2 shows. These large utilities dominate 
total electrical energy sales in the state.  
This long-term downward trend has two impacts. First, 
when adjusted for inflation, utility revenue has declined 
by 2.4% since 2005 and by 15.3% from its peak in 
2011. As Figure 3 on the next page shows, this is 
especially acute for investor-owned utilities, which have 
seen revenues fall by an inflation adjusted $1.2 billion 
since their 2011 peak. Falling total revenue may make 
long-term infrastructure investments by utilities more 
difficult. 
Second, though the total amount of electricity 
purchased has fallen, the costs of massive 
infrastructure projects like transmission lines and new 
or expanded power plants have not. This means that 
each kWh of energy sold has to cover a greater share of 
a utility’s total operating costs. As Figure 4 shows, 
inflation-adjusted revenue per megawatt hour sold
---
[ref_id=wpf2026] Page 2
---
[ref_id=jiang2019] 1 INTRODUCTION
In recent years, several large-scale household energy consumption datasets are made publicly
available, e.g.
---
[ref_id=jiang2019] 2 J. Jiang et al.
1 INTRODUCTION
In recent years, several large-scale household energy consumption datasets are made publicly
available, e.g. UK-DALE [15] (UK Domestic Appliance-Level Electricity) and REFIT [21] (Person-
alised Retrofit Decision Support Tools For UK Homes Using Smart Home Technology). These
datasets boost the studies on energy disaggregation, also known as Non-Intrusive Load Monitoring
(NILM) [10]. Energy disaggregation is a challenging blind source separation problem that aims
to separate the energy consumption of individual appliances from the readings of the aggregate
meter measuring the total consumption of multiple appliances for example in a house. Figure 1
gives an example of how the energy consumption of a whole house changes along with that of
the individual appliances. This problem is difficult due to a number of uncertainties such as the
existence of background noise, the lack of knowledge on the numbers of different appliances and
their true energy consumption patterns in a given household, replacements of old appliances, and
overlapped operations of multiple appliances with similar energy consumption patterns.
Energy disaggregation finds its usefulness in many applications. For example, disaggregated
data could be used by feedback systems to provide pertinent information about energy usage
and educate consumers at opportune times [6], which in turn helps the consumers better control
their consumption and ultimately save energy [5]. Disaggregated data may also help identify
malfunctioning equipments or inefficient settings [7]. For policy makers, knowing the amount
of energy each category of appliances consumes is critical to the development and evaluation
of energy efficiency policies [27, 28]. Disaggregated data may also provide valuable information
to facilitate power system planning, load forecasting, new types of billing procedures, and the
ability to pinpoint the origins of certain customer complaints [7]. Another application is to help
researchers understand the occurrences of home activities which nowadays are heavily related
with the usage of different types of appliances [13].
Fig. 1. An example of energy consumption of individual appliances and a whole house
In the literature, a lot of research has been done on applying machine learning methods to the
problem of energy disaggregation. Among the popular approaches, different variants of HMMs
(Hidden Markov Models) such as FHMMs (Factorial HMMs) have attracted a lot of attention
[18, 25, 33]. With the availability of large-scale open datasets such as UK-DALE and REFIT [15, 21],
, Vol. 1, No. 1, Article . Publication date: August 2019.
---
[ref_id=iea2025] Consumption 
increases by around 240 TWh (up 130%) in the United  States, compared to the 2024 level  
(Figure 2.12).
---
[ref_id=iea2025] 64 International Energy Agency | Energy and AI 
for almost half of the net  increase in global data centre electricity consumption , while 
conventional servers account for only around 20%. Other IT equipment and infrastructure 
(cooling and other  infrastructure) account for around  10% and 20% of the net increase, 
respectively (Figure 2.11). All three types of data centres – enterprise, colocation and server 
provider, and hyperscale – contribute to the growth in electricity consumption. 
Figure 2.11 ⊳ Global data centre electricity consumption in the Base Case, 
2020-2030 
IEA. CC BY 4.0. 
Around 70% of the growth in electricity demand from servers 
between 2025 and 2030 comes from accelerated servers 
Regional results 
The United States, China and Europe are projected to remain the largest regions for data 
centre electricity demand over the coming years. However, o ther regions are experiencing 
strong growth in data centre development, positioning them to play increasingly important 
roles in the global data centre landscape. A notable example is Southeast Asia , where 
electricity demand from data centres is expected to more than double by 2030, partially due 
to the presence of a regional hub in Singapore and southern Malaysia (Johor province). 
China and the United  States are the most significant regions for data centre electricity 
consumption growth, accounting for nearly 80% of global growth to 2030. Consumption 
increases by around 240 TWh (up 130%) in the United  States, compared to the 2024 level  
(Figure 2.12). In China it increases by around 175 TWh (up 170%). In Europe it grows by more 
than 45 TWh (up 70%). Japan increases by around 15 TWh (up 80%).  
Comparing data centre electricity consumption normalised per capita can give a sense of the 
importance of this sector in different economies. Africa has the lowest consumption at less 
than 1 kWh of data centre electricity consumption per capita in 2024, rising to slightly less 
than 2 kWh per capita by the end of the decade. However, there are strong differences within 
 250
 500
 750
1 000
2020 2024 2030
Accelerated servers Conventional servers Other IT equipment Cooling Other infrastructure
Electricity consumption
TWh
25%
50%
75%
100%
2020 2024 2030 2020 2024 2030
Server stock Server capacity
ProjectedHistorical
IEA. CC BY 4.0.
---
[ref_id=li2025b] The official estimate indicates that
GPT-3 consumes an order of 0.4 kWh of electricity to generate 100 pages of content, equivalent to roughly
0.004 kWh per page [11].
---
[ref_id=li2025b] Table 1: Estimate of GPT-3’s operational water consumption footprint. “*” denotes data centers under construction
as of July 2023, whose PUE and WUE are projected by Microsoft.
Location PUE
On-site
WUE
(L/kWh)
Off-site
EWIF
(L/kWh)
Water for Training (million L) Water for Each Request (mL) # of Requests
for 500ml
Water
On-site
Water
Off-site
Water
Total
Water
On-site
Water
Off-site
Water
Total
Water
U.S. Average 1.170 0.550 3.142 0.708 4.731 5.439 2.200 14.704 16.904 29.6
Arizona 1.180 1.630 4.959 2.098 7.531 9.629 6.520 23.406 29.926 16.7
Georgia* 1.120 0.060 2.309 0.077 3.328 3.406 0.240 10.345 10.585 47.2
Illinois 1.350 0.740 2.233 0.952 3.880 4.833 2.960 12.060 15.020 33.3
Iowa 1.160 0.140 3.104 0.180 4.634 4.814 0.560 14.403 14.963 33.4
Texas 1.280 0.250 1.287 0.322 2.120 2.442 1.000 6.590 7.590 65.9
Virginia 1.140 0.140 2.385 0.180 3.499 3.679 0.560 10.875 11.435 43.7
Washington 1.150 0.950 9.501 1.223 14.063 15.285 3.800 43.706 47.506 10.5
Wyoming 1.110 0.130 2.574 0.167 3.677 3.845 0.520 11.429 11.949 41.8
Australia* 1.120 0.012 4.259 0.015 6.138 6.154 0.048 19.078 19.126 26.1
Denmark* 1.160 0.010 3.180 0.013 4.747 4.760 0.040 14.754 14.794 33.8
Finland* 1.120 0.010 4.542 0.013 6.548 6.561 0.040 20.350 20.390 24.5
India* 1.430 0.000 3.445 0.000 6.340 6.340 0.000 19.704 19.704 25.4
Indonesia* 1.320 1.900 2.271 2.445 3.858 6.304 7.600 11.992 19.592 25.5
Ireland 1.190 0.020 1.476 0.026 2.261 2.287 0.080 7.027 7.107 70.4
Mexico* 1.120 0.056 5.300 0.072 7.639 7.711 0.224 23.742 23.966 20.9
Netherlands 1.140 0.060 3.445 0.077 5.054 5.131 0.240 15.708 15.948 31.4
Sweden 1.160 0.090 6.019 0.116 8.986 9.101 0.360 27.927 28.287 17.7
and the servers are expected to operate for a period of T0, then the embodied water footprint over a period
of T is calculated as W aterEmbodied = T ·W T0
By adding up the operational and embodied water footprints, we can obtain the total water footprint
as W aterT otal = PT t=1 et · [ρs1,t + θt · ρs2,t] + T ·W T0 . In practice, to obtain a rough estimate, we can use the average values for the annualized WUE and the estimated AI server energy consumption.
3.3 Case Study: Estimating GPT-3’s Operational Water Consumption Footprint
The core of ChatGPT, a popular online service, is a large language model (LLM) based on subsequent ver-
sions of GPT-3. We present a case study to estimate the operational water consumption for the full GPT-3
model with 175 billion parameters [11]. We exclude embodied water footprint due to the lack of public data
for scope-3 water usage. We choose GPT-3 as Microsoft publishes its location-wise WUE and PUE [27,28].
The results are summarized in Table 1.
3.3.1 Training
GPT-3 was trained and deployed by OpenAI in Microsoft’s data centers, with an estimated training energy
of 1287 MWh [29]. In line with the practice of estimating the carbon footprint, we use the most recent
annualized average on-site PUE and WUE for each location, as reported by Microsoft [27, 28]. For power
plant water efficiency, different references may provide different estimates of EWIF. Thus, for consistency
across regions, we use the EWIF provided by [8] to estimate scope-2 water consumption, as it employs the
same methodology for calculating EWIF. Moreover, a large number of Microsoft’s data centers are located
in the U.S., where the average EWIF provided by [8] is 3.14 L/kWh and significantly lower than 4.35 L/kWh
reported by the recent study [1]. The specific location for training GPT-3 is not public. Thus, we consider
Microsoft’s different data center locations, while excluding Singapore and Taiwan as EWIF data for these
regions is not available in [8].
3.3.2 Inference
As a representative usage scenario for an LLM, we consider a conversation task, which typically includes
a CPU-intensive prompt phase that processes the user’s input (a.k.a., prompt) and a memory-intensive
token phase that produces outputs [30]. More specifically, we consider a medium-sized request, each with
approximately ≤800 words of input and 150 – 300 words of output [30]. The official estimate indicates that
GPT-3 consumes an order of 0.4 kWh of electricity to generate 100 pages of content, equivalent to roughly
0.004 kWh per page [11]. While no details are provided, the estimate likely considers only the GPU energy
used during token generation.
To account for both the prompt phase and the non-GPU energy consumption of servers, we assume a
5
---
[ref_id=chen2025grid] Furthermore, training GPT-4 required an estimated over 50
GWh of electricity, approximately 40 times more than GPT-3,
and equivalent to nearly 0.02% of California’s annual elec-
tricity consumption1 [6], [7].
---
[ref_id=iea2025] Page 42
---
[ref_id=morrison2025] (2023) estimate the water consumption of some closed models like GPT-3, but these estimates are
based on speculation about location of training, energy consumption, etc., as there is very little
public information about GPT-3’s training.
---
[ref_id=morrison2025] Published as a conference paper at ICLR 2025
Luccioni et al. (2023) reported estimates for emissions from the manufacturing process (embodied
emissions), from electricity consumption during training, and from electricity consumption of the
cluster while it was idle (see their Table 2). Dodge et al. (2022) measured electricity consump-
tion and carbon emissions for training language models and computer vision models with granular
timesteps with region-specific carbon intensity, but did not measure development costs, water con-
sumption, or inference. Similarly, developers of the Llama models (Touvron et al., 2023a;b; Dubey
et al., 2024) reported electricity consumption and carbon emissions estimates of training their final
models; they did not estimate development cost or water consumption, and their approach to carbon
intensity varied.5 Gemma developers (Gemma Team et al., 2024) only report a single number: the
total emissions from pretraining their models, not broken down by model or by different stages of
training, or by electricity consumption and carbon intensity. The OLMo report (Groeneveld et al.,
2024) documents electricity consumption per model, and uses region-specific carbon intensity to
estimate emissions for two regions, but does not estimate other environmental impacts. The OLMo
2 report (OLMo et al., 2025) again documents electricity consumption per model and uses region-
and datacenter-specific intensity factors to estimate emissions and also water consumption, but does
not measure development costs or potential inference costs. Energy use and environmental impacts
are not typically documented for proprietary models.
Comparably little transparency has been provided on the water consumption of AI systems. Li et al.
(2023) estimate the water consumption of some closed models like GPT-3, but these estimates are
based on speculation about location of training, energy consumption, etc., as there is very little
public information about GPT-3’s training. Similarly, there are few estimates of embodied carbon
for AI systems, as the manufacturing process is notoriously opaque. In addition, almost all reporting
of environmental impact is based on training of the final model that is released. Instead of only
focusing on training, Luccioni et al. (2024) estimate the impact of inference of deployed AI systems.
To the best of our knowledge our work provides the first public estimates of environmental impact
of development of an LLM, i.e. hyperparameter tuning and ablations before the main training run.
3 METHODOLOGY
Our goal in this work is to characterize the holistic environmental impacts of large language models
in as much detail as possible, enabling assessment of key challenges and future directions towards
reducing those impacts. Typically, studies documenting language model training and development
methodology will address this concern by reporting the cost to train the final, deployed model mea-
sured in GPU hours, kWh energy, and/or CO2 emissions. However, this calculation provides an
incomplete characterization of the factors leading to environmental degradation due to LLMs that
under-estimates impacts and provides insufficient information to inform strategies for developing
and deploying LLMs in a more environmentally conscious way.
Following the more comprehensive analysis provided for the BLOOM model (Luccioni et al., 2023),
we expand our measurement to include both operational GHG emissions arising from the energy
required for the development, training, and inference phases of the ML model lifecycle, as well as
embodied emissions attributed to manufacturing of the hardware supporting those operations. We
also go beyond previous work to report non-GHG externalities such as water use, and finer-grained
data such as variance in energy use throughout training. We describe our methodology for measuring
and estimating these impacts in more detail below.
3.1 OPERATIONAL IMPACTS
Operational environmental impacts of LLMs are those that arise directly from the development
and use of models, and include the GHG emissions arising from energy sources used to power
model training and deployment, including servers and data center cooling. We base our analysis of
operational emissions around the following equation introduced by Schwartz et al. (2020) to describe
the amount of computation required to produce a machine learning artifact, such as an LLM:
Cost(R) ∝ E · D · H (1)
5Llama 1 did not use the data center location’s carbon intensity, instead using US national average carbon
intensity; Llama 2 did not specify the carbon intensity; Llama 3 used a region-specific carbon intensity. All 3
assumed 100% GPU power draw throughout training.
3
---
[ref_id=shehabi2024] electricity consumption.
---
[ref_id=shehabi2024] After 2023, total data center energy use is presented as a range to reflect various scenarios of 
future equipment shipments and operational practices, as well as variations in cooling energy 
use. The equipment variations are based on the range of GPU shipments, average operational 
power and operational time of GPU-accelerated servers, as previously outlined for the future 
range of server electricity use. The cooling energy use variations are based on scenarios in 
cooling system selection type and efficiency of those cooling systems, as previously outlined in 
the infrastructure section of this report. Together the scenario variations provide a range of total 
data center energy, with the low and high end representing about 325 and 580 TWh in 2028, as 
shown in Figure 5.5, representing 6.7% to 12.0% of total U.S. electricity consumption.
---
[ref_id=shehabi2024] 2024 United States Data Center Energy Usage Report 52 
Total Electricity Use 
Figure 5.5 presents total annual data center energy use from 2014 to 2023, along with a future 
scenario range of total data center energy use in 2024 and 2028. Data center energy use 
remained fairly stable between 2014–2016 at about 60 TWh. Energy use began to increase as 
the amount of accelerated AI servers in the server stock began to become significant in 2017, 
and by 2018 data centers consumed about 76 TWh, representing 1.9% of total U.S. electricity 
consumption. U.S. data center energy use continued to grow at an increasing rate, reaching 
176 TWh by 2023, representing 4.4% of total U.S. electricity consumption.
---
[ref_id=shehabi2024] As Figure ES-1 shows, U.S. data center annual energy use remained stable between 2014–
2016 at about 60 TWh, continuing a minimal growth trend observed since about 2010. In 2017, 
the overall server installed base started growing and Graphic Processing Unit (GPU)-
accelerated servers for artificial intelligence (AI) became a significant enough portion of the 
data center server stock that total data center electricity use began to increase again, such that 
by 2018 data centers consumed about 76 TWh, representing 1.9% of total annual U.S. 
electricity consumption. U.S. data center energy use has continued to grow at an increasing 
rate, reaching 176 TWh by 2023, representing 4.4% of total U.S. electricity consumption.
---
[ref_id=li2025b] Specifically, we present a principled methodology to estimate AI’s
total water footprint, including both operational water and embodied water. By taking the GPT-3 model
with 175 billion parameters as an example [11], we show that training GPT-3 in Microsoft’s U.S. data cen-
ters can consume a total of 5.4 million liters of water, including 700,000 liters of scope-1 on-site water con-
sumption.
---
[ref_id=meulemeester2022] This mea-
surements lives in the grey zone between common
and advanced data science. Training GPT-3 in the EU. This measurement is an es-
timate taken from Anthony et al.
---
[ref_id=meulemeester2022] Model Gridsearch #1 Gridsearch #2
Random Forest
n estimators: [100, 500, 1000, 2000],
max depth: [2, 10, 50, 100],
min samples split: [2, 5, 10, 50]
n estimators: [2000, 3000],
max depth: [30, 50, 70],
min samples split: [2]
KNN n neighbors: [20, 100, 500, 1000], p: [1, 2] n neighbors: [10, 20, 50], p: [1]
Logistic Regression
penalty: [l2, l1, elasticnet],
C: [0.1, 1, 10, 100, 1000],
max iter: [100, 1000, 2000]
penalty: [l2],
C: [80, 100, 200, 300, 400],
max iter: [1500, 2000, 3000]
Table 1: Hyperparameter grids for the two gridsearches performed during the task Gridsearch & ﬁt.
2.6.3. Measurements of advanced data science
Training a CNN on images. This measurement was
taken from Anthony et al. (2020), where more details
can be found. This advanced data science task was per-
formed by training the CNN U-NET for 100 epochs
on the LIDC medical image dataset. This required
1.25 ± 0.25 kW h, as is visible in Figure 1 of Anthony
et al. (2020). Note that:
• This value was measured using different hardware
• The dataset was already processed; processing
does not contribute to the reported value
• Only one training session is reported, which does
not reﬂect a realistic case of trial and error, with
multiple training sessions.
• While computationally challenging, it is feasible to
replicate this task on a home computer. This mea-
surements lives in the grey zone between common
and advanced data science.
Training GPT-3 in the EU. This measurement is an es-
timate taken from Anthony et al. (2020), assuming Mi-
crosoft’s average datacenter PUE (Power Usage Effec-
tiveness) of 2015, re-calculated with updated values for
the GHGe associated with energy production (EU28 av-
erage from 2020) and GHGe of cars (EU28 average
from 2021).
3. Results
Figure 1 shows the power consumption distribution
per task.
Figure 2 shows the energy consumption of working
on a certain task. For tasks with an unspeciﬁed end time,
a duration of 8 hours is used to reﬂect a day worth of
work.
Figure 1: Power consumption distributions of working on common
computer tasks and data science, measured by CarbonTracker (dark
blue) and sampling the RAPL interface (light teal). RAPL samples
are taken every 10 seconds, while CarbonTracker samples are taken
every successful run of a piece of code.
5
---
[ref_id=li2025b] 2027, which is more than the total annual water withdrawal of 4 – 6 Denmark or half of the United King-
dom.3 Simultaneously, a total of 0.38 – 0.60 billion cubic meters of water will be evaporated and considered
“consumption” due to the global AI demand in 2027. Moreover, these global estimates will be exceeded by
the total water withdrawal and consumption attributed to AI in the U.S. alone in 2028 if the projection in [1]
comes to fruition.
Despite its profound environmental and societal impact, the increasing water footprint of AI has received
disproportionately less attention from the AI community as well as the general public. For example, while
the scope-2 carbon emissions are routinely included as part of AI model cards, even scope-1 direct water
usage (either withdrawal or consumption) is missing, let alone scope-2 water usage. This may impede inno-
vations to enable water sustainability and build truly sustainable AI. Crucially, water and carbon footprints
are complementary to, not substitutable of, each other for understanding the environmental impacts. In-
deed, optimizing for carbon efficiency does not necessarily result in, and may even worsen, water efficiency,
which varies with the fuel mixes for electricity generation and outside weather in a unique way [1,9].
To ensure that the growth in AI does not exacerbate the global water stresses or outweigh the environ-
mental benefits it provides, it is a critical time to uncover and address AI’s hidden water footprint amid the
increasingly severe freshwater scarcity crisis, worsened extended droughts, and quickly aging public water
infrastructure. The urgency can also be reflected in part by the recent commitment to “Water Positive by
2030” from industry leaders, including Google [4] and Microsoft [6], and by the inclusion of water foot-
print as a key metric into the world’s first international standard on sustainable AI to be published by the
ISO/IEC [10].
In this paper, we advocate for a holistic approach to sustainable AI that extends beyond the carbon foot-
print to also address the water footprint. Specifically, we present a principled methodology to estimate AI’s
total water footprint, including both operational water and embodied water. By taking the GPT-3 model
with 175 billion parameters as an example [11], we show that training GPT-3 in Microsoft’s U.S. data cen-
ters can consume a total of 5.4 million liters of water, including 700,000 liters of scope-1 on-site water con-
sumption. Additionally, GPT-3 needs to “drink” (i.e., consume) a 500ml bottle of water for roughly 10 – 50
medium-length responses, depending on when and where it is deployed.
Next, we show that WUE (Water Usage Effectiveness, a measure of water efficiency) varies both spatially
and temporally, suggesting that judiciously deciding “when” and “where” to train a large AI model can
significantly cut the water footprint. We also emphasize the need for increasing transparency of AI’ water
footprint, including disclosing more information about operational data and keeping users informed of the
runtime water efficiency. Finally, we highlight the necessity of holistically addressing water footprint along
with carbon footprint to enable truly sustainable AI — the water footprint of AI can no longer stay under the
radar.
2 Background
2.1 Water Withdrawal vs. Water Consumption
There are two related but different concepts — water withdrawal and water consumption, both of which are
important for understanding the impacts on water stress and availability [12,13].
• Water withdrawal: It refers to freshwater taken from the ground or surface water sources, either tem-
porarily or permanently, and then used for agricultural, industrial, or municipal uses (normally excluding
water used for hydroelectricity generation) [12]. As water is a finite shared resource, water withdrawal
indicates the level of competition as well as dependence on water resources among different sectors.
• Water consumption: It is defined as “water withdrawal minus water discharge”, and means the amount
of water “evaporated, transpired, incorporated into products or crops, or otherwise removed from the im-
mediate water environment” [13]. Water consumption reflects the impact on downstream water availability
and is crucial for assessing watershed-level scarcity [12].
These two types of water usage correspond to two different water footprints, i.e., water withdrawal foot-
3The scope definition of water usage [8] is in line with that of carbon emissions and is discussed in Section 2.2. Our scope-2 water
withdrawal (and consumption when applicable) is for location-based electricity generation throughout the paper. Large data centers
often adopt sustainability programs (e.g., renewable purchasing agreements) to offset their location-based electricity usage and thus
may have lower market-based carbon and water footprints.
2
---
[ref_id=han2024] Specifically, we consider the training of
an LLM and assume that the electricity consumption is the same as training Llama-3.1 recently released by
Meta [84]. While we use Meta’s Llama-3.1 training electricity consumption and U.S. data center locations
as an example, our results should be interpreted as the estimated public health impact of training a general
LLM with a comparable scale of Llama-3.1.
---
[ref_id=bolaoszuiga2026] 1 Introduction
Electricity demand from data centers has increased with the expansion of digital services
across the economy (International Energy Agency, 2025; Jones, 2018). These facilities sup-
port data storage, cloud computing, and large-scale applications, and are among the most
energy-intensive commercial users due to continuous operation and cooling requirements.
The demand of a typical data center can be comparable to that of 25,000 households (Da-
yarathna et al., 2016), and data centers accounted for about 4.4% of total U.S. electricity
consumption in 2023 (Shehabi et al., 2024).
Despite rapid growth in computing workloads, electricity use increased only modestly over
much of the last decade due to efficiency improvements and consolidation into hyperscale
facilities (Masanet et al., 2020). More recently, electricity demand has accelerated, growing
by about 1.7% annually between 2020 and 2025 compared to 0.1% between 2005 and 2019
(EIA, 2026c). Data centers are identified as one of the drivers of this increase, alongside
industrial demand, with AI workloads expected to further contribute to future growth, see
Shehabi et al. (2024) and EIA (2026a).
Many AI workloads involve the training of machine learning (ML) models, which rely
on large clusters of specialized processors such as GPUs and other accelerators (see e.g.,
de Vries, 2023). These processes require highly parallel computation and substantial energy
inputs (Strubell et al., 2019).
Such clusters exhibit higher electricity densities than traditional data center workloads
(Aljbour et al., 2024). The resulting heat loads require advanced cooling systems and special-
ized facility designs to ensure reliable operation (VanGeet and Sickinger, 2024). In addition
to electricity use, cooling may involve significant water consumption in some facilities (Lei
et al., 2025), introducing additional infrastructure requirements related to water supply,
cooling systems, and site-specific resource constraints (see e.g., American Society of Civil
Engineers, 2024).
The discussion above highlights important differences between traditional and AI data
centers in terms of computational intensity, power density, and cooling requirements. AI
workloads rely on concentrated clusters of specialized processors that operate at higher elec-
tricity densities and generate larger heat loads than conventional computing applications.
As a result, AI data centers exhibit distinct operational and environmental profiles, with
implications for electricity demand, cooling infrastructure, and resource use. Table 1 sum-
marizes key differences between traditional data center workloads and AI computing clusters
in terms of facility scale, electricity intensity, and cooling requirements.
2
---
[ref_id=hybridcluster2024] The energy intensity of AI systems
can be broadly divided into the energy required for training versus
inference after models are deployed [13]. Training complex models
on massive datasets is an energy-intensive process, with estimates
finding that training GPT-3 required 1,287 megawatt-hours of en-
ergy [26]. LLMs can also have huge emissions depending on deploy-
ment scale and hardware efficiency [29].
---
[ref_id=li2025b] Nonethe-
less, the equally important water (withdrawal and consumption) footprint of AI has largely remained under
the radar. For example, training the GPT-3 language model in Microsoft’s state-of-the-art U.S. data centers
can directly evaporate 700,000 liters of clean freshwater, but such information has been kept a secret.
---
[ref_id=jegham2025] Li et al. [13] analyzed GPT-3’s freshwater consumption, estimating over 5 million liters used during
training and projecting that AI-related withdrawals could reach 6.6 trillion liters annually by 2027. Although their spatiotemporal methodology is a significant early contribution, it overlooks carbon
emissions, depends on an outdated model, and requires previous knowledge of energy usage, which
restricts its scalability.
---
[ref_id=han2024] Thus, we apply a reduction by x% to the baseline
emissions of all the power plants within the respective electricity region in COBRA and estimate the corre-
sponding county-level health impacts, including health outcomes and costs. When assessing the health impact of generative AI training, we follow the same approach, except for
changing the total data center electricity consumption to the AI model training electricity consumption. Assuming a medium growth rate, McKinsey projects that the U.S.
---
[ref_id=li2025b] Making AI Less “Thirsty”: Uncovering and Addressing the
Secret Water Footprint of AI Models
Pengfei Li
UC Riverside
Jianyi Yang
UC Riverside
Mohammad A. Islam
UT Arlington
Shaolei Ren1
UC Riverside
Abstract
The growing carbon footprint of artificial intelligence (AI) has been undergoing public scrutiny. Nonethe-
less, the equally important water (withdrawal and consumption) footprint of AI has largely remained under
the radar. For example, training the GPT-3 language model in Microsoft’s state-of-the-art U.S. data centers
can directly evaporate 700,000 liters of clean freshwater, but such information has been kept a secret. More
critically, the global AI demand is projected to account for 4.2 – 6.6 billion cubic meters of water withdrawal
in 2027, which is more than the total annual water withdrawal of 4 – 6 Denmark or half of the United King-
dom. This is concerning, as freshwater scarcity has become one of the most pressing challenges. To respond
to the global water challenges, AI can, and also must, take social responsibility and lead by example by ad-
dressing its own water footprint. In this paper, we provide a principled methodology to estimate the water
footprint of AI, and also discuss the unique spatial-temporal diversities of AI’s runtime water efficiency.
Finally, we highlight the necessity of holistically addressing water footprint along with carbon footprint to
enable truly sustainable AI.
1 Introduction
Artificial intelligence (AI) has enabled remarkable breakthroughs in numerous areas of critical importance,
including tackling global challenges such as climate change. On the other hand, many AI models, especially
large generative ones like GPT-4, are trained and deployed on energy-hungry servers in warehouse-scale
data centers, accelerating the data center energy consumption at an unprecedented rate [1]. As a result,
AI’s carbon footprint has been undergoing scrutiny, driving the recent progress in AI carbon efficiency [2,3].
However, AI’s water footprint — many millions of liters of freshwater consumed for cooling the servers and
for electricity generation — has largely remained under the radar and keeps escalating. If not properly
addressed, AI’s water footprint can potentially become a major roadblock to sustainability and create social
conflicts as freshwater resources suitable for human use are extremely limited and unevenly distributed.
As acknowledged in Google’s sustainability report [4] and the recent U.S. data center energy report [1],
the expansion of AI products and services is a key driver of the rapid increase in data center water consump-
tion. Even excluding the water usage in leased third-party colocation facilities, one technology company’s
self-owned data centers alone directly withdrew 29 billion liters and consumed (i.e., evaporated) more than
23 billion liters of freshwater for on-site cooling in 2023, nearly 80% of which was potable water [4].2 This
amount of annual water consumption even rivals that of a major household-name beverage company [5].
Importantly, the company’s data center water consumption increased by ∼20% from 2021 to 2022 and by
∼17% from 2022 to 2023 [4], and another technology company’s data center water consumption saw ∼34%
and ∼22% increases over the same periods, respectively [6]. Furthermore, according to the recent U.S. data
center energy report, the total annual on-site water consumption by U.S. data centers in 2028 could double
or even quadruple the 2023 level, reaching approximately 150 – 280 billion liters and further stressing the
water infrastructures [1].
AI represents the fastest expanding workloads in data centers [1, 4]. For example, a recent study sug-
gests that the global AI could consume 85 – 134 TWh of electricity in 2027 [7], whereas a more aggressive
projection by the recent U.S. data center energy report predicts that AI servers’ electricity consumption in
the U.S. alone will surpass 150 – 300 TWh in 2028 [1]. Even considering the lower estimate, the combined
scope-1 and scope-2 water withdrawal of global AI is projected to reach 4.2 – 6.6 billion cubic meters in
1Corresponding author: Shaolei Ren (shaolei@ucr.edu), University of California, Riverside.
2The detailed difference between water withdrawal and water consumption is presented in Section 2.1.
1
arXiv:2304.03271v5  [cs.LG]  26 Mar 2025
---
[ref_id=rubei2025] T. Footprint, “Carbon footprint of training gpt-
3 and large language models,” 2023, accessed:
2024-07-22. [Online].
---
[ref_id=schwartz2019] As a result, it is not
comparable between researchers in different locations or even the same location at different times. Electricity usage Electricity usage is correlated with carbon emission while being time- and location-agnostic. Moreover, GPUs often report the amount of electricity each of their cores consume at each time point, which facilitates
the estimation of the total amount of electricity consumed by generating an AI result.
---
[ref_id=luccioni2025a] Initiatives such as energy
efficiency certifications (e.g. the U.S EPA’s Energy Star certifica-
tion, Energy Labels in the EU) can also reduce resource use by
incentivizing the sales and production of more efficient tools and
systems, successful for increasing energy efficiency for household
appliances [27]. Related proposals have been introduced for AI mod-
els [38, 71], although the lack of centralized authority for regulating
AI (either at a national or international level) has made it difficult
---
[ref_id=han2026] 2005 2013 2020 2024
Year
0
100,000
200,000
300,000
400,000
500,000
600,000
700,000
800,000
900,000Water Use (Million Gallons)
Municipal
Recycled
Wells
Rivers, streams, creeks
Canals
Lakes, ponds
Figure 6: Statistics of the total water use of U.S. golf courses [156]
overall water availability at regional watersheds remains important, and actual peak power reductions can
vary depending on local climate conditions and cooling system design.
H Water Footprint of Animal Products
The study [112] offers a comprehensive assessment of the water footprint associated with farm animals and
their products. To make our study self-contained and for clarity, we summarize the key findings in [112]
related to animal products.
In hydrological accounting, the total water footprint is divided into three distinct categories: green water,
which is the volume of rainwater consumed by crops that is stored in the soil; blue water, which refers to
surface and groundwater sourced from aquifers and rivers for agricultural irrigation, livestock consumption,
and industrial processes, including but not limited to municipal public water supply; and grey water, which
represents the volume of freshwater required to dilute pollutants, such as fertilizer runoff, to meet water
quality standards.
The total water footprint of global animal production was roughly 2,400 Gm3 of water annually during
the period 1996-2005. The vast majority of the water footprint is green water (rainfall stored in soil), with
smaller portions coming from blue (surface and groundwater) and grey (polluted) water sources. Beef pro-
duction alone accounts for about one-third of the total water footprint, while dairy production contributes
19%. The overwhelming portion of the water, i.e., approximately 98%, is the indirect water used to grow
feed for the animals, whereas direct water use make up only a small fraction of the total. More specifically,
drinking water for the animals, service water and feed mixing water account only for 1.1%, 0.8% and 0.03%,
respectively.
Even assuming that all the direct water use originates from public or municipal water systems, it ac-
counts for less than 2% of the total water footprint. Therefore, comparing the total water footprint of animal
products with data centers’ Scope 1 municipal water use is uninformative and obscures the actual challenges
faced by public water systems.
I Water Use of U.S. Golf Courses
We summarize the results of a national water use survey of U.S. golf courses reported in [156]. Although
golf courses represent a substantial water user in aggregate when measured by total volumetric withdrawals,
the reliance on municipal drinking water is relatively limited, representing approximately 7-9% of their total
applied water nationwide between 2005 and 2024. The limited use of municipal water is partly attributable
to state and local regulations that restrict or discourage the use of potable water for landscape irrigation, par-
ticularly in water-stressed regions [157]. In addition, total projected irrigation demand for U.S. golf courses
declined by approximately 31% nationally between 2005 and 2024, reflecting changes in course manage-
ment practices and efficiency improvement. Region-wise results and further breakdowns are provided in
49
---
[ref_id=shehabi2024] Figure 5.6 presents the total historical and future ranges of U.S. data center energy use 
allocated by data center equipment, showing that total energy use growth between 2014 and
---
[ref_id=luccioni2023] _Considering the trade-off between sustainability and fairness._ The environmental impacts of ML also come with consequences in terms of fairness, given the interplay between fairness and sustainability, most recently discussed by Hessenthaler et al. [21]. This includes, for instance, the consideration of the environmental impacts of ML approaches when benchmarking models [58], but also, conversely, considering the impact on robustness and bias of model distillation techniques that improve model efficiency [23, 55]. Generally speaking, given that many advances in ML from last Manuscript pending review
---
[ref_id=luccioni2023] years can be attributed to training increasingly deep and computationally expensive models, especially in fields such as natural language processing, it is important to be cognizant of the broader societal impacts of these models, be it from the perspective of their energy consumption [8, 15], the attribution of computing resources [2, 3] or the influence of corporate interests on research directions [1, 9].
---
[ref_id=shehabi2024] Areas of future research identified in this report include benchmarking initiatives, collaborations with electric utilities, and technology development, all of which would be furthered by greater transparency in data center energy use, as the lack of data availability significantly limits the analysis in this report. The estimates in this report are based on a “bottom-up” energy use model that calculates total electricity use from an installed base of data center equipment.  This method avoids overestimation that can be caused by tracking data center load for projects that
---
[ref_id=shehabi2024] have not yet selected a power provider, but requires many inputs and assumptions developed from limited publicly available data, proprietary market analyst data, and review by industry representatives and stakeholders. The lack of direct energy data available in a sector with rapidly evolving technologies limits the analysis in this report, especially when trying to understand and estimate future energy demand scenarios.
---
[ref_id=iea2025] **Data centres account for around one-tenth of global electricity demand growth to 2030, less than the share from industrial motors, air conditioning in homes and offices, or electric vehicles.** However, the significance of data centres in driving electricity demand differs by country. Emerging and developing economies are already experiencing rapid electricity
---
[ref_id=iea2025] demand growth. In these countries, data centres account for around 5% of the increase in electricity demand to 2030. Advanced economies, on the other hand, have seen several decades of essentially stagnant electricity demand. In this group of countries, data centres account for more than 20% of demand growth to 2030, presenting a wake-up call on the need to put the electricity sector on a growth footing again.
---
[ref_id=iea2025] **There are uncertainties in how quickly AI will be adopted, how capable and productive it will become, how fast efficiency improvements will occur, and whether bottlenecks in the energy sector can be resolved.** These uncertainties are explored in sensitivity cases. A LiftOff Case assumes higher rates of AI uptake and proactive action to reduce energy sector bottlenecks. A Headwinds Case incorporates bottlenecks – including macroeconomic headwinds – in the uptake of AI and the buildout of energy infrastructure to power it. Our High Efficiency Case highlights the potential for even stronger gains in the efficiency of AIrelated hardware and AI models. In this case, electricity demand from data centres is 20% lower in 2035 than in the Base Case. By 2035, the range of data centre electricity demand across our cases spans from 700 to 1 700 TWh. The increase in gas-fired power to meet data
---
[ref_id=iea2025] centre demand in our Lift-Off Case is four times higher than in our Headwinds Case. Growth in nuclear output to meet data centre demand varies even more.

Return STRICT JSON with the following keys, in this order:
- explanation          (1–3 sentences explaining how the context supports the answer AND how you use the answer_unit; or "is_blank")
- answer               (short sentence in natural language)
- answer_value         (string with ONLY the numeric or categorical value in the requested unit, or "is_blank")
- ref_id               (list of document ids from the context used as evidence; or "is_blank")

JSON Answer:
~~~~~~~~

### q029 — gold và full user message

**Gold answer:** About 17 times (3.1 vs 0.18 L/kWh)

**Gold answer_value / unit:** `[16.9,17.6]` / `multiplier`.

**Gold supporting_materials (nguyên văn):**

~~~~~~~~text
li2025b: about 3.1 L of water consumed per kWh of U.S. electricity generated. amazon2023: AWS reports 0.18 L/kWh WUE.
~~~~~~~~

**Gold explanation (nguyên văn):**

~~~~~~~~text
Evidence: combination. 3.1 / 0.18 = 17.2; +-2% bracket. Ratio companion to the existing train-split sum question; both sit in train so no scored-split overlap.
~~~~~~~~

**Full user message — request SHA `998e40b3d921fde08db6f8d54a6d9c0d086384b73a6da50a57a2f838fa8c80b9`:**

~~~~~~~~text
You will be given a question and context snippets taken from documents.
You must follow these rules:
- Use only the provided context; do not rely on external knowledge.
- If the context does not clearly support an answer, use "is_blank".
- The additional info JSON contains an "answer_unit" field; you MUST interpret what this unit means and explain how you apply it in your reasoning.
- Express answer_value in that unit and do NOT include the unit name in answer_value.
- If the answer is a numeric range, format it as [lower,upper] using the requested unit.

Additional info (JSON): {"answer_unit": "multiplier"}

Question: Using the reported per-kWh water consumed generating U.S. electricity and the water-use effectiveness Amazon reports for AWS data centers, how many times more water does the electricity consume off-site than the data center uses on-site?

Context:
[ref_id=talukder2026] Off-site water consumption
occurs at power plants due to electricity generation and is there-
fore governed by the water stress at plant locations rather than at
the data center site.
---
[ref_id=talukder2026] Balancing Bits and Drops: Stress-Adjusted Water Management for Data Centers E-Energy ’26, June 22–25, 2026, Banff, AB, Canada
Figure 3: County-level water stress across the United States
based on the AWARE-US model, illustrating strong spatial
heterogeneity in water stress [31].
Figure 4: Monthly water stress across major U.S. data center
markets, illustrating both spatial variation across locations
and temporal variation throughout the year.
water demands. The CF of county𝑖 in month 𝑗 is:
𝐶𝐹𝑖,𝑗 = 𝐴𝑀𝐷𝑈𝑆 𝐴𝑀𝐷𝑖,𝑗 , (4)
where 𝐴𝑀𝐷𝑈𝑆 is the U.S. reference value [31]. CF is capped between
0.1 and 100 to avoid extreme values dominating assessments. In our
interpretation,𝐶𝐹 > 1 indicates above-average water stress.
Spatiotemporal variation. Water stress exhibits pronounced
heterogeneity across both geography and time due to seasonal hy-
drology and regional demand patterns. Fig. 3 illustrates county-level
water stress during the summer, revealing strong spatial disparities
in water availability across the United States at a single point in
time. Fig. 4 further highlights this variability by showing monthly
water stress across the top 20 U.S. data center markets, where
stress levels fluctuate substantially throughout the year and differ
markedly between locations. Together, these results demonstrate
that water stress is inherently spatiotemporal, implying that the
environmental impact or value of a unit of water consumption can
vary significantly depending on when and where it occurs. This
variability motivates the need for stress-adjusted water accounting
rather than volume-based metrics.
Figure 5: Off-site water stress across EPA eGRID sub-regions,
computed using generation-weighted AWARE-US characteri-
zation factors.
3.3 Stress-Adjusted Water Consumption
We define stress-adjusted water as water consumption weighted
by local stress conditions.
On-site stress-adjusted water. For a data center located in
county 𝑐 and month 𝑚, on-site stress-adjusted water is computed
as:
𝑊𝑜𝑛 𝑆𝐴(𝑚) =𝑊𝑜𝑛(𝑚)·𝐶𝐹𝑐,𝑚, (5)
where𝑊𝑜𝑛(𝑚) is the on-site water consumption in month𝑚.
Off-site stress-adjusted water. Off-site water consumption
occurs at power plants due to electricity generation and is there-
fore governed by the water stress at plant locations rather than at
the data center site. Estimating off-site stress-adjusted water thus
requires mapping a data center’s electricity consumption to the
upstream generation portfolio supplying its electricity.
3.4 Estimating Off-Site Water Stress
Tracing the exact power flow from generators to a specific data cen-
ter is challenging due to the physics of power networks, dispatch
dynamics, and market operations. Instead, we approximate electric-
ity provenance using the EPA eGRID framework, which partitions
the U.S. grid into 27 sub-regions [12, 49]. Within an eGRID sub-
region, electricity is shared among consumers, and therefore, the
regional generation portfolio provides a practical approximation
for attributing off-site impacts.
We compute a region-level off-site stress factor by taking a
generation-weighted average of county-level CF values of water-
consuming power plants in that region:
𝐶𝐹𝑟 =
˝
𝑖𝐺𝑖 ·𝐶𝐹𝑖˝
𝑖𝐺𝑖
, (6)
where 𝐺𝑖 is the annual net generation of plant 𝑖 and 𝐶𝐹𝑖 is the CF
of the county containing that plant. We align monthly AWARE-US
stress factors with monthly averaged generation profiles; annual
generation shares are used only to approximate spatial provenance.
Fig. 5 visualizes off-site stress across eGRID regions based on this
metric.
3.5 U.S. Data Centers’ Exposure to Water Stress
Many major U.S. data center markets (e.g., California, Arizona,
Texas) operate in regions experiencing substantial seasonal water
scarcity. To quantify the prevalence of water stress across the U.S.
data center market, we analyze 4,147 data center locations from
---
[ref_id=amazon2023] 0.18   -5%
AWS Water Use Effectiveness
improve AWS’s industry-leading global data center WUE to 
0.18 liters of water per kilowatt-hour (L/kWh) in 2023 from 
0.19 L/kWh in 2022—a 5% improvement year over year and 
a 28% improvement since 2021.
---
[ref_id=amazon2023] 0.18   -5%
AWS Water Use Effectiveness
improve AWS’s industry-leading global data center WUE to 
0.18 liters of water per kilowatt-hour (L/kWh) in 2023 from 
0.19 L/kWh in 2022—a 5% improvement year over year and 
a 28% improvement since 2021.
and fix leaks, and gain other efficiencies. AWS finds ways to 
return used non-contact cooling water to the community, 
including conveying the water to third parties to use in 
growing crops such as alfalfa, soybeans, and wheat.
Delivering Water Replenishment
By the end of 2023, AWS had invested in 15 water 
replenishment activities, returning water to the communities 
where it operates across 12 of our global infrastructure 
regions.25 These investments have expanded AWS 
replenishment activities to three new countries, bringing the 
total to 10: Australia, Brazil, India, Indonesia, Ireland, South 
Africa, Spain, Sweden, the UK, and the U.S. These activities 
help recharge groundwater, build wetlands, improve water 
quality, and reduce water loss in utility systems. In 2023, 
AWS’s water replenishment portfolio returned 3.5 billion 
liters to local communities.
Watershed Restoration in Australia
AWS is working with the Great Eastern Ranges (GER)—a 
nongovernmental organization whose aim is to protect, 
connect, and regenerate wildlife habitats across eastern 
Australia—to enhance the health and functioning of the 
major watershed serving Sydney. Catastrophic bushfires 
in late 2019 and early 2020 damaged large areas of 
this watershed. This joint project is restoring the local 
environment in key locations to improve water yield and 
quality, boost biodiversity, and enhance the resilience of 
local communities against the effects of climate change. 
Together, AWS and GER have supported initiatives that are 
reducing polluted stormwater runoff, increasing groundwater 
recharge, enhancing local biodiversity, and supporting 
wildlife, including 15 endangered species in the affected 
area. Once complete, the project is expected to deliver 
an additional 32 million liters of water each year to the 
Sydney watershed.
Tackling Water Leaks in Spain 
Spain is considered one of the most water-stressed 
industrialized countries in the world. It has experienced long-
term drought since 2022, driven in part by water loss from 
aging infrastructure. To help address this, AWS worked with 
FIDO Tech, a cloud-based water leak detection company that 
uses AWS technology, to identify and reduce leakages in the 
water system in Spain’s Villanueva de Gállego community. 
This municipality is located in the province of Zaragoza, 
Aragon, between Barcelona and Madrid, where AWS data 
centers are located.
Acoustic sensors placed on water pipes and meters used 
FIDO’s machine learning algorithm—built on AWS—to 
identify the location and size of leaks so the community 
could prioritize fixing the largest ones first.
In total, the sensors identified 21 leaks and other types of 
water loss. By repairing the largest, highest-priority leaks 
first, the project is reducing water loss by an estimated 33 
million liters per year.
Supplying Water to Farmers in India and Indonesia
To improve access to water across India and Indonesia, 
AWS works with Water.org and WaterAid on a variety of 
projects, such as microfinance loans, rainwater harvesting, 
groundwater recharge, and piped water supply projects. For 
example, loans have helped communities finance water pipe 
connections and toilet installations in homes. Altogether, 
AWS’s investments in Water.org and WaterAid initiatives have 
benefited 290,000 people.
In 2023, AWS announced new projects with SEARCH, a 
nonprofit organization that enables marginalized groups 
in rural India to enhance their socioeconomic status. These 
projects will help provide a consistent water supply to 
farmers in villages surrounding Hyderabad, where AWS has 
operations, by rehabilitating existing water storage ponds 
and constructing new ones. Once complete, the ponds are 
expected to deliver 86 million liters of water back to the 
community each year and help increase agricultural output. 
The ponds will also help recharge groundwater in an area 
designated as a semi-critical exploitation zone due to 
overpumping of its underlying aquifer. In 2023, SEARCH 
began a detailed community engagement process to ensure 
projects are implemented to maximize benefits for villagers. Using More Sustainable Sources
Recycled water typically has limited uses, including irrigation 
and industrial use. AWS uses recycled water for cooling, 
which helps preserve drinking water for local communities. 
In 2023, AWS increased the number of data centers using 
recycled water for cooling from 20 to 24, including two data 
centers in Virginia, one in California, and one in Singapore.
AWS has additionally begun harvesting rainwater as a 
sustainable water source. Using rainwater minimizes 
demands on community water resources and reduces 
potential surface water pollution from stormwater runoff. In 
Brazil, two of its data centers collect rainwater, reducing how 
much potable water AWS needs for cooling.
Reusing Cooling Water in Communities
AWS data centers circulate water through their cooling 
systems as many times as possible, but eventually it needs to 
be replaced with new water. While spent water can no longer 
be used for cooling, it may be used for other purposes, such 
as irrigation. AWS is using advanced cloud services, such as 
IoT technologies, to analyze real-time water use, identify 
In collaboration with the Washington Water Trust, AWS supported a drought relief program that enhances stream flows to help ensure 
healthy salmon runs in the Dungeness River in Washington state’s Olympic Peninsula.
42
2023 Amazon Sustainability Report AppendixPeople
Overview Environment Value Chain
Waste and CircularityPackagingCarbon-Free EnergyCarbon Water
---
[ref_id=han2026] Data center water use.
---
[ref_id=han2026] in the United States. This study is not intended to advocate for or against the construction of data centers. We do
not take a position on decisions pertaining to any specific data center, including decisions that may be directly or
indirectly related to water use. In addition, our estimates of water capacity valuation are intended to illustrate the scale
of new water infrastructure needed to meet data center demand and should not be interpreted as the actual financial
obligations of data center operators, which may vary depending on contractual arrangements, accounting practices,
local rate structures, and other context specific factors.
2 Preliminaries on U.S. Data Centers and Public Water Systems
This section provides background on data centers and their water use, followed by a brief overview of public
water systems in the United States and discussion on the emerging water capacity bottleneck for data centers.
2.1 Overview of U.S. Data Centers and Water Use
We broadly classify data centers into the following three types according to a recent report from LBNL [2].
• Hyperscaler: Hyperscaler data centers typically refer to large-scale facilities owned and operated by ma-
jor technology companies to support massive computing workloads, often spanning multiple build-
ings or campuses.
• Colocation: Colocation data centers are operated by third-party providers that lease space, power, and
cooling to multiple tenants (or a single large tenant), enabling organizations to outsource the physical
infrastructure while retaining full control over their IT hardware. Some colocation data centers have
IT loads comparable to, or even exceeding, those of hyperscale facilities.
• Others: Other types of data centers include enterprise or in-house data centers, telecommunications
data centers, and small server rooms, which are often owned and operated by individual organizations
to meet internal computing and networking needs. They are typically smaller and more geographically
dispersed than hyperscalers.
In the United States, as of 2024, colocation and hyperscaler data centers constitute the dominant total
data center energy consumption [2]. Specifically, colocation data centers account for approximately 48%,
hyperscalers represent 36-40%, and the other data centers make up the remaining small share. Fueled by
accelerating AI demand, the total U.S. data center energy consumption is expected to grow at an annual rate
of 13–27%, reaching 325–580 TWh in 2028 [2]. Colocation and hyperscaler data centers continue to constitute
the two largest segments, with colocation accounting for a slightly higher share. In contrast, other types of
data centers, including enterprise and in-house facilities, are expected to comprise a declining share of total
data center energy consumption, falling to approximately 4-6% by 2028 [2].
Data center water use. There are three related concepts in water-related studies: water withdrawal, water
consumption, and water discharge. Water withdrawal refers to freshwater taken from surface or groundwa-
ter sources for use, regardless of whether it is later returned, and reflects competition for shared water
resources [54]. Water consumption denotes the portion of withdrawn water that is not returned because it
is evaporated or otherwise removed, thereby directly affecting downstream water availability [55]. Water
discharge is defined as the difference between withdrawal and consumption and refers to the portion of
withdrawn water that is immediately returned.
Data centers use water both directly (Scope 1) and indirectly (Scopes 2 and 3) [56]. We discuss each in
the remainder of this section.
Scope 1. The direct water use of data centers is primarily associated with cooling, although humidification
control can also require water. For a large data center, humidification demand alone may reach on the order
of millions of gallons per year [57]. Critically, IT equipment, including servers, storage systems, and net-
working devices, generates heat that must be dissipated to the surrounding environment to ensure reliable
operation. The cooling process typically occurs in two stages [58,59].
The first stage is server-level cooling, which transfers heat from the IT equipment to an intermediate
facility-level heat exchanger through either air-based or closed-loop liquid-based cooling, without direct
water consumption. Notably, the high power density of GPU-powered AI servers often necessitates liquid
cooling (e.g., direct-to-chip and immersion cooling) because of its superior heat removal capability [58,60],
whereas liquid-cooled AI racks still have approximately 20% or more loads cooled by air [15,61].
5
---
[ref_id=han2026] data centers’ total water.
---
[ref_id=han2026] Table 6: Estimated U.S. data center network and storage energy used in our IT energy estimation, 2024–2030. Shares
represent each component’s proportion relative to total server energy under the low and high assumptions.
Year Energy (TWh) Storage Ratio Network Ratio Storage Network Low High Low High
2024 17.10 9.08 0.15 0.13 0.08 0.07
2025 17.75 12.35 0.13 0.10 0.09 0.07
2026 18.44 16.18 0.11 0.08 0.10 0.07
2027 19.70 19.92 0.10 0.07 0.10 0.07
2028 22.02 23.19 0.09 0.06 0.10 0.06
2029 23.46 29.32 0.08 0.05 0.10 0.06
2030 24.99 37.06 0.07 0.04 0.11 0.06
types yields total U.S. IT energy. The resulting estimates are summarized in Table 7.
Table 7: Estimated U.S. data center IT energy by data center type in our analysis (2024–2030). IT energy equals the
sum of server, network, and storage energy, with network and storage energy allocated across types according to annual
server energy shares. Mid values are defined as the arithmetic average of the corresponding low and high estimates.
Year Hyperscale (TWh) Colocation (TWh) Others (TWh) Total IT (TWh) Low Mid High Low Mid High Low Mid High Low Mid High
2024 59.90 66.81 73.31 62.38 66.25 70.13 17.23 16.98 16.74 139.51 149.85 160.18
2025 72.52 83.59 94.65 76.55 84.58 92.62 16.00 15.56 15.12 165.08 183.73 202.38
2026 87.73 104.98 122.23 93.87 108.11 122.35 14.84 14.25 13.66 196.43 227.34 258.25
2027 105.96 131.93 157.90 114.93 138.30 161.68 13.74 13.05 12.35 234.63 283.28 331.92
2028 127.89 166.03 204.18 140.61 177.23 213.86 12.71 11.95 11.18 281.21 355.21 429.21
2029 154.89 209.94 264.99 172.62 228.26 283.91 11.81 10.98 10.15 339.31 449.18 559.05
2030 187.76 266.12 344.49 212.11 294.83 377.55 10.97 10.10 9.24 410.84 571.05 731.27
Comparing the IT energy values in Table 7 (our analysis) and Table 4 (LBNL), we find that the differ-
ences are reasonably small. Specifically, from 2024 to 2028, the percentage deviation remains constantly
small, ranging from -1.8% to +0.3% under the low assumption and from -6.8% to +0.2% under the high as-
sumption, indicating that our estimates are generally lower than or close to the LBNL values. In 2029–2030,
the deviation becomes positive, reaching +4.4% and +9.9% for the low case and +1.3% and +2.8% for the
high case, respectively. Although our estimates exceed the LBNL values in these later years, the differ-
ences remain moderate and within an acceptable range and align well with other projections through 2030
(e.g., [5,113,114]).
Overall, the results suggest that our estimation remains close to the LBNL values. Unless otherwise
specified, the IT energy values used in this study refer to those reported in Table 7.
A.3 Reference Scenarios
This subsection describes the calculation procedures for the Reference (LBNL) and Reference (NS) scenar-
ios. For both scenarios, the respective U.S.-wide average WUE is applied and multiplied by the total IT
energy (for all the data center types) to obtain the U.S. data centers’ total water.
Reference (LBNL) [2]. The LBNL report provides national-level WUE estimates for 2024–2028 under
low and high assumptions only. For 2029–2030, WUE values are estimated by extending the observed trend,
assuming an annual increase of 0.01. Water consumption under the LBNL reference is calculated by com-
bining low IT energy with low WUE and high IT energy with high WUE.
Reference (NS) [5]. The recent study classifies data centers based on the adoption of advanced liquid
cooling (ALC) and reports state-level PUE and WUE values with and without ALC for 2024. The Reference
(NS) scenario in our study adopts the baseline case defined in [5], which assumes an initial ALC adoption
rate of 5% in 2024, increasing at a CAGR of 20%, together with the corresponding PUE and WUE values
reported for that baseline case. Nationwide weighted averages are computed using each state’s total data
34
---
[ref_id=talukder2026] WUE is the standard metric
for reporting data center water efficiency [5], but it captures water
volume rather than environmental impact.
---
[ref_id=talukder2026] Balancing Bits and Drops: Stress-Adjusted Water Management for Data Centers E-Energy ’26, June 22–25, 2026, Banff, AB, Canada
Ashburn
Santa Clara
DallasChicagoAtlantaNew York MiamiSeattle BoardmanCharlottePhoenixLas VegasPittsburghColumbusKansas CityMinneapolis Denver Indianapolis Tulsa Stamford
−20
0
20
40
Savings (%)
Water Stress-adjusted Water
Figure 18: Dry cooling impact across major markets at PUE=1.5: volumetric water savings versus stress-adjusted water change.
increase in off-site stress-adjusted water induced by higher elec-
tricity demand. In practice, this occurs when local water stress is
high, and the supplying grid’s water stress is relatively low.
5 Related Work
Sustainability-aware data center operation. Prior work has
extensively studied sustainability-aware data center operation by
adapting workload placement, scaling, and resource allocation to
environmental signals. Most systems focus on carbon-aware op-
timization, exploiting temporal variation in grid carbon intensity
[23, 51] and geographic diversity across data centers [34, 35], or
combining both dimensions [46]. These approaches are effective for
carbon, whose impacts are global, but implicitly assume spatially
homogeneous environmental effects—an assumption that does not
hold for water.
Water metrics and accounting. WUE is the standard metric
for reporting data center water efficiency [5], but it captures water
volume rather than environmental impact. Recent efforts recognize
this limitation: SCARF introduces an AWI metric that weights wa-
ter use by regional scarcity [52], demonstrating that water-aware
accounting can substantially alter sustainability conclusions. How-
ever, SCARF applies regional adjustments at an aggregate level and
does not distinguish between on-site and off-site water pathways
or model electricity-generation provenance.
Water-aware scheduling and trade-offs. Early systems re-
duce total water consumption by shifting spatial and temporal
workloads [25, 27, 28], but optimize volumetric water use with-
out accounting for stress. More recently, WaterWise incorporates
water stress into scheduling decisions and shows that optimizing
water and carbon independently can lead to conflicting outcomes
[29]. However, it models off-site water impacts using region-level
abstractions and does not account for the geographic locations of
water-consuming power plants, leading to significant misestimation
of off-site water stress.
Infrastructure-based techniques. Complementary work stud-
ies cooling-system design and water-saving infrastructure, includ-
ing flexible cooling [16] and rainwater harvesting [4]. These stud-
ies highlight strong location dependence but typically evaluate
volumetric water savings. Our work differs by evaluating both
software- and infrastructure-level techniques using stress-adjusted
water, explicitly accounting for spatiotemporal water value and
on-site/off-site impacts.
6 Conclusion
As data centers continue to grow in scale and importance, their envi-
ronmental footprint—particularly water consumption—has become
an increasingly critical yet under-addressed sustainability chal-
lenge. Unlike carbon emissions, whose impacts are largely global,
water impacts are inherently local, seasonal, and spatially hetero-
geneous. This paper advances the notion of stress-adjusted water,
arguing that sustainable data center operation must account not
only for how much water is consumed, but also for where and when
that consumption occurs, and whether it arises on-site or through
electricity generation.
We introduce a stress-adjusted water accounting framework
based on the AWARE-US model that jointly captures on-site and off-
site water stress and explicitly models the provenance of electricity
consumption. Our analysis reveals substantial regional variation
in electricity-water intensity, showing that commonly used fixed
national factors can significantly misestimate off-site and stress-
adjusted water impacts. Using this framework, we demonstrate
that software-based workload scheduling can reduce stress-adjusted
water while simultaneously lowering carbon emissions, particularly
when spatiotemporal flexibility is available.
Beyond scheduling, we evaluate complementary infrastructure-
level interventions. We show that rainwater harvesting can provide
an effective supplemental water source in precipitation-rich regions,
achieving near-complete or even full on-site water offset under
realistic storage constraints. In contrast, dry cooling shifts water
impact from on-site to off-site and can increase stress-adjusted
water and carbon when the associated energy penalty is high or
electricity is sourced from water-stressed regions.
Overall, our findings demonstrate that meaningful improvements
in data center water sustainability are achievable through stress-
aware scheduling, alternative water sourcing, and carefully evalu-
ated cooling technologies. More broadly, this work underscores the
need to treat water as a first-class sustainability metric and to move
beyond uniform accounting toward context-aware, impact-driven
evaluation of digital infrastructure.
Acknowledgments
This work is supported in part by the U.S. National Science Foun-
dation under grant numbers ECCS-2152357, CCF-2324915, CCF-
2324916, and CCF-2324941.
---
[ref_id=talukder2026] Water consumption in data centers.
---
[ref_id=talukder2026] Balancing Bits and Drops: Stress-Adjusted Water Management for
Data Centers
Zahidur Talukder∗
Department of Math and Computer
Science
Texas Lutheran University
Seguin, Texas, USA
ztalukder@tlu.edu
Imtiaz Bin Rahim
Department of Computer Science and
Engineering
University of Texas at Arlington
Arlington, Texas, USA
ixb6394@mavs.uta.edu
Pranjol Sen Gupta
Department of Computer Science
Kennesaw State University
Kennesaw, Georgia, USA
pgupta10@kennesaw.edu
Shaolei Ren
Department of Electrical and
Computer Engineering
University of California, Riverside
Riverside, California, USA
shaolei@ucr.edu
Mohammad A. Islam
Department of Computer Science and
Engineering
University of Texas at Arlington
Arlington, Texas, USA
mislam@uta.edu
Abstract
Data centers are critical to today’s digital economy, but are also
among the largest industrial consumers of freshwater. Beyond the
sheer volume of water use, the environmental impact of data cen-
ter water consumption varies significantly across locations and
seasons, depending on local and regional water stress. However,
prior research has largely focused on reducing total water use, over-
looking that the same unit of water can have drastically different
environmental consequences depending on when and where it is
consumed. In this paper, we introduce a stress-adjusted water frame-
work that quantifies the true sustainability impact of data center
water consumption by incorporating both spatial and temporal
water stress. Using the AWARE-US model, we capture county-level
monthly variations in water availability and extend this framework
to account for the off-site water footprint of electricity generation.
Based on this stress-aware accounting, we analyze stress-adjusted
water-computing strategies spanning both the software and infras-
tructure layers. Specifically, we study workload scheduling policies
that jointly optimize water and carbon efficiency, evaluate the po-
tential of rainwater harvesting as a supplemental water source, and
investigate the feasibility of dry cooling as a water-free alternative
to evaporative cooling. Our evaluation across major U.S. data center
markets shows that stress-aware workload scheduling can reduce
stress-adjusted water consumption by up to 25% while preserving
performance and balancing carbon emissions. We further show that
rainwater harvesting can offset up to 100% of on-site cooling water
in regions with sufficient precipitation, while offering diminishing
returns in arid locations. Finally, our analysis of dry cooling reveals
that its effectiveness depends critically on energy efficiency and off-
site water stress, highlighting important trade-offs between water
∗Part of this work was done at the University of Texas at Arlington.
This work is licensed under a Creative Commons Attribution 4.0 International License.
E-Energy ’26, Banff, AB, Canada
© 2026 Copyright held by the owner/author(s).
ACM ISBN 979-8-4007-2011-6/2026/06
https://doi.org/10.1145/3744255.3811726
savings, energy use, and carbon emissions. Together, these results
demonstrate that incorporating water stress as a first-class sus-
tainability metric enables more informed and effective data center
design and operation.
CCS Concepts
• Hardware → Impact on the environment; • General and
reference→ Empirical studies.
Keywords
Data centers, water sustainability, water stress, workload schedul-
ing, rainwater harvesting, dry cooling
ACM Reference Format:
Zahidur Talukder, Imtiaz Bin Rahim, Pranjol Sen Gupta, Shaolei Ren, and Mo-
hammad A. Islam. 2026. Balancing Bits and Drops: Stress-Adjusted Wa-
ter Management for Data Centers. In The 17th ACM International Con-
ference on Future and Sustainable Energy Systems (E-Energy ’26), June 22–
25, 2026, Banff, AB, Canada. ACM, New York, NY, USA, 13 pages. https:
//doi.org/10.1145/3744255.3811726
1 Introduction
Water is one of the most abundant natural resources on Earth,
yet access to freshwater remains limited and unevenly distributed.
The global water crisis is further intensified by climate change,
rapid population growth, and aging infrastructure. The United
Nations (UN) highlights water scarcity as one of the most pressing
consequences of climate change, underscoring the urgency of global
action [39]. Since water is a shared societal resource, industries
across all sectors must actively contribute to sustainability efforts.
Among them, data centers—given their immense scale and critical
role in the digital economy—have both the opportunity and the
responsibility to lead by example in advancing sustainable water
management [36].
Water consumption in data centers. Data centers are widely
recognized for their massive energy consumption, but they are also
huge water guzzlers [16, 33]. Due to their high server cooling loads,
most large-scale data centers rely on highly efficient cooling tower
systems that use water evaporation to expel heat. However, this
arXiv:2607.22617v1  [cs.CY]  15 Jun 2026
---
[ref_id=talukder2026] A.3 Off-Site Water Consumption from
Electricity Generation
In addition to on-site water use, data centers incur indirect (off-site)
water consumption through electricity generation.
---
[ref_id=talukder2026] Balancing Bits and Drops: Stress-Adjusted Water Management for Data Centers E-Energy ’26, June 22–25, 2026, Banff, AB, Canada
the Yellow River basin (1961–2009). Advances in water resources 87 (2016), 29–41.
A Stress-Adjusted Water Modeling and
Optimization Formulation
This appendix presents the formal modeling details underlying
our analysis. We define stress-adjusted water consumption, ex-
plicitly decompose on-site and off-site impacts, and describe the
offline optimization formulation used to compute an upper bound
on achievable sustainability gains from workload scheduling.
A.1 Stress-Adjusted Water Consumption
Traditional volumetric water accounting implicitly assumes that all
water consumption has a uniform environmental impact. In reality,
the consequences of water withdrawal depend strongly on regional
availability and seasonal scarcity. To capture this heterogeneity, we
define stress-adjusted water consumption as volumetric water use
weighted by a location- and time-specific water-stress factor.
We adopt the Available WAter REmaining for the United States
(AWARE-US) model, which provides county-level monthly water
stress characterization. Higher AWARE values correspond to more
water-stressed conditions.
For a data center 𝑛 at time 𝑡, the total stress-adjusted water
impact is the sum of on-site and off-site components:
𝑤 stress 𝑛,𝑡 =𝜎𝑜𝑛 𝑛,𝑡 ·𝑤𝑜𝑛 𝑛,𝑡 +𝜎𝑜𝑓𝑓 𝑛,𝑡 ·𝑤𝑜𝑓𝑓 𝑛,𝑡 , (7)
where 𝜎𝑜𝑛 𝑛,𝑡 denotes the local water stress factor at the data cen-
ter location, and 𝜎𝑜𝑓𝑓 𝑛,𝑡 captures the water stress associated with
electricity generation supplying the data center.
A.2 On-Site Water Consumption
On-site water consumption arises primarily from evaporative cool-
ing systems, such as cooling towers. We model on-site water use
as proportional to IT power consumption:
𝑤𝑜𝑛 𝑛,𝑡 =𝜔𝑜𝑛 𝑛,𝑡 ·𝑝𝑛,𝑡, (8)
where 𝜔𝑜𝑛 𝑛,𝑡 (L/kWh) represents the on-site water usage effectiveness
under local weather and cooling conditions, and 𝑝𝑛,𝑡 is the IT power
consumption at data center 𝑛 and time 𝑡. The on-site stress factor
𝜎𝑜𝑛 𝑛,𝑡 is derived directly from the AWARE-US score of the county in
which the data center is located.
A.3 Off-Site Water Consumption from
Electricity Generation
In addition to on-site water use, data centers incur indirect (off-site)
water consumption through electricity generation. Many electric-
ity generation technologies, including thermal and nuclear plants,
consume water for cooling. We model off-site water consumption
as:
𝑤𝑜𝑓𝑓 𝑛,𝑡 =𝜔𝑜𝑓𝑓 𝑛,𝑡 ·𝜂𝑛 ·𝑝𝑛,𝑡, (9)
where 𝜂𝑛 is the power usage effectiveness (PUE) of data center 𝑛,
and 𝜔𝑜𝑓𝑓 𝑛,𝑡 denotes the average water intensity of electricity supplied
to the data center at time𝑡.
Crucially, electricity consumed by a data center may originate
from multiple power plants located in different regions. To account
for this geographic decoupling, we compute 𝜎𝑜𝑓𝑓 𝑛,𝑡 as the generation-
weighted average water stress of upstream power plants. This
provenance-aware modeling avoids the systematic bias introduced
by region-level or national-average abstractions.
A.4 Carbon Emissions
Carbon emissions are treated separately because their environ-
mental impact is global rather than location-specific. We compute
carbon emissions as:
𝑐𝑛,𝑡 =𝛾𝑛,𝑡 ·𝜂𝑛 ·𝑝𝑛,𝑡, (10)
where𝛾𝑛,𝑡 denotes the carbon intensity of electricity (e.g., kg CO2/kWh)
associated with the grid supplying data center𝑛 at time𝑡.
A.5 Offline Stress-Adjusted Water Scheduling
Formulation
To quantify the maximum achievable benefit of workload shifting,
we formulate an offline optimization problem that assumes perfect
future knowledge of water stress, water efficiency, and carbon
intensity signals. This formulation is used solely for evaluation
and benchmarking and is not intended as an online scheduling
algorithm.
We consider a time-slotted horizon 𝑡∈{1,...,𝑇}, 𝐺 workload
gateways indexed by 𝑔, and 𝑁 data centers indexed by 𝑛. At each
time 𝑡, the workload arriving at gateway 𝑔 is denoted by 𝜆𝑔,𝑡 . Work-
load may be executed immediately or deferred by up to 𝐾 time
slots.
Let 𝑥𝑔,𝑛,𝑡,𝑘 represent the amount of IT power (or power-equivalent
workload) originating from gateway 𝑔 at time 𝑡 that is scheduled
to execute at data center 𝑛 after a delay of 𝑘 slots. Performance
overheads, such as routing latency or migration costs, are modeled
using a multiplicative factorℎ𝑔,𝑛.
The total IT power at data center𝑛 and time𝑡 is:
𝑝𝑛,𝑡 =
𝐺∑︁
𝑔=1
𝐾∑︁
𝑘=0
𝑥𝑔,𝑛,𝑡−𝑘,𝑘 ·ℎ𝑔,𝑛. (11)
The objective minimizes a weighted combination of total carbon
emissions and total stress-adjusted water impact:
min
{𝑥𝑔,𝑛,𝑡,𝑘 }
𝑇∑︁
𝑡 =1
𝑁∑︁
𝑛=1

𝑐𝑛,𝑡 +𝛼·

𝜎𝑜𝑛 𝑛,𝑡𝑤𝑜𝑛 𝑛,𝑡 +𝜎𝑜𝑓𝑓 𝑛,𝑡 𝑤𝑜𝑓𝑓 𝑛,𝑡  , (12)
where𝛼 controls the trade-off between water and carbon.
The optimization is subject to the following constraints:
𝑝𝑛,𝑡 ≤𝑃𝑛, ∀𝑛,𝑡, (13)
𝑁∑︁
𝑛=1
𝐾∑︁
𝑘=0
𝑥𝑔,𝑛,𝑡,𝑘 =𝜆𝑔,𝑡, ∀𝑔,𝑡, (14)
𝑥𝑔,𝑛,𝑡,𝑘 ≥ 0, ∀𝑔,𝑛,𝑡,𝑘. (15)
By varying 𝛼, the formulation traces the Pareto frontier between
carbon- and water-centric operating regimes.
---
[ref_id=shehabi2024] Direct water consumption by data center type.
---
[ref_id=shehabi2024] 2024 United States Data Center Energy Usage Report 4 
Figure 5.2. Server annual electricity use by space type. ............................................................ 50 
Figure 5.3. Storage equipment annual electricity use by type. ................................................... 51 
Figure 5.4. Network electricity use by port speed, with InfiniBand switches. .............................. 51 
Figure 5.5. Total data center electricity use from 2014 through 2028. ........................................ 52 
Figure 5.6. Total data center electricity use from 2014 through 2028 by equipment type. .......... 53 
Figure 5.7. Total data center electricity use from 2014 through 2028 by space type. ................. 54 
Figure 5.8. Total electricity use for 2014–2020 as estimated in this report, compared to the 
“Current Trends” scenario from the 2016 report. ........................................................................ 55 
Figure 5.9. Direct water consumption by data center type. ......................................................... 56 
Figure 5.10. Water consumption and GHG emission intensity factors of electricity use  
by county. .................................................................................................................................... 57 
Figure 6.1. Annual energy consumption estimates for U.S. Bitcoin mining from 2016 to 2024. . 61 
Figure 6.2. Relationship between Bitcoin's price and estimated energy consumption from  
2020 to 2024, normalized to January 2016 price and best estimate energy use. ....................... 63 
Figure 6.3. Projected U.S. Bitcoin mining energy consumption under a moderate price  
growth scenario (2024–2028). .................................................................................................... 64 
Figure 6.4. Projected U.S. Bitcoin mining energy consumption under an aggressive price  
growth scenario (2024–2028). .................................................................................................... 65
---
[ref_id=shehabi2024] 2024 United States Data Center Energy Usage Report 56 
are expected to consume between 60 and 124 billion liters. 
Figure 5.9.  Direct water consumption by data center type. 
Indirect Water Consumption and Emissions from Electricity Use 
Indirect water use and GHG emissions associated with electricity use represent impacts 
occurring at the power generation source. The U.S. has over 12,000 utility-scale power plants 
using fossil fuels, nuclear, and renewables, each with unique water and emissions footprints 
(EIA 2022). Water usage during power generation varies based on the type of energy and the 
plant's efficiency. Water consumption refers to the amount of withdrawn water that is 
permanently removed from the immediate water cycle due to evaporation or other irreversible 
processes. Thermoelectric plants require significant cooling, while hydroelectric reservoirs lose 
water through open surface evaporation, leading to water consumption that impacts local 
resources. GHG emissions are primarily attributed to combustion from fossil-fuel-based (coal, 
natural gas, and petroleum) electricity generators, which account for more than 99% of 
emissions associated with electricity generation (EIA 2022). The water consumption and GHG 
emissions embedded in electricity use depend on the fuel type, technology, and the location of 
generation.  
B
alancing authorities manage the electrical grid, ensuring that electricity demand and supply 
balance within a specific portion of it. They oversee generation and coordinate electricity 
transfers with neighboring areas. Balancing authorities represent the most detailed level of the 
electricity grid, managing real-time electricity supply and demand through internal generation 
and external transfers. The water and emissions associated with electricity used by data
---
[ref_id=talukder2026] We model off-site water consumption
as:
𝑤𝑜𝑓𝑓 𝑛,𝑡 =𝜔𝑜𝑓𝑓 𝑛,𝑡 ·𝜂𝑛 ·𝑝𝑛,𝑡, (9)
where 𝜂𝑛 is the power usage effectiveness (PUE) of data center 𝑛,
and 𝜔𝑜𝑓𝑓 𝑛,𝑡 denotes the average water intensity of electricity supplied
to the data center at time𝑡.
---
[ref_id=han2026] Specifically,
data centers typically exhibit high consumptive water ratios, ranging from 70 to 90%, in contrast to urban
residential homes that consume only 5–15% of their total water withdrawals [88].
---
[ref_id=han2026] Table 2: 2024 U.S. data center water and energy use of selected companies. An asterisk “∗” denotes values estimated
or assigned based on third-party sources. A dagger “†” denotes ratios derived from reported water consumption values
when withdrawal-based ratios are not explicitly disclosed. A dash “–” indicates that the corresponding value is not
reported and cannot be plausibly estimated. Approximately 94% of Hyperscale-1’s water use is potable, although the
source is not explicitly identified as “municipal water.” The details of data sources are available in Appendix A.4.
Company IT Energy Total Energy PUE Water Consumption Water Withdrawal WUE Consumptive Municipal (MWh) (MWh) (ML) (ML) (L/kWh) Ratio Ratio
Hyperscale-1 20,417,908 22,255,520 1.09 23,120 29,510 1.13 0.78 –
Hyperscale-2 7,764,474 9,006,789 1.16 2,951 3,934 0.38 0.75∗ 99.45%†
Hyperscale-3 11,828,810 12,775,115 1.08 1,698 2,365 0.14 0.72 99.79%
Hyperscale-4 1,564,220 1,705,000 1.09∗ 2,132 2,842 1.36 0.75∗ 93.54%
Hyperscale-5 16,004,477∗ 18,245,104 1.14 1,560 2,081 0.10 0.75∗ –
Colocation-1 4,533,626 5,667,033 1.25∗ 2,793 3,724 0.62 0.75∗ 99.79%†
Colocation-2 1,741,150 2,420,198 1.39 1,654 2,153 0.95 0.77 94.49%
Colocation-3 2,584,146 3,617,805 1.40 2,119 2,323 0.82 0.91 100.00%
Colocation-4 3,520,345 5,139,703 1.46 1,021 1,312 0.29 0.78 –
Colocation-5 1,237,664 1,522,327 1.23 1,584 2,112 1.28 0.75∗ –
Colocation-6 598,551 826,000 1.38 431 575 0.72 0.75∗ –
Colocation-7 623,706 829,529 1.33 36 48 0.06 0.75∗ –
Hyperscale 57,579,889 63,987,528 1.11 31,460 40,732 0.55 0.77 –
Colocation 14,839,188 20,022,595 1.35 9,638 12,246 0.65 0.79 –
localities that are dependent on water supply.” As a result, future expansion of the data center project may
face substantial delays while new water supply sources are developed, a process which itself is a “lengthy
and costly project” [33].
Therefore, choosing between air-cooled and evaporative systems for facility-level cooling to manage the
tradeoff between water and electricity use may no longer be solely a design decision. Instead, the availability
of public water capacity is increasingly emerging as a binding, yet often underestimated, constraint and
projected to surpass power access as a limiting factor for data center siting within the next five years [48].
3 Understanding the Characteristics of Data Center Water Use
This section characterizes data center water usage, emphasizing its highly variable and spiky nature, which
can pose significant challenges for public water systems. We then examine the impact of data centers on
public water systems and the limitations of existing volumetric-based water footprint studies, which often
overlook temporal variability and peak water demand that are critical constraints for data centers.
3.1 How Data Centers Use Water Differently from Other Users
To understand the characteristics of data center water use, we review public reporting sources, including
data center sustainability reports and water utility data, and identify two key features: a high consumptive
ratio and a high peaking factor.
3.1.1 High consumptive ratio
The consumptive ratio quantifies the fraction of withdrawn water that is actually consumed, providing a
measure of the impact on downstream water availability. We see from Table 2 that data centers have a much
higher consumptive ratio than typical industrial or residential users served by public water systems, because
a large fraction of water withdrawal is lost to evaporation in facility-level cooling systems. Specifically,
data centers typically exhibit high consumptive water ratios, ranging from 70 to 90%, in contrast to urban
residential homes that consume only 5–15% of their total water withdrawals [88]. Manufacturing facilities
generally have a consumptive rate of around 20% [70], and office buildings are often estimated to consume
about 10% of their water use [17]. For comparison, the average consumptive rate for public water supply in
the contiguous United States is approximately 12% [52].
Unlike other industrial processes where water can often be recycled or returned to the system, evapora-
tive cooling converts water into vapor to remove heat, making these losses generally unavoidable. In fact,
some data centers may add chemicals to treat public water on-site, allowing for more cycles of concentra-
tion in cooling towers. This reduces blow-down water and further increases the consumptive ratio. Even
10
---
[ref_id=han2026] Finally, assuming a data center water consumptive ratio of 0.75, U.S.
---
[ref_id=han2026] tricity consumption is estimated to be approximately 18.2 TWh. A different electricity consumption value
would only slightly affect the average WUE for the hyperscale data center type (e.g., by less than 5% if the
total energy consumption of Hyperscale-5 were adjusted to match that of the current largest Hyperscale-1).
Notably, the reported WUE for Hyperscale-5 is explicitly defined as water withdrawal per unit of IT
energy. To maintain consistency, we convert the withdrawal-based WUE to a consumption-based WUE
using a data center water consumptive ratio of 0.75, yielding an effective WUE of approximately 0.10 L/kWh.
Applying this value to the estimated IT energy results in total water consumption of approximately 1,560 ML
and total water withdrawal of approximately 2,081 ML.
Colocation-1. The operator has significant non-U.S. presence and reports global-level water consump-
tion and total electricity consumption. We assume a U.S. share of 50% and apply this allocation factor to
estimate U.S. data center water consumption of approximately 2,793 ML and U.S. data center electricity con-
sumption of approximately 5.7 TWh. As colocation data centers generally have higher PUE values than
hyperscalers, a default PUE of 1.25 (assumed in this study) is then applied to derive U.S. data center IT
energy, yielding approximately 4.5 TWh. WUE is computed as water consumption divided by IT energy,
resulting in approximately 0.62 L/kWh. Finally, assuming a data center water consumptive ratio of 0.75, U.S.
data center water withdrawal is estimated based on the calculated water consumption.
In addition, the operator reports global municipal water consumption of 1,475,293 kGal out of a total
global water consumption of 1,475,762 kGal. We use this proportion as a proxy for the U.S. municipal water
ratio, yielding approximately 99.97%. Among the reported municipal water consumption, 849,319 kGal
is identified as potable water, resulting in approximately 57.55%. However, the low potable water ratio is
possibly due to the operator’s substantial non-U.S. presence, where stricter regulations on potable water use
may apply; the U.S. potable water ratio is likely higher.
Colocation-2. This operator reports global-level water withdrawal and water consumption, as well as
energy consumption by region. We compute the ratio of reported energy consumption in the Americas
to total global energy consumption and treat this ratio as the U.S. allocation factor in this study (approx-
imately 40%). Using this allocation factor, U.S. data center water withdrawal and water consumption are
estimated by scaling down the corresponding global totals, yielding approximately 2,153 ML and 1,654 ML,
respectively. The resulting water consumptive ratio is approximately 0.77. The operator reports a WUE of
0.95 L/kWh and a PUE of 1.39. Based on these values, IT energy is computed as water consumption divided
by WUE, yielding approximately 1.7 TWh. The total electricity consumption is then derived by applying
the reported PUE to the estimated IT energy.
In addition, the operator reports global municipal water withdrawal of 5,140 ML out of a total global
withdrawal of 5,440 ML. We use this proportion as a proxy for the U.S. municipal water ratio, resulting
in approximately 94.49%. The operator further reports that non-potable sources account for 37% of total
water use at the global level. Accordingly, the complementary share (63%) is the potable water ratio. How-
ever, similar to Colocation-1, the low potable water ratio is likely due to the operator’s substantial non-U.S.
presence, where stricter regulations on potable water use may apply; the U.S. potable water ratio is likely
higher.
Colocation-3. For this operator, the vast majority of data center operations are located in the United
States. The operator reports water consumption of 2,119 ML and water withdrawal of 2,323 ML, from
which a water consumptive ratio of approximately 0.91 is computed. The operator also reports a WUE
of 0.82 L/kWh and a PUE of 1.40. Based on these values, IT energy is calculated as water consumption di-
vided by WUE, yielding approximately 2.6 TWh. Total data center electricity consumption (approximately
3.6 TWh) is then derived by applying the reported PUE to the estimated IT energy. In addition, the operator
reports that all water withdrawal is sourced from third-party suppliers. Accordingly, we treat the municipal
water ratio as 100%.
Colocation-4. For this operator, nearly all data center operations are located in the United States. The
operator reports data center water consumption of approximately 1,021 ML and water withdrawal of ap-
proximately 1,312 ML, from which a water consumptive ratio of approximately 0.78 is calculated. The op-
erator also reports a WUE of 0.29 L/kWh and a PUE of 1.46. Based on the reported WUE, U.S. data center
IT energy is computed as water consumption divided by WUE, yielding approximately 3.5 TWh. Total data
center energy is then derived by applying the reported PUE to the estimated IT energy.
Colocation-5. For this operator, nearly all data center operations are located in the United States. The
38
---
[ref_id=bolaoszuiga2026] Besides direct use, data centers rely on water embedded in electricity generation.
---
[ref_id=bolaoszuiga2026] 2.2 Water
Water use in data centers is primarily driven by cooling requirements, as computing equip-
ment generates substantial heat loads. Water use intensity (WUE) is commonly used to
measure this relationship, linking water use to IT electricity consumption. WUE can be
defined at the site level, capturing direct water use, and at the source level, which includes
indirect water use from electricity generation (Lei et al., 2025; Li et al., 2025).
At the facility level, water use is determined by heat rejection. Systems with water-
cooled chillers exhibit higher WUEsite due to evaporative losses in cooling towers, whereas
air-cooled or direct expansion systems reduce on-site water use (Lei et al., 2025). Cooling
design, therefore, determines whether water use occurs on-site or is shifted to electricity
consumption (Lei et al., 2025; Li et al., 2025).
Rising AI workloads have increased power densities, limiting the effectiveness of air cool-
ing and driving adoption of liquid cooling (National Academies of Sciences, Engineering, and
Medicine, 2025; SP, 2025; d’Orgeval et al., 2026). However, water consumption depends on
the heat rejection system: evaporative systems increase water use, whereas dry cooling can
eliminate on-site water use at the cost of higher electricity demand (Li et al., 2025).
Cooling configurations involve trade-offs between on-site water use and electricity con-
sumption. Air-cooled systems reduce on-site water use but require higher electricity input,
whereas water-cooled systems lower electricity demand at the expense of increased water con-
sumption (Lei et al., 2025). Alternative designs, such as economizers and adiabatic systems,
can reduce both under specific conditions (Lei et al., 2025).
Besides direct use, data centers rely on water embedded in electricity generation. This
indirect component depends on the water consumption factor of the power system, which
varies by generation technology and cooling method (Lei et al., 2025; Jin et al., 2019). For
thermoelectric generation with cooling towers, water consumption ranges from 490–1,900
L/MWh for natural gas and 1,970–3,940 L/MWh for coal (Grubert and Kitasei, 2011).
Total water use, therefore, depends on both cooling configuration and the characteristics of
the electricity supply.
Reported data remain limited and inconsistent across firms, with indirect water use
rarely disclosed (de Vries-Gao, 2026). As a result, water use is evaluated on an electricity
basis (L/kWh), allowing comparison across cooling systems and energy sources. Table 5
summarizes representative estimates combining direct and indirect components.
Table 5 shows indirect, upper part, and total water intensity. The water intensity in-
creases with the water consumption factor (WCF) of the electricity supply across all cooling
configurations. For low-WCF sources (e.g., wind or solar), differences are driven mainly by
direct water use, with water-cooled systems consuming more than dry air systems. As WCF
10
---
[ref_id=bolaoszuiga2026] At the facility level, larger data centers therefore exhibit higher total water use.
---
[ref_id=bolaoszuiga2026] Table 5: Water metrics based on Lei et al. (2025)
Cooling technology Water usea (L/kWh) Wind Solar Natural Gas Coal Oil Biomass Hydro Geothermal
Indirect 0.01 0.03 1.17 2.20 2.90 4.28 6.80 11.01
Air-cooled chiller Total 0.04 0.07 1.20 2.23 2.93 4.31 6.83 11.04
Airside economizer (air-cooled
chiller)
0.03 0.05 1.19 2.22 2.92 4.30 6.82 11.03
Direct expansion system 0.04 0.07 1.20 2.23 2.93 4.31 6.83 11.04
Airside economizer adiabatic cool-
ing (air-cooled chiller)
0.03 0.05 1.19 2.22 2.92 4.30 6.82 11.03
Airside economizer (water-cooled
chiller)
0.99 1.02 2.15 3.18 3.88 5.26 7.78 11.99
Airside economizer adiabatic cool-
ing (water-cooled chiller)
0.56 0.58 1.72 2.75 3.45 4.83 7.35 11.56
IT Liquid cooling: dry cooler with
adiabatic assist (air-cooled chiller)
0.15 0.17 1.31 2.34 3.04 4.42 6.94 11.14
IT Liquid cooling: waterside econ-
omizer (water-cooled chiller)
1.76 1.79 2.92 3.95 4.65 6.03 8.55 12.76
Water-cooled chiller 1.91 1.94 3.07 4.10 4.80 6.18 8.70 12.91
Waterside economizer (water-
cooled chiller)
1.88 1.91 3.04 4.07 4.77 6.15 8.67 12.88
a We adapt WUE values from Lei et al. (2025), originally defined per IT load, to a facility-level basis for consistency using
Power Usage Effectiveness (PUE) values from the same study.
rises (e.g., thermoelectric generation), indirect water use becomes dominant, reducing the
relative importance of cooling design. Total water use scales with facility demand because
water intensity is defined per unit of electricity. Although efficiency improvements reduce
water use per unit of computation (Lei et al., 2025), total consumption depends on overall
electricity demand, which has increased and is projected to continue growing (EPRI, 2024b).
As a result, total water use may rise despite efficiency gains.
At the facility level, larger data centers therefore exhibit higher total water use. A
substantial share may involve potable water; for instance, 5,984.6 of 7,657.2 million gallons
reported by Google correspond to potable withdrawals (Google, 2024). Water use can also
affect local systems through wastewater generation and resource management challenges
(Gour et al., 2026).
2.3 Land
Several studies characterize data center land use by the physical footprint of the facilities,
with classifications by EPRI (2025) and LVPC (2026) distinguishing small, medium, large,
and hyperscale data centers based on building size, as shown in Table 6. Although not
specific to AI, rising data processing requirements, particularly from AI applications, have
been associated with the expansion of hyperscale facilities (CRS, 2025; Smith, 2026).
Hyperscale data centers, though defined at the building level, are typically developed
as multi-building campuses, extending their footprint beyond a single structure, (see EPRI,
11
---
[ref_id=han2026] data center water consumption and the reported WUE,
U.S.
---
[ref_id=han2026] two other operators. Therefore, we exclude potable ratios in Table 2 and instead present them only in the
operator-specific results below.
The reported values in Table 2 are adopted directly whenever explicitly disclosed. When specific metrics
are unavailable, values estimated or assigned based on clearly stated assumptions or publicly available third-
party information are introduced and identified with an asterisk “∗” in Table 2.
Unless otherwise specified, the municipal and potable water ratios refer to shares of water directly sup-
plied by the municipal/public water systems and potable water relative to the total water withdrawal. If
withdrawal-based ratios are explicitly reported, they are used directly; if only consumption-based ratios are
disclosed, the corresponding ratios are derived from reported water consumption values and marked with
a dagger symbol (†). If neither withdrawal- nor consumption-based ratios are available, the corresponding
entry is denoted by “–”, indicating that the value is unreported and cannot be reliably estimated, although
public potable water is likely used as a general industry practice. Energy and water quantities are rounded
to the nearest integer, while all other numerical values are rounded to two decimal places.
For hyperscale operators, total water consumption generally includes both data center water use and
office-related water use. When separate reporting is unavailable, office water consumption is estimated us-
ing an industry-standard consumptive ratio of 10% [17], while data center water consumption is estimated
using a default consumptive ratio of 75% [50]. For colocation operators, office water use is assumed to be
negligible, as they typically employ significantly fewer staff than hyperscalers, which maintain large teams
of software developers and corporate employees; accordingly, reported water consumption is attributed
primarily to data center operations. Additional default settings and estimation details are provided in the
operator-specific calculation procedures presented below.
Hyperscale-1. This operator reports data center water withdrawal and water consumption at the lo-
cation/site level. We aggregate all U.S. data center sites to obtain total U.S. data center water withdrawal
(approximately 29,510 ML) and water consumption (approximately 23,120 ML), yielding a water consump-
tive ratio of approximately 0.78. The operator reports North America–level electricity consumption (treated
as U.S.) but does not separately disclose electricity use attributable to data center operations. To estimate
U.S. data center electricity consumption, we apply the ratio of global data center electricity consumption
to the combined global electricity consumption for data center and office operations (approximately 96%).
This yields an estimated U.S. data center electricity consumption of approximately 22 TWh. A global PUE
value of 1.09 is then applied to derive U.S. data center IT energy, resulting in approximately 20 TWh. Finally,
WUE is calculated as the ratio of U.S. data center water consumption to U.S. data center IT energy, yielding
approximately 1.13 L/kWh. In addition, the operator reports location-level potable water use. Based on the
aggregated U.S. data center locations, the U.S.-level potable water ratio is approximately 94.40%.
Hyperscale-2. This operator reports Americas-level (North and South America combined) PUE and
WUE values of 1.16 and 0.38 L/kWh for 2024, respectively, which we adopt as proxies for U.S. data center
operations. Total water withdrawal and water consumption are reported at the North America level and
are treated as U.S.-level totals in this study (5,789 ML and 3,136 ML, respectively). U.S. data center wa-
ter withdrawal and water consumption are estimated by applying a data center water consumptive ratio of
0.75 and an office water consumptive ratio of 0.10. Combined with the water withdrawal and consumption
numbers, this yields approximately 3,934 ML of U.S. data center water withdrawal and 2,951 ML of U.S. data
center water consumption. Using the estimated U.S. data center water consumption and the reported WUE,
U.S. data center IT energy is calculated as approximately 7.8 TWh. Total electricity consumption is then
derived by applying the reported PUE, yielding approximately 9.0 TWh. Although a North America–level
electricity consumption of approximately 16.6 TWh is reported, it is not disaggregated for data center op-
erations. We therefore base our estimation on the disclosed water quantities and estimate electricity use
accordingly. Note that by applying 3,136 ML (including office use but assumed here to be entirely for data
centers) with a WUE of 0.38 L/kWh and a PUE of 1.16, we obtain an alternative estimate of 9.6 TWh for
the North America–level total data center electricity consumption, which still differs from the reported total
electricity consumption of 16.6 TWh in North America (including non-data center electricity consumption).
This discrepancy is likely due to reporting or accounting inconsistencies by the operator. The operator re-
ports global water consumption by source. Third-party water accounts for 5,775 ML out of a total water
consumption of 5,807 ML worldwide. We use this proportion as a proxy for the U.S. data center municipal
water ratio, yielding approximately 99.45%.
36
---
[ref_id=talukder2026] Beyond direct water use for cooling, data centers are
also responsible for the water consumption associated with their
grid electricity use [27, 45].
---
[ref_id=talukder2026] E-Energy ’26, June 22–25, 2026, Banff, AB, Canada Zahidur Talukder, Imtiaz Bin Rahim, Pranjol Sen Gupta, Shaolei Ren, and Mohammad A. Islam
evaporation leads to continuous water loss, requiring constant re-
plenishment [44]. In 2023 alone, Google’s self-operated data centers
withdrew approximately 29 billion liters of water for on-site cool-
ing, with over 23 billion liters evaporated—nearly 80% of which was
potable water [48]. As the demand for digital services surges, driven
largely by advances in artificial intelligence (AI) and machine learn-
ing (ML), data center water usage is rising at an unprecedented
rate. From 2021 to 2022, Google’s water consumption increased by
around 20%, followed by another 17% increase from 2022 to 2023.
Similarly, Microsoft reported a 34% increase between 2021 and 2022,
and a further 22% rise from 2022 to 2023 [8]. The U.S. Department of
Energy projects that, by 2028, total annual on-site water consump-
tion by U.S. data centers could double or even quadruple from 2023
levels [40]. Beyond direct water use for cooling, data centers are
also responsible for the water consumption associated with their
grid electricity use [27, 45]. Electricity generation from nuclear and
thermal energy sources also requires water in their cooling systems.
Excluding hydroelectricity, which itself is a major water consumer,
the national average water consumption by electricity power plants
in the U.S. is as high as 1.8 L/kWh [20].
Limitations of prior works. Over the past decade, data cen-
ters have made substantial progress in improving energy efficiency
and reducing carbon emissions through carbon-aware scheduling,
placement, and infrastructure design [22, 32, 46]. In contrast, data
center water sustainability has largely been studied through the
lens of total water consumption, often mirroring carbon-centric opti-
mization approaches [26–28]. While these efforts provide valuable
insights into improving water efficiency, they overlook a funda-
mental distinction between the environmental impacts of water
consumption and carbon emissions. Carbon emissions contribute
to climate change at a global scale, and their marginal impact is
largely independent of where or when they occur [41]. In contrast,
the environmental impact of water consumption is inherently lo-
cal and time dependent [30, 31, 37]. Consuming one liter of water
in a water-stressed region during a dry season can have orders-
of-magnitude greater ecological and societal consequences than
consuming the same amount of water in a water-abundant region
or during a wet season. As a result, treating all water consumption
as environmentally equivalent fundamentally misrepresents its true
impact.
Recent work has begun to move beyond purely volumetric ac-
counting by explicitly valuing water based on its scarcity. In a
recent presentation, the Open Compute Project (OCP) introduced
an updated water-efficiency metric that adjusts for regional water
scarcity, expressed as the ratio of water withdrawal to water avail-
ability [50]. Wu et al. proposed SCARF, which introduces an Ad-
justed Water Impact (AWI) metric to reflect regional water scarcity
when evaluating computing workloads [52]. SCARF demonstrates
that treating water as location-invariant can substantially alter sus-
tainability conclusions. However, it applies regional adjustment
at an aggregate level and does not explicitly distinguish between
on-site and off-site water pathways or model the provenance of
electricity generation. More closely related in spirit, Jiang et al.
proposed WaterWise, a scheduler that incorporates water stress
into workload scheduling and shows that optimizing for water and
carbon independently can yield conflicting outcomes [29]. Water-
Wise models off-site water impact using region-level abstractions
and does not explicitly account for the geographic locations of
water-consuming power plants, which can misestimate the water
stress borne by electricity generation—especially when data centers
draw power from stressed generation sites located far from the data
center itself.
Our key insight and contributions. This paper builds on and
extends these efforts by explicitly modeling the provenance of both
on-site and off-site water consumption. Our key insight is that
sustainable data center operation must reason about the value of
water1, not merely its volume. Specifically, the environmental cost
of water consumption depends on where and when the water is
consumed, as well as whether it occurs directly at the data center
or indirectly through electricity generation.
To capture these effects, we leverage the Available WAter RE
maining for the United States (AWARE-US) model, which pro-
vides county-level monthly water-stress characterization across
the U.S. [31]. Using AWARE-US, we introduce the notion of stress-
adjusted water consumption, which weights water usage by local
water scarcity to reflect its true environmental impact. We apply
this metric to both direct (on-site) water consumption and indirect
(off-site) water consumption embedded in electricity use.
While AWARE-US provides fine-grained characterization of local
water stress, it does not capture the off-site water impacts embed-
ded in electricity generation. To address this limitation, we explic-
itly trace data center electricity consumption to upstream power
plants within the U.S. eGRID sub-regions [12] and estimate off-
site water stress by weighting plant-level water stress according
to electricity generation. This enables a more accurate estimation
of off-site water stress than region-level or national-average ab-
stractions. In practice, water intensity varies substantially across
locations even for the same generation technology. As shown in
Table 2, relying on fixed national water-intensity factors can lead
to substantial misestimation of off-site water use. Because stress-
adjusted water combines both volumetric consumption and local
water stress, such inaccuracies directly propagate into errors in the
overall water-impact assessment. Notably, minimizing volumetric
water can misrank decisions under geographic flexibility and may
even increase stress-adjusted water by shifting demand toward a
more water-stressed electricity supply.
Using our framework, we analyze more than 4,000 U.S. data cen-
ter locations obtained from datacentermap.com [10]. Our analysis
reveals that nearly 75% of U.S. data centers experience at least one
month of elevated water stress annually, and that off-site water
stress can dominate total water impact in many major markets.
Stress-adjusted water computing strategies. Building on this
framework, we investigate three complementary approaches for
reducing stress-adjusted water impact in data center operations,
spanning software-level optimizations and infrastructure-level in-
terventions.
Workload scheduling. We study how spatial and temporal work-
load flexibility can be leveraged to reduce stress-adjusted water
consumption by preferentially executing workloads at locations
and times with lower water stress. Our analysis considers multiple
1We interpret the value of water based on availability; its value rises with scarcity and
falls with abundance.
---
[ref_id=shehabi2024] data centers is nearly 800 billion liters, attributed to water 
consumed indirectly through electricity use, based on the regional electricity grid mix for U.S.
---
[ref_id=shehabi2024] 2024 United States Data Center Energy Usage Report 57 
centers and other end users depends on the power plants supplying their electricity, influenced 
by the fuel mix and efficiency managed by the balancing authorities. The U.S. Energy 
Information Administration (EIA) gathers and disseminates detailed data on U.S. power plants, 
thereby enhancing our understanding of the U.S. electricity generation portfolio and its 
environmental impact. We used detailed electricity interchange data between balancing 
authorities from the EIA hourly electric grid monitor (EIA 930 2024) and combined it with power 
plant-level electricity generation (EIA 923 2024), water consumption (EIA 2024), and GHG data 
(EPA 2024) to estimate the environmental impact associated with a unit of supplied electricity 
for each balancing authority. The detailed methodology, intensity factors, and related scripts 
can be found in Siddik et al. (2024). 
The water
 and emissions associated with electricity use can be quantified using water 
consumption intensity, which measures the volume of water consumed per unit of electricity 
used, and GHG emission intensity, which measures the mass of GHG per unit of electricity 
used. Each county is assigned a balancing authority based on its geographic location, linking 
the environmental impact of electricity use to the end users. Figure 5.10 illustrates the spatial 
variation of the annual average water consumption intensity and GHG emission intensity 
factors across U.S. counties, derived from the balancing authorities governing those areas. 
This visualization reveals significant, yet uneven, variability across different regions of the 
country.  
Figure 5.10.  Water consumption and GHG emission intensity factors of electricity use by 
county. 
As noted earlier, U.S. data centers consumed approximately 176 TWh in 2023. The total 
indirect water footprint of U.S. data centers is nearly 800 billion liters, attributed to water 
consumed indirectly through electricity use, based on the regional electricity grid mix for U.S. 
data center locations. Concurrently, total GHG emissions for that same electricity grid mix 
would be 61 billion kilograms of CO2 equivalent. In 2023, energy consumption by a data center 
translates to national average of 4.52 L/kWh of indirect water consumption, along with 0.34 kg/
kWh emissions. In comparison, the average water intensity factor for electricity use in the U.S. 
overall is 4.35 L/kWh, while the emission factor is 0.35 kg/kWh of CO₂ equivalent.  
It is important to note that the methodology used here to calculate indirect water and emission 
impacts does not incorporate any power purchase agreements between individual data center 
facilities and their electricity providers or on-site “behind the meter” generation, which could
---
[ref_id=talukder2026] Excluding hydroelectricity, which itself is a major water consumer,
the national average water consumption by electricity power plants
in the U.S.
---
[ref_id=han2026] data
center water consumption and IT energy, WUE is computed as water consumption divided by IT energy,
yielding approximately 0.06 L/kWh.
---
[ref_id=han2026] operator reports total electricity consumption and specifies a PUE of 1.23, calculated as a 12-month trailing
average across seasoned sectors, which we adopt in this study. A WUE value of 1.28 L/kWh is also disclosed.
Using the reported electricity consumption (approximately 1.5 TWh) and the disclosed PUE, we derive the
corresponding U.S. data center IT energy (approximately 1.2 TWh). Based on the reported WUE, total water
consumption is then estimated at approximately 1,584 ML. Finally, applying the default consumptive ratio
of 0.75, we estimate total U.S. data center water withdrawal at approximately 2,112 ML.
Colocation-6. For this non-U.S. operator, we assume that 20% of its data center capacity is located in the
United States. The operator reports global total energy consumption, which is treated as total global data
center electricity consumption. Applying the 20% allocation factor yields U.S. data center electricity con-
sumption of approximately 0.8 TWh. Using the reported PUE of 1.38, IT energy is derived as total electricity
divided by PUE, resulting in approximately 0.6 TWh. The reported WUE of 0.72 L/kWh is then applied to es-
timate U.S. data center water consumption based on the derived IT energy, yielding approximately 431 ML.
Finally, by applying the water consumptive ratio of 0.75, U.S. data center water withdrawal is estimated from
the calculated water consumption.
Colocation-7. For this operator with significant non-U.S. presence, we assume that 50% of its data center
capacity is located in the United States. The operator reports global water withdrawal for evaporative cool-
ing, which is treated as total data center water withdrawal in this study. Applying the 50% allocation factor
yields U.S. data center water withdrawal of approximately 48 ML. U.S. data center water consumption is
then estimated by applying the default water consumptive ratio of 0.75, resulting in approximately 36 ML.
The operator also reports total purchased electricity at the global level, which is treated as total global data
center electricity consumption, together with a reported PUE of 1.33. Applying the same 50% allocation
factor yields U.S. data center electricity consumption of approximately 0.8 TWh. IT energy is then derived
as total electricity divided by PUE, resulting in approximately 0.6 TWh. Based on the estimated U.S. data
center water consumption and IT energy, WUE is computed as water consumption divided by IT energy,
yielding approximately 0.06 L/kWh.
Data center type-specific WUE. We assign the 2024 U.S.-level hyperscale WUE as the IT energy–weighted
average across the five hyperscale operators (approximately 0.55), and the 2024 U.S.-level colocation WUE
as the IT energy–weighted average across the seven colocation operators (approximately 0.65); the WUE for
others is set to 0. Note that while IT energy is estimated for some companies and may differ from the actual,
undisclosed values, such differences affect only the weights in our aggregation, and our methodology of
aggregating multiple companies provides a reasonably robust reflection of the industry’s prevailing WUE.
A.4.2 The Years of 2025 to 2030
We obtain WUE trajectories under three different scenarios. For our Baseline, Moderate, and Optimistic sce-
narios, WUE is differentiated by data center type. Starting from the 2024 values, WUE varies with compound
annual rates of 0%, -5%, and -10% under the Baseline, Moderate, and Optimistic scenarios, respectively. The
data center type-specific IT energy values in our calculations are reported in Table 7. Accordingly, water
consumption is first computed separately for each data center type and then aggregated to obtain national
totals.
The Reference (LBNL and NS) scenarios focus on WUE at the aggregate national level. To enable a con-
sistent and direct comparison, we therefore also compute a total U.S.-average WUE for our three scenarios
by aggregating across the data center types. For each year, the total water consumption is calculated as the
sum of type-specific IT energy multiplied by the corresponding WUE values, and the U.S.-average WUE is
then obtained by dividing this aggregate water consumption by total IT energy. By construction, this total
WUE is an IT energy–weighted average across data center types. Because IT energy differs under the low
and high assumptions, total WUE is calculated separately for the two cases, yielding corresponding low and
high total WUE values.
The resulting WUE trajectories from 2024 to 2030 for all the scenarios are summarized in Table 8. The
corresponding annual water consumption values under each scenario are reported in Table 9. For our Base-
line, Moderate, and Optimistic scenarios, both total and type-specific (hyperscale and colocation) values
are provided. Annual water consumption values are reported without decimal places. As the differences
between the low and high total WUE values under the Baseline, Moderate, and Optimistic scenarios are
small, all WUE values in Table 8 are reported to three decimal places to ensure clear numerical distinction.
39
---
[ref_id=amazon2023] Global teams deploy water monitoring technology in AWS 
data centers to determine where they need to take action to 
maintain or improve WUE.
---
[ref_id=amazon2023] Our Approach Our Progress
Water Positive in Data Centers
In 2022, AWS announced its commitment to being water 
positive by 2030. To meet this goal, AWS is delivering on 
four strategies:
• Water use effectiveness: AWS is continually working to 
optimize its water consumption and aims to improve its 
overall WUE by reducing how much incoming water it 
uses. AWS uses cloud technologies such as Internet of 
Things (IoT) to analyze real-time water use and identify 
leaks.
• Using more sustainable sources: AWS strives to use 
sustainable water sources, such as recycled water and 
harvested rainwater, where possible. Using recycled 
water for data center cooling preserves valuable drinking 
water for communities.
• Reusing cooling water in communities: Data centers 
use non-contact cooling water to keep our servers from 
overheating. AWS finds ways to return the water to 
the community, including conveying the water to third 
parties for use in irrigation.
• Delivering water replenishment: AWS invests in water 
replenishment projects in the communities where it 
operates. These projects expand community water 
access, availability, and quality by restoring watersheds 
and bringing clean water, sanitation, and hygiene 
services to water-stressed communities.
At the end of 2023, AWS was 41% of the way toward 
achieving its water positive goal. AWS measures progress 
against this goal annually by adding together reused 
water and water from replenishment projects and dividing 
that number by total water withdrawal minus water from 
sustainable sources. 
In addition to reporting overall progress, AWS measures 
and tracks two other important water metrics: WUE for 
its data centers and the number of projects contributing 
to its water positive goal. At the end of 2023, AWS had 15 
replenishment projects in 10 countries and 26 data centers 
using more sustainable water sources.
In 2023, AWS used its water footprint analysis to inform 
where and how it can use more sustainable water sources 
(including recycled water and harvested rainwater), 
improve WUE, expand water reuse, and grow water 
replenishment investments. 
AWS works toward its water positive goal through cross-
team collaboration, with input from civil and environmental 
engineers, data center operations specialists, and water 
stewardship experts.
Learn more about how AWS calculates its progress using its 
Water Positive Methodology   
Water Use Effectiveness
AWS minimizes water use by using real-time data to identify 
leaks, piloting new treatment technologies, and exploring a 
range of operational changes, such as installing sensors and 
alerts to track water use and detect anomalies. 
Global teams deploy water monitoring technology in AWS 
data centers to determine where they need to take action to 
maintain or improve WUE. In 2023, AWS installed thousands 
of sensors in its data centers to track water use. Automatic 
alerts inform AWS of any anomalies so that operators can 
investigate in near-real time. AWS also invested in on-site 
water treatment systems that remove scale-forming minerals 
and allow AWS to recycle more water on-site and minimize 
the water consumed for cooling. These technologies helped 
We take a proactive approach to water stewardship, 
analyzing our footprint, driving operational resilience, and 
building more efficient systems that reduce our impact on 
local water sources. Our global water use includes water used 
in both our direct operations and wider supply chain. 
Within our direct operations, we use water in the 
following ways:
• AWS data centers: Water is an essential resource for 
AWS. AWS primarily uses it to cool its global data 
centers, which give customers continuous access to AWS 
technologies. As a leader in water use effectiveness 
(WUE) among cloud providers, AWS aims to do its part 
to help solve water scarcity challenges. That is why 
it has set a goal to become water positive by 2030, 
meaning it will return more water to communities and 
the environment than its direct operations use. Through 
this goal, AWS is focused on reducing overall water 
withdrawal and replenishing water in basins facing water 
scarcity located in communities around data centers.
• Water use and replenishment across Amazon: For 
other water-intensive Amazon facilities, including 
logistics, grocery, and corporate office sites, we 
concentrate abatement efforts on regions with the 
highest risk of water scarcity based on their climates 
and watershed conditions. Our logistics buildings 
(fulfillment centers, sort centers, and delivery stations) 
and corporate offices use water in break rooms, kitchens, 
bathrooms, and for landscape irrigation. Our grocery 
stores (Amazon Fresh and Whole Foods Market) also 
use water for these purposes, as well as to cook, clean, 
and defrost food; in water refill stations; and as ice in 
product displays.
We track our progress by measuring and analyzing our direct 
operational water footprint. Since our different businesses 
use water in different ways, and water risk varies significantly 
across geographies, the aim of our data insights is to design 
a water program that we can tailor to specific needs across 
our company. This enables us to better forecast future 
water demand, determine the best ways to conserve water, 
and create more efficient systems that will benefit local 
watersheds over time.
Water Risk Assessment
In 2023, Amazon conducted an in-depth, site-level global 
water risk assessment of our retail, operations, and corporate 
buildings to determine which regions to prioritize for 
intervention. We ranked regions by looking at their intrinsic 
water scarcity based on hazards such as water stress, 
groundwater table decline, and variability of water supply. 
Additionally, we examined the exposure and vulnerability of 
our operations and communities to those hazards, looking 
at factors such as the density and occupancy of our sites, 
amount of fresh water we withdraw, social vulnerability of 
local populations, and general ability of our operations to 
adapt to water shortage events. We used this assessment to 
build a water risk dashboard, which enables us to identify 
priority regions and sites for water stewardship projects.
41
2023 Amazon Sustainability Report AppendixPeople
Overview Environment Value Chain
Waste and CircularityPackagingCarbon-Free EnergyCarbon Water
---
[ref_id=shehabi2024] Data Center Infrastructure Electricity and Water Modeling 
Method Overview 
Two key metrics are used when describing the resource intensity of data center facility 
infrastructure. Power Usage Effectiveness (PUE) is defined as the total electricity demand of 
the data center divided by the electricity demand of the IT equipment. Water Usage 
Effectiveness is similarly defined as the total water consumption of the data center divided by 
the electricity demand of the IT equipment. In this section, we discuss the on-site (or “direct”) 
water consumption, sometimes referred to as “WUE (site)” primarily associated with cooling 
infrastructure, as opposed to the water consumption from the electricity generation (“WUE 
(source)”). PUE is technically dimensionless (kWh/kWh), while WUE is reported in terms of 
liters per kWh.
---
[ref_id=shehabi2024] Page 39
---
[ref_id=amazon2023] As a leader in water use effectiveness 
(WUE) among cloud providers, AWS aims to do its part 
to help solve water scarcity challenges.
---
[ref_id=shehabi2024] Water Usage 
Effectiveness is similarly defined as the total water consumption of the data center divided by 
the electricity demand of the IT equipment.
---
[ref_id=gao2025] Similarly, WUE is the 
ratio of the data center’s annual water use to 
the energy consumed by its IT computing 
equipment.5 For example, a WUE of 1.80 
would indicate that 1.80 liters of water were 
used for every kilowatt-hour of electricity 
consumed.
---
[ref_id=gao2025] Generative AI’s Environmental and Human Effects GAO-25-107172   5 
can account for up to 40 percent of data 
center energy usage.4 
1.3 Measuring environmental effects 
There are many ways to measure 
environmental effects associated with 
generative AI, including facility-level and 
model-specific measurements. For example, 
environmental effects could be considered 
based on the efficiency of a facility, the 
resources needed for a particular application, 
or by the source of greenhouse gas emissions. 
Specific to data centers, measures of interest 
include power usage effectiveness (PUE) and 
water usage effectiveness (WUE). PUE is a 
measurement of how efficiently a data center 
uses energy. A lower PUE ratio indicates 
better energy performance. For example, a 
PUE of 2.0 means that for every watt of IT 
power, an additional watt is consumed to cool 
and distribute power to the IT equipment. A 
PUE closer to 1.0 means nearly all the energy 
is used for computing. Similarly, WUE is the 
ratio of the data center’s annual water use to 
the energy consumed by its IT computing 
equipment.5 For example, a WUE of 1.80 
would indicate that 1.80 liters of water were 
used for every kilowatt-hour of electricity 
consumed. Since data centers vary widely in 
their geographic location, equipment, and
---
[ref_id=amazon2023] In addition to reporting overall progress, AWS measures 
and tracks two other important water metrics: WUE for 
its data centers and the number of projects contributing 
to its water positive goal.
---
[ref_id=gao2025] Specific to data centers, measures of interest 
include power usage effectiveness (PUE) and 
water usage effectiveness (WUE).
---
[ref_id=han2026] To maintain consistency, we convert the withdrawal-based WUE to a consumption-based WUE
using a data center water consumptive ratio of 0.75, yielding an effective WUE of approximately 0.10 L/kWh.
---
[ref_id=han2026] data
center water consumption.
---
[ref_id=han2026] data center water consumption to U.S.
---
[ref_id=han2026] Because approximately 43%
of total data center water withdrawal/consumption occurs outside the United States, the reported global
WUE may not accurately represent U.S.-level performance.
---
[ref_id=han2026] Hyperscale-3. This operator reports data center water withdrawal at the location/site level, which al-
lows us to aggregate all facilities explicitly identified as located in the United States and obtain total U.S. data
center water withdrawal. Based on the disclosed values, U.S. water withdrawal is approximately 2,365 ML
out of a global data center water withdrawal of approximately 4,143 ML, corresponding to a share of about
0.57. We directly sum the water withdrawals of all disclosed data center locations, and the resulting total is
slightly different from the reported total water withdrawal 4,145 ML due to rounding errors. The U.S. data
center water consumption is then estimated by scaling the reported global data center water consumption
(2974 ML) according to the observed U.S. withdrawal share, yielding approximately 1,698 ML. This pro-
cedure implicitly assumes a uniform data center water consumptive ratio of approximately 0.72 across all
facilities. The operator also reports global third-party water withdrawal of 5,625 ML out of a total withdrawal
of 5,637 ML. We treat this proportion as a proxy for the U.S. municipal water ratio, yielding approximately
99.79%.
The operator reports a global WUE of 0.19 L/kWh and a global PUE of 1.08. Because approximately 43%
of total data center water withdrawal/consumption occurs outside the United States, the reported global
WUE may not accurately represent U.S.-level performance. We therefore do not directly adopt the global
WUE for estimating U.S. operations. However, in the absence of U.S.-level PUE disclosure, we adopt the
reported global PUE of 1.08 for U.S.-level estimation, since average PUE values are typically more consistent
across U.S. and non-U.S. locations.
The operator also discloses location/site-based data center electricity consumption. By aggregating all
facilities explicitly identified as located in the United States, we obtain total U.S. data center electricity con-
sumption of approximately 12.8 TWh. Dividing this value by the global PUE yields U.S. IT energy of ap-
proximately 11.8 TWh. Using the estimated U.S. water consumption, we derive a U.S.-level WUE of approx-
imately 0.14 L/kWh, which is lower than the reported global WUE.
Hyperscale-4. The operator reports location-based data center electricity consumption by region, from
which we aggregate approximately 1.7 TWh for U.S. hyperscale data centers (excluding colocation data cen-
ters). The reported global data center electricity consumption is approximately 2.5 TWh (including colo-
cation data centers), implying that self-managed U.S. operations account for about 68% of total data center
electricity use. This share is subsequently used to scale global water-related quantities to the U.S. level.
Specifically, global data center water withdrawal and discharge are reported as approximately 1,800 mil-
lion gallons (MG) and 900 MG, respectively. We therefore compute water consumption as the difference
between withdrawal and discharge, yielding approximately 900 MG. After separating data center and office
water use using consumptive ratios of 0.75 for data centers and 0.10 for office operations, the resulting global
data center water withdrawal is scaled using the 68% U.S. energy share, yielding approximately 2,842 ML
for U.S. data centers. Applying the default data center consumptive ratio of 0.75 results in an estimated U.S.
data center water consumption of approximately 2,132 ML. To derive IT energy, we assume a PUE of 1.09,
consistent with the value adopted for Hyperscale-1 due to the lack of disclosure by this operator, yielding an
estimated U.S. data center IT energy of approximately 1.6 TWh. Dividing the estimated water consumption
by IT energy results in a WUE of approximately 1.36 L/kWh.
The operator further reports total global water use of 1,756 MG (slightly different from 1,800 MG), con-
sisting of 1,532 MG of freshwater, 197 MG of recycled water, and 27 MG of other alternative water sources.
The report indicates that freshwater and recycled water are primarily supplied through municipal systems,
with less than 5% obtained from other providers. Accordingly, we attribute 95% of the combined freshwa-
ter and recycled water volumes to municipal supply, yielding an estimated U.S. municipal water ratio of
approximately 93.54%.
Hyperscale-5. For this operator, U.S. data center total electricity consumption and IT energy are not
directly reported. The operator reports a North America–level WUE of 0.13 L/kWh and a PUE of 1.14,
which are treated as values of its U.S. operations in this study.
Despite the lack of detailed electricity consumption data, Hyperscale-5 reportedly maintains one of the
largest data center footprints in the United States and ranks among the top purchasers of renewable en-
ergy, surpassing many of its peers. Thus, for the purpose of setting its contribution to average WUE within
the hyperscale data center category, we assume its U.S. IT energy to be 120% of the average combined IT en-
ergy of the three largest hyperscale operators (Hyperscale-1, Hyperscale-3, and Hyperscale-2, in descending
order), yielding approximately 16.0 TWh. Based on the reported PUE of 1.14, the corresponding total elec-
37
---
[ref_id=shumba2024] COMPASS ’25, July 22–25, 2025, Toronto, ON, Canada Noah Shumba, Opelo Tshekiso, Pengfei Li, Giulia Fanti, and Shaolei Ren
study on AI sustainability to analyze these factors, which strongly
influence water consumption.
To demonstrate the utility of this dataset, we estimate the wa-
ter consumption of two recent large language models (LLMs), i.e.,
Llama-3-70B and GPT-4, across 11 selected African countries and
compare their AI inference water consumption with that in the U.S.
and globally. We also illustrate how these estimates compare to
water scarcity in various countries.
These insights can be important for policy development, data
center site selection, and infrastructure planning. By making our
dataset publicly available, we aim to inform sustainable AI deploy-
ment strategies that align with Africa’s unique environmental and
resource constraints.
2 Background and Methodology
While our dataset is partly based on the methodology and modeling
of [15, 23], which study WUE and AI model water consumption
with a heavy emphasis on the U.S. data centers, we also incorpo-
rate regional water stresses and infrastructure inefficiencies due to
leakages in our model.
2.1 Water Usage Effectiveness (WUE)
WUE is measured in units of L/kWh: liters of water consumed
per kWh of energy used. Like [15], we do not model supply chain
manufacturing because this aspect often relies on generalized, less
accurate data that may not reflect the unique operational practices
of individual data centers or computing workloads. The method-
ology in [15] provides equations for modeling onsite WUE, which
refers to water directly consumed/evaporated to cool down the fa-
cility for each unit of server energy consumption, and offsite WUE,
which is also called the electric water intensity factor and refers
to indirect water consumption by the generation of electricity that
supplies each unit of data center energy. Note that water consump-
tion is defined as “water withdrawal minus water discharge”, i.e.,
the evaporated portion of water withdrawal that may not be imme-
diately available for reuse [36]. Data centers commonly consume
80% of their direct freshwater withdrawal (in many cases, potable
water), while only about 10% of the water withdrawal is consumed
by typical households and offices [13].
2.1.1 Onsite Water Usage Effectiveness. To assess onsite WUE, [15]
presents an empirical model created from a commercial cooling
tower by considering two configurations. The first configuration is
called “fixed approach”, which fixes the differential between wet-
bulb and cold water temperatures, and the second one “fixed cold
water temperature” sets a constant cold water temperature. The
WUE formulas for these two configurations are as follows:
𝛾Approach =

−0.0001896·𝑇 2 𝑤 + 0.03095·𝑇𝑤 + 0.4442 + , (1)
𝛾ColdWater =

0.0005112·𝑇 2 𝑤 − 0.04982·𝑇𝑤 + 2.387 + , (2)
where 𝑇𝑤 is the wet-bulb temperature in Fahrenheit and [𝑥]+ =
max{0,𝑥}. Unless otherwise noted, we will focus on Equation (2)
and simply refer it to as onsite WUE (i.e., 𝛾off =𝛾ColdWater), because
it is typically easier to set a fixed cold water temperature without
adjustment in real systems. While the onsite WUE for a cooling
tower can differ from other cooling methods such as air econo-
mization with water evaporation, we note that cooling towers are
one of the most commonly adopted and efficient heat rejection
mechanisms for data centers [6, 13], especially in hot regions like
Africa.
2.1.2 Offsite Water Usage Effectiveness. Electricity generation is
water-intensive and must respond to demand in real-time to main-
tain grid stability. Thus, similar to carbon emissions associated with
electricity usage, data centers are also accountable for their elec-
tricity water consumption. Technology companies (e.g., Meta) have
recently begun to include indirect water consumption for electricity
generation in their sustainability reports [28]. This is critical for
holistically understanding the true water impact of data centers,
especially in regions where the energy mix includes significant
hydroelectric and/or thermal power generation with high water
intensities [36, 42]. Based on [15, 36], we use the following offsite
WUE formula:
𝛾off (𝑡) =
˝
𝑘 𝑒𝑘 (𝑡)·𝑤𝑘˝
𝑘 𝑒𝑘 (𝑡) , (3)
where 𝑒𝑘 (𝑡) is the amount of electricity produced by energy fuel
type 𝑘 (e.g., hydroelectric, geothermal, coal) at time 𝑡 and 𝑤𝑘 is the
corresponding water consumption or intensity factor in L/kWh.
2.2 Water Leakage
Leakage refers to water lost during transmission to its destination
[30]; in our case, the destination of interest is data centers. Existing
studies quantifying data center water usage in the U.S. and Western
regions typically do not model the impact of water infrastructure
damage [15, 19, 24].
Incorporating leakage into water usage estimates is crucial for
regions with aging or poorly maintained infrastructure. In many
African countries, deteriorating water infrastructure contributes
to substantial losses. According to [30], global water leakage rates
average around 39%, while Africa-specific leakage is estimated at
46%. Some countries, such as Nigeria, experience extreme losses
exceeding 61%, significantly affecting the effective water availability
for data center operations.
To account for this issue, we account for water leakage in our
estimates, modeling it as a proportional loss of transmitted water for
onsite cooling. Using country-level average leakage estimates from
[16], we adjust onsite water consumption estimates. Specifically,
to estimate L, the rate of water lost in transmission per kWh of
server energy used, we multiply the baseline onsite WUE by the
leakage rateℓ for a given country:
L =ℓ·𝛾on, (4)
where the leakage rate ℓ is taken directly from [16]. This lost volume
is then added to the baseline WUE to obtain the adjusted onsite
water consumption:
˜𝛾on =𝛾on +L, (5)
and our subsequent analysis uses these leakage-adjusted rates ˜𝛾on.
2.3 Water Stress
The impact of data centers’ water usage varies heavily with the
level of water stress in a country, which roughly measures how
---
[ref_id=shumba2024] Page 2
---
[ref_id=han2026] water consumption, we derive a U.S.-level WUE of approx-
imately 0.14 L/kWh, which is lower than the reported global WUE.
---
[ref_id=shehabi2024] In comparison, the average water intensity factor for electricity use in the U.S.
---
[ref_id=morrison2025] (energy usage,
1 home, U.S.)
Water
Consumption
(kL)
Equivalent to...
---
[ref_id=morrison2025] Published as a conference paper at ICLR 2025
Table 1: We developed our models in five groups, based on parameter count and architecture: less than 1
billion, 1 billion, 7 billion, and 13 billion parameters, and our mixture-of-experts model with 1 billion active
and 7 billion total parameters. We found that ∼70% of our developmental environmental impact came from
developing the 7B and 13B models, and the total impact was emissions equivalent to 2.1 tanker trucks’ worth
of gasoline, and equal to about 7 and a half years of water used by the average person in the United States.
GPU
Hours
Total
MWh # Runs
Carbon
Emissions
(tCO2eq)
Equivalent to...
(energy usage,
1 home, U.S.)
Water
Consumption
(kL)
Equivalent to...
(water usage,
1 person)
<1B 29k 19 20 6 1 yr, 4 mo 24 3 mo
7B 269k 196 375 65 13 yrs, 6 mo 252 2 yrs, 7 mo
13B 191k 116 156 46 9 yrs, 7 mo 402 3 yrs, 7 mo
MoE 27k 19 35 6 1 yr, 4 mo 24 3 mo
Total 680k 459 813 159 33 yrs, 1 mo 843 7 yrs, 5 mo
Hardware manufacturing NVIDIA does not release the embodied carbon emissions or water
consumption about the hardware it produces, so we assume the same embodied carbon emissions
as Luccioni et al. (2023), or 3700 kg of CO2eq per 8x server node, equal 463 kg per GPU. There
is little public information on how much water is required to produce a single GPU, though chip
manufacturing facilities require millions of liters per day.10 Some estimates11 place TSMC water
usage at 12.33 liters per square centimeter of hardware, which equals 100.4 liters per H100, which
we use for our analysis.
We additionally estimate the environmental impact from mining rare earth metals used during man-
ufacturing, assuming an H100 is 0.1% rare earth metal by mass. Mining 1 kg of rare earth materials
consumes about 11 kL of water and releases 65.4 kg CO2eq (Browning et al., 2016), and one 12-
inch silicon wafer weighs 125 grams12 and produces about 63 H100s.13 14 Together, these add an
additional 2.2 liters consumed and 0.013 kg CO2eq per GPU.
Internally, we assume a 4 year lifespan for our GPUs, which leads to an embodied emissions of
0.013 kg of CO2eq and 0.003 liters of water consumed per GPU hour when the estimated embodied
impacts is amortized over the assumed lifetime of the GPU. We used 1.65 million GPU hours in
total, leading to a total of 22 tCO2eq emitted and 4.8 kL of water consumed during manufacturing.
Development Before launching our final training runs for each model, we ran a series of controlled
experiments to stabilize and improve our training setup, to explore different parameter initializations
and mid-training recipes, and to determine our final hyperparameters and data mixtures through
scaling law experiments (Bhagia et al., 2024). We ran these in five distinct groups: small models
with less than 1 billion parameters, 1 billion parameter models, 7 billion parameter models, 13
billion parameter models, and our mixture-of-experts model. We report detailed development costs
for each group in Table 1.
Unsurprisingly, we find that the majority of development costs (∼70%) were incurred at the 7 and
13 billion parameter scale, due to both the relative size of the model and our own prioritization, and
we see this both in the total environmental impact and the number of individual runs per category.
Using our data center’s efficiency factors, we find that our development runs led to 159 tCO2eq
emitted and 843 kL of water consumed.
Final training runs Finally, we fully trained our series of models, ranging from 20 million to
13 billion active parameters, with detailed information provided in Table 2. As we saw during
development, the majority of the cost incurred came from training our 7B and 13B models, which
we trained to 2 to 5 trillion tokens. We also see that the 1B dense model required about as much
energy per trillion tokens as the MoE model with 1B active parameters, though the MoE model was
slightly less efficient, most likely due to the extra compute required for routing tokens. In summary,
we find that our training runs led to 312 tCO2eq emitted and 1,921 kL of water consumed.
10https://www.azcentral.com/story/opinion/op-ed/joannaallhands/2024/06/12/
tsmc-arizona-water-use-recycling/74059522007/
11https://www.semiconductor-digest.com/water-supply-challenges-for-the-semiconductor-industry/
12https://web.archive.org/web/20131207002716/http://wafercare.com/Page.aspx?id=1012
13https://anysilicon.com/die-per-wafer-formula-free-calculators/
14https://developer.nvidia.com/blog/nvidia-hopper-architecture-in-depth/
6
---
[ref_id=shehabi2024] Page 56
---
[ref_id=morrison2025] (energy usage,
1 home, U.S.)
Water
Consumption
(kL)
Equiv.
---
[ref_id=morrison2025] Published as a conference paper at ICLR 2025
Table 2: We list the estimated power usage, carbon emissions, and water consumption from training our
dense transformers, ranging from 20 million to 13 billion parameters, trained on 1.7 to 5.6 trillion tokens, and
a mixture-of-experts model with 1 billion active and 7 billion total parameters, trained to 5 trillion tokens. We
find that the environmental impact is quite high, even for our relatively small models. Training our series of
models emitted equivalent carbon to over 65 years of electricity use by the average household in the U.S., and
consumed equivalent water to the average person in the U.S. for about 17 years.
* One of the original OLMo 7B models was trained on LUMI, which runs entirely on hydroelectric power. See
Groeneveld et al. (2024) for more information.
† denotes unreleased models that were trained for various internal experiments.
Power
Usage
(MWh)
Carbon
Emissions
(tCO2eq)
Equiv. to...
(energy usage,
1 home, U.S.)
Water
Consumption
(kL)
Equiv. to...
(water usage,
1 person, U.S.)
Gemma 2B & 9B - 131 25 yrs, 11 mo - -
Llama 2 7B 81 31 6 yrs, 1 mo - -
Llama 2 13B 162 62 12 yrs, 2 mo - -
Llama 3.1 8B - 420 83 years - -
Llama 3.2 1B - 107 14 years - -
OLMo 20M† 0.8 0.3 3 weeks 1 3 days
OLMo 60M† 1.2 0.4 1 month 1.6 5 days
OLMo 150M† 2.4 1 2 mo, 1 wk 3.6 12 days
OLMo 300M† 5 2 5 months 5.9 19 days
OLMo 700M† 8 3 7 months 10 33 days
OLMo 7B† 67 22 4 yrs, 4 mo 87 9 months
OLMo 1B (3T) 30 10 2 years 39 4 months
OLMo 7B 149 0* - 0* -
OLMo 7B (Twin) 114 70 13 yrs, 10 mo 487 4 yrs, 4 mo
OLMo (04|07)24 7B 95 32 6 yrs, 4 mo 122 1 yr, 1 mo
OLMo 2 7B 157 52 10 yrs, 4 mo 202 1 yr, 9 mo
OLMo 2 13B 230 101 21 years 892 7 yrs, 10 mo
OLMoE 0924 54 18 3 yrs, 7 mo 70 7 months
Total (Ours) 913 312 65 years 1,921 17 yrs, 1 mo
Putting it in perspective In total, our series of models led to at least 493 tCO2eq emitted. Using
the U.S. Environmental Protection Agency’s Greenhouse Gas Equivalencies Calculator15, this is
equivalent to 6.5 tanker trucks’ worth of gasoline burned, emissions from the average yearly energy
use for 98.2 homes in the U.S., or the amount of carbon sequestered by 472 acres of U.S. forests in
one year. We additionally estimate we consumed at least 2,769 kL of water, which is equivalent to
about 24 and a half years of water consumption by the average person in the U.S.16
Other Costs In this work, we strive to provide a thorough accounting of the total cost of develop-
ing our models. However, there remain a number of sources of emissions and water consumption
that are difficult, if not impossible to comprehensively measure without access to proprietary in-
formation across a range of industries, such as transportation and end of life hardware disposal.
While the costs we report above represent a large portion of the total development process, more
transparency is needed to understand the full impact of model training.
4.2 SIMULATING DEPLOYMENT & INFERENCE
We report simulated inference costs; that is, we explore the question of what our models’ impact
might be if they were put into production. In contrast to §4.1, where we reported the actual im-
pact from our actions, this section reports partial estimates of Scope 3 carbon emissions and water
consumption: the impact from the downstream actions of others using our models. We include
comparisons with recent instruction-tuned models as well.
In Table 3, we display 1) power and energy costs, 2) carbon and water consumption, and 3) the
time to complete 100 requests. We additionally report “breakeven” points, that is the number of
15https://www.epa.gov/energy/greenhouse-gas-equivalencies-calculator
16https://www.epa.gov/watersense/statistics-and-facts
7
---
[ref_id=li2025b] national average water withdrawal and consumption are estimated at about 43.8 L/kWh [20]
and 3.1 L/kWh [8], respectively.
---
[ref_id=li2025b] 2.2.2 Scope-2 Water Usage
In many countries, thermoelectric power is among the top sectors in terms of water withdrawal and water
consumption [8]. Thus, similarly to scope-2 carbon emissions, data centers are accountable for off-site scope-
2 water usage associated with electricity consumption, which forms part of the “true water cost of data
centers,” as highlighted by the recent U.S. data center energy report [1].
Different power plants use different amounts of water for each kWh generation, depending on the cooling
techniques. Typically, water withdrawal due to hydropower generation is excluded, but water consumption
due to increased water evaporation rates from hydropower generation is included [1]. For electricity gener-
ation, the U.S. national average water withdrawal and consumption are estimated at about 43.8 L/kWh [20]
and 3.1 L/kWh [8], respectively. Meta’s self-reported scope-2 water consumption for its global data center
fleet was 3.7 L/kWh (i.e., 55,475 megaliters divided by 14,975,435 MWh) in 2023 [18].
2.2.3 Scope-3 Water Usage
AI chip and server manufacturing uses a huge amount of water [21, 22]. For example, ultrapure water is
needed for wafer fabrication and water is also needed for keeping semiconductor plants cool. Importantly,
the discharged water may contain toxic chemicals and/or hazardous wastes. While water recycling at semi-
conductor plants can effectively reduce water withdrawal, the recycling rate in many cases remains low, e.g.,
the average recycling rate for wafer plants and semiconductor plants in Singapore are 45% and 23%, respec-
tively [22]. Although largely obscure, scope-3 water usage is likely significant [21]. For instance, Apple
reports that its supply chain accounts for 99% of its total water footprint [23].
It is important to recognize that, unlike agriculture whose water footprint is mostly green (i.e., water
stored in soil and used by plants), the majority of AI’s water footprint is blue water extracted from rivers,
lakes, or groundwater, which is directly accessible for human use but often more limited in availability.
3 Estimating AI’s Water Footprint
We present a general methodology for estimating AI’s water consumption footprint. To obtain the water
withdrawal footprint, we simply replace the WUE with water withdrawal efficiency.
3.1 Operational Water Footprint
We collectively refer to on-site scope-1 water and off-site scope-2 water as the operational water.
• On-site WUE. We denote the on-site scope-1 WUE at time t by ρs1,t, which is defined as the ratio of
the on-site water consumption to server energy consumption and varies over time depending on the outside
temperature (see [9] for an example of on-site WUE based on cooling towers). Concretely, ρs1,t increases
significantly for cooling towers when the outside wet bulb temperature increases, and increases for outside
air cooling when the outside dry bulb temperature is too hot or the humidity is too low.
• Off-site WUE. We denote the off-site scope-2 WUE at time t as ρs2,t, which is defined as the ratio
of off-site water consumption for each kWh of electricity consumption and measures the electricity water
intensity factor (EWIF). While there are different methods to estimate ρs2,t, a common one is weighted
averaging: ρs2,t =
P
k bk,t ×EW IFkP
k bk,t where bk,t denotes the amount of electricity generated from fuel type k
at time t for the grid serving the data center under consideration, and EW IFk is the EWIF for fuel type
k [24,25]. Thus, variations in energy fuel mixes of electricity generation result in temporal variations of the
off-site WUE. Moreover, the off-site WUE also varies across regions due to different energy fuel mixes [1,8].
• Operational water footprint. Consider a time-slotted model t = 1, 2, · · · , T , where the length of each
time slot depends on how frequently we want to assess the operational water footprint. At time t, suppose
that an AI model uses energy et which can be measured using power meters and/or servers’ built-in tools,
and the data center hosting the AI model has a power usage effectiveness (PUE) of θt that accounts for
the non-IT energy overhead. Then, the total operational water footprint of the AI model can be written as
W aterOperational = PT t=1 et · [ρs1,t + θt · ρs2,t].
3.2 Embodied Water Footprint
Similar to accounting for the embodied carbon footprint [26], the total scope-3 water footprint is amortized
over the lifespan of a server. Specifically, if W represents the total water used to manufacture the AI servers
4
---
[ref_id=bolaoszuiga2026] Water consumption in electricity systems.
---
[ref_id=bolaoszuiga2026] Grubert, E., Kitasei, S., 2011. How Energy Choices Affect Fresh Water Supplies: A Com-
parison of U.S. Coal and Natural Gas. Technical Report. Worldwatch Institute. Accessed:
2026-03.
Hamilton, J., 2024. Challenges in urban data center design. The Journal of the Acoustical
Society of America 155, A198.
Homer City Redevelopment, 2025. Homer city energy campus project overview. Accessed:
2026-03.
Hoosain, M.S., Paul, B.S., Kass, S., Ramakrishna, S., 2023. Tools Towards the Sustainability
and Circularity of Data Centers. Circular Economy and Sustainability 3, 173–197.
IMPLAN, I., 2026. IMPLAN. Accessed: 2026-05.
Inman, M., Grubert, E., Weller, Z., 2020. THE UNITED STATES’ NATURAL GAS SYS-
TEM HAS A SERIOUS PROBLEM IT LEAKS. Technical Report. The Gax Index.
Accessed: 2026-03.
International Energy Agency, 2025. Energy and AI. Technical Report. IEA. Accessed:
2026-03.
IPCC, 2006. 2006 ipcc guidelines for national greenhouse gas inventories, volume 2, chapter
2 (stationary combustion). Accessed: 2026-03.
IPCC, 2019. 2019 refinement to the 2006 ipcc guidelines for national greenhouse gas inven-
tories, volume 2, chapter 4 (fugitive emissions). Accessed: 2026-03.
Jenner, S., Lamadrid, A.J., 2013. Shale gas vs. coal: Policy implications from environmental
impact comparisons of shale gas, conventional gas, and coal on air, water, and land in the
united states. Energy Policy 53, 442–453.
Jin, Y., Behrens, P., Tukker, A., Scherer, L., 2019. Water consumption in electricity systems.
Energy Policy 115, 109391.
JLARC, 2024. Data Centers in Virginia: Impacts and Policy Considerations. Technical
Report. Joint Legislative Audit and Review Commission. Accessed: 2026-03.
Jones, N., 2018. How to stop data centres from gobbling up the world’s electricity. Nature
561, 163–166.
Kaeding, D., 2026. Microsoft wants to build 15 more data centers in mount pleasant. Wis-
consin Public Radio Accessed: 2026-03.
26
---
[ref_id=li2025b] Note that, since [8] includes hydropower in the calculation,
it has a higher electricity water withdrawal factor than the U.S.
---
[ref_id=li2025b] Appendix: Operational Water for Global AI in 2027
A recent study suggests that the global AI could consume 85 – 134 TWh of electricity in 2027 based on the
GPU shipment [7], whereas a more aggressive estimate by the U.S. data center energy report projects that
AI servers’ electricity consumption in the U.S. alone will surpass 150 – 300 TWh in 2028 [1]. Based on the
former and more conservative projection, we estimate the potential water usage for global AI in 2027, while
noting that our global estimates will be exceeded by the water usage attributed to AI in the U.S. alone in
2028 if the projection in [1] comes to fruition.
Scope-1 water usage. The scope-1 water efficiency depends on a variety of factors, including the cooling
system designs, climate conditions, and operational settings. To set the global scope-1 water efficiency, we
utilize the annualized water efficiencies reported by two leading data center operators, Google and Equinix,
in their latest sustainability reports [4, 34]. Specifically, for on-site scope-1 water withdrawal, we assume
1.2 L/kWh, which results in a total scope-1 water withdrawal of 0.11 – 0.16 billion cubic meters. Similarly,
assuming 1.0 L/kWh for global scope-1 water consumption efficiency, we obtain a total on-site scope-1 water
consumption of 0.09 – 0.14 billion cubic meters. Note that Google and Equinix both operate data centers
globally, but represent two distinct categories of data centers: hyperscale data centers (Google) and multi-
tenant colocation data centers (Equinix). According to the recent U.S. data center energy report [1], these
two types of data centers collectively account for the vast majority of data center energy consumption in the
U.S., with colocation data centers consuming slightly more energy than hyperscalers.
Scope-2 water usage. As noted by the recent U.S. data center energy report [1], scope-2 water usage
is part of the true water cost of data centers. The U.S. average electricity water withdrawal and consump-
tion intensity factors are both lower than the global averages [8]. Thus, in our estimate, we use the U.S.
average electricity water withdrawal intensity factor 43.83 L/kWh [35], and electricity water consumption
intensity factor 3.14 L/kWh [8], respectively. Note that, since [8] includes hydropower in the calculation,
it has a higher electricity water withdrawal factor than the U.S. Energy Information Administration’s calcu-
lation (i.e., 386.07 L/kWh vs. 43.83 L/kWh for the U.S.). Moreover, our value of 3.14 L/kWh for the U.S.
average water consumption factor is lower than 4.35 L/kWh reported by [1], as well as lower than Meta’s
global electricity water consumption intensity factor of 3.70 L/kWh in 2024 (i.e., 55,475 megaliters divided
by 14,975,435 MWh) [18]. Therefore, our choices of 43.83 L/kWh and 3.14 L/kWh for electricity water
withdrawal and consumption intensity factors are both on the conservative side, which can partly absorb
potential over-estimates of global AI’s energy demand in 2027 provided by [7].
To account for the data center non-IT energy overheads, we conservatively assume a power usage effec-
tiveness (PUE) of 1.1, which is a fairly low value even for state-of-the-art data center facilities [4]. Thus,
AI’s total electricity consumption becomes 93.5 – 147.4 TWh. Thus, after multiplying 43.83 L/kWh and 3.14
L/kWh by 93.5 – 147.4 TWh, we obtain the total scope-2 water withdrawal of 4.10 – 6.46 billion cubic meters
and water consumption of 0.29 – 0.46 billion cubic meters, respectively.
Total water usage. By adding up scope-1 and scope-2 water usage together, the total water withdrawal
and water consumption of global AI may reach 4.2 – 6.6 billion cubic meters and 0.38 – 0.60 billion cubic
meters, respectively. According to the U.S. Central Intelligence Agency [36], the estimated U.S. annual water
withdrawals in Denmark and the United Kingdom in 2020 (the latest year available as of January, 2025) were
0.98 billion cubic meters and 8.42 billion cubic meters, respectively. Thus, assuming that the 2027 water
withdrawals in these two countries remain similar to their 2020 levels, the total water withdrawal attributed
to global AI in 2027 is projected to surpass the equivalent of the total annual water withdrawal of 4 – 6
Denmark or approximately half of the United Kingdom. The U.S. Central Intelligence Agency [36] does not
provide the country-wide annual water consumption information, and hence we do not contextualize the
total water consumption of global AI in 2027.
The estimates of global AI’s water usage in 2027 are naturally subject to uncertainties, e.g., the future
water efficiency may differ from the current value we use. Nonetheless, we emphasize that our estimates
are on the conservative side. For example, according to the U.S. data center energy report, the scope-1 water
consumption attributed to AI in the U.S. alone could exceed 0.2 billion cubic meters in 2028 [1]. Moreover,
based on the reported scope-2 water consumption efficiency, the combined scope-1 and scope-2 water con-
sumption attributed to AI in the U.S. alone is projected to reach up to about 2 billion cubic meters in 2028 [1],
which is significantly higher than our estimate of global AI’s total water consumption in 2027.
10
---
[ref_id=shehabi2024] Water usage during power generation varies based on the type of energy and the 
plant's efficiency.
---
[ref_id=li2025b] average electricity water withdrawal and consump-
tion intensity factors are both lower than the global averages [8].
---
[ref_id=han2026] Finally, by applying the water consumptive ratio of 0.75, U.S.
---
[ref_id=shehabi2024] The water consumption and GHG 
emissions embedded in electricity use depend on the fuel type, technology, and the location of 
generation.
---
[ref_id=li2025b] 43.83 L/kWh for the U.S.).
---
[ref_id=han2026] I Water Use of U.S.
---
[ref_id=han2026] 2005 2013 2020 2024
Year
0
100,000
200,000
300,000
400,000
500,000
600,000
700,000
800,000
900,000Water Use (Million Gallons)
Municipal
Recycled
Wells
Rivers, streams, creeks
Canals
Lakes, ponds
Figure 6: Statistics of the total water use of U.S. golf courses [156]
overall water availability at regional watersheds remains important, and actual peak power reductions can
vary depending on local climate conditions and cooling system design.
H Water Footprint of Animal Products
The study [112] offers a comprehensive assessment of the water footprint associated with farm animals and
their products. To make our study self-contained and for clarity, we summarize the key findings in [112]
related to animal products.
In hydrological accounting, the total water footprint is divided into three distinct categories: green water,
which is the volume of rainwater consumed by crops that is stored in the soil; blue water, which refers to
surface and groundwater sourced from aquifers and rivers for agricultural irrigation, livestock consumption,
and industrial processes, including but not limited to municipal public water supply; and grey water, which
represents the volume of freshwater required to dilute pollutants, such as fertilizer runoff, to meet water
quality standards.
The total water footprint of global animal production was roughly 2,400 Gm3 of water annually during
the period 1996-2005. The vast majority of the water footprint is green water (rainfall stored in soil), with
smaller portions coming from blue (surface and groundwater) and grey (polluted) water sources. Beef pro-
duction alone accounts for about one-third of the total water footprint, while dairy production contributes
19%. The overwhelming portion of the water, i.e., approximately 98%, is the indirect water used to grow
feed for the animals, whereas direct water use make up only a small fraction of the total. More specifically,
drinking water for the animals, service water and feed mixing water account only for 1.1%, 0.8% and 0.03%,
respectively.
Even assuming that all the direct water use originates from public or municipal water systems, it ac-
counts for less than 2% of the total water footprint. Therefore, comparing the total water footprint of animal
products with data centers’ Scope 1 municipal water use is uninformative and obscures the actual challenges
faced by public water systems.
I Water Use of U.S. Golf Courses
We summarize the results of a national water use survey of U.S. golf courses reported in [156]. Although
golf courses represent a substantial water user in aggregate when measured by total volumetric withdrawals,
the reliance on municipal drinking water is relatively limited, representing approximately 7-9% of their total
applied water nationwide between 2005 and 2024. The limited use of municipal water is partly attributable
to state and local regulations that restrict or discourage the use of potable water for landscape irrigation, par-
ticularly in water-stressed regions [157]. In addition, total projected irrigation demand for U.S. golf courses
declined by approximately 31% nationally between 2005 and 2024, reflecting changes in course manage-
ment practices and efficiency improvement. Region-wise results and further breakdowns are provided in
49
---
[ref_id=agl2025] While this report will focus on water 
use from a U.S.
---
[ref_id=agl2025] The Compact’s prohibition on diversions is designed 
to generally ensure that Great Lakes water stays in 
the Great Lakes Basin. Proposals to pipe Great 
Lakes water for any use to a location outside the 
Great Lakes Basin are legally and logistically not in 
the cards – the Compact prohibits it. Any exception 
to the diversion prohibition can happen only in a 
county that is partially in the Basin, and the water 
must be returned after use. Beyond the legal 
constraints, moving vast amounts of Great Lakes 
water away from our region makes no economic or 
logistic sense. While this report will focus on water 
use from a U.S. perspective, a parallel good-faith 
agreement extends identical requirements to the 
Canadian provinces of Ontario and Quebec and 
establishes a regional body of which the eight states 
and two provinces are all members.3 In short, the 
good news is that Great Lakes water will be staying 
in the Great Lakes.
---
[ref_id=jegham2025] Additionally, we conduct a case study estimating GPT-4o’s annual environmental footprint based
on scaled usage data, providing the first infrastructure-aware, prompt-level benchmark of inference
sustainability at scale. 3 Preliminaries
To capture infrastructure-level overhead in data center operations, we apply three standard environ-
mental multipliers: Power Usage Effectiveness (PUE) [21, 22], Water Usage Effectiveness (WUE)
[21, 22], and Carbon Intensity Factor (CIF) [23, 24]. PUE accounts for non-computational energy overheads such as cooling, lighting, and power distribu-
tion.
---
[ref_id=jegham2025] not include LLMs, API-based deployments, or essential infrastructure considerations like PUE and
WUE.
Complementary studies, including Luccioni et al. [29], assess general-purpose and task-specific
models in the A100 systems. While they provide valuable cross-model insights, they do not consider
proprietary models, water usage, or carbon emissions. CodeCarbon [15] calculates carbon footprints
based on device-level data and regional carbon intensity, but it lacks the granularity needed for
prompt-level analysis and does not work with API-based inferences. On a larger scale, Harding
et al. [30] connect AI adoption to national productivity, allowing for extrapolation of energy and
carbon effects. Though this provides a useful overarching view, it overlooks variability in per-prompt
inference, the behavior of specific models, and the infrastructure used for deployment.
Most efforts focus on training and local model evaluation, lacking standardized, scalable methods,
ignoring infrastructural overhead, and omitting resource categories such as water consumption and
carbon emissions. Our work addresses these gaps by integrating API-based performance metrics with
GPU and system power specifications and environmental multipliers to estimate the environmental
impact of LLM inference at the prompt level in data centers. We infer deployment infrastructure
through statistical analysis and apply DEA to contextualize environmental impact versus performance.
Additionally, we conduct a case study estimating GPT-4o’s annual environmental footprint based
on scaled usage data, providing the first infrastructure-aware, prompt-level benchmark of inference
sustainability at scale.
3 Preliminaries
To capture infrastructure-level overhead in data center operations, we apply three standard environ-
mental multipliers: Power Usage Effectiveness (PUE) [21, 22], Water Usage Effectiveness (WUE)
[21, 22], and Carbon Intensity Factor (CIF) [23, 24].
PUE accounts for non-computational energy overheads such as cooling, lighting, and power distribu-
tion. Defined as the ratio of total data center energy consumption to IT-specific energy use.
WUE captures the water used per kilowatt-hour of IT energy, encompassing on-site cooling (Scope
1), off-site electricity generation (Scope 2), and embodied water from hardware manufacturing and
transport (Scope 3). WUE can be computed based on either water withdrawal (the total volume
drawn from natural or municipal sources) or water consumption (the portion of withdrawn water
permanently lost, primarily through evaporation).
CIF measures carbon emissions per kilowatt-hour of energy consumed, largely driven by the regional
electricity mix. Emissions are categorized as direct on-site combustion (Scope 1), off-site electricity
generation (Scope 2), and embodied emissions from manufacturing and transport (Scope 3).
4 Methodology
This section presents our novel methodology for estimating the environmental footprint of LLM
inference. Our framework integrates model-specific performance metrics with infrastructure-level
environmental multipliers to calculate operational energy consumption, water usage, and carbon
emissions per query. We also evaluate eco-efficiency using DEA, mapping sustainability trade-offs
against a composite performance benchmark.
4.1 Model Selection and Hardware Estimation
We analyze 30 large language models across OpenAI, Anthropic, Meta, and DeepSeek. Table 1
summarizes each model’s deployment context, including provider, cloud host, hardware type and
specifications, and regional environmental multipliers (PUE, WUE, CIF). All models are usually run
on NVIDIA DGX systems using A100, H100, H200, or H800 GPUs [35, 31, 32, 33, 34]. U.S.-based
providers such as OpenAI and Anthropic have acquired large volumes of H200 and H100 chips
[38, 47, 48], making them the most probable choice for recent deployments. DeepSeek, which
operates under U.S. export restrictions, uses the H800, NVIDIA’s export-compliant GPU for the
Chinese market [44, 50]. Both the H200 and H800 retain the same Hopper architecture and peak
power draw as the H100, with system-level energy characteristics that are nearly identical [51]. While
3
---
[ref_id=iea2025] R&D Data centres Chips  Emissions Electricity consumption  PUE WUE 
Argentina ⬤           
Australia ⬤  ⬤ ⬤   ⬤ ⬤  ⬤  
Brazil ⬤  ⬤ ⬤ ⬤       
Canada ⬤  ⬤ ⬤ ⬤  ⭘ ⭘    
China ⬤  ⬤ ⬤ ⬤   ⬤  ⬤ ⬤ 
European Union ⬤  ⬤ ⬤ ⬤  ⬤ ⬤    
France ⬤  ⬤  ⬤  ⬤   ⬤  
Germany ⬤  ⬤  ⬤  ⬤ ⬤  ⬤  
India ⬤  ⬤ ⭘ ⬤       
Indonesia ⬤  ⬤ ⬤ ⬤       
Italy ⬤  ⬤  ⬤  ⬤     
Japan ⬤  ⬤ ⬤ ⬤  ⬤ ⬤  ⬤  
Korea ⬤  ⬤ ⬤ ⬤       
Mexico ⬤           
Russian Federation ⬤  ⬤ ⬤   ⬤     
Saudi Arabia ⬤  ⬤ ⬤ ⬤       
South Africa ⬤  ⬤         
Türkiye ⬤  ⬤ ⬤ ⬤  ⬤     
United Kingdom ⬤  ⬤ ⬤ ⬤  ⬤ ⬤    
United States ⬤  ⬤ ⬤ ⬤  ⭘ ⭘  ⭘  
Notes: ⭘ = subnational only; PUE = power usage effectiveness; WUE = water usage effectiveness. 
Reporting requirements for data centres are on a voluntary basis in most jurisdictions as of 
2025, but some mandatory schemes are being developed  (see Table 5.1 and 5.2) . The EU 
Corporate Sustainability Reporting Directive notably entered into force in 2023 and requires 
direct and indirect greenhouse gas emissions reporting from large and listed companies, that 
is, including emissions from electricity consumption or data provider subsidiaries. The Energy 
Efficiency Directive sets annual reporting obligations across 31 metrics for data centre 
owners and operators, and the implementation of certified energy management  systems, 
such as  ISO 50001, for large energy users, replacing the previous four -year audit 
requirement. The Del egated Regulation 2024/1364 set reporting requirements for data 
centres specifically on PUE and a water usage effectiveness (WUE ) metric (Box 5.4 contains 
a discussion on water use by data centres). Singapore reformed its Green Data Centre 
Standard in 2020 to meet the ISO 50001 standard for energy management. Canada’s Energy 
Star voluntary programme provides its own certificate for each piece of data centre 
equipment, including data storage, large network equipment, servers and uninterruptible 
power supplies.  
IEA. CC BY 4.0.
---
[ref_id=han2024] data center locations in 2023, excluding their leased colocation data centers whose locations
are proprietary. Due to the lack of information about the per-data center electricity consumption, we uni-
formly distribute Google’s North America electricity consumption over its U.S. data center locations based
on Google’s latest sustainability report [10].
---
[ref_id=guidi2026] same scenario-based WUE, so the spatial heterogeneity of Scope 1 reflects capacity distri-
bution and location rather than observed differences in cooling technology across sites. The
Scope 1 estimates should therefore be understood as showing where cooling-water exposure
is largest given current siting, not as measured consumption at individual facilities. Hy-
dropower attribution remains contested and substantially affects the Scope 2 estimate, as de-
scribed above. The boundary excludes embodied and supply-chain water. These limitations
affect absolute totals more than the main geographic finding: cooling-side and electricity-side
water concerns concentrate in different places, and this conclusion holds across all scenarios
tested (Figs. S1–S4).
References and Notes
References
[1] David Mytton. Data centre water consumption. npj Clean Water, 4(1):11, 2021. doi:
10.1038/s41545-021-00101-w. URL https://doi.org/10.1038/s41545-021-00101-w.
[2] International Organization for Standardization and International Electrotechnical Com-
mission. ISO/IEC 30134-9: Information technology — data centres — key performance
indicators — part 9: Water usage effectiveness (WUE), 2022. Standard defining WUE
for data centers.
[3] U.S. Environmental Protection Agency. WaterSense at work: Best
management practices for commercial and institutional facilities.
https://www.epa.gov/watersense/watersense-work, 2012. Cooling-tower and
water-management guidance for facilities.
[4] Jordan Macknick, Robin Newmark, Garvin Heath, and Kimberly C. Hal-
lett. Operational water consumption and withdrawal factors for electricity
generating technologies: a review of existing literature. Environmental Re-
search Letters, 7(4):045802, 2012. doi: 10.1088/1748-9326/7/4/045802. URL
https://doi.org/10.1088/1748-9326/7/4/045802.
[5] Jordan Meldrum, Syndi Nettles-Anderson, Garvin Heath, and Jordan Macknick. Life
cycle water use for electricity generation: a review and harmonization of literature
estimates. Environmental Research Letters, 8(1):015031, 2013. doi: 10.1088/1748-
9326/8/1/015031.
[6] Pengfei Li, Jianyi Yang, Mohammad A. Islam, and Shaolei Ren. Making AI less
“thirsty”: Uncovering and addressing the secret water footprint of AI models. arXiv
preprint arXiv:2304.03271, 2023. URL https://arxiv.org/abs/2304.03271.
[7] Pengfei Li, Jianyi Yang, Mohammad A. Islam, and Shaolei Ren. Making AI less
“thirsty”: Uncovering and addressing the secret water footprint of AI models. Commu-
nications of the ACM, 2025. doi: 10.1145/3724499.
7
---
[ref_id=guidi2026] Facility locations were linked to balancing authorities, hydrologic basins, and Aqueduct
water-stress indicators through geospatial joins. Scope 1 was estimated using Water Us-
age Effectiveness (WUE), defined in ISO/IEC 30134-9 as litres of site water consumption
per kWh of IT electricity [2]. Scope 2 was estimated by combining facility electricity de-
mand with balancing-authority generation mixes from eGRID [13] and technology-specific
water-consumption factors from the literature [4, 5].
---
[ref_id=bisht2022] A. Electricity Generation by U.S. Energy 
Information Administration (EIA)[1]  
B. Bitcoin Blockchain Historical Data in 
Kaggle[2] 
C. Carbon life cycle emission by IPCC[9] 
D. Average Temperature by National Centers 
for Environmental Information (NCDC)[10] 
E. Bitcoin’s carbon footprint for classification 
validation from the Cambridge study[3] and 
EIA Co2 emission per Mw[4]
---
[ref_id=li2025b] While there are various cooling methods, water-intensive cooling towers and water evaporation-assisted
air cooling are two common approaches used in many data centers, including those operated by major
technology companies [1,4]. Data Center
Chilled 
Water
Warm 
Water
Pump
Cooling 
Tower
Server Rack
CRAHWater
Source
Cooling
Tower
Heat 
Exchanger
ChatGPT
 AlphaGO
Power 
Plant
Scope-1 Water
Scope-2 Water
Figure 1: An example of data center’s operational water us-
age: on-site scope-1 water usage for data center cooling (via
cooling towers in the example), and off-site scope-2 water
usage for electricity generation. The icons for AI models
are only for illustration purposes.
---
[ref_id=iea2025] PUE = power usage effectiveness; WUE = water usage effectiveness. Reporting requirements for data centres are on a voluntary basis in most jurisdictions as of 
2025, but some mandatory schemes are being developed  (see Table 5.1 and 5.2) .
---
[ref_id=bisht2022] A. Electricity Generation by U.S. Energy 
Information Administration (EIA)[1]  
B.
---
[ref_id=han2024] Location Pearson Correlation Normalized IQR Normalized STD Health Carbon Health Carbon Ratio Health Carbon Health Carbon Ratio
Loudoun County, VA 0.427 0.158 0.065 2.409 0.131 0.059 2.222
Central Ohio, OH 0.479 0.160 0.065 2.441 0.137 0.066 2.064
The Dalles, OR 0.326 0.957 0.099 9.614 0.546 0.103 5.296
Douglas County, GA 0.756 0.507 0.093 5.418 0.293 0.075 3.913
Montgomery County, TN 0.760 0.289 0.067 4.320 0.195 0.046 4.236
Papillion, NE 0.736 0.748 0.840 0.891 0.487 0.553 0.881
Storey County, NV 0.584 0.178 0.057 3.132 0.168 0.042 4.004
Ellis County, TX 0.474 0.196 0.082 2.384 0.232 0.361 0.641
Berkeley County, SC 0.416 0.156 0.054 2.911 0.105 0.044 2.405
Council Bluffs, IA 0.361 0.185 0.111 1.671 0.129 0.311 0.415
Henderson, NV 0.584 0.178 0.057 3.132 0.168 0.042 4.004
Jackson County, AL 0.760 0.289 0.067 4.320 0.195 0.046 4.236
Lenoir, NC 0.240 0.176 0.059 2.982 0.129 0.046 2.800
Mayes County, OK 0.617 0.122 0.049 2.495 0.171 0.222 0.772
Table 7: Correlation analysis of marginal carbon emissions and health impacts for Google’s U.S. data center locations
between October 1, 2023, and September 30, 2024 [71]. According to the region classification of WattTime [95], the
two data centers in Storey County, NV, and Henderson, NV, belong to the same power grid region, and so do those in
Jackson County, AL, and Montgomery County, TN.
D Health-informed AI
We now provide additional results to highlight the importance of health-informed AI.
D.1 Correlation Analysis of Marginal Carbon Intensity and Health Impact for Google’s
U.S. Data Center Locations
In addition to the analysis in Section 5, we study the scope-2 marginal carbon intensity and public health
cost for each unit of electricity generation across Google’s U.S. data center between October 1, 2023, and
September 30, 2024, provided by [71]. The health cost signal provided by [71] only considers mortality from
PM2.5, while COBRA includes a variety of health outcomes including asthma, lung cancer, and mortality
from Ozone, among others [22]. The time granularity for data collection is 5 minutes.
We present the results Table 7, further confirming that carbon intensities and health impacts are not
always aligned and that health impacts vary more significantly than carbon intensities in almost all the
locations. This suggests that, by judiciously accounting for and exploiting the spatial-temporal diversity of
health costs, AI data centers can be optimized to minimize adverse public health impacts while supporting
sustainability goals.
D.2 Location-dependent Public Health Impact
We now show the location-dependent public health impacts of two technology companies based on Google’s
and Meta’s U.S. data center locations in 2023, excluding their leased colocation data centers whose locations
are proprietary. Due to the lack of information about the per-data center electricity consumption, we uni-
formly distribute Google’s North America electricity consumption over its U.S. data center locations based
on Google’s latest sustainability report [10]. Meta discloses its per-location electricity usage [45]. We con-
sider criteria air pollutants without accounting for renewable energy credits these two companies apply
to offset their grid electricity consumption (see “Location-based emission” in Appendix A.2). As a conse-
quence, although we consider the U.S. data center locations of Google and Meta, our results should not be
interpreted as a quantitative evaluation of these two specific companies’ actual public health impacts. We
also emphasize that our goal is to highlight the locational dependency of public health impacts and to mo-
tivate the need for health-informed siting of data centers. In our results, we refer to Google and Meta as
Company A and Company B, respectively, to avoid potential misunderstandings.
We first see from Table 8 that while the two companies have different public health costs due to their dif-
ferent electricity consumption, their health-to-electricity cost ratios are similar at the national level. Nonethe-
less, we notice from Fig. 12 that the two companies have significant differences in terms of the per-household
health cost distribution and most-affected counties. This is primarily due to the two companies’ different
data center locations, and highlights the locational dependency of public health impacts. That is, unlike
carbon emissions that have a similar effect on climate change regardless of the emission source locations,
the public health impact of criteria air pollutants heavily depends on the location of the emission source.
28
---
[ref_id=li2025b] 2.2 How Does AI Use Water? AI’s water usage spans three scopes: on-site water for data center cooling (scope 1), off-site water for elec-
tricity generation (scope 2), and supply-chain water for server manufacturing (scope 3). 2.2.1 Scope-1 Water Usage
Nearly all the server energy is converted into heat, which must then be removed from the data center server
room to avoid overheating.
---
[ref_id=guidi2026] refer to this as Scope 2, or electricity-related water [4, 5]. Existing studies have advanced
understanding of each pathway individually [1, 6–9], but these pathways have not been
mapped together in a facility-resolved national analysis. Collapsing them into one footprint
hides which problem is local and which is regional.
Place matters because the same volume of water consumption can imply different levels of
risk depending on local hydrology and baseline water stress [10, 11]. Cooling-water intensity
also varies with climate, cooling architecture, and operating efficiency [9, 12]. National or
state totals alone are therefore insufficient for planning. A site may appear water-light
locally but be connected to a water-intensive grid, or it may impose direct cooling demand
in a stressed basin even when the electricity supply is less water-intensive.
We developed a facility-resolved national framework for estimating annual operational
water consumption from 472 U.S. hyperscale data centers across the two pathways (Fig. 1).
Facility locations were linked to balancing authorities, hydrologic basins, and Aqueduct
water-stress indicators through geospatial joins. Scope 1 was estimated using Water Us-
age Effectiveness (WUE), defined in ISO/IEC 30134-9 as litres of site water consumption
per kWh of IT electricity [2]. Scope 2 was estimated by combining facility electricity de-
mand with balancing-authority generation mixes from eGRID [13] and technology-specific
water-consumption factors from the literature [4, 5]. Unless otherwise noted, results refer
to the baseline scenario; efficiency, high-load, and no-hydro sensitivities are reported in the
Supplementary Materials.
Electricity-related water dominates the national total
The 472 facilities in the baseline inventory represent 20 041 MW of hyperscale nameplate
capacity and approximately 116 TWh yr−1 of facility electricity demand. Their operational
water consumption totals approximately 300 GL yr−1—nearly 300 billion litres per year—
under the baseline scenario (range 205–451 GL yr−1 across the efficiency and high-load
scenarios; table S2). For reference, this baseline total is comparable to the annual residential
water consumption of a metropolitan area of roughly 2–3 million people [14]. Of the base-
line total, approximately 74 GL yr−1 is direct cooling water (Scope 1) and approximately
226 GL yr−1 is electricity-related water (Scope 2). Scope 2 therefore contributes about 75%
of the national total, roughly three times the Scope 1 contribution.
An important methodological caveat applies to the Scope 2 estimate. We attribute reser-
voir evaporation to hydropower generation at 8.0 L kWh−1 in the baseline [4], a convention
that is methodologically contested [15]. Under a no-hydro sensitivity that sets this factor
to zero, Scope 2 drops from 226 to approximately 128 GL yr−1—a 43% reduction—and the
national total falls to approximately 202 GL yr−1 (table S2). Even in this conservative case,
Scope 2 remains the larger component (63% of the total). We report both the baseline
and no-hydro results throughout the Supplementary Materials so that readers can assess the
influence of this single assumption.
As a partial external check, the three largest hyperscale operators (Google, Microsoft,
and Meta) collectively reported approximately 25 GL of direct water consumption in their
most recent sustainability disclosures [16–18]. These operators represent a substantial but
incomplete share of the facilities in our inventory. Scaling by their approximate share of
the sample’s total capacity yields a Scope 1 estimate broadly consistent with our baseline,
2
---
[ref_id=talukder2026] We construct a dataset comprising 4,147 U.S. data center
locations annotated with on-site and off-site water stress metrics,
electricity provenance, regional precipitation profiles, cooling effi-
ciencies, and electricity-generation water efficiencies. To support
transparency and future research, our dataset is made publicly
available on the Open Science Framework (OSF) [47].
---
[ref_id=ebert2024] From the reported data the Commission
calculates the data center sustainability indicators which are made
publicly available on an aggregate level. They include the power
usage effectiveness (PUE), the water usage effectiveness (WUE)2,
the energy reuse factor (ERF)3, and the renewable energy factor
(REF)4. 4.2 Energy Management Systems and Energy
Audits
The EED also requires that Member States mandate companies
with an average annual energy consumption of more than 10 TJ to
conduct an energy audit at least every four years and those with a
consumption of more than 85 TJ to implement an energy manage-
ment system including regular energy audits (Art.
---
[ref_id=talukder2026] 2011. Water usage
effectiveness (WUE): A green grid datacenter sustainability metric. The Green
Grid 32 (2011).
---
[ref_id=talukder2026] https://doi.org/10.1145/3744255.3811726
---
[ref_id=talukder2026] evaporation leads to continuous water loss, requiring constant replenishment [44]. In 2023 alone, Google’s self-operated data centers withdrew approximately 29 billion liters of water for on-site cooling, with over 23 billion liters evaporated—nearly 80% of which was potable water [48]. As the demand for digital services surges, driven largely by advances in artificial intelligence (AI) and machine learning (ML), data center water usage is rising at an unprecedented rate. From 2021 to 2022, Google’s water consumption increased by around 20%, followed by another 17% increase from 2022 to 2023. Similarly, Microsoft reported a 34% increase between 2021 and 2022, and a further 22% rise from 2022 to 2023 [8]. The U.S. Department of Energy projects that, by 2028, total annual on-site water consumption by U.S. data centers could double or even quadruple from 2023 levels [40]. Beyond direct water use for cooling, data centers are also responsible for the water consumption associated with their grid electricity use [27, 45]. Electricity generation from nuclear and thermal energy sources also requires water in their cooling systems. Excluding hydroelectricity, which itself is a major water consumer, the national average water consumption by electricity power plants in the U.S. is as high as 1.8 L/kWh [20].
---
[ref_id=han2026] Unfortunately, many U.S. public water systems lack sufficient available capacity to accommodate new, large-scale industrial peak demands [24, 28]. Table 1 summarizes the surplus water treatment capacity of U.S. community water systems based on the EPA’s most recent nationwide survey conducted in 2006 [78]. The results indicate that the available surplus capacity is limited across all system sizes when compared with the water capacity demand of large data centers. Systems relying on surface water generally have larger total and surplus capacities than those relying on groundwater sources [79]. Although this survey has not been updated, the current situation is likely similar or potentially more constrained, as reflected by the rapidly
---
[ref_id=han2026] growing water infrastructure funding needs (after inflation adjustment) shown in the EPA’s 2023 Report to Congress [28]. Meanwhile, water capacity expansions are typically implemented incrementally in line with population growth, making it unlikely that the current nationwide statistics of water treatment surplus capacity differs substantially from the values reported in Table 1. For example, under California’s Drinking Water State Revolving Fund (DWSRF) policies [81], funding for capacity expansions is generally limited to 10% above the existing maximum daily demand. This rule is intended to ensure engineering reliability, maintain service to existing customers, and reduce financial and operational risk.
---
[ref_id=shehabi2024] It is important to note that the methodology used here to calculate indirect water and emission impacts does not incorporate any power purchase agreements between individual data center facilities and their electricity providers or on-site “behind the meter” generation, which could
---
[ref_id=shehabi2024] significantly affect water consumption and emissions estimates, depending on the electricity source. Nevertheless, due to the unavailability of facility-level data, we are constrained to assume the same electricity grid mix as that provided by the local balancing authority for all data centers within its jurisdiction.
---
[ref_id=han2026] Despite the lack of detailed electricity consumption data, Hyperscale-5 reportedly maintains one of the largest data center footprints in the United States and ranks among the top purchasers of renewable energy, surpassing many of its peers. Thus, for the purpose of setting its contribution to average WUE within the hyperscale data center category, we assume its U.S. IT energy to be 120% of the average combined IT energy of the three largest hyperscale operators (Hyperscale-1, Hyperscale-3, and Hyperscale-2, in descending order), yielding approximately 16.0 TWh. Based on the reported PUE of 1.14, the corresponding total elec-
---
[ref_id=han2026] tricity consumption is estimated to be approximately 18.2 TWh. A different electricity consumption value would only slightly affect the average WUE for the hyperscale data center type (e.g., by less than 5% if the total energy consumption of Hyperscale-5 were adjusted to match that of the current largest Hyperscale-1).
---
[ref_id=li2025b] Pinned-PDF table grid li2025b:pdf5:table0 (physical page 5); row and column numbers follow PDF cell geometry.
Original parsed table region (verbatim pipe-delimited source extraction; no numeric normalization):
|||**On-site**|**Off-site**|**Water fo**|**r Training** (|million L)|**Water fo**|**r Each Requ**|**est** (mL)|**# of Requests**|
|---|---|---|---|---|---|---|---|---|---|---|
|**Location**|**PUE**|**WUE**<br>(L/kWh)|**EWIF**<br>(L/kWh)|On-site<br>Water|Off-site<br>Water|Total<br>Water|On-site<br>Water|Off-site<br>Water|Total<br>Water|**for 500ml**<br>**Water**|
|U.S. Average|1.170|0.550|3.142|0.708|4.731|**5.439**|2.200|14.704|**16.904**|**29.6**|
|Arizona|1.180|1.630|4.959|2.098|7.531|**9.629**|6.520|23.406|**29.926**|**16.7**|
|Georgia*|1.120|0.060|2.309|0.077|3.328|**3.406**|0.240|10.345|**10.585**|**47.2**|
|Illinois|1.350|0.740|2.233|0.952|3.880|**4.833**|2.960|12.060|**15.020**|**33.3**|
|Iowa|1.160|0.140|3.104|0.180|4.634|**4.814**|0.560|14.403|**14.963**|**33.4**|
|Texas|1.280|0.250|1.287|0.322|2.120|**2.442**|1.000|6.590|**7.590**|**65.9**|
|Virginia|1.140|0.140|2.385|0.180|3.499|**3.679**|0.560|10.875|**11.435**|**43.7**|
|Washington|1.150|0.950|9.501|1.223|14.063|**15.285**|3.800|43.706|**47.506**|**10.5**|
|Wyoming|1.110|0.130|2.574|0.167|3.677|**3.845**|0.520|11.429|**11.949**|**41.8**|
|Australia*|1.120|0.012|4.259|0.015|6.138|**6.154**|0.048|19.078|**19.126**|**26.1**|
|Denmark*|1.160|0.010|3.180|0.013|4.747|**4.760**|0.040|14.754|**14.794**|**33.8**|
|Finland*|1.120|0.010|4.542|0.013|6.548|**6.561**|0.040|20.350|**20.390**|**24.5**|
|India*|1.430|0.000|3.445|0.000|6.340|**6.340**|0.000|19.704|**19.704**|**25.4**|
|Indonesia*|1.320|1.900|2.271|2.445|3.858|**6.304**|7.600|11.992|**19.592**|**25.5**|
|Ireland|1.190|0.020|1.476|0.026|2.261|**2.287**|0.080|7.027|**7.107**|**70.4**|
|Mexico*|1.120|0.056|5.300|0.072|7.639|**7.711**|0.224|23.742|**23.966**|**20.9**|
|Netherlands|1.140|0.060|3.445|0.077|5.054|**5.131**|0.240|15.708|**15.948**|**31.4**|
|Sweden|1.160|0.090|6.019|0.116|8.986|**9.101**|0.360|27.927|**28.287**|**17.7**|




r0: c0[PDF-cell-extractor]='' | c1[PDF-cell-extractor]='' | c2[PDF-cell-extractor]='On-site' | c3[PDF-cell-extractor]='Off-site' | c4[PDF-cell-extractor]='Waterfor' | c5[PDF-cell-extractor]='Training(millionL)' | c6[PDF-cell-extractor]=None | c7[PDF-cell-extractor]='Waterfor' | c8[PDF-cell-extractor]='EachRequest(mL)' | c9[PDF-cell-extractor]=None | c10[PDF-cell-extractor]='#ofRequests'
r1: c0[PDF-cell-extractor]='Location' | c1[PDF-cell-extractor]='PUE' | c2[PDF-cell-extractor]='WUE\n(L/kWh)' | c3[PDF-cell-extractor]='EWIF\n(L/kWh)' | c4[PDF-cell-extractor]='On-site\nWater' | c5[PDF-cell-extractor]='Off -site\nWater' | c6[PDF-cell-extractor]='Total\nWater' | c7[PDF-cell-extractor]='On-site\nWater' | c8[PDF-cell-extractor]='Off -site\nWater' | c9[PDF-cell-extractor]='Total\nWater' | c10[PDF-cell-extractor]='for500ml\nWater'
r2: c0[PDF-cell-extractor]='U .S Average\n.' | c1[PDF-cell-extractor]='1170\n.' | c2[PDF-cell-extractor]='0550\n.' | c3[PDF-cell-extractor]='3142\n.' | c4[PDF-cell-extractor]='0708\n.' | c5[PDF-cell-extractor]='4731\n.' | c6[PDF-cell-extractor]='5439\n.' | c7[PDF-cell-extractor]='2200\n.' | c8[PDF-cell-extractor]='14704\n.' | c9[PDF-cell-extractor]='16904\n.' | c10[PDF-cell-extractor]='296\n.'
r3: c0[PDF-cell-extractor]='Arizona' | c1[PDF-cell-extractor]='1180\n.' | c2[PDF-cell-extractor]='1630\n.' | c3[PDF-cell-extractor]='4959\n.' | c4[PDF-cell-extractor]='2098\n.' | c5[PDF-cell-extractor]='7531\n.' | c6[PDF-cell-extractor]='9629\n.' | c7[PDF-cell-extractor]='6520\n.' | c8[PDF-cell-extractor]='23406\n.' | c9[PDF-cell-extractor]='29926\n.' | c10[PDF-cell-extractor]='167\n.'
r4: c0[PDF-cell-extractor]='Georgia*' | c1[PDF-cell-extractor]='1120\n.' | c2[PDF-cell-extractor]='0060\n.' | c3[PDF-cell-extractor]='2309\n.' | c4[PDF-cell-extractor]='0077\n.' | c5[PDF-cell-extractor]='3328\n.' | c6[PDF-cell-extractor]='3406\n.' | c7[PDF-cell-extractor]='0240\n.' | c8[PDF-cell-extractor]='10345\n.' | c9[PDF-cell-extractor]='10585\n.' | c10[PDF-cell-extractor]='472\n.'
r5: c0[PDF-cell-extractor]='Illinois' | c1[PDF-cell-extractor]='1350\n.' | c2[PDF-cell-extractor]='0740\n.' | c3[PDF-cell-extractor]='2233\n.' | c4[PDF-cell-extractor]='0952\n.' | c5[PDF-cell-extractor]='3880\n.' | c6[PDF-cell-extractor]='4833\n.' | c7[PDF-cell-extractor]='2960\n.' | c8[PDF-cell-extractor]='12060\n.' | c9[PDF-cell-extractor]='15020\n.' | c10[PDF-cell-extractor]='333\n.'
r6: c0[PDF-cell-extractor]='Iowa' | c1[PDF-cell-extractor]='1160\n.' | c2[PDF-cell-extractor]='0140\n.' | c3[PDF-cell-extractor]='3104\n.' | c4[PDF-cell-extractor]='0180\n.' | c5[PDF-cell-extractor]='4634\n.' | c6[PDF-cell-extractor]='4814\n.' | c7[PDF-cell-extractor]='0560\n.' | c8[PDF-cell-extractor]='14403\n.' | c9[PDF-cell-extractor]='14963\n.' | c10[PDF-cell-extractor]='334\n.'
r7: c0[PDF-cell-extractor]='Texas' | c1[PDF-cell-extractor]='1280\n.' | c2[PDF-cell-extractor]='0250\n.' | c3[PDF-cell-extractor]='1287\n.' | c4[PDF-cell-extractor]='0322\n.' | c5[PDF-cell-extractor]='2120\n.' | c6[PDF-cell-extractor]='2442\n.' | c7[PDF-cell-extractor]='1000\n.' | c8[PDF-cell-extractor]='6590\n.' | c9[PDF-cell-extractor]='7590\n.' | c10[PDF-cell-extractor]='659\n.'
r8: c0[PDF-cell-extractor]='Virginia' | c1[PDF-cell-extractor]='1140\n.' | c2[PDF-cell-extractor]='0140\n.' | c3[PDF-cell-extractor]='2385\n.' | c4[PDF-cell-extractor]='0180\n.' | c5[PDF-cell-extractor]='3499\n.' | c6[PDF-cell-extractor]='3679\n.' | c7[PDF-cell-extractor]='0560\n.' | c8[PDF-cell-extractor]='10875\n.' | c9[PDF-cell-extractor]='11435\n.' | c10[PDF-cell-extractor]='437\n.'
r9: c0[PDF-cell-extractor]='Washington' | c1[PDF-cell-extractor]='1150\n.' | c2[PDF-cell-extractor]='0950\n.' | c3[PDF-cell-extractor]='9501\n.' | c4[PDF-cell-extractor]='1223\n.' | c5[PDF-cell-extractor]='14063\n.' | c6[PDF-cell-extractor]='15285\n.' | c7[PDF-cell-extractor]='3800\n.' | c8[PDF-cell-extractor]='43706\n.' | c9[PDF-cell-extractor]='47506\n.' | c10[PDF-cell-extractor]='105\n.'
r10: c0[PDF-cell-extractor]='Wyoming' | c1[PDF-cell-extractor]='1110\n.' | c2[PDF-cell-extractor]='0130\n.' | c3[PDF-cell-extractor]='2574\n.' | c4[PDF-cell-extractor]='0167\n.' | c5[PDF-cell-extractor]='3677\n.' | c6[PDF-cell-extractor]='3845\n.' | c7[PDF-cell-extractor]='0520\n.' | c8[PDF-cell-extractor]='11429\n.' | c9[PDF-cell-extractor]='11949\n.' | c10[PDF-cell-extractor]='418\n.'
r11: c0[PDF-cell-extractor]='' | c1[PDF-cell-extractor]='' | c2[PDF-cell-extractor]='' | c3[PDF-cell-extractor]='' | c4[PDF-cell-extractor]='' | c5[PDF-cell-extractor]='' | c6[PDF-cell-extractor]='' | c7[PDF-cell-extractor]='' | c8[PDF-cell-extractor]='' | c9[PDF-cell-extractor]='' | c10[PDF-cell-extractor]=''
r12: c0[PDF-cell-extractor]='Australia*' | c1[PDF-cell-extractor]='1120\n.' | c2[PDF-cell-extractor]='0012\n.' | c3[PDF-cell-extractor]='4259\n.' | c4[PDF-cell-extractor]='0015\n.' | c5[PDF-cell-extractor]='6138\n.' | c6[PDF-cell-extractor]='6154\n.' | c7[PDF-cell-extractor]='0048\n.' | c8[PDF-cell-extractor]='19078\n.' | c9[PDF-cell-extractor]='19126\n.' | c10[PDF-cell-extractor]='261\n.'
r13: c0[PDF-cell-extractor]='Denmark*' | c1[PDF-cell-extractor]='1160\n.' | c2[PDF-cell-extractor]='0010\n.' | c3[PDF-cell-extractor]='3180\n.' | c4[PDF-cell-extractor]='0013\n.' | c5[PDF-cell-extractor]='4747\n.' | c6[PDF-cell-extractor]='4760\n.' | c7[PDF-cell-extractor]='0040\n.' | c8[PDF-cell-extractor]='14754\n.' | c9[PDF-cell-extractor]='14794\n.' | c10[PDF-cell-extractor]='338\n.'
r14: c0[PDF-cell-extractor]='Finland*' | c1[PDF-cell-extractor]='1120\n.' | c2[PDF-cell-extractor]='0010\n.' | c3[PDF-cell-extractor]='4542\n.' | c4[PDF-cell-extractor]='0013\n.' | c5[PDF-cell-extractor]='6548\n.' | c6[PDF-cell-extractor]='6561\n.' | c7[PDF-cell-extractor]='0040\n.' | c8[PDF-cell-extractor]='20350\n.' | c9[PDF-cell-extractor]='20390\n.' | c10[PDF-cell-extractor]='245\n.'
r15: c0[PDF-cell-extractor]='India*' | c1[PDF-cell-extractor]='1430\n.' | c2[PDF-cell-extractor]='0000\n.' | c3[PDF-cell-extractor]='3445\n.' | c4[PDF-cell-extractor]='0000\n.' | c5[PDF-cell-extractor]='6340\n.' | c6[PDF-cell-extractor]='6340\n.' | c7[PDF-cell-extractor]='0000\n.' | c8[PDF-cell-extractor]='19704\n.' | c9[PDF-cell-extractor]='19704\n.' | c10[PDF-cell-extractor]='254\n.'
r16: c0[PDF-cell-extractor]='Indonesia*' | c1[PDF-cell-extractor]='1320\n.' | c2[PDF-cell-extractor]='1900\n.' | c3[PDF-cell-extractor]='2271\n.' | c4[PDF-cell-extractor]='2445\n.' | c5[PDF-cell-extractor]='3858\n.' | c6[PDF-cell-extractor]='6304\n.' | c7[PDF-cell-extractor]='7600\n.' | c8[PDF-cell-extractor]='11992\n.' | c9[PDF-cell-extractor]='19592\n.' | c10[PDF-cell-extractor]='255\n.'
r17: c0[PDF-cell-extractor]='Ireland' | c1[PDF-cell-extractor]='1190\n.' | c2[PDF-cell-extractor]='0020\n.' | c3[PDF-cell-extractor]='1476\n.' | c4[PDF-cell-extractor]='0026\n.' | c5[PDF-cell-extractor]='2261\n.' | c6[PDF-cell-extractor]='2287\n.' | c7[PDF-cell-extractor]='0080\n.' | c8[PDF-cell-extractor]='7027\n.' | c9[PDF-cell-extractor]='7107\n.' | c10[PDF-cell-extractor]='704\n.'
r18: c0[PDF-cell-extractor]='Mexico*' | c1[PDF-cell-extractor]='1120\n.' | c2[PDF-cell-extractor]='0056\n.' | c3[PDF-cell-extractor]='5300\n.' | c4[PDF-cell-extractor]='0072\n.' | c5[PDF-cell-extractor]='7639\n.' | c6[PDF-cell-extractor]='7711\n.' | c7[PDF-cell-extractor]='0224\n.' | c8[PDF-cell-extractor]='23742\n.' | c9[PDF-cell-extractor]='23966\n.' | c10[PDF-cell-extractor]='209\n.'
r19: c0[PDF-cell-extractor]='Netherlands' | c1[PDF-cell-extractor]='1140\n.' | c2[PDF-cell-extractor]='0060\n.' | c3[PDF-cell-extractor]='3445\n.' | c4[PDF-cell-extractor]='0077\n.' | c5[PDF-cell-extractor]='5054\n.' | c6[PDF-cell-extractor]='5131\n.' | c7[PDF-cell-extractor]='0240\n.' | c8[PDF-cell-extractor]='15708\n.' | c9[PDF-cell-extractor]='15948\n.' | c10[PDF-cell-extractor]='314\n.'
r20: c0[PDF-cell-extractor]='Sweden' | c1[PDF-cell-extractor]='1160\n.' | c2[PDF-cell-extractor]='0090\n.' | c3[PDF-cell-extractor]='6019\n.' | c4[PDF-cell-extractor]='0116\n.' | c5[PDF-cell-extractor]='8986\n.' | c6[PDF-cell-extractor]='9101\n.' | c7[PDF-cell-extractor]='0360\n.' | c8[PDF-cell-extractor]='27927\n.' | c9[PDF-cell-extractor]='28287\n.' | c10[PDF-cell-extractor]='177\n.'
---
[ref_id=talukder2026] Pinned-PDF table grid talukder2026:pdf7:table0 (physical page 7); row and column numbers follow PDF cell geometry.
Original parsed table region (verbatim pipe-delimited source extraction; no numeric normalization):
|**Technique**|**On-site Water**|**Off-site Water**|**Carbon**|
|---|---|---|---|
|Workload Scheduling|↓|↓|↓|
|Rainwater Harvesting|↓↓|–|–|
|Dry Cooling|↓↓|↑|↑|




r0: c0[parsed]='**Technique**' | c1[parsed]='**On-site Water**' | c2[parsed]='**Off-site Water**' | c3[parsed]='**Carbon**'
r1: c0[parsed]='Workload Scheduling' | c1[parsed]='↓' | c2[parsed]='↓' | c3[parsed]='↓'
r2: c0[parsed]='Rainwater Harvesting' | c1[parsed]='↓↓' | c2[parsed]='–' | c3[parsed]='–'
r3: c0[parsed]='Dry Cooling' | c1[parsed]='↓↓' | c2[parsed]='↑' | c3[parsed]='↑'

Return STRICT JSON with the following keys, in this order:
- explanation          (1–3 sentences explaining how the context supports the answer AND how you use the answer_unit; or "is_blank")
- answer               (short sentence in natural language)
- answer_value         (string with ONLY the numeric or categorical value in the requested unit, or "is_blank")
- ref_id               (list of document ids from the context used as evidence; or "is_blank")



[ref_id=amazon2023]
(Selective recovery [T_table_header]: amazon2023:sec34:p79, p.34)
Waste and 
Circularity
Around the world, natural resource extraction and 
waste generation have grown significantly. In the 
last six years alone, the global economy consumed 
over half a trillion tons of materials—nearly as 
much as the materials consumed throughout the 
entire 20th century.19 As resources continue to 
be extracted, it is imperative for businesses to 
do all they can to prevent and reduce waste. At 
Amazon, we strive to be a responsible steward 
of our planet’s finite resources. We know that 
contributing to a circular economy will help 
mitigate the effects of climate change, reduce 
biodiversity loss, and alleviate other global 
challenges by decoupling economic activity from 
resource consumption. With this in mind, we are 
working to increase what we resell, reuse, and 
recycle across our business and to reduce what we 
ultimately send to landfills.
Goal
Reduce food waste by 50% across U.S. and Europe 
operations by 203020
75%
Reduction in food waste intensity—a measure of 
food waste as a percentage of total food handled 
by weight—in Europe operations compared to a 
2021 baseline
28%
Reduction in food waste intensity in U.S. 
operations compared to a 2021 baseline
452
Whole Foods Market locations and 62 Amazon 
Fresh stores have active organics diversion 
programs to divert food waste
All final assembly sites worldwide for Echo, Kindle, 
Fire tablet, Fire TV devices, cables, and adapters 
achieved UL’s Zero Waste to Landfill certification 
at Silver or better21
Actions
82%
Of all construction waste from the building of our 
second headquarters in Arlington, Virginia, was 
diverted from landfills
24%
More items were repaired worldwide in 2023 than 
in 2022
All device packaging sites in China achieved  
UL’s Zero Waste to Landfill certification at Silver  
or better
 Nearly 
368M
Items were resold, liquidated, or donated in the 
U.S. and Europe by sellers with Amazon’s help, a 
42% increase compared to 2022
14.6M
AWS hardware components were diverted 
from landfills by being recycled or sold into the 
secondary market for reuse
Where possible, we give inventory an extended life, including by 
repairing or reselling items—and we help our sellers do the same.
34
2023 Amazon Sustainability Report AppendixPeople
Overview Environment Value Chain
Waste and CircularityPackagingCarbon-Free EnergyCarbon Water
[/ref_id=amazon2023]

[ref_id=amazon2023]
(Selective recovery [T_second_doc]: amazon2023:sec8:p11, p.8)
In This Section
8
2023 Amazon Sustainability Report 
Environment
9 Carbon
24 Carbon-Free Energy
29 Packaging 
34 Waste and Circularity
40 Water
At Amazon, we combine data and science with passion and invention 
to drive everything we do. We are committed to and invested in 
sustainability because it’s a win all around—it’s good for the planet, for 
business, for our customers, and for our communities. We set big goals 
and work backward to achieve them. We are working to innovate and 
scale solutions that minimize our emissions, waste, and water usage; 
increase our use of carbon-free energy; and pioneer new approaches for 
packaging, materials, and products..
Wind Wall, a wind farm located in California’s Tehachapi Mountains, generates carbon-free energy to AWS.
AppendixPeople
Overview Environment Value Chain
[/ref_id=amazon2023]

[ref_id=morrison2025]
(Selective recovery [T_off_passage_child_descent]: morrison2025:sec4:p4:s88, p.4)
We follow Li et al. (2023) to calculate water consumed onsite and through power generation:
Consumption = P · P U E · (W U Eonsite + W U Eoffsite) (3)
where WUEonsite is the water usage effectiveness of the data center, dictated by the cooling hardware
used, and WUEoffsite is the water usage effectiveness of the local power provider, dictated by the
precise mixture of sources of power generation, as thermo- and hydro-electric power plants lead to
evaporated water that is lost and will not re-enter circulation in the local environment. As our data center uses an efficient closed-loop cooling system with no evaporative cooling, we
assume a WUEonsite of 0 liters per kWh.
[/ref_id=morrison2025]

JSON Answer:
~~~~~~~~

### q052 — gold và full user message

**Gold answer:** 2.9 kWh

**Gold answer_value / unit:** `2.9` / `kWh`.

**Gold supporting_materials (nguyên văn):**

~~~~~~~~text
Quote: "multimodal tasks such as image captioning and image generation are on the highest end of the spectrum (0.06-2.9 kWh for 1,000 inferences)".
~~~~~~~~

**Gold explanation (nguyên văn):**

~~~~~~~~text
Evidence: quote. Upper bound of the multimodal task range.
~~~~~~~~

**Full user message — request SHA `85261481664772d42fac6da30e4a66f94f9886c709f323dce200b90a29162206`:**

~~~~~~~~text
You will be given a question and context snippets taken from documents.
You must follow these rules:
- Use only the provided context; do not rely on external knowledge.
- If the context does not clearly support an answer, use "is_blank".
- The additional info JSON contains an "answer_unit" field; you MUST interpret what this unit means and explain how you apply it in your reasoning.
- Express answer_value in that unit and do NOT include the unit name in answer_value.
- If the answer is a numeric range, format it as [lower,upper] using the requested unit.

Additional info (JSON): {"answer_unit": "kWh"}

Question: What is the average energy consumption, in kWh per 1,000 inferences, at the very top of the range reported across tasks, which is reached by image generation?

Context:
[ref_id=luccioni2024] Table 2 shows each of the ten tasks that we analyzed as well as the mean energy used across all models for
1,000 inferences and its standard deviation.
---
[ref_id=luccioni2024] Power Hungry Processing ACM FAccT ’24, June 3–6, 2024, Rio de Janeiro, Brazil
Multi-Purpose Models. In addition to the task-specific models listed above, we also selected 8 multi-purpose models
to analyze on different tasks – models that were specifically trained to perform well in various different application
settings. We chose 4 sequence-to-sequence models of different sizes from the Flan-T5 family [8] (base, large, xl and
xxl) and 4 decoder-only models from the BLOOMz family [34]: BLOOMz-560M, BLOOMz-1B, BLOOMz-3B and BLOOMz-7B.
We tested these on a subset of the tasks to allow a comparison of multi-purpose generative models with individual
task-specific systems in terms of their energy consumption and emissions: question answering, text classification and
summarization. We selected these three tasks because we were able to find a set of models that were capable of carrying
them out with a unified model architecture (which wasn’t possible for all tasks, especially ones that involved multiple
modalities.) We prompted these 8 models in a zero-shot setting that was constant across models, e.g. "Summarize the
following text: [text]. Summary:" on the same 1,000 samples as the fine-tuned models, also repeating each experiment
ten times to measure the significance of results.
We ran all of our experiments on a node of 8 NVIDIA A100-SXM4-80GB GPUs hosted on Amazon Web Services, and
used the Code Carbon package [47] to measure both the energy consumed and the carbon emitted during inference 3.
Given that all of our experiments were run in the same compute region (AWS’s us-west-2), which is based in Oregon
and has an average carbon intensity of 297.6 grams of 𝐶𝑂2𝑒𝑞 per kWh4, this means that both the energy consumed
during inference and the carbon emitted are correlated; we will therefore plot one or the other depending on which
aspect of our results we are discussing. While the energy consumed during inference will remain similar for models
deployed on A100 GPUs in other compute regions, the carbon emissions will vary depending on the source of energy
used in the region – it is therefore helpful to report both energy and carbon separately to allow for meaningful
comparisons across regions and hardware. We provide all the code used for our experiments in our GitHub repository,
alongside the logs produced by Code Carbon, which not only provides the total energy consumed but also a more
fine-grained breakdown by hardware component (GPU, CPU and RAM), which can be used to carry out further analyses.
In total, for all of model experimentation and evaluation, we used a total of 754.66 kWh of energy and emitted 178.97 kg
of 𝐶𝑂2𝑒𝑞.
4 RESULTS
We present our results in the subsections below: in Section 4.1, we analyze the range of energy used and carbon emitted
for each task for task-specific models. In Section 4.2, we shift our focus to multi-purpose (i.e. ‘zero-shot‘ models), looking
at the variation between different sizes and architectures of multi-purpose models and the difference in the energy
consumption and emissions between task-specific and multi-purpose models. In Section 4.3, we carry out a comparison
between model training and inference costs for models of different sizes, calculating when parity is reached.
4.1 Task-specific model analysis
We start by analyzing the degree of variability in terms of the energy cost of ML models specifically trained for a variety
of tasks. Table 2 shows each of the ten tasks that we analyzed as well as the mean energy used across all models for
1,000 inferences and its standard deviation. We can see that classification tasks for both images and text are on the
lower end of the spectrum in terms of emissions (ranging between 0.002 and 0.007 kWh for 1,000 inferences), whereas
3While all of our experiments were run on a single GPU, the idle power usage of the other GPUs is also reflected in the numbers that we report in our
results.
4The carbon intensity of an energy grid is measured in 𝐶𝑂2𝑒𝑞, and not in 𝐶𝑂2 specifically, because the different greenhouse gases that are generated
during electricity generation are reduced to a common denominator, that of carbon dioxide, or 𝐶𝑂2. For a more in-depth discussion of how this is done,
see Luccioni and Hernandez-Garcia [2023].
5
---
[ref_id=iea2025] Image generation takes  around 
1.7 Wh per task.
---
[ref_id=iea2025] 46 International Energy Agency | Energy and AI 
Figure 1.16 shows the  GPU energy consumption of different model tasks  under test 
conditions. Text generation using a small language model takes around 0. 3 Wh. Using a 
medium-sized language model consumes around 5 Wh. Image generation takes  around 
1.7 Wh per task. Video generation, however, is two orders of magnitude more energy  
intensive, taking around 115 Wh to generate a short, relatively low-quality video (6 seconds 
in length, at 8 frames per second). To put these numbers into perspective, charging a mobile 
phone or laptop requires around 15 Wh and 60 Wh, respectively. 
Figure 1.17 ⊳ Indicative inference electricity consumption across different 
model types for text generation tasks in experimental conditions 
IEA. CC BY 4.0. 
Model design and model choice have large impacts on electricity intensity 
Notes: LM = language model; MoE  = mixture of experts. Very small LM = SmolLM2 -1.7B-Instruct. Small LM = 
Yi-1.5. Medium-sized LM = Llama 3.3 with 70 billion parameters. Large MOE = Mixtral-8x 22B. Large reasoning 
model = DeepSeek -R1. Only the GPU electricity consumption is shown in this graph as this is the metric for 
which measurement is the most reliable. The large reasoning model electricity consump tion was estimated 
based on the relationship in electricity consumption observed between DeepSeek and a language model of 
the same size for a specific sample of prompts (O'Donnell, 2025). 
However, it is also important to note that AI models come in many different sizes and set -
ups. Larger models tend to perform better in terms of accuracy and quality. However, they 
also consume much more energy. To explore the importance  of model size and set -up for 
energy consumption, we performed the same text generation task on several different 
language models. The very small language model tested ha d 1.7 billion parameters and 
consumed 0.1  Wh for the task. The medium -sized language model tested ha d around 
40 times more parameters and used more than 40 times more electricity to perform the task 
(around 4 Wh). The MoE model tested had two-and-a-half times more parameters than the 
medium-sized language model but consumed only around 45% more electricity on the task. 
We also estimated a large reasoning model (DeepSeek- R1, see Box 1.2 ). As noted above, 
reasoning models “think” more when developing their responses, using inference -time 
scaling to give better answers on reasoning -intensive problems like maths and coding. 
 2
 4
 6
 8
 10
Very small LM Small LM Medium-sized LM Large
MoE
Large reasoning
model
Wh
IEA. CC BY 4.0.
---
[ref_id=luccioni2024] Mean and standard deviation of energy per 1,000 queries for the ten tasks examined in our analysis.
---
[ref_id=luccioni2024] ACM FAccT ’24, June 3–6, 2024, Rio de Janeiro, Brazil Luccioni et al
generative tasks such as text generation and summarization use, on average, over 10 times more energy for the same
number of inferences (around 0.05 kWh for 1,000 inferences), and multimodal tasks such as image captioning and image
generation are on the highest end of the spectrum (0.06-2.9 kWh for 1,000 inferences). Text-based tasks are, all things
considered, more energy-efficient than image-based tasks, with image classification requiring less energy (median
of 0.0068 kWh for 1,000 inferences) than image generation (1.35 kWh) and, conversely, text generation (0.042 KwH)
requiring more than text classification (0.0023 kWh). For comparison, charging the average smartphone requires 0.022
kWh of energy [51], which means that the most efficient text generation model uses as much energy as 9% of a full
smartphone charge for 1,000 inferences, whereas the least efficient image generation model uses as much energy as
522 smartphone charges (11.49 kWh), or around half a charge per image generation 5, although there is also a large
variation between image generation models, depending on the size of image that they generate.
inference energy (kWh)
task mean std
text classification 0.002 0.001
extractive QA 0.003 0.001
masked language modeling 0.003 0.001
token classification 0.004 0.002
image classification 0.007 0.001
object detection 0.038 0.02
text generation 0.047 0.03
summarization 0.049 0.01
image captioning 0.063 0.02
image generation 2.907 3.31
Table 2. Mean and standard deviation of energy per 1,000 queries for the ten tasks examined in our analysis.
We can also observe that there is a large variation in the amount of energy used, from the least energy-intensive
task, text classification, with mean consumption of 0.002 KwH per 1,000 inferences, to the most energy-intensive one,
image generation, whose mean consumption is 2.9kWh. This means that the different models examined in our study
can vary by a factor of over 1450 in terms of the energy required to perform the same number of inferences. Intuitively,
this is coherent given the decision space that different types of models have - from a binary classification task such as
sentiment analysis (which can only output, for instance, a 0 for negative sentiment and a 1 for positive) to an entire
vocabulary for text generation and summarization models. The length of text generated also impacts energy usage: on
average, text generation uses 15 times more energy than masked language modeling, which makes sense given that the
masked language modeling task only generates a single token, whereas in our setup the text generation task generates
10 new tokens for each input text, with the length of the input text rising as new tokens are generated, since each
sequence of tokens gets fed back into the model to generate subsequent tokens. Finally, for image-based tasks, the level
of abstraction is lower and the decision space is larger given that they generate raw pixels as opposed to tokens for text,
making image-based tasks more energy intensive than text based ones, e.g. image classification uses over 3 times more
energy than text classification (0.007 vs. 0.002 kWh) and image generation uses, on average, over 60 times more energy
than text generation (0.047 vs. 2.9 kWh).
5Before January 2024, the EPA website estimated a smartphone charge to consume 0.012 kWh of energy, which was the number used for comparisons in
an earlier version of this study.
6
---
[ref_id=luccioni2024] 0.002 kWh) and image generation uses, on average, over 60 times more energy
than text generation (0.047 vs.
---
[ref_id=chen2025grid] Reference [65] compares inference energy consumption across
a wide range of tasks and shows that image generation is
among the most energy-intensive, whereas simpler tasks, such
as text classification, consume significantly less electricity.
---
[ref_id=chen2025grid] 7
derscoring the need to enhance its efficiency. For example, ref-
erence [61] introduced GreenTrainer, an adaptive fine-tuning
algorithm that strategically selects which model parameters to
update. This method reduces fine-tuning workload by up to
64% without significant accuracy loss, highlighting the poten-
tial to make fine-tuning more energy-efficient [61]. Reference
[62] analyzes the trade-offs between energy consumption and
model performance, showing that fine-tuning smaller models
such as T5-base, BART-base, or LLaMA3-8B can achieve
competitive results while significantly reducing energy usage.
4) Inference Stage: Inference is the process of executing a
well-trained AI model to generate outputs in response to user
inputs. On a per-query basis, it is the least electricity-intensive
stage of the AI model lifecycle. Nevertheless, as inference
is performed continuously at scale, often serving millions or
billions of requests, its cumulative electricity consumption can
exceed that of training. According to [63], compared to 40%
for training, inference represents about 60% of total AI energy
usage at Google, owing to the billion-user services that rely on
AI. Recent estimates suggest inference can account for up to
90% of a model’s total lifecycle energy use [26]. The electric-
ity consumption for a single AI inference query varies widely
depending on the model size and architecture, prompt length,
and task complexity [26]. Compared to a traditional Google
search, which consumes about 0.3 Wh [64], a recent study
[26] estimates that GPT-o3 consumes 39.2 Wh, DeepSeek-
R1 33.6 Wh, and GPT-4.5 30.5 Wh for processing a long
prompt query, whereas GPT-4.1 Nano requires only 0.45 Wh.
Reference [65] compares inference energy consumption across
a wide range of tasks and shows that image generation is
among the most energy-intensive, whereas simpler tasks, such
as text classification, consume significantly less electricity.
Unlike the sustained, high load profile of model training,
inference workloads are characterized by significant variabil-
ity. This is driven by fluctuating user requests, diverse query
complexities, and the unpredictable nature of real-time inter-
actions, resulting in short, intense bursts of computing load.
As a result, typical electricity use patterns in the inference
stage include: (i) low average demand per query but high
total demand over time due to continuous operation; (ii)
bursty and unpredictable spikes from user activity and varying
task complexity; and (iii) strong diurnal patterns, with peak
usage during business or social activity hours. Supporting
such dynamic loads necessitates scalable and flexible IT and
power infrastructure capable of rapidly adjusting resources
to provide fast response and maintain operational reliability.
Energy efficiency can be improved at both the hardware and
software levels. Specialized low-power accelerators such as
FPGAs and ASICs [66] can reduce energy consumption, while
techniques like model quantization, pruning, and knowledge
distillation further enhance performance [67], [68]. Emerging
architectures such as retrieval augmented generation (RAG)
[69] introduce additional complexity by combining model
inference with large-scale data retrieval processes. Despite the
exponential growth in model parameters, the associated energy
cost of inference has been shown to grow sub-linearly, sug-
gesting that efficiency gains can partially offset the demands
of larger architectures [70].
Fig. 3. Illustration of the patterns of AI computing load (represented by
GPU power) during training, fine-tuning, and inference stages. (The data are
derived from [16]; refer to Figures 9, 13, 15 and Table III in [16] for detailed
data and experimental settings.)
C. Summary and Discussion
AI computing load is highly energy-intensive, with each
stage of the workflow contributing differently to the total
electricity consumption. According to [14], the inference stage
represents a dominant share of approximately 60% of the
energy footprint, while training accounts for 30%, and model
preparation and fine-tuning make up the remaining 10%.
Moreover, these stages exhibit distinct load patterns. Figure
3 illustrates the typical time-varying electric computing load
(measured by GPU power) patterns across different stages of
the AI workflow, excluding the data preparation stage due to its
typically dispersed energy usage. The electricity load estimates
for each stage are derived from [16], where the tasks were
executed using GPT-2. Additional experimental details are
available in [16]. As shown in Figure 3, all stages exhibit an
initial rapid ramp-up phase, during which power consumption
rises sharply from a low (near-zero) value to a high operational
level. In the training stage, power remains consistently high,
characterized by intermittent large rapid load fluctuations,
along with persistent high-frequency, small-scale variations,
the magnitude of which depends on the underlying hardware
and training algorithms [16]. The fine-tuning stage begins
with pronounced high-frequency, large-magnitude fluctuations,
which gradually decrease in frequency over time; however,
moderate fluctuations continue throughout the process. In con-
trast, the inference stage operates over much shorter durations
and exhibits highly variable short bursts of power demand,
driven by the stochastic nature of real-time inference requests.
This diversity in load profiles underscores the critical need for
advanced AI data center designs, grid integration strategies,
and power-aware workload scheduling approaches that balance
performance, sustainability, and system reliability.
IV. GRID IMPACTS AND EMERGING CHALLENGES OF AI
DATA CENTERS
The rapid expansion of large-scale AI data centers is im-
posing unprecedented demands on electric power grids. With
immense electricity consumption subject to large and fast
fluctuations, these facilities introduce emerging impacts and
operational challenges for power grids. This section analyzes
these challenges across three interrelated timescales, including
long-term planning and interconnection, short-term operation
---
[ref_id=luccioni2024] We can also observe that there is a large variation in the amount of energy used, from the least energy-intensive
task, text classification, with mean consumption of 0.002 KwH per 1,000 inferences, to the most energy-intensive one,
image generation, whose mean consumption is 2.9kWh.
---
[ref_id=santos2022] 1: Energy consumption in Inference per image for Classiﬁcation Models
Table 2 shows the energy consumption, estimated carbon emission and also the duration
time for the inference process.
---
[ref_id=santos2022] Understanding the Energy Consumption of HPC Scale Artiﬁcial Intelligence 9
VGG-16 had the highest energy consumption among the evaluated models, but it did not
offer better accuracy. It is even lower than MobileNet-V2, even though its parameters
are approximately 30 times more.
MobileNet-V2Inception-V3Inception-V4
Inception-ResNet-V2
ResNet-V2-50ResNet-V2-152
VGG-16
Classification Models
0.0000
0.0005
0.0010
0.0015
0.0020
0.0025
0.0030Energy Consumption (kWh)
Energy Consumption in inference for classification
accuracy
71.0
71.9
77.5
78.0
78.5
80.0
81.0
Fig. 1: Energy consumption in Inference per image for Classiﬁcation Models
Table 2 shows the energy consumption, estimated carbon emission and also the duration
time for the inference process. We separately run the inference process on the same
dataset with training. Usually, this is not the case when we run on the same dataset.
However, it works to simulate the real-life process, and this result still contributes to
the conclusion in comparing the energy consumption when we use trained models.
Comeback with training, Table 3 gives the detailed energy consumption scores. From
Figure 2, 3, the complexity of the models explains that InceptionResNet-V2, with twice
as many parameters for the model as Inception-V3, and Inception-V4, has the high-
est energy consumption level. Likewise, the training time for Inception-ResNet-V2 is
the biggest among the three models mentioned above. The same goes for ResNet-152,
---
[ref_id=luccioni2024] Page 6
---
[ref_id=zhang2026] We compute total energy over
the full 50-inference run (multi-second duration) and report
per-inference averages.
---
[ref_id=zhang2026] 512MB RAM, 530 gCO2/kWh—average scenario), and Node-
Green (0.4 CPU, 512MB RAM, 380 gCO2/kWh—low-carbon
scenario).
The carbon intensity range (380–620 gCO2/kWh) reflects
realistic spatial variations across regional grids [14]. Code-
Carbon operates on the host in machine mode, measuring
total host power via RAPL (CPU) and nvidia-smi (GPU).
Node-level energy values are estimated by apportioning host
energy proportionally based on Docker cgroup resource quotas
(--cpus, --memory); this is an accounting method, not
direct per-container measurement.
2) Dataset: We used the ImageNet ILSVRC2012 valida-
tion set [31] for inference evaluation. Input images were
preprocessed to 224×224 pixels with standard normalization
(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]). We
randomly sampled 50 images per experiment to simulate real-
istic edge inference workloads with varied input complexity.
3) Test Models: We evaluated three lightweight CNN ar-
chitectures commonly deployed in edge environments: Mo-
bileNetV2 [32] (3.5M parameters), MobileNetV4 [33] (3.8M
parameters), and EfficientNet-B0 [34] (5.3M parameters).
These models represent the spectrum of efficient architectures
suitable for resource-constrained edge devices.
4) Baselines: We compared CarbonEdge against several
baselines. The Monolithic approach performs single-node in-
ference without partitioning. AMP4EC [10] represents our
prior distributed inference framework without carbon aware-
ness. CarbonEdge was evaluated in three modes: Performance
mode (wC = 0.05), Balanced mode (wC = 0.30), and Green
mode (wC = 0.50).
Each configuration was evaluated over 50 inference
iterations with batch size 1. We measured inference
latency (ms), throughput (req/s), energy (kWh), and
carbon emissions (gCO2) using CodeCarbon [24] with
measure_power_secs=1. We compute total energy over
the full 50-inference run (multi-second duration) and report
per-inference averages. Each experiment was repeated three
times; 95% confidence intervals were below 15% of mean
values.
B. Carbon Footprint Analysis
In general, our evaluation reveals three key findings.
CarbonEdge-Green achieves significant carbon reduction
(14.8%–32.2%) compared to monolithic execution while main-
taining comparable latency. The carbon-aware scheduling ef-
fectively routes tasks to nodes with lower carbon intensity
scenarios. The framework generalizes across different model
architectures. These findings establish the viability of carbon-
aware scheduling for sustainable edge AI.
Table II presents the detailed carbon emission results for
MobileNetV2 across different configurations, serving as the
primary benchmark for evaluating scheduling mode effective-
ness.
The results demonstrate that CarbonEdge-Green achieves
a 22.9% reduction in carbon emissions compared to the
TABLE II
CARBON FOOTPRINT COMPARISON (MOBILENETV2)
Configuration Latency Throughput Carbon Reduction
(ms) (req/s) (gCO2/inf) vs Mono (%)
Monolithic 254.85 3.93 0.0053 -
AMP4EC 277.22 3.62 0.0056 -6.7%
CE-Performance 271.38 3.69 0.0067 -26.7%
CE-Balanced 271.11 3.70 0.0066 -24.7%
CE-Green 272.02 3.68 0.0041 +22.9%
255 260 265 270 275
Inference Latency (ms)
160
180
200
220
240Carbon Efficiency (inferences/gCO2)
Performance vs Carbon Efficiency Trade-off
Monolithic
Amp4Ec
Carbonedge Performance
Carbonedge Green
Carbonedge Balanced
Fig. 2. Trade-off between inference latency and carbon efficiency.
CarbonEdge-Green achieves the highest carbon efficiency (245.8 inf/gCO2)
with minimal latency impact.
monolithic baseline. This reduction is achieved by preferen-
tially routing inference tasks to nodes configured with lower
carbon intensity (380 gCO2/kWh vs. 530 gCO2/kWh average).
This result falls within the range reported by recent carbon-
aware scheduling work: Rajashekar et al. [16] report up to 35%
reduction for LLM inference, while prior work reports up to
24% energy savings in DRL-based schedulers (summarized
in [17]).
Notably, Performance and Balanced modes show increased
carbon emissions because they prioritize high-performance
nodes configured with higher carbon intensity. This trade-
off illustrates the importance of carbon-aware scheduling for
sustainable edge AI.
C. Performance-Carbon Trade-off
Figure 2 illustrates the relationship between inference la-
tency and carbon efficiency across scheduling modes, reveal-
ing that carbon reduction can be achieved with minimal latency
impact.
The results reveal several key findings. Regarding carbon
efficiency, CarbonEdge-Green achieves 245.8 inferences per
gram of CO2, compared to 189.5 for monolithic execution—
a 1.30× improvement. In terms of latency, all CarbonEdge
modes maintain comparable response times (approximately
271ms), with less than 7% overhead compared to monolithic
execution. The trade-off analysis shows that Performance
mode sacrifices carbon efficiency (149.6 inf/gCO2) for optimal
---
[ref_id=fu2024] Each infer-
ence was executed 5 times, and the average energy consumption was recorded as the ground truth.
---
[ref_id=fu2024] Table 2: The configuration of GPUs used for LLM inferences.
GPU max throughput (TOPs/s) memory network power node area tech FP32 FP16 INT8 (GB/s) (GB/s) (W ) size (mm2) (nm)
T4 8.1 65 130 320 64 70 4 545 12
L4 121 242 485 300 64 72 4 294 5
A100 312 624 1248 2039 600 400 4 826 7
H100 989 1979 3958 3350 900 700 4 814 5
Focused data sampling. Instead of employing random sampling, we propose a focused energy data
sampling strategy, as outlined in Algorithm 1, to identify the most influential data points within the
space of LLM architectural, inference, and hardware configurations that significantly affect predic-
tion accuracy. Our approach deliberately omits rarely encountered configurations, such as an LLM
with a hidden size of 32 or an inference request generating 16K tokens. Instead, our method itera-
tively samples additional data around points with high prediction errors. In line 8 of Algorithm 1, we
initially select A = 50K data points from the combined space of LLM architecture A, inference I,
and hardware H configurations. We curated A using 17 state-of-the-art LLMs, adjusting parameters
such as head count, layer count, intermediate size, quantization bitwidth, and hidden size. Inference
configurations (I) were derived from public LLM inference request traces (Microsoft, 2024), while
four GPU configurations (as detailed in Table 2) were considered for H. Our experimental setup is
further explained in Section 5.1. To assess the quality of the sampled data, we train a GNN-based
predictor and construct a test dataset (lines 9-11), incorporating 20% of the newly sampled data in
each iteration. We then perform fine-grained sampling on data points with significant regression
errors (lines 1-7). For each data point, we randomly sample B = 100 data points within a range
of ±C from their original values in A × I × H, where C varies for different configurations. For
instance, C = 10 for input prompt length, C = 1 for generated token count, and C = 1 for layer
number. This iterative process continues until the energy predictor’s accuracy reaches the desired
target (lines 12-18).
5 EVALUATION
5.1 EXPERIMENTAL METHODOLOGY
Dataset construction. We developed an energy dataset to evaluate the performance of various
energy prediction methods, selecting six LLM series: Bloom (Bloom-560m, Bloom-1b1, Bloom-
1b7, Bloom-3b, Bloom-7b1) (BigScience, 2023), Gemma (Gemma-2b, Gemma-7b) (Team et al.,
2024a), Gemma2 (Gemma2-2b, Gemma2-9b, Gemma2-27b) (Team et al., 2024b), Qwen2 (Qwen2-
0.5b, Qwen2-1.5b, Qwen2-7b, Qwen2-72b) (Yang et al., 2024), Llama3.1 (Llama3.1-8b, Llama3.1-
70b) (Meta, 2024), and Mixtral (Mixtral-8×7b) (Jiang et al., 2024). The LLM architectural design
space was explored by varying parameters such as quantization bitwidth, hidden size, intermediate
size, head count, and layer count. Public Azure LLM serving traces (Microsoft, 2024) were used to
generate inference requests, encompassing two distinct traces: one for chat (19,336 entries) and the
other for code completion (8,199 entries), for LLMCO2. We sampled inference configurations by
adjusting input prompt lengths and generated token numbers, ensuring batch sizes remained under
two. We adopted random sampling to generate inference requests with different input prompt lengths
and generated token numbers for our baseline schemes. LLM inferences were executed using the
GPU configurations detailed in Table 2, with the number of GPUs per inference ranging from the
minimum required to a maximum of four, regardless of each hardware configuration’s total GPU
capacity. For the training dataset, we considered L4, A100, and H100 GPUs, while all four GPU
configurations were included in the test dataset.
Measurement and implementation. We used the Nvidia Management Library (NVML) (NVIDIA,
2024) to measure the energy consumption of LLM inferences on the target GPUs. Each infer-
ence was executed 5 times, and the average energy consumption was recorded as the ground truth.
LLMCO2 consists of two graph convolution layers and two linear layers. LLMCO2 was developed
using the PyG package (Team, 2024) and trained on a Tesla L4 GPU. The model training used the
Adam optimizer, with a learning rate of 0.001 and a batch size of 512.
Evaluation metrics. We evaluated prediction accuracy using the Mean Absolute Percentage Error
(MAPE) and Error Bound Accuracy (EBA(δ)). MAPE quantifies the average absolute percentage
7
---
[ref_id=santos2022] Figure 1 presents the energy consumption in the inference process per image for classi-
ﬁcation, which shows us the amount of energy it will cost each time we input one more
image into the trained relative model.
---
[ref_id=santos2022] 8 Carastan-Santos and Pham
– MobileNet-V2: Depth wise Separable Convolution which dramatically reduces the
complexity cost and model size of the network.
– Inception-V3: Factorizing Convolutions, which reduces the number of connection-
s/parameters without decreasing network efﬁciency, helps realize computational
efﬁciency and fewer parameters.
– Inception-V4: A more uniform, simpliﬁed architecture and more inception modules
than Inception-v3. It uses asymmetric ﬁlters.
– Inception-ResNet-V2: Use a part of Inception-V4 and replace connection by resid-
ual links.
– ResNet-V2-50: It introduces skip connection (or shortcut connection) to ﬁt the in-
put from the previous layer to the next layer without any modiﬁcation of the input.
This version has 50 layers and uses residual links.
– ResNet-V2-152: Same idea with ResNet-V2-50, but this one has the maximum
number of layers 152. ResNet is the Winner of ILSVRC 2015 in image classiﬁca-
tion, detection, and localization, as well as Winner of MS COCO 2015 detection,
and segmentation.
– VGG-16: by using 3 × 3 ﬁlters uniformly, VGG-16 reduces the number of weight
parameters in the model signiﬁcantly. It helps in reducing the complexity of com-
puting.
We describe the results in inference belonging to each type of model. Additionally, the
rectangle’s color shows the reported accuracy on ImageNet for each of the evaluated
models12.
Figure 1 presents the energy consumption in the inference process per image for classi-
ﬁcation, which shows us the amount of energy it will cost each time we input one more
image into the trained relative model. The small number of parameters and the simple
model structure are the main contributors to MobileNet-V2 having the lowest power
level. However, this entails that it also has almost the lowest accuracy. The increase in
the number of parameters increased the power consumption of Inception-V4 compared
to Inception-V3.
With double the parameters, InceptionResNet-V2 offers 3% better accuracy than Inception-
V3 and 1% in Inception-V4. However, it has an energy consumption of approximately
the same as Inception-V4 or even lower. It can also be remarked that the relationship be-
tween model complexity and energy levels cannot be linear. Because if this happens, the
energy consumption of InceptionResNet-V2 will probably double with the correspond-
ing increase in the number of parameters. This result contributes to the hypothesis that
the number of parameters of the model does not seem to be the only factor determining
the energy consumption. The DNN model’s structure also signiﬁcantly inﬂuences the
energy it consumes.
12 https://ai-benchmark.com/tests.html
---
[ref_id=rubei2025] Finally, the measurements calculated on the inference
without any customization are strictly related to the particular
task that we decided to study, thus code generation or text
summarization might require different energy resources.
---
[ref_id=rubei2025] [39] conduct a controlled experiment in which code generated
by CodeLlama is compared with the human one considering
different languages, i.e., C++, Java, and Python, tested on a
dedicated platform. The results show that explicitly asking to
generate energy-efficient code results in an equal or worse
energy efficiency. In our work, we focus on reducing energy
consumption of Llama by customizing the prompt and using
a dedicated GPU.
Prompt customization: Fagadau et al. [40] explored the
influence of eight prompt features on Copilot’s code outputs,
analyzing 124,800 prompts designed to implement 200 Java
methods. The findings indicate that prompts including concise
method summaries and examples lead to higher accuracy in
generated code while additional details as boundary cases
have a negative impact. Reynolds and McDonell [41] ex-
plored example-free strategies in prompt engineering, aiming
to enhance results by refining prompt structure. In particular,
they embody analogies and synonyms during task specifica-
tion and limit undesired outputs with negative prompting. Li
et al. [42] investigate prompt modifications using metamorphic
testing. Using Copilot as baseline model, code fragments are
injected in the prompts instead of natural language. Then,
semantic mutations are introducted to modify the prompts.
Similar to our approach, Wang et al. [28] proposes prompt
tuning, a novel PET executed during the fine-tuning process.
This technique involves the soft prompting in which task-
related knowledge are tagged using virtual tokens instead of
using fixed annotation, i.e., hard prompting. The empirical
evaluation conducted on CodeBERT and CodeT5 shows that
prompt tuning consistently outperforms fine-tuning in three
code-related tasks, i.e., defect prediction, code summarization,
and code translation. Compared to those works, we introduce
explanations in prompts to reduce the energy consumption of
Llama 3 model in code generation task.
VI. THREATS TO VALIDITY
This section discusses threats that may hamper the results
of our study and corresponding mitigation strategies.
Internal validity concerns factors that may impact the
measurements, i.e., noise interference, background processes,
and voltage fluctuations. To mitigate these issues, all the
experiments have been conducted in an isolated Linux-based
system without parallel or background tasks running on the
GPU. In addition, we repeated each experiment five times and
a 10-second pause between each query execution to prevent
potential performance degradation and statistical anomalies,
thus increasing the reliability of measurements.
Threats to external validity are related to the generalizability
of the performed experiments, i.e., the obtained results in terms
of energy consumption and accuracy may vary considering
different tasks and LLMs. Concerning the data, we employed
CodeXGLUE, a well-known dataset exploited in several stud-
ies. We were forced to cap our dataset to 1,000 snippets, since
the time needed to test one snippet has been evaluated to 900
seconds. Finally, the measurements calculated on the inference
without any customization are strictly related to the particular
task that we decided to study, thus code generation or text
summarization might require different energy resources. We
mitigated this threat focusing on the effects of the customiza-
tion.
VII. CONCLUSION AND FUTURE WORK
Motivated by the increasing carbon emissions of LLMs, we
proposed a preliminary investigation on the effects of prompt
customizations on Llama 3 model for the specific task of code
completion. Our results show that augmenting prompts with
dedicated custom tags and explanations succeed in reducing
the energy consumption yet preserving adequate accuracy.
In particular, with the best configuration, zero-shot reduced
the consumption of about 7%, whereas one-shot and few-
shots decreased their consumption of about 99% and 83%,
respectively. For future work, we plan to extend the study
to additional LLMs and code-related tasks. In addition, we
will investigate advanced techniques, e.g., retrieval augmented
generation (RAG) or fine-tuning, to further reduce the carbon
emissions of LLMs. Finally, we plan to investigate the effects
of custom prompts in different software engineering tasks.
ACKNOWLEDGMENTS
This work has been partially supported by the EMELIOT
national research project, which has been funded by the MUR
under the PRIN 2020 program grant n. 2020W3A5FY, the
European Union–NextGenerationEU through the Italian Min-
istry of University and Research, Projects PRIN 2022 PNRR
“FRINGE: context-aware FaiRness engineerING in complex
software systEms” grant n. P2022553SL, and the Italian
“PRIN 2022” project “TRex-SE: Trustworthy Recommenders
for Software Engineers,” grant n. 2022LKJWHC.
REFERENCES
[1] R. Verdecchia, P. Lago, C. Ebert et al., “Green it and green software,”
IEEE Software, vol. 38, no. 6, pp. 7–15, 2021.
[2] S. Georgiou, M. Kechagia, and D. Spinellis, “Analyzing programming
languages’ energy consumption: An empirical study,” in Proceedings of
the 21st Pan-Hellenic Conference on Informatics, 2017, pp. 1–6.
[3] C. Calero and M. Piattini, Eds., Green in Software Engineering.
Cham: Springer International Publishing, 2015. [Online]. Available:
https://link.springer.com/10.1007/978-3-319-08581-4
[4] A. Guldner, R. Bender, C. Calero et al., “Development and evaluation
of a reference measurement model for assessing the resource
and energy efficiency of software products and components—green
software measurement model (gsmm),” Future Generation Computer
Systems, vol. 155, pp. 402–418, 2024. [Online]. Available: https:
//www.sciencedirect.com/science/article/pii/S0167739X24000384
[5] PowerAPI, “pyrapl: A python library for measuring energy
consumption,” 2023, accessed: 2024-03-05. [Online]. Available:
https://github.com/powerapi-ng/pyRAPL/tree/master
[6] A. Noureddine, “Powerjoular and joularjx: Multi-platform software
power monitoring tools,” in 18th International Conference on Intelligent
Environments (IE2022), Biarritz, France, Jun 2022.
[7] J. Mancebo, C. Calero, F. Garcia et al., “Feetings: Framework
for energy efficiency testing to improve environmental goal of the
software,” Sustainable Computing: Informatics and Systems, vol. 30,
p. 100558, 2021. [Online]. Available: https://www.sciencedirect.com/
science/article/pii/S2210537921000494
[8] E. Strubell, A. Ganesh, and A. McCallum, “Energy and policy
considerations for modern deep learning research,” Proceedings of
the AAAI Conference on Artificial Intelligence, vol. 34, no. 09,
pp. 13 693–13 696, Apr. 2020. [Online]. Available: https://ojs.aaai.org/
index.php/AAAI/article/view/7123
---
[ref_id=rubei2025] In its report, we focus on the value of gpu energy
which calculates the energy consumed during in the inference,
expressed in kWh.
---
[ref_id=rubei2025] Listing 2: Fragment of a prompt including custom tags.
1 {
2 "role": "user",
3 "content" :"<code> package com.lmax.disruptor.
support; import java.util.concurrent.
ThreadFactory; </code> <incomplete> public
final </incomplete>"
4 }
C2 - use of custom tags with explanation: We embed the
meaning of the custom tags in the prompt as shown in
Listing 3.
Listing 3: Fragment of a prompt including custom tags expla-
nation.
1 {
2 "role": "user",
3 "content" :"The code to analyze is marked by
the <code> tag and the line to be
completed is marked by the <incomplete>
tag. <code> package com.lmax.disruptor.
support; import java.util.concurrent.
ThreadFactory;</code><incomplete> public
final </incomplete>"
4 }
C3 - custom prompt explained in the system: Differently from
configuration C2, the explanation of custom tags is given in
the system role part of the input prompt as shown in Listing
4.
Listing 4: Example of a zero-shot prompt including the defi-
nition of custom tags.
1 {
2 "role": "system",
3 "content" : "You are an AI assistant
specialized in code completion for Java.
Your task is to complete the provided Java
code segment with one line. Give only the
code completion. The code to analyze is
marked by the <code> tag and the line to
be completed is marked by the <incomplete>
tag.",
4 },{
5 "role": "user",
6 "content": "<code> package com.lmax.disruptor.
support; import java.util.concurrent.
ThreadFactory;</code><incomplete> public
final </incomplete>"
7 }
C4 - no system definition: With this configuration, we want to
assess the effect of the complete absence of the system role
definition. Therefore, we provide only the incomplete input
snippet and a task definition directly in the prompt without
any customization as illustrated in Listing 5.
Listing 5: Fragment of a prompt including custom tags.
1{
2"role": "system",
3"content" : "",
4},{
5"role": "user",
6"content" :"Hi, complete the following snippet
adding one line please: package com.lmax.
disruptor.support; import java.util.
concurrent.ThreadFactory; public final"
7}
The process ends with the generation of three different arti-
facts, i.e., questions, answers, and measurements. A question
is a copy of the query given to the LLM and it is stored
for subsequent analysis. The measurement is the outcome of
the Llama 3 process monitored by CodeCarbon to solve the
code completion task. Meanwhile, an answer is just a sequence
of Java statements to complete the input snippet. In some
cases, the LLM answer is verbose. Therefore, we can notice
a sequence of several lines of code.
C. Metrics
Concerning the metrics, we rely on CodeCarbon predefined
format4 to avoid any bias in the comparison. Since our study
focuses on the energy effects on the GPU, we rely on the
gpu energy value to support the evaluation.
During our investigation, we evaluate the effects of prompt-
ing techniques and customization of the prompts. Therefore,
we employ the following metrics:
➤ Energy Consumption: This metric quantifies the energy
consumed during the inference phase of Llama excluding the
model loading. We rely on the calculation provided by Code-
Carbon. In its report, we focus on the value of gpu energy
which calculates the energy consumed during in the inference,
expressed in kWh. To reduce biases related to unprecise mon-
itoring, we repeated the tests 5 times, calculating eventually
the average.
➤ Execution Time: The execution time calculates the du-
ration needed by Llama 3 to perform the inference. The
monitoring is limited only on the inference phase, excluding
the model loading time. The time is excerpted from the
CodeCarbon report similarly for the energy value.
➤ Edit Distance: The edit distance metric calculates how
similar the proposed answer is to the ground truth, by counting
the number of characters that need to be substituted, inserted,
or deleted to transform an input string into a target one. We
used the nltk edit distance, which implements the well-known
Levenshtein Distance [32].
➤ Exact Match The exact match metric measures whether
the answer of the LLM has an edit distance of 0, meaning
that the ground truth and answer are the same. Since LLMs
are generally verbose, we fixed the exact match threshold to
edit distance less or equal to 2. The rationale is that Llama
produces the results by adding several random characters
to the answer, e.g. extra spaces, single and double quotes,
semicolons.
D. Execution process
The experiments have been performed by considering the
settings shown in Table I. In particular, we tested 1,000 random
4https://mlco2.github.io/codecarbon/output.html
---
[ref_id=luccioni2024] For comparison, charging the average smartphone requires 0.022
kWh of energy [51], which means that the most efficient text generation model uses as much energy as 9% of a full
smartphone charge for 1,000 inferences, whereas the least efficient image generation model uses as much energy as
522 smartphone charges (11.49 kWh), or around half a charge per image generation 5, although there is also a large
variation between image generation models, depending on the size of image that they generate.
---
[ref_id=caravaca2025] Understanding and accurately quantifying
inference energy consumption is therefore essential.
---
[ref_id=caravaca2025] 1
From Prompts to Power: Measuring the Energy
Footprint of LLM Inference
Francisco Caravaca∗, ´Angel Cuevas∗†, Rub´en Cuevas∗ † ‡
∗Universidad Carlos III de Madrid †Hiili S.L. ‡UC3M-Santander Big Data Institute
Abstract—The rapid expansion of Large Language Models
(LLMs) has introduced unprecedented energy demands, extend-
ing beyond training to large-scale inference workloads that often
dominate total lifecycle consumption. Deploying these models
requires energy-intensive GPU infrastructure, and in some cases
has even prompted plans to power data centers with nuclear
energy. Despite this growing relevance, systematic analyses of
inference energy consumption remain limited. In this work, we
present a large-scale measurement-based study comprising over
32,500 measurements across 21 GPU configurations and 155
model architectures, from small open-source models to frontier
systems. Using the vLLM inference engine, we quantify energy
usage at the prompt level and identify how architectural and
operational factors shape energy demand. Building on these
insights, we develop a predictive model that accurately estimates
inference energy consumption across unseen architectures and
hardware, and implement it as a browser extension to raise
awareness of the environmental impact of generative AI.
Index Terms—Large language models, Energy measurement,
Sustainability, Predictive models, Carbon Footprint
I. INTRODUCTION
Generative Artificial Intelligence (AI) has profoundly re-
shaped the landscape of modern technology and research,
driving advances across science, industry, and everyday life.
At the core of this transformation lies the Transformer ar-
chitecture [69], a foundational innovation that redefined how
machines process and generate language. By introducing the
concept of self-attention and enabling large-scale paralleliza-
tion, Transformers overcame the limitations of earlier recurrent
and convolutional models, unlocking new levels of scalability
and efficiency. This breakthrough paved the way for the devel-
opment of Large Language Models (LLMs), which have since
achieved remarkable performance across an expanding range
of tasks. Beyond natural language understanding and genera-
tion, LLMs now demonstrate strong capabilities in specialized
domains such as code synthesis [22], text classification [79],
and mathematical reasoning [36], illustrating their growing
versatility and impact.
However, the rapid expansion of model size and deployment
scale has introduced significant operational challenges. Be-
yond the computational cost of training and storage, practical
concerns such as inference latency, model serving efficiency,
and overall sustainability have become increasingly pressing
for both AI researchers and industry practitioners. Among
these issues, energy consumption has emerged as a particularly
critical factor due to its direct environmental and economic
implications. Large-scale AI facilities are highly dependent on
stable and continuous power supplies, and the growing energy
demands of modern LLM deployments have even sparked
discussions of using nuclear energy. For instance, companies
like Amazon and Google have announced plans to employ
Small Modular Reactors (SMRs) to power portions of their
data centers [60, 50]. This trend highlights the unprecedented
influence that LLMs now exert on global energy consumption.
While most discussions have traditionally focused on the
energy required for model training, we argue that inference
deserves greater attention. In practice, inference can account
for up to 90% of the total energy consumed over a model’s
lifecycle [6, 71, 75]. Understanding and accurately quantifying
inference energy consumption is therefore essential. Existing
research in this area remains limited: many studies examine
only a narrow set of models, fail to consider variations in
architectural characteristics, or overlook the differences be-
tween GPU types and multi-node deployments. As a result,
substantial gaps persist in our understanding of the energy
footprint of real-world LLM deployment. Addressing these
gaps requires large-scale, systematic measurements across
diverse hardware configurations and model architectures.
In this work, we present a comprehensive study comprising
more than 32,500 measurements across nearly one million
prompts. Our evaluation covers 21 distinct GPU configurations
and 155 model architectures, including some of the largest
open-source models such as Llama 3.1 405B and DeepSeek
V3/R1 (685B), thus we cover an unprecedented range of
models. All experiments were conducted in cloud-based en-
vironments using the state-of-the-art inference engine vLLM,
thereby closely mirroring real-world LLM serving conditions.
This setup enables us to measure the energy consumption of
individual prompts with high granularity.
To this end, we adopt a fine-grained approach to analyzing
how architectural factors affect energy usage. Specifically,
we estimate the energy consumed per prompt, accounting
for the fact that prompts are often processed in batches.
This allows us to model consumption at the prompt level
while also incorporating prompt-specific characteristics, such
as input and output length, which strongly influence energy
demand. In addition to these factors, energy consumption
is also influenced by the underlying hardware and specific
architectural details of the deployed model.
Finally, we introduce a predictive model that accurately
estimates inference energy consumption across a wide range
of architectures, including those not seen during training. Our
results demonstrate that the model generalizes effectively, pro-
viding a practical tool for anticipating the energy requirements
of future LLM deployments and supporting informed design
arXiv:2511.05597v1  [cs.AI]  5 Nov 2025
---
[ref_id=inoue2019] We then deﬁne the average energy eﬃciency η of the system as
η := λ
λ
E[B]
∞∑
b=1
Pr(B = b)c[b]
, (18)
i.e., the mean number of inference jobs processed with unit energy.
---
[ref_id=inoue2019] In steady state, the server processes λ/E[B] batches per unit time with energy consumption∑∞
b=1 Pr(B = b)c[b] on average. We then deﬁne the average energy eﬃciency η of the system as
η := λ
λ
E[B]
∞∑
b=1
Pr(B = b)c[b]
, (18)
i.e., the mean number of inference jobs processed with unit energy. Under Assumption 2, (18) is
rewritten as
η = 1 β + c0/E[B]. (19)
In what follows, we show that the energy eﬃciency η is non-decreasing with respect to the arrival
rate λ. To establish this monotonicity result for η, we need an additional assumption on the batch
processing time distribution H [b](x) (b = 1, 2,...):
Deﬁnition 1 ([23, Eq. (1.A.1)]). Let X and Y denote non-negative random variables. X is said to
be smaller than Y in the usual stochastic order if and only if
Pr(X >x) ≤ Pr(Y >x), for all x≥ 0.
Remark 2 ([23, Eq. (1.A.7)]). X ≤st Y holds if and only if
E[φ(X)] ≤ E[φ(Y )],
for any non-decreasing function φ(x) (x ≥ 0) provided the expectations exist. In particular, X ≤st
Y ⇒ E[X] ≤ E[Y ].
Assumption 3. H [b] ≤st H [b′] holds for any b≤b′.
Although Assumption 3 is a strong assumption on the batch processing time distribution, it is
reduced to the condition about only their the mean value in several probability distributions, as
shown in the following example:
Example 1. In the following cases, we have E[H [b]] ≤ E[H [b′]] ⇒H [b] ≤st H [b′] (cf. Remark 2):
(a) H [b] (b = 1, 2,...) follows an exponential distribution, i.e.,
Pr(H [b] >x) = e−x/E[H [b]], x≥ 0.
(b) H [b] (b = 1, 2,...) follows a gamma distribution with a ﬁxed coeﬃcient of variation c, i.e.,
Pr(H [b] >x) = 1 − γ(1/c2,x/(c2E[H [b]]) Γ(1/c2) , x≥ 0.
where Γ(x) and γ(x,y) denotes the gamma function and the lower incomplete gamma function.
(c) H [b] (b = 1, 2,...) takes a constant value, i.e.,
Pr(H [b] >x) = 1 {E[H [b]]>x}, x≥ 0.
Let B⟨λ⟩ and η⟨λ⟩ (λ > 0) denote the stationary batch size and the energy eﬃciency represented
as functions of the arrival rate λ.
8
---
[ref_id=chung2025] How much energy does a model
consume during inference?
---
[ref_id=chung2025] arXiv:2505.06371v1  [cs.LG]  9 May 2025
The ML.ENERGY Benchmark: Toward Automated
Inference Energy Measurement and Optimization
Jae-Won Chung Jiachen Liu Jeff J. Ma Ruofan Wu
Oh Jun Kweon Yuxuan Xia Zhiyu Wu Mosharaf Chowdhury
University of Michigan
Abstract
As the adoption of Generative AI in real-world services grow explosively, energy
has emerged as a critical bottleneck resource. However, energy remains a metric
that is often overlooked, under-explored, or poorly understood in the context of
building ML systems. We present the ML.ENERGY Benchmark, a benchmark
suite and tool for measuring inference energy consumption under realistic service
environments, and the corresponding ML.ENERGY Leaderboard, which have
served as a valuable resource for those hoping to understand and optimize the
energy consumption of their generative AI services. In this paper, we explain four
key design principles for benchmarking ML energy we have acquired over time,
and then describe how they are implemented in the ML.ENERGY Benchmark.
We then highlight results from the latest iteration of the benchmark, including
energy measurements of 40 widely used model architectures across 6 different
tasks, case studies of how ML design choices impact energy consumption, and
how automated optimization recommendations can lead to significant (sometimes
more than 40%) energy savings without changing what is being computed by the
model. The ML.ENERGY Benchmark is open-source and can be easily extended
to various customized models and application scenarios.
1 Introduction
Generative AI models have rapidly transitioned from research prototypes to real-world services such
as ChatGPT [48], Character AI [4], Sora [49], and Midjourney [45]. However, exponential growth
rarely continues without facing scaling bottlenecks; currently for generative AI, one of the most
crucial bottlenecks is the energy bottleneck [3, 13, 14, 43, 44, 46]. That is, even with fleets of latest
GPUs and exploding demand for ML compute, getting access to the energy necessary to power these
systems is becoming increasingly costly, slow, and sometimes impossible. This particularly impacts
serving real-world services as ML inference reportedly accounts for 80–90% of the total compute
demand [10, 27, 50, 51]. Left unaddressed, the energy bottleneck will not only hinder AI research and
development progress [26], but also lead to energy being either squeezed out of existing electricity
grids and impacting availability and price [3], or generated from power sources like fossil fuels [29].
However, despite its growing importance, energy remains a secondary consideration compared to
traditional optimization objectives like time and accuracy [57]. How much energy does a model
consume during inference? What is the right way for energy measurement and accounting during
execution, let alone optimization? To bridge this gap, we launched the ML.ENERGY Leaderboard,1
the first inference energy leaderboard for modern generative AI models to the best of our knowledge.
The Leaderboard has been gradually expanding in multiple dimensions to now include (1) 40 different
generative AI model architectures across a wide range of tasks – including LLM [64] chat and
1https://ml.energy/leaderboard
Preprint. Under review.
---
[ref_id=luccioni2024] This means that the different models examined in our study
can vary by a factor of over 1450 in terms of the energy required to perform the same number of inferences.
---
[ref_id=iea2025]  An image generation model could generate around 55 trillion images with around
100 TWh of input.
---
[ref_id=iea2025] 48 International Energy Agency | Energy and AI 
Box 1.3 ⊳ A bag of heuristics to go from tasks to TWh 
Humans use heuristics (rules -of-thumb) as important tools in our reasoning processes. 
There is some evidence that AI models do too. Heuristics can be useful, but care need s 
to be taken to ensure that they are not overly simplified and are applied in the right 
situation. Here we use heuristics to understand the relationship between electricity 
demand from data centres and their potential output. 
Looking ahead, electricity demand from data centres, driven in particular by AI, is 
projected to grow by several hundred TWh (see Chapter 2). This box tries to answer the 
question: how much  inference demand for generative AI would it take to consume 
100 TWh of electricity?  For reference, in 2023 , the largest four hyperscalers (Google, 
Amazon, Meta and Microsoft) had a combined data centre electricity consumption in the 
order of 90 TWh. 
 A large language model, with optimised implementation, could generate more than
4 250 trillion words of output with 100 TWh of input.  For comparison,  this is
equivalent to around 110 million copies of the Encyclopaedia Britannica.
 An image generation model could generate around 55 trillion images with around
100 TWh of input.
 A video generation model could generate in the order of 950 million hours of videos 
with 100 TWh of input. To put this in perspective, Netflix viewers streamed around
94 billion hours of content in the second half of 2024.
These numbers provide rough orders of magnitude of the scale of generative AI outputs 
that could be produced with 100 TWh of electricity input.  They highlight that this scale 
of generative- AI driven electricity demand is plausible once multimodal outputs are 
stacked together (text, image, video). These estimates should be seen as rough 
approximations, because real-world model implementations may be more efficient than 
the experimental conditions  that were used  for this report. On the other hand, 
commercial models also tend to be more powerful and therefore possibly more energy 
intensive than the open-source models we tested in this report. 
IEA. CC BY 4.0.
---
[ref_id=zschache2025] (2023) highlighted
the substantial energy demands of LLM inference but did not explore the relationship
between energy consumption and task-specific performance.
---
[ref_id=zschache2025] AI development (Kaack et al.; Luccioni et al., 2025). By systematically evaluating
inference efficiency and runtime across architectures and hardware settings, we con-
tribute to the ongoing discourse on AI’s environmental impact and provide actionable
guidelines for optimizing NLP applications for both performance and sustainability.
2 Previous research
Research on the environmental impact of machine learning (ML) has primarily focused
on the energy consumption and carbon emissions produced during the training phase of
large-scale models. Most famously, Strubell et al. (2019) quantify the carbon footprint
of NLP models, revealing that the training of a single large-scale transformer model
can emit as much carbon as five cars over their entire lifetimes (their measurements
include thousands of hyperparameter tuning jobs, which makes it difficult to disen-
tangle model-inherent efficiency from experimental setup). This seminal work spurred
further investigations into the environmental costs of training neural networks, includ-
ing large language models (Patterson et al., 2021; Luccioni and Hernandez-Garcia,
2023; Patterson et al., 2022).
While training remains a significant contributor to energy consumption, recent
studies have begun to focus on the inference phase. Samsi et al. (2023) highlighted
the substantial energy demands of LLM inference but did not explore the relationship
between energy consumption and task-specific performance. Liu et al. (2022) under-
score the importance of evaluating NLP models not just on efficiency metrics but also
on accuracy by introducing the Efficient Language Understanding Evaluation (ELUE)
benchmark. ELUE aims to establish a Pareto frontier that balances performance and
efficiency. It includes various language understanding tasks, facilitating fair and com-
prehensive comparisons among models. However, the framework adopts number of
parameters and FLOPs as the metrics for model efficiency, disregarding hardware
specific factors. Similarly, Chien et al. (2023) estimate the energy consumption associ-
ated with the inference phase of generative AI applications based on the output word
count and several assumptions about the application such as the number of FLOPS
per inference and the sampling rate.
In contrast, we promote energy-efficient NLP models by the direct measurement
of the power consumed during inference. Hence, our work follows the approach of the
SustaiNLP 2020 shared task (Wang and Wolf, 2020). SustaiNLP demonstrated that
substantial energy savings are achievable with minimal performance loss. While this
study was limited to the performance of a couple of small language models on a single
benchmark, we extend these efforts to a greater number of partially very large models
deployed to a practical inference scenario.
This makes our study very similar to the one by Alizadeh et al. (2025), who inves-
tigated the trade-offs between accuracy and energy consumption when deploying large
language models (LLMs) for software development tasks. Besides the finding that
larger LLMs with higher energy consumption do not always yield significantly bet-
ter accuracy, the authors demonstrated that architectural factors, such as feedforward
layer size and transformer block count, directly correlate with energy usage.
3
---
[ref_id=zschache2025] Their study systematically com-
pared the energy costs of 88 models across 10 tasks and 30 datasets, including both
smaller task-specific and larger multi-purpose models.
---
[ref_id=zschache2025] Finally, Luccioni et al. (2024) provide one of the most comprehensive analyses
of energy consumption during ML model inference. Their study systematically com-
pared the energy costs of 88 models across 10 tasks and 30 datasets, including both
smaller task-specific and larger multi-purpose models. They found that the larger
models are orders of magnitude more energy-intensive than smaller task-specific ones,
especially for tasks involving text and image generation. Furthermore, their research
underscores the variability in energy consumption across tasks and model architec-
tures. The authors advocate for increased transparency and sustainable deployment
practices, emphasizing that the environmental costs of deploying large, multi-purpose
AI systems must be carefully weighed against their utility.
3 Data and methods
Our experiments are inspired by an occasionally occurring use case in public admin-
istration: the management of objections that are submitted by the population. Due
to a potentially very large amount of submissions, an automatic preprocessing of the
objections is of high value. One of the possible steps of an automated workflow is to
categorize each submission for optimal forwarding to the responsible department.
The data of our study originates from the process of selecting a repository site
for high-level radioactive waste in Germany. During the first phase, sub-areas were
identified and discussed in a process called FKTG (Fachkonferenz Teilgebiete). The
statements from the population were categorized, processed and published as the
FKTG-dataset (https://beteiligung.bge.de/index.php). The text of the submission is
given by the column ‘Beitrag’ (input). The column ‘Themenkomplex’ (topic) contains
the category of the text.
We scraped the dataset from the website and restricted it to entries for which the
topic occurs at least 10 times. The remaining 378 entries were split into half: 189
entries for training and 189 entries for testing. This unusual 50:50 split was done so
that the test set should be sufficiently representative by containing enough examples
of each of the 14 categories. Each of the following experiments was repeated 10 times
with different train-test-splits. To increase comparability, every experiment was run
with the same 10 train-test-splits.
An experiment run consists of a training phase and a testing phase. Since large
language models have been argued to be applicable to text categorization without
training (zero-shot), we omit the training phase for these models and apply LLMs
without fine-tuning. We report the energy consumption and accuracy only for the test
phase as averages over all runs.
3.1 Traditional models
Besides LLMs, we initially run the experiments with lightweight NLP models that we
call traditional because they have been used for categorization tasks long before LLMs
existed. Specifically, we use a linear model (logistic regression) and a gradient boosting
algorithm (xgboost). Logistic regression is a simple, interpretable model that estimates
the probability of a class based on a linear combination of input features. XGBoost
4
---
[ref_id=husom2024] Our raw data consists of power usage
over time, which we aggregate to calculate the energy con-
sumption for each inference process as outlined in Section 3.
---
[ref_id=husom2024] 5
TABLE 4: Hardware used in the data collection.
Machine CPU Memory GPU GPU memory
Server AMD EPYC 7643 48-Core Processor 528GB NVIDIA RTX A5000 24GB
Workstation Intel Xeon W-2223 8-core @ 3.6GHz 128GB NVIDIA RTX A2000 12GB
Laptop 1 Intel i5 11th Gen 12-core @ 2.4GHz 16GB None None
Laptop 2 Intel i7 10th Gen 12-core @ 2.7GHz 32GB NVIDIA Quadro RTX 4000 8GB
TABLE 5: Overview of the energy consumption dataset.
ID Prompt dataset Model Model size Hardware No. of prompts Average energy consumption per response (kWh) Average response token length
1 code-feedback codellama 7b laptop1 5347 1.85e-04 403.63
2 code-feedback codellama 7b laptop2 3572 2.46e-04 518.40
3 code-feedback codellama 7b workstation 1000 2.73e-04 685.06
4 code-feedback codellama 70b workstation 1000 3.33e-03 342.64
5 alpaca gemma 2b laptop1 5347 1.85e-04 401.64
6 alpaca gemma 2b laptop2 5101 4.70e-05 181.52
7 alpaca gemma 2b workstation 1000 3.84e-05 184.30
8 code-feedback gemma 2b laptop2 5008 7.33e-05 303.98
9 code-feedback gemma 2b workstation 1000 6.60e-05 324.14
10 alpaca gemma 7b laptop2 5099 9.81e-05 160.60
11 alpaca gemma 7b workstation 1000 8.05e-05 164.90
12 code-feedback gemma 7b laptop2 3405 2.00e-04 332.62
13 code-feedback gemma 7b workstation 1000 1.65e-04 339.21
14 alpaca llama3 8b laptop2 5101 1.34e-04 255.20
15 alpaca llama3 70b server 1026 2.26e-03 251.46
16 alpaca phi 2b laptop2 674 3.22e-05 221.63
17 alpaca phi 2b workstation 1000 3.15e-05 136.98
18 alpaca qwen2 7b laptop2 821 1.22e-04 300.70
19 alpaca qwen2 7b workstation 1000 1.11e-04 97.99
20 alpaca qwen2 72b workstation 1000 2.25e-03 210.82
Table 2 summarizes the energy dataset collected by
MELODI across multiple hardware setups and LLMs under
diverse operational conditions. Each sample includes the
prompt and response, prompt/response token counts, API
timestamp, time-series power traces for the LLM process
and Scaphandre during monitoring, and the aggregated
inference energy consumption.
4.2 Experiments Setup
Data Preparation. Our raw data consists of power usage
over time, which we aggregate to calculate the energy con-
sumption for each inference process as outlined in Section 3.
These aggregated values are compiled into distinct energy
consumption datasets, categorized by the specific hardware,
model, and prompt dataset utilized during the inference.
Statistical Analysis. Our analysis of the energy con-
sumption datasets focuses on two metrics: energy per token
and energy per response. Energy consumption per token is
crucial as it evaluates resource use across different inference
setups regardless of text volume. Meanwhile, energy per
response is beneficial for estimating resource usage relative
to the input prompt. We conduct statistical analyses on these
metrics to compare across model types, sizes, hardware
setups, and the specific prompt datasets used during infer-
ence, providing a comprehensive view of energy dynamics.
Visualization. We employ box plots to visualize the dis-
tribution of energy consumption for each model and hard-
ware. The box plots depict the median energy consumption
as a red line, the interquartile range (IQR) with the main box,
and extend to 1.5 times the IQR with whiskers, providing a
clear summary of variability and central tendency.
Interpretation. We interpret results through a compara-
tive analysis of energy consumption across different scenar-
ios. The relationship between prompt complexity and en-
ergy consumption is assessed using the Pearson correlation
coefficient, which ranges from 0 to 1 to indicate variable
correlation. Additionally, predictive models for energy con-
sumption are evaluated using the R2 score.
4.3 Results
4.3.1 RQ1 (energy consumption of LLM inference across
different setups)
To address RQ1, we performed a comparative analysis
of energy consumption across various LLMs operating on
different hardware (see Figures 3 and 4).
Model Size. Figures 3a and 4 categorize energy con-
sumption per token by the model utilized for infer-
ence. Notably, the largest models (codellama-70b with
Code-Feedback, qwen2-72b and llama3-70b with
Alpaca) exhibit energy usage approximately 100 times
greater than their smallest counterparts (codellama-7b
with Code-Feedback, qwen2-7b and llama3-8b with
Alpaca). Additionally, the larger models (gemma-7b with
both Alpaca and Code-Feedback) show an energy con-
sumption that is roughly ten times higher than their smaller
versions (gemma-2b with Alpaca and Code-Feedback).
Hardware. Figure 3b organizes results by the hard-
ware. Energy consumption is noticeably higher for the
laptops than the workstation. Laptop 1 (CPU-only) shows
similar energy usage when operating different models
(codellama-7b with Code-Feedback and gemma-2b
with Alpaca), suggesting inefficiencies in CPU-based pro-
cessing for LLM tasks since we would expect a significant
difference when running a 2b model vs a 7b model. Com-
parisons between the workstation and Laptop 2, despite the
former’s more robust GPU (12GB vs. 8GB), reveal roughly
equivalent energy usage, underscoring potential disparities
in hardware efficiency.
Model. In energy assessments of different models of
the same size (codellama-7b with Code-Feedback vs.
gemma-7b with Code-Feedback) run on the worksta-
tion and Laptop 2, gemma-7b displayed higher energy
consumption than codellama-7b. This observation sug-
gests that codellama-7b is a slightly more energy-efficient
model than gemma-7b. phi-2b shows comparable energy
consumption per token to the gemma-2b of similar size but
has a slightly higher consumption on the workstation.
---
[ref_id=ebert2024] However, to calculate the overall
energy consumption for inferences, the total number of inferences
would need to be available as well.
---
[ref_id=ebert2024] AI, Climate, and Regulation: From Data Centers to the AI Act Conference’17, July 2017, Washington, DC, USA
Recital 109). Hence, there is a palpable incentive for companies to
avoid provider status.
Concerning HRAI systems, pursuant to Art. 25(1), deployers can
become providers if they market an existing HRAI system under
their name or trademark, substantially modify an HRAI system, or
change the intended purpose of a non-high-risk AI system such
that it falls under one of the high-risk sectors (e.g., employment;
life- or health insurance; education). Specifically, if a deployer uses
a GPAI system, such as ChatGPT, in a high-risk setting, for example,
by harnessing it for resume screening in hiring, they automatically
assume the responsibilities of a provider of an HRAI system (Art.
25(1)(c)).
An existing HRAI system can be altered. If the modification is
substantial, the modifying entity becomes a new provider (Article
25(1)(b)). It is unclear, however, what precisely constitutes a "sub-
stantial modification" that would trigger provider status for the
modifying entity. A formal interpretation suggests that any change
to the model could be deemed substantial, based on Art. 3(23), which
defines substantial modification as any unplanned change affect-
ing compliance or intended purpose. On the other hand, a—more
convincing—material interpretation would claim that provider sta-
tus should only apply if the modification increases the model’s
risk in a nonnegligible way. This aligns with the AI Act’s focus on
risk mitigation and also the language in Article 3(23) according to
which any significant modification must affect compliance with the
high-risk rules of the Act (or change the purpose).
For GPAI models, Recitals 97, 109, and 111 suggest that any
entity performing even minimal fine-tuning of a GPAI model is
automatically classified as the provider of a new model, including
all associated responsibilities [4]. For minor modifications this is
disproportionate, even if Recital 109 states that obligations are
limited to the fine-tuning itself [4]. A solution could be an analogy
with Article 25(1)(b) so that provider status would only be triggered
by a substantial modification made through fine-tuning, rather than
any minor changes [4].
This is particularly important for SMEs using powerful mod-
els (GPAI models with systemic risk): if they become providers,
they need to comply with the much more stringent obligations in
Article 55 concerning evaluation and risk management, including
environmental risk.
5.2 Legislative History and Intent
In the original Commission proposal of April 2021, the AI Act only
included minimal references to environmental effects, mostly as a
potential benefit to climate change mitigation (see above, 2.), and
in the section on voluntary commitments [63]. The General Ap-
proach adopted by the Council in December 2022 continued this
narrow framing. However, the momentum changed, particularly
with the position of the European Parliament (EP), published in
June 2023. The suggested EP sustainability amendments to the AI
Act introduce environmental principles for AI development, prefer-
ential funding for eco-friendly AI, mandatory energy and resource
consumption reporting, sustainability risk assessments (SIAs) for
foundation models, and Commission-led guidance on environmen-
tal impact measurement and review [33]. During the final trilogue
negotiations, several of these amendments were dropped (e.g., the
principle; explicit SIAs). However, simultaneously, the impact of
fundamental rights was strengthened, and environmental protec-
tion listed as one such right that must be considered in a range of
provisions [33, 63]. This is supported by the mention of environ-
mental protection as a key policy goal of the AI Act in Article 1
and Recitals 1, 2 and 8.
5.3 Transparency
The first climate-related obligation in the AI Act concerns trans-
parency and reporting, however not with respect to data centers,
but concerning providers of high-risk and GPAI models [4]. Yet,
the rules come with significant ambiguities and loopholes. In the
following, we detail the six most important ones.
1) For high-risk AI systems, pursuant to Article 11(1) providers
must document the computational resources utilized during the
development, training, testing, and validation stages, as outlined in
Annex IV(2) which does, however, not include the energy consump-
tion directly [4]. This omission hinders the capacity to evaluate and
compare the environmental impact of such systems accurately. As
a result, the environmental footprint must be estimated indirectly
based on the recorded computational resources.
2) The AI Act requires providers of general-purpose AI models
to meet transparency obligations. Article 53(1)(a) mandates that
providers maintain up-to-date technical documentation, including
the details outlined in Annex XI. This annex requires the reporting
of energy consumption, whether known or estimated, while esti-
mates may be based on the computational resources used. However,
this requirement exhibits a significant gap as it only covers the
energy used during the model’s development phase, but leaves out
the inference phase [4]. Recent research has shown that energy con-
sumption during inference often exceeds that of the development
phase very significantly over time [55, 79].
To bridge this gap, we propose an alternative interpretation,
based on the information provided to downstream actors (see also
[4]). As a result of the AI Act, providers must supply downstream
developers and relevant authorities with technical information on
how to incorporate GPAI models into AI systems (Articles 53(1)(a)
and (b), together with Annex XI and Annex XII). While energy
consumption is not explicitly referenced in these provisions, they
could reasonably be understood to include details about the com-
putational resources required for inference because downstream
providers need this information to properly allocate resources, e.g.,
purchasing computing power for operating the model. As a side-
effect, this information could be used to calculate energy consump-
tion for individual inferences. However, to calculate the overall
energy consumption for inferences, the total number of inferences
would need to be available as well. While the typical energy costs of
inferences should therefore be mandatorily disclosed by providers,
deployers should be compelled to divulge information on the num-
ber of inferences, as well, e.g., on an aggregate monthly level.
3) Open-source (OS) GPAI models are largely excluded from
transparency requirements unless they present a systemic risk,
as outlined in Articles 2(12) and 53(2) [4]. The idea is that OS
models, by definition, already disclose certain types of informa-
tion. Hence, Recital 102 lists information on parameters, including
weights, model architecture, and model usage as a prerequisite for
---
[ref_id=pronk2025] However, most recent research
in inference has been limited in collecting energy consumption
in the lab conditions [1], [3].
---
[ref_id=pronk2025] Benchmarking Energy Efficiency of Large
Language Models Using vLLM
1st Kalle Pronk
Allumni Master Applied IT
Fontys University of Applied Sciences
Eindhoven, The Netherlands
kallepronk@proton.me
2nd Qin Zhao
Sustainable Data & AI Group
Fontys University of Applied Sciences
Eindhoven, The Netherlands
q.zhao@fontys.nl
Abstract—The prevalence of Large Language Models (LLMs)
is having an growing impact on the climate due to the substan-
tial energy required for their deployment and use. To create
awareness for developers who are implementing LLMs in their
products, there is a strong need to collect more information
about the energy efficiency of LLMs. While existing research
has evaluated the energy efficiency of various models, these
benchmarks often fall short of representing realistic production
scenarios. In this paper, we introduce the LLM Efficiency
Benchmark, designed to simulate real-world usage conditions.
Our benchmark utilizes vLLM, a high-throughput, production-
ready LLM serving backend that optimizes model performance
and efficiency. We examine how factors such as model size,
architecture, and concurrent request volume affect inference
energy efficiency. Our findings demonstrate that it is possible to
create energy efficiency benchmarks that better reflect practical
deployment conditions, providing valuable insights for developers
aiming to build more sustainable AI systems.
Index Terms—vLLM, Carbon Emissions, Inference, Large
Language Model, LLM, Pythia, HuggingFace, Energy Efficiency
I. INTRODUCTION
Large Language Models (LLMs) have seen a significant rise
in popularity in recent years. They are increasingly integrated
into everyday applications, such as Google’s AI-generated
summaries for search results, OpenAI’s GPT-4o, and the
growing adoption of AI agents across various platforms. The
industry’s pursuit of more accurate and capable models has
led to a dramatic increase in the size of LLMs. This trend
is evident in the evolution of OpenAI’s GPT series. GPT-1
contained 117 million parameters, while GPT-3, released just
three years later, scaled up to 175 billion parameters. GPT-4
is estimated to exceed one trillion parameters, highlighting the
exponential growth in model complexity.
As models grow in size, their energy consumption increases
accordingly. The widespread adoption of LLMs has led to a
significant rise in energy usage and associated CO2 emissions,
raising concerns about their environmental impact.
Energy consumption and carbon emission both from the
training of LLMs, as well as from the inference have gained
attention in academia [1], [2]. However, most recent research
in inference has been limited in collecting energy consumption
in the lab conditions [1], [3]. By simulating models in settings
that do not adapt up-to-date tooling, that do not reflect how
modern LLM services serve text generation and other appli-
cation.
We introduce the LLM Efficiency Benchmark, designed to
evaluate LLMs under realistic conditions that reflect modern
serving environments. This benchmark leverages vLLM [4], a
high-performance LLM backend optimized for handling large
volumes of requests. vLLM improves model throughput by
optimizing memory management and GPU utilization, making
it well-suited for simulating production-level workloads.
The remainder of this paper is organized as follows: Section
II reviews related work. Section III outlines the design of the
benchmark along with the hardware and software configura-
tions used in our experiments. In Section IV, we present our
results, analyzing how LLM energy efficiency varies across
different scenarios. Section V discusses how our findings
relate to prior research and offers recommendations for future
efforts in developing realistic benchmarks. Finally, Section VI
concludes the paper.
II. RELATED WORK
AI models have taken a exponential leap in complexity
ever since Alex-Net came out in 2012 [5]. The increased
complexity of AI models are often a product of trying to
achieve more accuracy. Less attention has been directed at
the carbon offset of these models. This section will discuss
how carbon offset estimations can be made based on en-
ergy consumption, how computer energy consumption can
be measured, what earlier researches have measured Large
Language Model power consumption, and how vLLM serves
as an efficient LLM serving backend.
A. Carbon Offset
An AI model’s carbon offset can be estimated by measur-
ing its power consumption and multiplying it with its local
power grid’s carbon intensity. This can be location and time
dependent, as power grids can have different power sources
such as solar, hydro, wind, coal or gas power stations. Another
factor necessary to estimate the carbon offset of AI models is
its Power Usage Effectiveness (PUE). This coefficient accounts
for the extra infrastructure power draw from the data center or
other location the model is being run on [6]. Carbon offset can
best be represented with CO2eq. This measures the effect of
arXiv:2509.08867v1  [cs.SE]  10 Sep 2025
---
[ref_id=caravaca2025] 4
These measurements focus on the total energy consumed
throughout the entire inference process.
---
[ref_id=caravaca2025] 4
These measurements focus on the total energy consumed
throughout the entire inference process. As such, we do not
analyze token generation speed or break down the energy
consumption by individual phases of inference. Specifically,
we do not measure the energy used during the prefill and
decode phases separately. Our reasoning is based on the
continuous batching mechanism used by vLLM, where a query
can enter the prefill stage while another is in the decode stage.
However, by designing specific scenarios, we can still gain
insight into each phase: when using inputs with many tokens
and few outputs, we primarily capture the energy usage of
the prefill stage; conversely, when using minimal input and
generating many output tokens, we effectively capture the
energy consumption of the decode phase.
C. LLM Selection
In this paper, we aimed for a comprehensive selection of
LLMs to support the development of a generalist model that
performs reliably across diverse architectures. We focused on
state-of-the-art open-source models, prioritizing popularity and
coverage across different model sizes. This process resulted in
a set of 55 root LLMs, listed in Annex A.
To further investigate how specific architectural factors, such
as the number of layers, affect energy consumption, we created
additional model variants by systematically modifying one
characteristic at a time. This allowed us to (i) analyze the
impact of individual features on energy usage and (ii) refine
our estimation model to better capture architectural effects.
Through this procedure, the total number of evaluated models
increased to 155.
D. Experiment design
For each selected LLM, we performed measurements across
a grid of input and output token sizes, enabling us to capture
their interaction effects. These measurements were conducted
for both single prompts and batched prompts, with all prompts
in a batch configured to the same input and output lengths to
ensure accurate per-prompt comparisons.
The grid was limited to token values below 1,000, following
Perez-Ramirez et al. [56], who showed that publicly available
datasets of open-ended instructions, problem-solving tasks,
and code generation rarely exceed 1,000 tokens—even at the
99th percentile. Similar patterns were observed for average re-
sponse lengths. We therefore consider this threshold sufficient
to capture the majority of common LLM usage scenarios.
This setup does not cover all possible use cases. To address
this, we conducted additional inference experiments using a
broader range of batch sizes with a reduced token grid. Since
some applications require longer context windows, we also
included experiments with input lengths extending to tens of
thousands of tokens, allowing us to capture such scenarios
more accurately. These complementary tests provide a broader
view of LLM behavior.
We further repeated measurements across different GPU
configurations, specifically NVIDIA V100, T4, L4, A100, and
H100. These GPUs vary in capabilities, memory, bandwidth,
and computational power (TFLOPs). Incorporating this di-
versity enables us to model LLM energy consumption while
accounting for the impact of underlying hardware.
E. Elements to Evaluate
Based on our experimental design, we aim to examine
several features and factors that may influence energy con-
sumption.
1) Content length: Includes both input and output tokens.
The amount of text processed or generated can have a
significant impact.
2) Batch size: Refers to the number of samples processed
simultaneously, which can affect efficiency and resource
usage.
3) Architectural details: Covers model size as well as more
specific aspects such as the number of layers, hidden
dimensions, and other structural properties.
4) Quantized models: Models that use reduced precision
representations to lower computational demands.
5) Hardware differences: Considers the impact of using
different types of GPUs, as well as the effect of scaling
the number of devices.
IV. DATA EXPLORATION AND VARIABLES
EXPLAINABILITY
In this section, we explore some of the metrics of the dataset
we have collected, which already gives an idea on how the
architecture of these models and the selected hardware defines
how these models consume energy.
We have made more than 32,500 different measurements
which accounts for almost one million prompts, using 21
different GPU configurations, with a total of 149 different
models.
A. Content length: Input and Output Tokens
Due to the transformers’ nature, it is clear that the amount
of tokens generated will determine the energy consumed, i.e.,
the inferring process is repeated for each token. However, also
having longer prompts fed into the transformer means that
bigger matrix operations need to be performed.
In Figure 1, we show how input and output tokens affect
the GPU’s energy consumption per prompt across nine models
using an NVIDIA A100 80GB accelerator. The results reveal
two key points: (i) both input tokens (Tinput) and output tokens
(Tout) contribute to energy consumption in a linear or near-
linear manner, and (ii) output tokens have a much stronger
impact than input tokens. Although the figure presents only
nine models, the same patterns are observed across all other
models we evaluated.
Using the model facebook/opt-30b as a reference, we
observe that a prompt P with 100 input and 100 output tokens,
denoted as P1(100Tinput, 100Tout), consumes approximately
0.0137 Wh of energy. When the prompt length increases
to 900 input tokens while maintaining 100 output tokens
(P2(900Tinput, 100Tout)), the energy consumption rises to
0.08 Wh. Conversely, with a short input and a much longer
---
[ref_id=luccioni2024] We present these numbers, alongside the average energy consumption
per inference, in Table 5.
---
[ref_id=luccioni2024] ACM FAccT ’24, June 3–6, 2024, Rio de Janeiro, Brazil Luccioni et al
choices to deploy these models for different tasks and applying them in different scenarios. We further discuss our
results and further avenues of research in the next and final section.
4.3 Comparing model training and inference costs
An important trade-off for many AI practitioners and policy-makers is determining when exactly model inference costs
reach parity with model training (and fine-tuning) - i.e. when does the deployment of models use as much energy as
their initial training? This comparison is often hard to make because it requires the total energy cost of all steps of the
ML model life cycle, which is very rarely available. Of the models that we examined in our study, neither the BLOOMz
nor the Flan-T5 families of models reported the total energy used nor carbon emitted during their training in the papers
describing the models. However, given that the BLOOMz models are fine-tuned versions of the original BLOOM family
of models [56], we can base ourselves on the logs provided by the authors of the BLOOM carbon footprint estimation
paper [31]. We can add to these numbers the energy cost of fine-tuning each model, which we were able to estimate
based on the training logs provided by the authors of the BLOOMz paper [34], although we were lacking the necessary
information to infer the carbon footprint 6. We present these numbers, alongside the average energy consumption
per inference, in Table 5. We can see that the amount of energy required per inference varies from 5.4 × 10−5 for the
smallest model, BLOOMz-560M to 1.0 × 10−4 kWh for the biggest one, BLOOMz-7B. This is coherent to the numbers
reported by Luccioni et al. for BLOOM-176B, which required, on average, 0.004 kWh of energy per query, or 40 times
more than BLOOMz-7B, being roughly 25 times bigger [31] - although this included API deployment of the model,
which is not the case for the models in our study.
BLOOMz-7B BLOOMz-3B BLOOMz-1B BLOOMz-560M
Training energy (kWh) 51,686 25,634 17,052 10,505
Finetuning energy (kWh) 7,571 3,242 1,081 543
Inference energy (kWh) 1.0 × 10−4 7.3 × 10−5 6.2 × 10−5 5.4 × 10−5
Cost parity (# inferences) 592,570,000 395,602,740 292,467,741 204,592,592
Table 5. The BLOOMz models from our study with their training energy cost (from [31]), finetuning energy cost (from [34]), inference
cost (from the present study), and cost parity, as the number of inferences required to sum to the training cost.
If we compare the amount of energy used per inference for each of the models with the total amount of energy
used for both training and fine-tuning them, we can estimate how many inferences would be needed to be carried
out with a given model in order for the cost of inference to reach the cost of training. As can be seen in Table 5, this
varies depending on model size: from around 200 million inferences for the smallest model, BLOOMz-560M, to over
590 million inferences for the biggest model, BLOOMz-7B. This may seem like a lot if a single instance of a model is
deployed, but can add up quickly if there are multiple instances of models deployed in parallel. For instance, it has been
estimated that, at its peak, ChatGPT had upward of 10 million users per day [36]; the most recent statistics indicate that
the ChatGPT login page received 1.7B visits in October 2023 7. Even assuming a single query per user, which is rarely
the case, the energy costs of deploying it would surpass its training costs after a few weeks or months of deployment.
While the BLOOMz models are not deployed in real-time in the same manner as ChatGPT, they have been downloaded
hundreds of thousands of times from the Hugging Face Hub, which would indicate that they have been extensively used
6The energy consumption can be based on the Thermal Design Power (TDP) of the GPUs used – while it assumes 100% GPU utilization, it is the most
accurate estimate possible without energy usage tracking during training.
7According to SimilarWeb: https://www.similarweb.com/website/chat.openai.com/.
12
---
[ref_id=lin2023] The low-resolution images are generated as
the moving average of five high resolution slices and the ground-truth image is taken as the middle slice.
---
[ref_id=lin2023] that contribute to the degradation of image quality including but not limited to blurring, sensor noise, and
compression artifacts. Intuitively, one can think of the low-resolution image as the output of a degradation
function with an input high-quality image. In the most general case, the degradation function is unknown and
an approximate mapping is learned through deep learning. These degradation factors influence the design of
loss function, and thus training approaches. A detailed discussion of the various loss functions, SR network
architectures, and learning frameworks is out of scope for this paper; however, see [70] for details.
An example application that applies super resolution is for X-ray CT imaging. As mentioned earlier, CT
imaging has many factors that impact the resulting image quality such as radiation dose and slice thickness.
In addition, 3D image reconstruction may require heavy computational power due to the number of slices or
projection views taken, where thicker slices results in lower image resolution, and slower operational speed,
which increases with the number of slices. To address this issue, it is desirable to obtain higher-resolution
(thin-slice) images from low-resolution (thick-slice) ones. [71] develops an end-to-end super-resolution method
based on a modified U-Net. The network takes as input the low-resolution image and outputs the high-
resolution one. The network is trained on slices of brain CT images obtained from a 65 clinical positron
emission tomography (PET)/CT studies for Parkinson’s disease. The low-resolution images are generated as
the moving average of five high resolution slices and the ground-truth image is taken as the middle slice. The
performance of the proposed method is compared with the Richardson-Lucy (RL) deblurring algorithm using
the PSNR and normalized root mean square error (NRMSE) metrics. The results show that the proposed
method achieves the highest PSNR and lowest NRMSE values compared to the RL algorithm. In addition,
the noise level of the enhanced images are reported to be lower than that of the ground-truth.
3.2.2 Segmentation
Image segmentation is the process which segments an image or video frames into multiple regions or clusters,
where each pixel can be represented by a mask or be assigned a class [72]. This task is essential in a broad
range of computer vision problems, especially for visual understanding systems. A few applications that utilize
image segmentation include but are not limited to medical imaging for organ and tumor localization [73],
autonomous vehicles for surface and object detection, and video footage for object and people detection and
tracking [74]. Numerous techniques for image segmentation have been proposed throughout the years, ranging
from early techniques based on region splitting or merging such as thresholding and clustering algorithms,
to newer algorithms based on active contours and level sets such as graph cuts and Markov random fields
[72, 75]. Although these conventional methods have achieved acceptable performance for some applications,
image segmentation still remains a challenging task due to various image degradation factors such as noise,
blur, and contrast. To address these issue, numerous deep learning methods have been developed and have
been shown to achieve remarkable performance. This is due to the powerful feature learning capabilities
of DNNs, which allows DNNs to have reduced sensitivity to image degradation factors compared to the
conventional methods. Popular neural network architectures used for DL-based segmentation includes CNNs,
encoder-decoder models, and multiscale architectures; see [75] for details. Two popular DNN architectures
used for image segmentation problems are U-Net [55] and SegNet [74].
Image segmentation is an important step in analyzing X-ray radiographs from, for example, inertial
confinement fusion (ICF) experiments [76]. ICF experiments typically use single or double shell targets which
are imploded as the laser energy or laser-induced X-rays rapidly compress the target surface. X-ray and
neutron radiographs of the target provide insight to the shape of target shells during the implosion. Contour
extraction methods are used to extract the shell shape to conduct shot diagnostics such as quantifying the
12
---
[ref_id=lin2023] Page 12
---
[ref_id=chung2025] Also, generating images in lower resolution and then upscaling them with a separate
super-resolution model (e.g., DAT [16]) may consume less energy end-to-end.
---
[ref_id=chung2025] 0.0 2.5 5.0 7.5 10.0 12.5 15.0
Batch size
0
1000
2000
3000Energy consumption (J)
SDXL (1024x1024)
SDXL Turbo (512x512)
(a) Different Resolutions
0 10 20 30 40 50
Number of denoising steps
0
1000
2000
3000Energy consumption (J)
SXDL (1024x1024)
SDXL Turbo (512x512) (b) Varying Denoising Steps
Figure 6: Energy consumption of SDXL [52] and SDXL Turbo [5] on one NVIDIA A100 GPU.
0.0 0.1 0.2 0.3 0.4
Average Time Per Output Token (s)
0
20
40
60
80
100Energy consumption (J)
Pareto frontier
A100 H100
(a) Llama 3.1 8B [64]
0 5 10 15 20 25
Generation latency (s)
0
100
200
300
400
500Energy consumption (J)
Pareto frontier
A100 H100 (b) Stable Diffusion 2.1 [55]
Figure 7: Time–energy Pareto frontiers constructed by the ML.ENERGY Benchmark.
Compute-intensity of operations and power draw. Figure 5 shows the power consumption of
Llama 3.1 70B [64] and Stable Diffusion 3 Medium [20] on A100 and H100 GPUs. It can be
seen that the LLM’s power consumption is much lower than what the GPUs can draw at maximum,
whereas the Diffusion model’s power consumption is close to the maximum. This is because LLM
decoding is characterized by low compute-intensity, meaning that the number of arithmetic operations
(e.g., multiplication and addition) per byte of memory loaded is low [33, 50]. This leads to the
GPU’s computation throughput being bottlenecked by VRAM bandwidth and results in the GPU’s
computation units being underutilized, leading to low power draw. Appendix C dives deeper into
power consumption with measurements for all models and GPU power breakdowns over time.
Inference-time parameters and energy. Figure 6 shows the energy consumption of Stable Diffu-
sion XL (SDXL) [52] and SDXL Turbo [5]. On the left, while SDXL and SDXL Turbo have identical
model sizes and architectures, their energy consumption is significantly different. This is because
SDXL Turbo is tuned to generate smaller resolution images (512×512) than SDXL (1024×1024),
which leads to different latent sizes and amounts of computation. On the right, it can be seen that the
number of denoising steps linearly increases energy consumption, as one denoising step requires one
forward pass through the model. While simple in isolation, these inference-time parameters lead to
non-trivial design tradeoffs at the application-level. For instance, increasing the number of denoising
steps may improve final image quality, but beyond some point, it may be virtually indistinguishable
to human users. Also, generating images in lower resolution and then upscaling them with a separate
super-resolution model (e.g., DAT [16]) may consume less energy end-to-end.
4.3 Automated Energy Optimization Recommendation
Figure 7 shows the time–energy Pareto frontier constructed by the ML.ENERGY Benchmark mea-
surement results for Llama 3.1 8B and Stable Diffusion 2.1. In general, the Pareto frontier is convex,
meaning that by sacrificing some latency, one can achieve significant energy savings.
Conversational AI services like LLM-based chatbots achieve interactivity by streaming tokens to users
either in written text or synthesized speech, making Time Per Output Token (TPOT) an important
8
---
[ref_id=iea2025] 1
 2
 3
 4
 5
Low High Image
generation
Wh
Text generation
 25
 50
 75
 100
 125
Video Mobile
phone
Laptop
AI task
Charging
Wh
IEA.
---
[ref_id=iea2025] Chapter 1 | The rise of AI and its nexus with energy 45 
1 
This discussion highlights three themes that run through this report. First, substantial 
progress has been made in making models more efficient, and this is certain to continue: 
efficiency is both a software and  a hardware issue. Second, cheaper, more efficient 
models are likely not only to incentivise greater use but also more compute use to 
improve performance , i.e.  the rebound effect . Third, incentivising the efficient use of 
models (i.e. the right model for the right task) will have a large impact on th e energy 
pathway of AI. This is likely to depend on the price and information environment that 
users face , on the business models developed to amortise model training and 
deployment, and on the regulatory and policy environment. 
We therefore conducted an assessment of the energy intensity of different open -source 
models across a variety of generative AI tasks. 8 Initially, we present the results for isola ted 
tests taking into account only the GPU  energy costs, as the GPU is the most energy -intense 
part of the computation.  Tests were performed on H100 GPUs. The results presented in 
Figure 1.16 and Figure 1.17 should be seen as highly controlled experimental results – real-
world implementations are likely to differ.  Further down  in Figure 1.18, we present the 
effects of operational optimisations that are implemented in the real world, such as batching. 
Figure 1.16 ⊳ Indicative inference electricity consumption for selected 
generative AI tasks in experimental conditions and the electricity 
consumption of charging consumer electronics  
IEA. CC BY 4.0. 
The electricity intensity of different generative AI tasks varies greatly –  
generating a single short video can be as energy intensive as charging a laptop two times 
Notes: Text generation, low = Yi-1.5 9B model with 9 billion parameters. Text generation, high = Llama 3.3 with 
70 billion parameters. Image generation = SD-XL 1.0-base model. Video generation = CogVideoX-5b. For video 
generation, the videos are 6  seconds long and 8  frames per second. Only the GPU electricity consumption is 
shown in the figure as this is the metric for which the measurement is the most reliable.  
8  We are thankful to Dr  Sasha Luccioni for her collaboration on this analysis. All errors, omissions and 
conclusions drawn from this analysis are those of the IEA alone.  
 1
 2
 3
 4
 5
Low High Image
generation
Wh
Text generation
 25
 50
 75
 100
 125
Video Mobile
phone
Laptop
AI task
Charging
Wh
IEA. CC BY 4.0.
---
[ref_id=iea2025] 3
 6
 9
Medium-sized
LM
Large
MoE
Large
reasoning
model
Image
generation
Wh
 40
 80
 120
Video
generation
1
2e
4e
8e
Batch size
IEA.
---
[ref_id=iea2025] Chapter 1 | The rise of AI and its nexus with energy 47 
1 
However, using a reasoning model on a simple text generation task uses twice as much 
electricity as a model of a comparable size ( Figure 1.17). While these tests isolate the issue 
of model performance, they clearly highlight that model design and choice have large 
impacts on electricity intensity. 
In the real world, inferences are often processed through batching. This means grouping 
different independent inputs together and processing them in parallel. By handling multiple 
inputs simultaneously, batching allows for more efficient utilisation of GPU  computing 
capabilities that would otherwise be underutilised , thereby increasing per-token energy 
consumption. 
Figure 1.18 ⊳ Impact of batching on electricity consumption per task for 
inference across various generative AI models 
IEA. CC BY 4.0. 
Efficiency measures for inferencing such as batching  
halve the electricity consumption per task 
Notes: LM = language model; MoE = mixture of experts; e = estimated. Only the GPU electricity consumption 
is shown in this graph as this is the metric for which measurement is the most reliable. Efficiency gains are 
estimated based on the relationship observed between  batch size, number of parameters of the model and 
normalised GPU electricity consumption per token (Argerich and Patiño-Martinez, 2024).  
Figure 1.18 shows estimates of the efficiency gains achievable through batching. It is worth 
mentioning that such gains have diminishing returns with increasing batch size . Batching is 
also constrained by the memory capacity of the hardware, making large batch sizes 
impractical for very large models or for hardware with a smaller memory size. 
 3
 6
 9
Medium-sized
LM
Large
MoE
Large
reasoning
model
Image
generation
Wh
 40
 80
 120
Video
generation
1
2e
4e
8e
Batch size
IEA. CC BY 4.0.
---
[ref_id=iea2025] Image generation = SD-XL 1.0-base model.
---
[ref_id=iea2025] Page 45
---
[ref_id=lin2023] 3.2.1 Restoration
Image restoration is the process of adjusting the quality of digital images such that the enhanced image can
facilitate further image analysis. Common enhancement operations include histogram-based equalization,
brightness, and contrast adjustment. However, these operations are very elemental and advanced operations
are necessary to further improve the perceptual quality. These advanced operations include image denoising,
deblurring, and super-resolution (SR).
Denoising. One of the fundamental challenges in image processing, image denoising aims to estimate
the ground-truth image by suppressing internal and external noise factors such as sensor and environmental
noise, as discussed in Section 2.3. Conventional methods including but not limited to adaptive nonlinear
filters, Markov random field (MRF), and weighed nuclear norm minimization (WNNM), have achieved good
performance in image denoising [52], however, they suffer from several drawbacks [53]. Two major drawbacks
are the need to manually set parameters as the proposed methods are non-convex and the high computational
cost for the optimization problem for the test phase. To overcome these challenges, DL methods are applied
for image denoising problems to learn the underlying noise distribution. Various neural network architectures,
such as CNNs, encoder-decoders, and GANs, have been proposed for image denoising in recent years; see [52]
for details.
On example application that uses image denoising is in X-ray computed tomography (CT). X-ray CT
imaging is a common noninvasive imaging technique that allows for reconstructing the internal structure
of objects by using 3D reconstruction from 2D projection images; see Section 3.2.5 on 3D reconstruction.
The spatial resolution of CT images can range from tens of microns to a few nanometers, while higher
resolutions can be obtained by using higher radiation doses. However, some experiments may require short
exposure times or low radiation dosage to avoid damaging the sample. The low-dose image conditions
results in noisy 2D projection images, which in turn impacts the quality of the 3D reconstructed image. To
address this issue, [54] developed a GAN-based image denoising method called TomoGAN. TomoGAN is
a conditional GAN model where the generator G conditionally uses the noisy reconstruction as input and
outputs enhanced (denoised) reconstructions. Furthermore, the generator network architecture adopts a
modified U-Net [55] architecture, popularly used for image segmentation. Meanwhile, the discriminator D
is trained to classify reconstructions of the enhanced reconstructions and reconstructions of normal dose
projections. [54] evaluates the effectiveness of TomoGAN on two experimental (shale sample) datasets.
TomoGAN outperforms conventional methods in noise reduction and reports a higher structural similarity
(SSIM) value. In addition, TomoGAN is demonstrated to be robust to images with dynamic features from
faster experiments, e.g. collecting fewer projections and/or using shorter exposure times.
Denoising has also been applied to synchrotron radiation CT (SR-CT) in a recent work by [56], which
developed a CNN-based image denoising method called Sparse2Noise. Similar to the previous work for
TomoGAN, this work presents a low-dose imaging strategy and utilizes paired normal-flux CT images (sparse-
view) and low-flux CT image (full-view) to train Sparse2Noise. In addition, Sparse2Noise also adopts a modified
U-Net architecture for its performance of removing image degradation factors such as noise and ring artifacts.
The Sparse2Noise network takes as input the normal-flux CT images into the modified U-Net architecture and
outputs the enhanced image. During training, the network is trained in a supervised fashion using the low-flux
CT images. The loss function to update the network weights is defined to minimize the difference between
the enhanced image and the reconstructed low-flux CT image. [56] evaluates the effectiveness of Sparse2Noise
on one simulated and two experimental datasets. Furthermore, Sparse2Noise is compared to simultaneous
iterative reconstruction technique (SIRT), unsupervised deep imaging prior (DIP), and supervised training
10
---
[ref_id=lin2023] Page 10
---
[ref_id=lin2023] algorithms Noise2Inverse [57] and Noise2Noise [58]. For the simulated dataset, Sparse2Noise outperforms all
methods by achieving the highest SSIM and peak signal to noise ratio (PSNR) values, and in terms of removing
image degradation factors such as noise and ring artifacts. For the experimental datasets, Sparse2Noise
also achieves the best performance in terms of noise and ring artifact removal. Most importantly, however,
Sparse2Noise can achieve excellent performance for low-dose experiments (0.5 Gy per scan).
Deblurring. Image deblurring aims to recover a sharp image from a blurred image by suppressing blur
factors such as lack of focus, camera shake, and target motion. Some blur factors are application specific such
as multiple Coulomb scattering and chromatic aberration in proton radiography [59]. A blurred image can be
modeled mathematically as B = K ∗ I + N , where B denotes the blurred image, K the blur kernel, I the
sharp image, N the additive noise, and ∗ the convolution operation. The blur kernel K is typically modeled
as a convolution of blur kernels that are spatially invariant or varying [60]. Conventional methods aim to
solve the inverse filtering problem to estimate K, however, this is an ill-posed problem as the sharp image
I needs to be estimated as well. To address this issue, prior-based optimization approaches, also known as
maximum a posteriori (MAP)-based approaches, have been proposed to define priors for K and I [61]. While
these approaches are shown to achieve good results for image deblurring, deep learning approaches can further
improve the accuracy of the blur kernel estimation or even skip the kernel estimation process altogether by
using end-to-end methods. Various neural network architectures, such as CNNs, LSTMs, and GANs, have
been proposed for image deblurring; see [60, 61] for details.
One example application that uses image deblurring is in neutron imaging restoration (NIR), a non-
destructive imaging method. However, the neutron images suffer from noise and blur artifacts due to the
neutron source and the digital image system. The low quality of raw neutron images limits their applications
in research, and thus image denoising and deblurring techniques are necessary to produce sharp images. To
address these issues, [62] proposes a fast and lightweight neural network called DAUNet. DAUNet consists
of three main blocks: a feature extraction block (FEB), multiple cascaded attention U-Net blocks (AUB),
and a reconstruction block (RB). First, DAUNet takes as input a degraded neutron image and feeds it into
the FEB to extract important underlying features. Next, the AUB inputs the extracted feature maps into a
modified U-Net with an attention mechanism, which allows U-Net to focus on harder to address features such
as texture and structure information, and outputs a restored image. Last, the RB block outputs the enhanced
image by reconstructing the restored image. To evaluate DAUNet, its performance is compared with several
popular DNN image restoration methods such as DnCNN [63] and RDUNet [64]. Due to the lack of available
neutron imaging datasets, the networks are trained on X-ray images that are similar to the neutron imaging
principle; specifically, the X-ray images are obtained from the SIXray dataset [65], where 4699 and 23 images
are used as the training and test set respectively. In addition, seven clean neutron images are added to the
test set. Results show that DAUNet can effectively improve the image quality by removing noise and blurring
artifacts, while achieving quality close to the large network with faster running times and a smaller number of
network parameters.
Super-resolution (SR). Image SR is the process of reconstructing high-resolution images from low-
resolution images. It has been widely applied in many real-world applications, especially in medical imaging
[66] and surveillance [67], where the spatial resolution of captured images are not sufficient due to limitations
such as hardware and imaging conditions. A variety of DL-based methods for SR have been explored, ranging
from CNN-based methods (e.g SRCNN [68]) to more recent GAN-based methods (e.g. SRGAN [69]). In
addition to utilizing different neural network architectures, DL-based SR algorithms also differ in other major
aspects such as their loss functions and training approaches [70]. These differences result from various factors
11
---
[ref_id=lin2023] Page 11
---
[ref_id=hassid2024] (2022) used non-learned approaches, Ni et al. (2023) trained an external verifier on
top of the generation and the execution feedback. 7 Discussion & Limitations
Our results show that using smaller models with the same amount of compute can improve
LLM code-generation performance.
---
[ref_id=johnson2026] Their key finding was that task-specific fine-tuned models are
significantly more energy-efficient than general-purpose generative models, a result with important implications for
deployment strategy. They also established that image generation tasks consume dramatically more energy than
text-based tasks, with Stable Diffusion XL consuming nearly one smartphone charge worth of energy per generation. The TokenPowerBench benchmark (Samsi et al., 2024) provided granular measurements of energy consumption
per token across model sizes and hardware configurations.
---
[ref_id=luccioni2025c] Table 2. Range of Inference Energy Use21 (Representative Models Displayed)
Model Organization GPU Energy for 1k Queries (Wh) Task
bert-tiny-finetuned-squadv2 mrm8488 0.06 Extractive QA
GIST-all-MiniLM-L6-v2 avsolatorio 0.11 Sentence Similarity
dynamic_tinybert Intel 0.21 Extractive QA
distilbert-imdb lvwerra 0.22 Text Classification
question_answering_v2 Falconsai 0.23 Extractive QA
Resnet 18 Microsoft 0.30 Image Classification
yolos-tiny hustvl 1.00 Object Detection
Vision Perceiver Conv Google 2.64 Image Classification
SFR-Embedding-Mistral Salesforce 5.22 Sentence Similarity
yolos-base hustvl 7.98 Object Detection
Gemma 7B Google 18.90 Text Generation
T5 11b Google 27.79 Text Classification
phi-4 Microsoft 28.74 Text Generation
T5 11b Google 178.13 Extractive QA
Mitsua Diffusion One Mitsua 186.81 Image Generation
Mixtral 8x7B Mistral 615.39 Text Generation
Stable Diffusion XL Base Stability AI 1,639.85 Image Generation
Llama 3 70B Meta 1,719.66 Text Generation
Qwen2.5 72B Qwen 1,869.55 Text Generation
Command-R Plus Cohere 3,426.38 Text Generation
Max/Min Variance: 57,106
12/12
---
[ref_id=luccioni2023] 18 Alexandra Sasha Luccioni and Alex Hernandez-Garcia
A.3 Energy Consumption by Task
In Figure 5 below, we plot the same four tasks as in Figure 3, representing the energy consumed instead of the
CO2 emitted. We find largely similar trends as the ones we describe in Section 4.4, with better performance on tasks
like machine translation and image classification not necessarily being contingent on higher energy consumption.
Fig. 5. Comparison of the performance achieved by each model trained on Machine Translation tasks (BLEU score) and Image
Classification (top-1 accuracy), and the energy consumed.
Manuscript pending review
---
[ref_id=tokenpowerbench2025] For instance,
MLPerf Inference benchmark (Reddi et al. 2020) standard-
izes performance benchmarking across a range of machine
learning (ML) tasks but does not systematically capture
end-to-end power or normalize energy to LLM-specific ser-
vice units (e.g., Joules per generated token, per prompt). MLPerf Power benchmark (Tschand et al.
---
[ref_id=sobhani2025] IMPLEMENTATION AND DEPLOYMENT
This section details the deployment workflow and measure-
ment setup for evaluating AI models on edge devices. We
describe the standardized procedure used to deploy models,
execute inferences, and collect performance and energy met-
rics across all platforms.
---
[ref_id=mlperfpower2024] Generative transformer-based model archi-
tectures are much more complex than other models in both
raw MAC computation and data movement [36]. Stable
Diffusion [73] computes 673× more MACs and con-
sumes 1082× more energy for a single image generation
Fig. 7: Energy consumption and total MAC operations per
inference for each MLPerf Inference and MLPerf Tiny bench-
marks.
---
[ref_id=husom2024] Shorter
responses generally
reduce the total energy
for processing. The
variability is the smallest in all the models (see its IQR),
suggesting similar energy use across repeated inferences. Figure 8b displays the energy consumption per to-
ken, noting a wide IQR for gemma-2b, which is signifi-
cantly greater than that of other models.
---
[ref_id=eiadc2025] 0
200
400
600
800
2020 2030 2040 2050
Western U.S. electricity generation by 
technology 
billion kilowatthours
other 
renewables
geothermal
Data source: U.S. Energy Information Administration, Annual Energy 
Outlook 2026, April 2026
Note: Thermal includes natural gas, coal, oil, and nuclear generation.
2025
projections Counterfactual 
Baseline (line) 
and range 
across other 
cases (area)
---
[ref_id=luccioni2024] Power Hungry Processing ACM FAccT ’24, June 3–6, 2024, Rio de Janeiro, Brazil
Fig. 2. The 5 modalities examined in our study, with the number of parameters of each model on the x axis and the average amount
of carbon emitted for 1000 inferences on the y axis. NB: Both axes are in logarithmic scale.
Next, we examine the respective influences of model size and task structure on model emissions. Figure 2 shows the
relationship between model emissions (in grams of 𝐶𝑂2𝑒𝑞 per 1,000 inferences) and sizes (in terms of the number of
parameters) across the task categories listed in Section 3.1. We do observe a relationship between model size and quantity
of emissions produced during inference, with differing progressions for each modality – however, the task structure ac-
counts for more of the variation than the model size does. We can observe once again that text-to-image is by far the most
carbon- and energy-intensive task, with smaller image generation models such as segmind/tiny-sd that have around
500M parameters producing magnitudes more carbon than text-to-category models (100g vs. 0.6g of 𝐶𝑂2𝑒𝑞 per 1,000
inferences). Within the text-to-text tasks, we see two separate sets of models: the masked language modeling task follow-
ing a lower trend, producing emissions akin to text-to-category models, compared to text generation and summarization
tasks, which produce similar amounts of carbon to the image captioning models with a similar number of parameters.
For context, the most carbon-intensive image generation model (stable-diffusion-xl-base-1.0) generates 1,594
grams of 𝐶𝑂2𝑒𝑞 for 1,000 inferences, which is roughly the equivalent to 4.1 miles driven by an average gasoline-powered
passenger vehicle [51], whereas the least carbon-intensive text generation model (distilbert-base-uncased) gener-
ates as much carbon as 0.0006 miles driven by a similar vehicle, i.e. 6,833 times less. This can add up quickly when
image generation models such as Dall·E and MidJourney are deployed in user-facing applications and used by millions
of users globally (we discuss this point further in Section 5).
The (high-level) takeaway of this analysis is that even for models specifically trained to carry out a single task,
there is a large level of variation both within each task and an even larger one between tasks from different modalities.
In essence, tasks that map both image and text inputs to categorical outputs are less energy- and carbon-intensive
than those that generate text or images. Making these distinctions can help inform policies seeking to mitigate the
environmental impacts of AI, given that it is important to be aware of this variation, which can sometimes reach several
orders of magnitude. In the next section, we delve deeper into multi-purpose systems, which are meant to carry out
several tasks concurrently, to better understand their environmental impacts and how they compare to task-specific
models.
7
---
[ref_id=luccioni2023] Training time was computed as the total number of hardware hours, which is different from the
"wall time" of ML model training, since most models were trained on multiple units at once. For instance, if training a
1For instance, methane is 28 times more potent than CO2 based on its 100-year global warming potential, so energy generation emitting 1 gram of
methane per kWh will emit 28 grams of CO2eq per kWh. Manuscript pending review
---
[ref_id=dutt2025] C ADDITIONAL RESULTS: ALLREDUCE ENERGY CONSUMPTION
Figure 5 shows the energy consumption breakdown for parallelized inference across different GPU
configurations for four model families: Vicuna, Mistral, Llama, and Qwen. Across all model families,
AllReduce consumes a considerable amount of energy both for 2 to 4 GPUs in tensor-parallel
configurations for batched inferences. For example, for the Vicuna family, the AllReduce energy
constitutes 14.2% (1.7 Wh/12.0 Wh) of total energy with 2 GPUs for the 7B model, increasing to
15.9% (2.5 Wh/15.7 Wh) with 4 GPUs.
---
[ref_id=luccioni2024] seq2seq models decoder-only models
model
name
number of
parameters
emissions
(g 𝐶𝑂2𝑒𝑞)
energy
(kWh)
model
name
number of
parameters
emissions
(g 𝐶𝑂2𝑒𝑞)
energy
(kWh)
Flan-T5-base 222M 3.67 0.026 BLOOMz-560M 559M 7.5 0.054
Flan-T5-large 750M 7.68 0.055 BLOOMz-1B 1.7B 8.66 0.062
Flan-T5-xl 2.8B 8.08 0.058 BLOOMz-3B 3B 10.17 0.073
Flan-T5-xxl 11B 11.48 0.083 BLOOMz-7B 7B 14.46 0.104
Table 3. Zero-shot models in our analysis with their architecture type, model size (in number of parameters), average quantity of
emissions (in g of 𝐶𝑂2𝑒𝑞) and average energy usage (in kWh) for 1,000 inferences. We can analyse the relationship between sequence-to-sequence and decoder-only models noted in Table 3: whereas
for tasks such as summarization, decoder models do generate more emissions than sequence-to-sequence models of
a similar size, for question answering and text classification, the two architectures have similar emissions.
---
[ref_id=li2025b] (c) A 5-day snapshot of energy fuel mixes serving Virginia,
starting from April 4, 2022 [20]. per-request server energy consumption of 0.004 kWh for our conversation task. The PUE, WUE, and EWIF
are the same as those used for estimating the training water consumption.
---
[ref_id=chung2025] 4.1 Energy Measurements
Significant variation in energy consumption. The solid bars in Figure 3 (A100 GPUs in Figure 3a
and H100 in Figure 3b) show the per-request energy consumption of various generative AI models
across different tasks. First, energy consumption varies widely across models.
---
[ref_id=johnson2026] comparable performance with reduced computation. These recommendations have gained traction, though adoption
remains inconsistent. A survey by Henderson et al. (2020) found that among 100 randomly sampled NeurIPS 2019
papers, precisely zero reported carbon impacts, only 1% reported energy metrics, and just 17% reported any compute-
related metrics at all.
2.2 Training Energy: The Early Focus
The seminal work of Strubell et al. (2019) brought widespread attention to AI’s energy consumption by estimating
that training a single Transformer model could emit more CO2 than five automobiles over their entire lifetimes. Their
analysis considered not just the final training run but also the extensive hyperparameter search and failed experiments
that precede publication, an approach they termed the “development accounting” perspective. This comprehensive view
revealed that reported training costs dramatically underestimate the true energy footprint of AI research.
Patterson et al. (2021) refined these estimates through direct measurement at Google, finding that careful optimization
could dramatically reduce training emissions. Their key insight was that training energy depends critically on four
factors: model architecture (with sparse Mixture-of-Experts models consuming as little as one-tenth the energy of dense
equivalents), geographic location (with carbon intensity varying 5-10× across regions), datacenter efficiency (with
hyperscale facilities achieving 1.4-2× better efficiency than typical enterprise datacenters), and hardware generation
(with ML-optimized accelerators providing 2-5× improvements over general-purpose hardware). Combining these
optimizations, they argued, could yield 100-1000× reductions in carbon footprint.
The comprehensive lifecycle analysis of BLOOM by Luccioni et al. (2023a) provided the most detailed accounting
to date of a large language model’s carbon footprint. Their analysis went beyond operational energy to include embodied
emissions from hardware manufacturing, finding that the 176-billion parameter model’s training generated 24.7 tonnes
of CO2 from direct energy consumption and 50.5 tonnes when including the full lifecycle. Notably, embodied emissions
represented 24-35% of the total footprint, a factor often overlooked in energy-only analyses.
2.3 The Inference Imperative
While training emissions captured early attention, a growing body of work has highlighted that inference, the deployment
phase where models process user queries, increasingly dominates the AI carbon footprint. Wu et al. (2022) documented
this shift at Meta, finding that inference accounts for approximately one-third of their end-to-end ML carbon footprint
despite training receiving the bulk of research attention. For widely deployed models serving millions of users, the
cumulative energy of inference queries rapidly exceeds training costs.
Luccioni et al. (2023b) conducted the first systematic comparison of inference costs across different ML system
categories, measuring 88 models across 10 tasks. Their key finding was that task-specific fine-tuned models are
significantly more energy-efficient than general-purpose generative models, a result with important implications for
deployment strategy. They also established that image generation tasks consume dramatically more energy than
text-based tasks, with Stable Diffusion XL consuming nearly one smartphone charge worth of energy per generation.
The TokenPowerBench benchmark (Samsi et al., 2024) provided granular measurements of energy consumption
per token across model sizes and hardware configurations. Their analysis revealed that moving from a LLaMA-65B
model on older V100 hardware to a LLaMA3-70B model on H100 GPUs with FP8 quantization reduced energy per
token from 3-4 Joules to just 0.39 Joules, a roughly 10× improvement reflecting both hardware advances and software
optimization. This rapid efficiency improvement suggests that energy-per-token is a useful but moving target.
2.4 Provider Transparency and Measurement Challenges
A persistent challenge in AI sustainability research is the opacity of major providers regarding their energy consumption.
While Google has published detailed methodology for estimating Gemini’s environmental impact (Google, 2024),
reporting a median of 0.24 Wh per text prompt and 0.03g CO2e, other providers have been less forthcoming. OpenAI
and Anthropic have not published sustainability reports or detailed emissions disclosures, instead relying on claims
about their cloud providers’ renewable energy commitments.
This transparency gap has motivated the development of estimation methodologies. The ML CO2 Impact Calculator
(Lacoste et al., 2019) provides a simple interface for estimating training emissions based on hardware, runtime,
and location. CodeCarbon (Lottick et al., 2019) offers a Python package for real-time energy tracking during local
computation. However, these tools are designed for scenarios with hardware access and are not directly applicable to
API-based inference where the underlying infrastructure is hidden.
3
---
[ref_id=luccioni2024] In Figure 3, we plot the mean query emissions for each model on a dataset-by-dataset basis. We can see that for the two _discriminative_ tasks, sentiment analysis (which includes SST 2, Rotten Tomatoes and IMDB datasets) and question answering (which encompasses SciQ, SQuAD and SQuAD v2) there is a clear distinction between task-specific discriminative models (in blue), which have less emissions than both multi-purpose sequence-to-sequence (in yellow) and decoder-only generative models (in green). Given that the y axis in Figure 3 is in logarithmic scale, this indicates that the difference is several orders of magnitude - e.g. with the most efficient task-specific models emit 0.3g of _𝐶𝑂_ 2 _𝑒𝑞_ per 1,000 inferences for extractive question answering on a dataset like SciQ, multi-purpose models emit 10g for the same task. This result follows intuitions derived from the model structures: while a task-specific model trained on binary text classification will carry out a softmax on a two-category vector to predict a class, a multi-purpose model will _generate_ ‘positive’ or ‘negative’, which logically requires more energy because the prediction is based on the model’s entire vocabulary. For the _generative_ task, summarization (represented by the SAMsum, XSum and CNN-Daily Mail datasets), the task-specific and multi-purpose models are closer in terms of emissions: task-specific sequence-to-sequence models
---
[ref_id=luccioni2024] generate 4-10g of _𝐶𝑂_ 2 _𝑒𝑞_ for 1,000 inferences, while multi-purpose models emit 20-30g for the same task. The difference appears to mostly come from model size – all of the task-specific summarization models we looked at were 600 million parameters at most, compared to the larger multi-purpose architectures, which attained the 11 billion parameters.
---
[ref_id=iea2025] Laptops typically consume between 20 W and 60 W during active use, making any incremental energy consumption from AI inference (1 W to 5 W) relatively small. With smaller and more optimised models at the edge, the shift towards AI inference at the edge is likely to reduce energy use in data centres with only a limited increase in energy use by
---
[ref_id=iea2025] devices. Shifting inference tasks to edge devices can also help electricity systems by distributing power demand across different locations and time.
---
[ref_id=iea2025] **There are uncertainties in how quickly AI will be adopted, how capable and productive it will become, how fast efficiency improvements will occur, and whether bottlenecks in the energy sector can be resolved.** These uncertainties are explored in sensitivity cases. A LiftOff Case assumes higher rates of AI uptake and proactive action to reduce energy sector bottlenecks. A Headwinds Case incorporates bottlenecks – including macroeconomic headwinds – in the uptake of AI and the buildout of energy infrastructure to power it. Our High Efficiency Case highlights the potential for even stronger gains in the efficiency of AIrelated hardware and AI models. In this case, electricity demand from data centres is 20% lower in 2035 than in the Base Case. By 2035, the range of data centre electricity demand across our cases spans from 700 to 1 700 TWh. The increase in gas-fired power to meet data
---
[ref_id=iea2025] centre demand in our Lift-Off Case is four times higher than in our Headwinds Case. Growth in nuclear output to meet data centre demand varies even more.
---
[ref_id=iea2025] At the same time, AI is also energy intensive. Globally, data centres consumed around 1.5% of electricity consumption in 2024. AI is only one of a range of workloads that data centres perform, but in anticipation of growing demand for AI-related services, investment in data
---
[ref_id=iea2025] centres is growing rapidly (see Chapter 5) and the size of the largest data centres is increasing. In terms of power draw, a conventional data centre may be around 10-25 megawatts (MW) in size. A hyperscale, AI-focused data centre can have a capacity of 100 MW or more, consuming as much electricity annually as 100 000 households. AI-focused data centres are increasing in size to accommodate larger and larger models and growing demand for AI services. Historically, data centres have been highly concentrated in spatial terms, posing significant challenges to local grids given their substantial power draw.
---
[ref_id=rubei2025] Pinned-PDF table grid rubei2025:pdf5:table0 (physical page 5); row and column numbers follow PDF cell geometry.
Original parsed table region (verbatim pipe-delimited source extraction; no numeric normalization):
|**Model**|Llama3 8B - Instruct|
|---|---|
|**Snippets**|1,000|
|**PETs**|3|
|**Custom Prompts**|5|
|**Repetitions**|5|
|**Pause**|10 seconds|
|**Metrics (Performance)**|Energy Consumption, Execution Time|
|**Metrics (Accuracy)**|Exact Match, Edit Distance|




r0: c0[parsed]='**Model**' | c1[parsed]='Llama3 8B - Instruct'
r1: c0[parsed]='**Snippets**' | c1[parsed]='1,000'
r2: c0[parsed]='**PETs**' | c1[parsed]='3'
r3: c0[parsed]='**Custom Prompts**' | c1[parsed]='5'
r4: c0[parsed]='**Repetitions**' | c1[parsed]='5'
r5: c0[parsed]='**Pause**' | c1[parsed]='10 seconds'
r6: c0[parsed]='**Metrics (Performance)**' | c1[parsed]='Energy Consumption, Execution Time'
r7: c0[parsed]='**Metrics (Accuracy)**' | c1[parsed]='Exact Match, Edit Distance'

Return STRICT JSON with the following keys, in this order:
- explanation          (1–3 sentences explaining how the context supports the answer AND how you use the answer_unit; or "is_blank")
- answer               (short sentence in natural language)
- answer_value         (string with ONLY the numeric or categorical value in the requested unit, or "is_blank")
- ref_id               (list of document ids from the context used as evidence; or "is_blank")



[ref_id=luccioni2024]
(Selective recovery [T_off_passage_child_descent]: luccioni2024:sec6:p7:s121, p.6)
Mean and standard deviation of energy per 1,000 queries for the ten tasks examined in our analysis. We can also observe that there is a large variation in the amount of energy used, from the least energy-intensive
task, text classification, with mean consumption of 0.002 KwH per 1,000 inferences, to the most energy-intensive one,
image generation, whose mean consumption is 2.9kWh. This means that the different models examined in our study
can vary by a factor of over 1450 in terms of the energy required to perform the same number of inferences.
[/ref_id=luccioni2024]

JSON Answer:
~~~~~~~~

### q183 — gold và full user message

**Gold answer:** 2.907 kWh

**Gold answer_value / unit:** `2.907` / `kWh`.

**Gold supporting_materials (nguyên văn):**

~~~~~~~~text
Table 2. Mean and standard deviation of energy per 1,000 queries for the ten tasks examined in our analysis.
~~~~~~~~

**Gold explanation (nguyên văn):**

~~~~~~~~text
Evidence: table. Table 2 (mean energy per 1,000 queries by task) lists image generation at a mean of 2.907 kWh per 1,000 inferences.
~~~~~~~~

**Full user message — request SHA `98e7238f6fb48099ad18b1b444eec8b9eb594e9c6fd6220b1434bc91ee262896`:**

~~~~~~~~text
You will be given a question and context snippets taken from documents.
You must follow these rules:
- Use only the provided context; do not rely on external knowledge.
- If the context does not clearly support an answer, use "is_blank".
- The additional info JSON contains an "answer_unit" field; you MUST interpret what this unit means and explain how you apply it in your reasoning.
- Express answer_value in that unit and do NOT include the unit name in answer_value.
- If the answer is a numeric range, format it as [lower,upper] using the requested unit.

Additional info (JSON): {"answer_unit": "kWh"}

Question: What is the average energy consumption, in kWh, for performing 1,000 image generation inferences?

Context:
[ref_id=iea2025] Image generation takes  around 
1.7 Wh per task.
---
[ref_id=iea2025] 46 International Energy Agency | Energy and AI 
Figure 1.16 shows the  GPU energy consumption of different model tasks  under test 
conditions. Text generation using a small language model takes around 0. 3 Wh. Using a 
medium-sized language model consumes around 5 Wh. Image generation takes  around 
1.7 Wh per task. Video generation, however, is two orders of magnitude more energy  
intensive, taking around 115 Wh to generate a short, relatively low-quality video (6 seconds 
in length, at 8 frames per second). To put these numbers into perspective, charging a mobile 
phone or laptop requires around 15 Wh and 60 Wh, respectively. 
Figure 1.17 ⊳ Indicative inference electricity consumption across different 
model types for text generation tasks in experimental conditions 
IEA. CC BY 4.0. 
Model design and model choice have large impacts on electricity intensity 
Notes: LM = language model; MoE  = mixture of experts. Very small LM = SmolLM2 -1.7B-Instruct. Small LM = 
Yi-1.5. Medium-sized LM = Llama 3.3 with 70 billion parameters. Large MOE = Mixtral-8x 22B. Large reasoning 
model = DeepSeek -R1. Only the GPU electricity consumption is shown in this graph as this is the metric for 
which measurement is the most reliable. The large reasoning model electricity consump tion was estimated 
based on the relationship in electricity consumption observed between DeepSeek and a language model of 
the same size for a specific sample of prompts (O'Donnell, 2025). 
However, it is also important to note that AI models come in many different sizes and set -
ups. Larger models tend to perform better in terms of accuracy and quality. However, they 
also consume much more energy. To explore the importance  of model size and set -up for 
energy consumption, we performed the same text generation task on several different 
language models. The very small language model tested ha d 1.7 billion parameters and 
consumed 0.1  Wh for the task. The medium -sized language model tested ha d around 
40 times more parameters and used more than 40 times more electricity to perform the task 
(around 4 Wh). The MoE model tested had two-and-a-half times more parameters than the 
medium-sized language model but consumed only around 45% more electricity on the task. 
We also estimated a large reasoning model (DeepSeek- R1, see Box 1.2 ). As noted above, 
reasoning models “think” more when developing their responses, using inference -time 
scaling to give better answers on reasoning -intensive problems like maths and coding. 
 2
 4
 6
 8
 10
Very small LM Small LM Medium-sized LM Large
MoE
Large reasoning
model
Wh
IEA. CC BY 4.0.
---
[ref_id=luccioni2024] 0.002 kWh) and image generation uses, on average, over 60 times more energy
than text generation (0.047 vs.
---
[ref_id=luccioni2024] ACM FAccT ’24, June 3–6, 2024, Rio de Janeiro, Brazil Luccioni et al
generative tasks such as text generation and summarization use, on average, over 10 times more energy for the same
number of inferences (around 0.05 kWh for 1,000 inferences), and multimodal tasks such as image captioning and image
generation are on the highest end of the spectrum (0.06-2.9 kWh for 1,000 inferences). Text-based tasks are, all things
considered, more energy-efficient than image-based tasks, with image classification requiring less energy (median
of 0.0068 kWh for 1,000 inferences) than image generation (1.35 kWh) and, conversely, text generation (0.042 KwH)
requiring more than text classification (0.0023 kWh). For comparison, charging the average smartphone requires 0.022
kWh of energy [51], which means that the most efficient text generation model uses as much energy as 9% of a full
smartphone charge for 1,000 inferences, whereas the least efficient image generation model uses as much energy as
522 smartphone charges (11.49 kWh), or around half a charge per image generation 5, although there is also a large
variation between image generation models, depending on the size of image that they generate.
inference energy (kWh)
task mean std
text classification 0.002 0.001
extractive QA 0.003 0.001
masked language modeling 0.003 0.001
token classification 0.004 0.002
image classification 0.007 0.001
object detection 0.038 0.02
text generation 0.047 0.03
summarization 0.049 0.01
image captioning 0.063 0.02
image generation 2.907 3.31
Table 2. Mean and standard deviation of energy per 1,000 queries for the ten tasks examined in our analysis.
We can also observe that there is a large variation in the amount of energy used, from the least energy-intensive
task, text classification, with mean consumption of 0.002 KwH per 1,000 inferences, to the most energy-intensive one,
image generation, whose mean consumption is 2.9kWh. This means that the different models examined in our study
can vary by a factor of over 1450 in terms of the energy required to perform the same number of inferences. Intuitively,
this is coherent given the decision space that different types of models have - from a binary classification task such as
sentiment analysis (which can only output, for instance, a 0 for negative sentiment and a 1 for positive) to an entire
vocabulary for text generation and summarization models. The length of text generated also impacts energy usage: on
average, text generation uses 15 times more energy than masked language modeling, which makes sense given that the
masked language modeling task only generates a single token, whereas in our setup the text generation task generates
10 new tokens for each input text, with the length of the input text rising as new tokens are generated, since each
sequence of tokens gets fed back into the model to generate subsequent tokens. Finally, for image-based tasks, the level
of abstraction is lower and the decision space is larger given that they generate raw pixels as opposed to tokens for text,
making image-based tasks more energy intensive than text based ones, e.g. image classification uses over 3 times more
energy than text classification (0.007 vs. 0.002 kWh) and image generation uses, on average, over 60 times more energy
than text generation (0.047 vs. 2.9 kWh).
5Before January 2024, the EPA website estimated a smartphone charge to consume 0.012 kWh of energy, which was the number used for comparisons in
an earlier version of this study.
6
---
[ref_id=luccioni2024] We can also observe that there is a large variation in the amount of energy used, from the least energy-intensive
task, text classification, with mean consumption of 0.002 KwH per 1,000 inferences, to the most energy-intensive one,
image generation, whose mean consumption is 2.9kWh.
---
[ref_id=luccioni2024] Page 6
---
[ref_id=iea2025]  An image generation model could generate around 55 trillion images with around
100 TWh of input.
---
[ref_id=iea2025] 48 International Energy Agency | Energy and AI 
Box 1.3 ⊳ A bag of heuristics to go from tasks to TWh 
Humans use heuristics (rules -of-thumb) as important tools in our reasoning processes. 
There is some evidence that AI models do too. Heuristics can be useful, but care need s 
to be taken to ensure that they are not overly simplified and are applied in the right 
situation. Here we use heuristics to understand the relationship between electricity 
demand from data centres and their potential output. 
Looking ahead, electricity demand from data centres, driven in particular by AI, is 
projected to grow by several hundred TWh (see Chapter 2). This box tries to answer the 
question: how much  inference demand for generative AI would it take to consume 
100 TWh of electricity?  For reference, in 2023 , the largest four hyperscalers (Google, 
Amazon, Meta and Microsoft) had a combined data centre electricity consumption in the 
order of 90 TWh. 
 A large language model, with optimised implementation, could generate more than
4 250 trillion words of output with 100 TWh of input.  For comparison,  this is
equivalent to around 110 million copies of the Encyclopaedia Britannica.
 An image generation model could generate around 55 trillion images with around
100 TWh of input.
 A video generation model could generate in the order of 950 million hours of videos 
with 100 TWh of input. To put this in perspective, Netflix viewers streamed around
94 billion hours of content in the second half of 2024.
These numbers provide rough orders of magnitude of the scale of generative AI outputs 
that could be produced with 100 TWh of electricity input.  They highlight that this scale 
of generative- AI driven electricity demand is plausible once multimodal outputs are 
stacked together (text, image, video). These estimates should be seen as rough 
approximations, because real-world model implementations may be more efficient than 
the experimental conditions  that were used  for this report. On the other hand, 
commercial models also tend to be more powerful and therefore possibly more energy 
intensive than the open-source models we tested in this report. 
IEA. CC BY 4.0.
---
[ref_id=chen2025grid] Reference [65] compares inference energy consumption across
a wide range of tasks and shows that image generation is
among the most energy-intensive, whereas simpler tasks, such
as text classification, consume significantly less electricity.
---
[ref_id=chen2025grid] 7
derscoring the need to enhance its efficiency. For example, ref-
erence [61] introduced GreenTrainer, an adaptive fine-tuning
algorithm that strategically selects which model parameters to
update. This method reduces fine-tuning workload by up to
64% without significant accuracy loss, highlighting the poten-
tial to make fine-tuning more energy-efficient [61]. Reference
[62] analyzes the trade-offs between energy consumption and
model performance, showing that fine-tuning smaller models
such as T5-base, BART-base, or LLaMA3-8B can achieve
competitive results while significantly reducing energy usage.
4) Inference Stage: Inference is the process of executing a
well-trained AI model to generate outputs in response to user
inputs. On a per-query basis, it is the least electricity-intensive
stage of the AI model lifecycle. Nevertheless, as inference
is performed continuously at scale, often serving millions or
billions of requests, its cumulative electricity consumption can
exceed that of training. According to [63], compared to 40%
for training, inference represents about 60% of total AI energy
usage at Google, owing to the billion-user services that rely on
AI. Recent estimates suggest inference can account for up to
90% of a model’s total lifecycle energy use [26]. The electric-
ity consumption for a single AI inference query varies widely
depending on the model size and architecture, prompt length,
and task complexity [26]. Compared to a traditional Google
search, which consumes about 0.3 Wh [64], a recent study
[26] estimates that GPT-o3 consumes 39.2 Wh, DeepSeek-
R1 33.6 Wh, and GPT-4.5 30.5 Wh for processing a long
prompt query, whereas GPT-4.1 Nano requires only 0.45 Wh.
Reference [65] compares inference energy consumption across
a wide range of tasks and shows that image generation is
among the most energy-intensive, whereas simpler tasks, such
as text classification, consume significantly less electricity.
Unlike the sustained, high load profile of model training,
inference workloads are characterized by significant variabil-
ity. This is driven by fluctuating user requests, diverse query
complexities, and the unpredictable nature of real-time inter-
actions, resulting in short, intense bursts of computing load.
As a result, typical electricity use patterns in the inference
stage include: (i) low average demand per query but high
total demand over time due to continuous operation; (ii)
bursty and unpredictable spikes from user activity and varying
task complexity; and (iii) strong diurnal patterns, with peak
usage during business or social activity hours. Supporting
such dynamic loads necessitates scalable and flexible IT and
power infrastructure capable of rapidly adjusting resources
to provide fast response and maintain operational reliability.
Energy efficiency can be improved at both the hardware and
software levels. Specialized low-power accelerators such as
FPGAs and ASICs [66] can reduce energy consumption, while
techniques like model quantization, pruning, and knowledge
distillation further enhance performance [67], [68]. Emerging
architectures such as retrieval augmented generation (RAG)
[69] introduce additional complexity by combining model
inference with large-scale data retrieval processes. Despite the
exponential growth in model parameters, the associated energy
cost of inference has been shown to grow sub-linearly, sug-
gesting that efficiency gains can partially offset the demands
of larger architectures [70].
Fig. 3. Illustration of the patterns of AI computing load (represented by
GPU power) during training, fine-tuning, and inference stages. (The data are
derived from [16]; refer to Figures 9, 13, 15 and Table III in [16] for detailed
data and experimental settings.)
C. Summary and Discussion
AI computing load is highly energy-intensive, with each
stage of the workflow contributing differently to the total
electricity consumption. According to [14], the inference stage
represents a dominant share of approximately 60% of the
energy footprint, while training accounts for 30%, and model
preparation and fine-tuning make up the remaining 10%.
Moreover, these stages exhibit distinct load patterns. Figure
3 illustrates the typical time-varying electric computing load
(measured by GPU power) patterns across different stages of
the AI workflow, excluding the data preparation stage due to its
typically dispersed energy usage. The electricity load estimates
for each stage are derived from [16], where the tasks were
executed using GPT-2. Additional experimental details are
available in [16]. As shown in Figure 3, all stages exhibit an
initial rapid ramp-up phase, during which power consumption
rises sharply from a low (near-zero) value to a high operational
level. In the training stage, power remains consistently high,
characterized by intermittent large rapid load fluctuations,
along with persistent high-frequency, small-scale variations,
the magnitude of which depends on the underlying hardware
and training algorithms [16]. The fine-tuning stage begins
with pronounced high-frequency, large-magnitude fluctuations,
which gradually decrease in frequency over time; however,
moderate fluctuations continue throughout the process. In con-
trast, the inference stage operates over much shorter durations
and exhibits highly variable short bursts of power demand,
driven by the stochastic nature of real-time inference requests.
This diversity in load profiles underscores the critical need for
advanced AI data center designs, grid integration strategies,
and power-aware workload scheduling approaches that balance
performance, sustainability, and system reliability.
IV. GRID IMPACTS AND EMERGING CHALLENGES OF AI
DATA CENTERS
The rapid expansion of large-scale AI data centers is im-
posing unprecedented demands on electric power grids. With
immense electricity consumption subject to large and fast
fluctuations, these facilities introduce emerging impacts and
operational challenges for power grids. This section analyzes
these challenges across three interrelated timescales, including
long-term planning and interconnection, short-term operation
---
[ref_id=luccioni2024] For comparison, charging the average smartphone requires 0.022
kWh of energy [51], which means that the most efficient text generation model uses as much energy as 9% of a full
smartphone charge for 1,000 inferences, whereas the least efficient image generation model uses as much energy as
522 smartphone charges (11.49 kWh), or around half a charge per image generation 5, although there is also a large
variation between image generation models, depending on the size of image that they generate.
---
[ref_id=santos2022] 1: Energy consumption in Inference per image for Classiﬁcation Models
Table 2 shows the energy consumption, estimated carbon emission and also the duration
time for the inference process.
---
[ref_id=santos2022] Understanding the Energy Consumption of HPC Scale Artiﬁcial Intelligence 9
VGG-16 had the highest energy consumption among the evaluated models, but it did not
offer better accuracy. It is even lower than MobileNet-V2, even though its parameters
are approximately 30 times more.
MobileNet-V2Inception-V3Inception-V4
Inception-ResNet-V2
ResNet-V2-50ResNet-V2-152
VGG-16
Classification Models
0.0000
0.0005
0.0010
0.0015
0.0020
0.0025
0.0030Energy Consumption (kWh)
Energy Consumption in inference for classification
accuracy
71.0
71.9
77.5
78.0
78.5
80.0
81.0
Fig. 1: Energy consumption in Inference per image for Classiﬁcation Models
Table 2 shows the energy consumption, estimated carbon emission and also the duration
time for the inference process. We separately run the inference process on the same
dataset with training. Usually, this is not the case when we run on the same dataset.
However, it works to simulate the real-life process, and this result still contributes to
the conclusion in comparing the energy consumption when we use trained models.
Comeback with training, Table 3 gives the detailed energy consumption scores. From
Figure 2, 3, the complexity of the models explains that InceptionResNet-V2, with twice
as many parameters for the model as Inception-V3, and Inception-V4, has the high-
est energy consumption level. Likewise, the training time for Inception-ResNet-V2 is
the biggest among the three models mentioned above. The same goes for ResNet-152,
---
[ref_id=santos2022] Figure 1 presents the energy consumption in the inference process per image for classi-
ﬁcation, which shows us the amount of energy it will cost each time we input one more
image into the trained relative model.
---
[ref_id=santos2022] 8 Carastan-Santos and Pham
– MobileNet-V2: Depth wise Separable Convolution which dramatically reduces the
complexity cost and model size of the network.
– Inception-V3: Factorizing Convolutions, which reduces the number of connection-
s/parameters without decreasing network efﬁciency, helps realize computational
efﬁciency and fewer parameters.
– Inception-V4: A more uniform, simpliﬁed architecture and more inception modules
than Inception-v3. It uses asymmetric ﬁlters.
– Inception-ResNet-V2: Use a part of Inception-V4 and replace connection by resid-
ual links.
– ResNet-V2-50: It introduces skip connection (or shortcut connection) to ﬁt the in-
put from the previous layer to the next layer without any modiﬁcation of the input.
This version has 50 layers and uses residual links.
– ResNet-V2-152: Same idea with ResNet-V2-50, but this one has the maximum
number of layers 152. ResNet is the Winner of ILSVRC 2015 in image classiﬁca-
tion, detection, and localization, as well as Winner of MS COCO 2015 detection,
and segmentation.
– VGG-16: by using 3 × 3 ﬁlters uniformly, VGG-16 reduces the number of weight
parameters in the model signiﬁcantly. It helps in reducing the complexity of com-
puting.
We describe the results in inference belonging to each type of model. Additionally, the
rectangle’s color shows the reported accuracy on ImageNet for each of the evaluated
models12.
Figure 1 presents the energy consumption in the inference process per image for classi-
ﬁcation, which shows us the amount of energy it will cost each time we input one more
image into the trained relative model. The small number of parameters and the simple
model structure are the main contributors to MobileNet-V2 having the lowest power
level. However, this entails that it also has almost the lowest accuracy. The increase in
the number of parameters increased the power consumption of Inception-V4 compared
to Inception-V3.
With double the parameters, InceptionResNet-V2 offers 3% better accuracy than Inception-
V3 and 1% in Inception-V4. However, it has an energy consumption of approximately
the same as Inception-V4 or even lower. It can also be remarked that the relationship be-
tween model complexity and energy levels cannot be linear. Because if this happens, the
energy consumption of InceptionResNet-V2 will probably double with the correspond-
ing increase in the number of parameters. This result contributes to the hypothesis that
the number of parameters of the model does not seem to be the only factor determining
the energy consumption. The DNN model’s structure also signiﬁcantly inﬂuences the
energy it consumes.
12 https://ai-benchmark.com/tests.html
---
[ref_id=luccioni2024] We present these numbers, alongside the average energy consumption
per inference, in Table 5.
---
[ref_id=luccioni2024] ACM FAccT ’24, June 3–6, 2024, Rio de Janeiro, Brazil Luccioni et al
choices to deploy these models for different tasks and applying them in different scenarios. We further discuss our
results and further avenues of research in the next and final section.
4.3 Comparing model training and inference costs
An important trade-off for many AI practitioners and policy-makers is determining when exactly model inference costs
reach parity with model training (and fine-tuning) - i.e. when does the deployment of models use as much energy as
their initial training? This comparison is often hard to make because it requires the total energy cost of all steps of the
ML model life cycle, which is very rarely available. Of the models that we examined in our study, neither the BLOOMz
nor the Flan-T5 families of models reported the total energy used nor carbon emitted during their training in the papers
describing the models. However, given that the BLOOMz models are fine-tuned versions of the original BLOOM family
of models [56], we can base ourselves on the logs provided by the authors of the BLOOM carbon footprint estimation
paper [31]. We can add to these numbers the energy cost of fine-tuning each model, which we were able to estimate
based on the training logs provided by the authors of the BLOOMz paper [34], although we were lacking the necessary
information to infer the carbon footprint 6. We present these numbers, alongside the average energy consumption
per inference, in Table 5. We can see that the amount of energy required per inference varies from 5.4 × 10−5 for the
smallest model, BLOOMz-560M to 1.0 × 10−4 kWh for the biggest one, BLOOMz-7B. This is coherent to the numbers
reported by Luccioni et al. for BLOOM-176B, which required, on average, 0.004 kWh of energy per query, or 40 times
more than BLOOMz-7B, being roughly 25 times bigger [31] - although this included API deployment of the model,
which is not the case for the models in our study.
BLOOMz-7B BLOOMz-3B BLOOMz-1B BLOOMz-560M
Training energy (kWh) 51,686 25,634 17,052 10,505
Finetuning energy (kWh) 7,571 3,242 1,081 543
Inference energy (kWh) 1.0 × 10−4 7.3 × 10−5 6.2 × 10−5 5.4 × 10−5
Cost parity (# inferences) 592,570,000 395,602,740 292,467,741 204,592,592
Table 5. The BLOOMz models from our study with their training energy cost (from [31]), finetuning energy cost (from [34]), inference
cost (from the present study), and cost parity, as the number of inferences required to sum to the training cost.
If we compare the amount of energy used per inference for each of the models with the total amount of energy
used for both training and fine-tuning them, we can estimate how many inferences would be needed to be carried
out with a given model in order for the cost of inference to reach the cost of training. As can be seen in Table 5, this
varies depending on model size: from around 200 million inferences for the smallest model, BLOOMz-560M, to over
590 million inferences for the biggest model, BLOOMz-7B. This may seem like a lot if a single instance of a model is
deployed, but can add up quickly if there are multiple instances of models deployed in parallel. For instance, it has been
estimated that, at its peak, ChatGPT had upward of 10 million users per day [36]; the most recent statistics indicate that
the ChatGPT login page received 1.7B visits in October 2023 7. Even assuming a single query per user, which is rarely
the case, the energy costs of deploying it would surpass its training costs after a few weeks or months of deployment.
While the BLOOMz models are not deployed in real-time in the same manner as ChatGPT, they have been downloaded
hundreds of thousands of times from the Hugging Face Hub, which would indicate that they have been extensively used
6The energy consumption can be based on the Thermal Design Power (TDP) of the GPUs used – while it assumes 100% GPU utilization, it is the most
accurate estimate possible without energy usage tracking during training.
7According to SimilarWeb: https://www.similarweb.com/website/chat.openai.com/.
12
---
[ref_id=rubei2025] In its report, we focus on the value of gpu energy
which calculates the energy consumed during in the inference,
expressed in kWh.
---
[ref_id=rubei2025] Listing 2: Fragment of a prompt including custom tags.
1 {
2 "role": "user",
3 "content" :"<code> package com.lmax.disruptor.
support; import java.util.concurrent.
ThreadFactory; </code> <incomplete> public
final </incomplete>"
4 }
C2 - use of custom tags with explanation: We embed the
meaning of the custom tags in the prompt as shown in
Listing 3.
Listing 3: Fragment of a prompt including custom tags expla-
nation.
1 {
2 "role": "user",
3 "content" :"The code to analyze is marked by
the <code> tag and the line to be
completed is marked by the <incomplete>
tag. <code> package com.lmax.disruptor.
support; import java.util.concurrent.
ThreadFactory;</code><incomplete> public
final </incomplete>"
4 }
C3 - custom prompt explained in the system: Differently from
configuration C2, the explanation of custom tags is given in
the system role part of the input prompt as shown in Listing
4.
Listing 4: Example of a zero-shot prompt including the defi-
nition of custom tags.
1 {
2 "role": "system",
3 "content" : "You are an AI assistant
specialized in code completion for Java.
Your task is to complete the provided Java
code segment with one line. Give only the
code completion. The code to analyze is
marked by the <code> tag and the line to
be completed is marked by the <incomplete>
tag.",
4 },{
5 "role": "user",
6 "content": "<code> package com.lmax.disruptor.
support; import java.util.concurrent.
ThreadFactory;</code><incomplete> public
final </incomplete>"
7 }
C4 - no system definition: With this configuration, we want to
assess the effect of the complete absence of the system role
definition. Therefore, we provide only the incomplete input
snippet and a task definition directly in the prompt without
any customization as illustrated in Listing 5.
Listing 5: Fragment of a prompt including custom tags.
1{
2"role": "system",
3"content" : "",
4},{
5"role": "user",
6"content" :"Hi, complete the following snippet
adding one line please: package com.lmax.
disruptor.support; import java.util.
concurrent.ThreadFactory; public final"
7}
The process ends with the generation of three different arti-
facts, i.e., questions, answers, and measurements. A question
is a copy of the query given to the LLM and it is stored
for subsequent analysis. The measurement is the outcome of
the Llama 3 process monitored by CodeCarbon to solve the
code completion task. Meanwhile, an answer is just a sequence
of Java statements to complete the input snippet. In some
cases, the LLM answer is verbose. Therefore, we can notice
a sequence of several lines of code.
C. Metrics
Concerning the metrics, we rely on CodeCarbon predefined
format4 to avoid any bias in the comparison. Since our study
focuses on the energy effects on the GPU, we rely on the
gpu energy value to support the evaluation.
During our investigation, we evaluate the effects of prompt-
ing techniques and customization of the prompts. Therefore,
we employ the following metrics:
➤ Energy Consumption: This metric quantifies the energy
consumed during the inference phase of Llama excluding the
model loading. We rely on the calculation provided by Code-
Carbon. In its report, we focus on the value of gpu energy
which calculates the energy consumed during in the inference,
expressed in kWh. To reduce biases related to unprecise mon-
itoring, we repeated the tests 5 times, calculating eventually
the average.
➤ Execution Time: The execution time calculates the du-
ration needed by Llama 3 to perform the inference. The
monitoring is limited only on the inference phase, excluding
the model loading time. The time is excerpted from the
CodeCarbon report similarly for the energy value.
➤ Edit Distance: The edit distance metric calculates how
similar the proposed answer is to the ground truth, by counting
the number of characters that need to be substituted, inserted,
or deleted to transform an input string into a target one. We
used the nltk edit distance, which implements the well-known
Levenshtein Distance [32].
➤ Exact Match The exact match metric measures whether
the answer of the LLM has an edit distance of 0, meaning
that the ground truth and answer are the same. Since LLMs
are generally verbose, we fixed the exact match threshold to
edit distance less or equal to 2. The rationale is that Llama
produces the results by adding several random characters
to the answer, e.g. extra spaces, single and double quotes,
semicolons.
D. Execution process
The experiments have been performed by considering the
settings shown in Table I. In particular, we tested 1,000 random
4https://mlco2.github.io/codecarbon/output.html
---
[ref_id=husom2024] Our raw data consists of power usage
over time, which we aggregate to calculate the energy con-
sumption for each inference process as outlined in Section 3.
---
[ref_id=husom2024] 5
TABLE 4: Hardware used in the data collection.
Machine CPU Memory GPU GPU memory
Server AMD EPYC 7643 48-Core Processor 528GB NVIDIA RTX A5000 24GB
Workstation Intel Xeon W-2223 8-core @ 3.6GHz 128GB NVIDIA RTX A2000 12GB
Laptop 1 Intel i5 11th Gen 12-core @ 2.4GHz 16GB None None
Laptop 2 Intel i7 10th Gen 12-core @ 2.7GHz 32GB NVIDIA Quadro RTX 4000 8GB
TABLE 5: Overview of the energy consumption dataset.
ID Prompt dataset Model Model size Hardware No. of prompts Average energy consumption per response (kWh) Average response token length
1 code-feedback codellama 7b laptop1 5347 1.85e-04 403.63
2 code-feedback codellama 7b laptop2 3572 2.46e-04 518.40
3 code-feedback codellama 7b workstation 1000 2.73e-04 685.06
4 code-feedback codellama 70b workstation 1000 3.33e-03 342.64
5 alpaca gemma 2b laptop1 5347 1.85e-04 401.64
6 alpaca gemma 2b laptop2 5101 4.70e-05 181.52
7 alpaca gemma 2b workstation 1000 3.84e-05 184.30
8 code-feedback gemma 2b laptop2 5008 7.33e-05 303.98
9 code-feedback gemma 2b workstation 1000 6.60e-05 324.14
10 alpaca gemma 7b laptop2 5099 9.81e-05 160.60
11 alpaca gemma 7b workstation 1000 8.05e-05 164.90
12 code-feedback gemma 7b laptop2 3405 2.00e-04 332.62
13 code-feedback gemma 7b workstation 1000 1.65e-04 339.21
14 alpaca llama3 8b laptop2 5101 1.34e-04 255.20
15 alpaca llama3 70b server 1026 2.26e-03 251.46
16 alpaca phi 2b laptop2 674 3.22e-05 221.63
17 alpaca phi 2b workstation 1000 3.15e-05 136.98
18 alpaca qwen2 7b laptop2 821 1.22e-04 300.70
19 alpaca qwen2 7b workstation 1000 1.11e-04 97.99
20 alpaca qwen2 72b workstation 1000 2.25e-03 210.82
Table 2 summarizes the energy dataset collected by
MELODI across multiple hardware setups and LLMs under
diverse operational conditions. Each sample includes the
prompt and response, prompt/response token counts, API
timestamp, time-series power traces for the LLM process
and Scaphandre during monitoring, and the aggregated
inference energy consumption.
4.2 Experiments Setup
Data Preparation. Our raw data consists of power usage
over time, which we aggregate to calculate the energy con-
sumption for each inference process as outlined in Section 3.
These aggregated values are compiled into distinct energy
consumption datasets, categorized by the specific hardware,
model, and prompt dataset utilized during the inference.
Statistical Analysis. Our analysis of the energy con-
sumption datasets focuses on two metrics: energy per token
and energy per response. Energy consumption per token is
crucial as it evaluates resource use across different inference
setups regardless of text volume. Meanwhile, energy per
response is beneficial for estimating resource usage relative
to the input prompt. We conduct statistical analyses on these
metrics to compare across model types, sizes, hardware
setups, and the specific prompt datasets used during infer-
ence, providing a comprehensive view of energy dynamics.
Visualization. We employ box plots to visualize the dis-
tribution of energy consumption for each model and hard-
ware. The box plots depict the median energy consumption
as a red line, the interquartile range (IQR) with the main box,
and extend to 1.5 times the IQR with whiskers, providing a
clear summary of variability and central tendency.
Interpretation. We interpret results through a compara-
tive analysis of energy consumption across different scenar-
ios. The relationship between prompt complexity and en-
ergy consumption is assessed using the Pearson correlation
coefficient, which ranges from 0 to 1 to indicate variable
correlation. Additionally, predictive models for energy con-
sumption are evaluated using the R2 score.
4.3 Results
4.3.1 RQ1 (energy consumption of LLM inference across
different setups)
To address RQ1, we performed a comparative analysis
of energy consumption across various LLMs operating on
different hardware (see Figures 3 and 4).
Model Size. Figures 3a and 4 categorize energy con-
sumption per token by the model utilized for infer-
ence. Notably, the largest models (codellama-70b with
Code-Feedback, qwen2-72b and llama3-70b with
Alpaca) exhibit energy usage approximately 100 times
greater than their smallest counterparts (codellama-7b
with Code-Feedback, qwen2-7b and llama3-8b with
Alpaca). Additionally, the larger models (gemma-7b with
both Alpaca and Code-Feedback) show an energy con-
sumption that is roughly ten times higher than their smaller
versions (gemma-2b with Alpaca and Code-Feedback).
Hardware. Figure 3b organizes results by the hard-
ware. Energy consumption is noticeably higher for the
laptops than the workstation. Laptop 1 (CPU-only) shows
similar energy usage when operating different models
(codellama-7b with Code-Feedback and gemma-2b
with Alpaca), suggesting inefficiencies in CPU-based pro-
cessing for LLM tasks since we would expect a significant
difference when running a 2b model vs a 7b model. Com-
parisons between the workstation and Laptop 2, despite the
former’s more robust GPU (12GB vs. 8GB), reveal roughly
equivalent energy usage, underscoring potential disparities
in hardware efficiency.
Model. In energy assessments of different models of
the same size (codellama-7b with Code-Feedback vs.
gemma-7b with Code-Feedback) run on the worksta-
tion and Laptop 2, gemma-7b displayed higher energy
consumption than codellama-7b. This observation sug-
gests that codellama-7b is a slightly more energy-efficient
model than gemma-7b. phi-2b shows comparable energy
consumption per token to the gemma-2b of similar size but
has a slightly higher consumption on the workstation.
---
[ref_id=iea2025] 42 International Energy Agency | Energy and AI 
 For models with data on maximum training power draw and estimated training duration, 
we computed the total training electricity consumption by multiplying these values by a
l
oad factor of 84%  (Shehabi, et al., 2024) . Calculated this way, the largest AI model in
this dataset had a maximum training power draw of around 154 MW4 and a training
electricity consumption of around 310 GWh.
 We then used this data to fit a statistical relationship between training compute
intensity and training electricity intensity. We use d this relationship to model the
electricity consumption of models in the EpochAI dataset for which compute intensity
estimates are available.
 Finally, we were left with the models in the EpochAI dataset for which neither compute 
intensity nor maximum training power draw and training duration data were available.
For these models, we extrapolated the training electricity consumption by assuming that 
these models have the average electricity  consumption of all models estimated and
modelled under the preceding two steps.
In the absence of better data, this gives us at least an order of magnitude for the total training 
electricity consumption of the large frontier AI models in the EpochAI dataset, which comes 
to around 1 700 GWh (1. 7 TWh). This is equivalent to around 0.001% of global electricity 
consumption during this period from all sources, or 0.1% of the global electricity 
consumption of data centres during these years. 
Figure 1.15 ⊳ Estimated training-related maximum power draw, electricity 
consumption and cumulative electricity consumption for a set of 
large AI models since 2020 
IEA. CC BY 4.0. 
Training the largest AI model today requires a power draw of around 154 MW; cumulative 
training consumption for large AI models collectively is estimated at around 1 700 GWh 
4 In practice, servers never hit their maximum designed power. 
 50
 100
 150
 200
Max training 
power draw (MW)
 100
 200
 300
 400
Max training electricity
consumption (GWh)
 500
1 000
1 500
2 000
Cumulative training electricity
consumption, all large models (GWh)
Estimated
Modelled
Extrapolated
IEA. CC BY 4.0.
---
[ref_id=iea2025] Page 42
---
[ref_id=fu2024] Each infer-
ence was executed 5 times, and the average energy consumption was recorded as the ground truth.
---
[ref_id=fu2024] Table 2: The configuration of GPUs used for LLM inferences.
GPU max throughput (TOPs/s) memory network power node area tech FP32 FP16 INT8 (GB/s) (GB/s) (W ) size (mm2) (nm)
T4 8.1 65 130 320 64 70 4 545 12
L4 121 242 485 300 64 72 4 294 5
A100 312 624 1248 2039 600 400 4 826 7
H100 989 1979 3958 3350 900 700 4 814 5
Focused data sampling. Instead of employing random sampling, we propose a focused energy data
sampling strategy, as outlined in Algorithm 1, to identify the most influential data points within the
space of LLM architectural, inference, and hardware configurations that significantly affect predic-
tion accuracy. Our approach deliberately omits rarely encountered configurations, such as an LLM
with a hidden size of 32 or an inference request generating 16K tokens. Instead, our method itera-
tively samples additional data around points with high prediction errors. In line 8 of Algorithm 1, we
initially select A = 50K data points from the combined space of LLM architecture A, inference I,
and hardware H configurations. We curated A using 17 state-of-the-art LLMs, adjusting parameters
such as head count, layer count, intermediate size, quantization bitwidth, and hidden size. Inference
configurations (I) were derived from public LLM inference request traces (Microsoft, 2024), while
four GPU configurations (as detailed in Table 2) were considered for H. Our experimental setup is
further explained in Section 5.1. To assess the quality of the sampled data, we train a GNN-based
predictor and construct a test dataset (lines 9-11), incorporating 20% of the newly sampled data in
each iteration. We then perform fine-grained sampling on data points with significant regression
errors (lines 1-7). For each data point, we randomly sample B = 100 data points within a range
of ±C from their original values in A × I × H, where C varies for different configurations. For
instance, C = 10 for input prompt length, C = 1 for generated token count, and C = 1 for layer
number. This iterative process continues until the energy predictor’s accuracy reaches the desired
target (lines 12-18).
5 EVALUATION
5.1 EXPERIMENTAL METHODOLOGY
Dataset construction. We developed an energy dataset to evaluate the performance of various
energy prediction methods, selecting six LLM series: Bloom (Bloom-560m, Bloom-1b1, Bloom-
1b7, Bloom-3b, Bloom-7b1) (BigScience, 2023), Gemma (Gemma-2b, Gemma-7b) (Team et al.,
2024a), Gemma2 (Gemma2-2b, Gemma2-9b, Gemma2-27b) (Team et al., 2024b), Qwen2 (Qwen2-
0.5b, Qwen2-1.5b, Qwen2-7b, Qwen2-72b) (Yang et al., 2024), Llama3.1 (Llama3.1-8b, Llama3.1-
70b) (Meta, 2024), and Mixtral (Mixtral-8×7b) (Jiang et al., 2024). The LLM architectural design
space was explored by varying parameters such as quantization bitwidth, hidden size, intermediate
size, head count, and layer count. Public Azure LLM serving traces (Microsoft, 2024) were used to
generate inference requests, encompassing two distinct traces: one for chat (19,336 entries) and the
other for code completion (8,199 entries), for LLMCO2. We sampled inference configurations by
adjusting input prompt lengths and generated token numbers, ensuring batch sizes remained under
two. We adopted random sampling to generate inference requests with different input prompt lengths
and generated token numbers for our baseline schemes. LLM inferences were executed using the
GPU configurations detailed in Table 2, with the number of GPUs per inference ranging from the
minimum required to a maximum of four, regardless of each hardware configuration’s total GPU
capacity. For the training dataset, we considered L4, A100, and H100 GPUs, while all four GPU
configurations were included in the test dataset.
Measurement and implementation. We used the Nvidia Management Library (NVML) (NVIDIA,
2024) to measure the energy consumption of LLM inferences on the target GPUs. Each infer-
ence was executed 5 times, and the average energy consumption was recorded as the ground truth.
LLMCO2 consists of two graph convolution layers and two linear layers. LLMCO2 was developed
using the PyG package (Team, 2024) and trained on a Tesla L4 GPU. The model training used the
Adam optimizer, with a learning rate of 0.001 and a batch size of 512.
Evaluation metrics. We evaluated prediction accuracy using the Mean Absolute Percentage Error
(MAPE) and Error Bound Accuracy (EBA(δ)). MAPE quantifies the average absolute percentage
7
---
[ref_id=mlperfpower2024] For this reason, we use the energy per
benchmark inference to evaluate its computational demands
and efficiency.
---
[ref_id=mlperfpower2024] C. Workload-Specific Insights
Unlike raw power measurements, which are impacted by
how submitters scale their hardware in relation to model
size, energy consumption is agnostic to constant power or
latency requirements. For this reason, we use the energy per
benchmark inference to evaluate its computational demands
and efficiency. We provide insights into the relationships
between model size, workload characteristics, and energy
consumption of each benchmark submission by evaluating two
divisions of inference benchmarks, datacenter and tiny. Note
that while there is no perfectly comparable metric for model
size, we use total matrix accumulation (MAC) operations as
an estimate. For an in-depth description of the workloads and
deeper insight into the computation of each benchmark, refer
to the MLPerf-Inference [70] and MLPerf-Tiny [5] papers.
Datacenter The blue bars in Figure 7 show the energy
per inference sample and workload computation size for each
MLPerf Inference benchmark on a large-scale datacenter sys-
tem. ResNet [24], [59], a classic image classification model
widely used as a baseline for computer vision (CV) tasks,
consumes the least energy per inference at 8.7 mJ/Sample.
As computer vision models get larger and more capable, the
energy for a single inference also grows. RetinaNet [45]
is an object detection model that uses multiple ResNet
inferences for multiple classifications within a single image
and thus a multiple order-of-magnitude growth in inference
energy. The computer vision benchmark, 3D U-Net [7] is
a 3-dimensional medical image segmentation model that uses
even more energy per inference due to the extra visual dimen-
sion and required precision.
Compared to CV models, recommendation models such
as DLRM-v2 [62] exhibit very different data movement
patterns [26]. Recommendation models are known to have
memory bandwidth bottlenecks and therefore exert a greater
percentage of total energy on data movement than compute
bound models. Although DLRM-v2 only has 1.06× more
MACs than ResNet, the 2.3× increase in J/Sample can be
attributed to the data movement energy not captured in pure
computation measurements.
We also evaluate two NLP benchmarks. RNN-T [33] is
a speech recognition model designed to transcribe spoken
language into text, while BERT [13] is a multipurpose encoder-
only transformer language model capable of various tasks
such as question answering. Despite their model architecture
similarities, these workloads likely have much lower inference
energy requirements than an LLM like GPT-J due to 1 order
of magnitude fewer parameters and and 2 orders of magnitude
fewer MAC computations.
The three generative AI models in MLPerf Inference are
significantly more energy-hungry than every benchmark other
than 3D U-Net. Generative transformer-based model archi-
tectures are much more complex than other models in both
raw MAC computation and data movement [36]. Stable
Diffusion [73] computes 673× more MACs and con-
sumes 1082× more energy for a single image generation
Fig. 7: Energy consumption and total MAC operations per
inference for each MLPerf Inference and MLPerf Tiny bench-
marks. Each benchmark is categorized by its workload type.
inference compared to RetinaNet’s image object detection
network. LLM inference is the most widely used generative AI
model in industry and is benchmarked by the 70B parameter
Llama2 [79] and the 6B parameter GPT-J [6]. Interestingly,
despite the 11.7× increase in parameters, Llama2 computes
4.4× more MACs and uses 4.2× more energy per inference
than GPT-J. This discrepancy could be due to the non-linear
scaling of energy efficiency in language models by parameters,
better energy efficiency of Llama2, or differences in the
benchmark datasets.
It is important to note that autoregressive language models
exhibit variability in their inference lengths. In MLPerf Infer-
ence v4.0, each of the two LLM benchmarks uses a different
metric. GPT-J is reported in samples/second, while Llama2
is given in tokens/second. From version 4.1 onward, all LLM
benchmarks will be reported in tokens/second, as is common
in industry. However, for better alignment with how humans
interact with LLMs and comparability with other MLPerf
Inference benchmarks, we use samples/second to evaluate
LLM performance for energy efficiency calculations in Fig. 7.
To do this, we convert tokens into samples using an estimated
median sequence length of 69 tokens/sample for GPT-J and
292 tokens/sample for Llama2, with an error margin due to
sequence length variation, user pairs, and other factors.
As newer ML models grow in their computational com-
plexity, their energy consumption scales by multiple orders
of magnitude. While our largest benchmarked LLM Llama2
consumes 111.4 J/Sample at 70B parameters, current models
are growing into the multi-trillion parameter scales [30]. Due
to propriety and compute resource limitations, we cannot
explicitly benchmark these large language models in MLPerf.
However, it is clear that as energy consumption reaches
multi-KJs for a single question-answer inference, it is more
important than ever to consider energy when designing and
optimizing models for more complex tasks.
Tiny Similar trends are seen in MLPerf-Tiny.
AutoEncoder [38], [39], [67], an anomoly detection
model, consumes the least energy at 20 mJ per inference on
the reference hardware and computes the fewest MACs at
265k (without batch norm operations). MobileNet [27],
---
[ref_id=tokenpowerbench2025] However, existing benchmarks focus on either
training/fine-tuning or performance of inference and provide
little support for power consumption measurement and anal-
ysis of inference.
---
[ref_id=tokenpowerbench2025] TokenPowerBench: Benchmarking the Power Consumption of LLM Inference
Chenxu Niu1, Wei Zhang2, Jie Li1, Yongjian Zhao1, Tongyang Wang1,
Xi Wang*3, Yong Chen1
1Texas Tech University
2Texas Advanced Computing Center
3Southeast University
chenxu.niu@ttu.edu, wei.zhang@tacc.utexas.edu, {jie.li, yongjian.zhao, tongyang.wang}@ttu.edu,
xi.wang@seu.edu.cn, yong.chen@ttu.edu
Abstract
Large language model (LLM) services now answer billions
of queries per day, and industry reports show that inference,
not training, accounts for more than 90% of total power
consumption. However, existing benchmarks focus on either
training/fine-tuning or performance of inference and provide
little support for power consumption measurement and anal-
ysis of inference. We introduce TokenPowerBench, the first
lightweight and extensible benchmark designed for LLM-
inference power consumption studies. The benchmark com-
bines (i) a declarative configuration interface covering model
choice, prompt set, and inference engine, (ii) a measurement
layer that captures GPU-, node-, and system-level power
without specialized power meters, and (iii) a phase-aligned
metrics pipeline that attributes energy to the prefill and de-
code stages of every request. These elements make it straight-
forward to explore the power consumed by an LLM inference
run; furthermore, by varying batch size, context length, par-
allelism strategy and quantization, users can quickly assess
how each setting affects joules per token and other energy-
efficiency metrics. We evaluate TokenPowerBench on four of
the most widely used model series (Llama, Falcon, Qwen,
and Mistral). Our experiments cover from 1 billion param-
eters up to the frontier-scale Llama3-405B model. Further-
more, we release TokenPowerBench as open source to help
users to measure power consumption, forecast operating ex-
penses, and meet sustainability targets when deploying LLM
services.
Introduction
Large Language Models (LLMs) such as LLaMA-
series (Touvron et al. 2023), Mixtral (Jiang et al. 2024),
Falcon (Almazrouei et al. 2023), Qwen (Bai et al. 2023a),
GPT-series (Radford et al. 2018, 2019; Brown et al. 2020),
OPT (Zhang et al. 2022), and BERT (Devlin et al. 2019)
have rapidly become foundational infrastructure for modern
AI applications. With remarkable capabilities in reasoning,
summarization, and text generation (Zhang et al. 2019; Niu
et al. 2022; Xu et al. 2025; Niu et al. 2023; Wang et al.
2024; Niu et al. 2025b; Wan et al. 2024; Niu et al. 2025a;
Liu et al. 2024; Niu et al. 2025c; Li et al. 2025; Ye et al.
*Corresponding author
Copyright © 2026, Association for the Advancement of Artificial
Intelligence (www.aaai.org). All rights reserved.
2025), LLMs are now central to large-scale production sys-
tems that translate, recommend, and converse across bil-
lions of user interactions. This rapid adoption has led uni-
versities, national laboratories, and cloud providers to set up
dedicated GPU-backed inference services and AI testbeds.
For instance, Indiana University (Jetstream2 2025) now ded-
icate on-premise GPU clusters exclusively to LLM infer-
ence, while many national laboratories (Argonne Leader-
ship Computing Facility 2025; Li et al. 2023) operate AI
“testbeds” that expose thousands of accelerators to external
users. As these services scale, a fundamental systems ques-
tion remains largely underexplored: “What is the power
consumption of serving an LLM prompt?”
While prior work (Mattson et al. 2020; Banbury et al.
2021; Reddi et al. 2020) primarily focused on the energy
demands of training LLMs, recent evidence shows that the
inference process now dominates the energy footprint in
large-scale deployments. As LLMs are integrated into count-
less applications serving billions of users, the cumulative
cost of inference is expected to significantly exceed the cost
of training. According to a report on the operational life-
cycle of LLMs from Amazon Web Services (AWS) (Hutt,
Viswanathan, and Nadolski 2019), inference consumes more
than 90% of the energy consumption. While training a fron-
tier model represents a significant one-time capital expense,
inference is a continuous operational expenditure that oc-
curs with every use of the model. This constant demand
makes inference the primary driver of computational ex-
pense, latency, and energy use. The global LLM market,
valued at approximately $5.6 billion in 2024, is projected
to exceed $35 billion by 2030, with a compound annual
growth rate (CAGR) of 36.9% (MarketsandMarkets 2024).
Meanwhile, the AI inference market is forecast to grow from
$106 billion in 2025 to over $250 billion by 2030, with a
compound annual growth rate of 19.2% (MarketsandMar-
kets 2025). Furthermore, Gartner predicts that by 2028, over
80% of data center workload accelerators will be dedicated
to inference, making a significant shift from the historically
training-centric deployments (Gartner, Inc. 2025). As shown
in the sustainability report of Microsoft (Microsoft Corpora-
tion 2025), for a LLM service, electricity expenditure is the
single largest component of ongoing operating cost. In other
words, Every Watt Counts as Cost! Therefore, measuring
and optimizing inference power consumption have become
arXiv:2512.03024v1  [cs.LG]  2 Dec 2025
---
[ref_id=chung2025] Gemma 2 2BGemma 2 9BGemma 2 27BLlama 3.1 8BLlama 3.1 70BLlama 3.1 405BPhi 3 mini (3.8B)Phi 3 small (7B)
Phi 3 medium (14B)
Mistral 7B
Mistral Nemo (12B)Mistral Large (123B)Mixtral 8x7B (47B)Mixtral 8x22B (141B)
CodeLlama 7BCodeLlama 13BCodeLlama 34BCodeLlama 70BStarCoder2 3BStarCoder2 7BStarCoder2 15BCodeGemma 2BCodeGemma 7B LLaVA 1.5 7BLLaVA 1.5 13BLLaVA NeXT 8B Phi 3 Vision Chameleon 7BChameleon 30B
SD2.1SDXL
SDXL TurboSD3 medium
SSD 1B
OpenJourney 4ModelScope T2V
AnimateDiffI2VGen XL
SVD
SVD XT
100
101
102
103
104
Energy consumption (J)
2.5x 1.8x
1.7x
2.1x
3.3x
2.5x
2.2x 2.1x 1.5x 1.9x 1.8x
2.6x
2.7x
3.2x
1.6x 1.4x
2.1x
2.4x
2.7x 1.9x 1.4x 3.4x 1.6x
1.6x
1.3x 1.5x 1.5x 1.5x
1.4x 1.1x 1.0x 1.4x 1.0x 1.1x
1.2x
1.1x
1.0x
1.1x
1.1x 1.1x
Energy Consumption Per Generation (A100)
(a) NVIDIA A100
Gemma 2 2BGemma 2 9BGemma 2 27BLlama 3.1 8BLlama 3.1 70BLlama 3.1 405BPhi 3 mini (3.8B)Phi 3 small (7B)
Phi 3 medium (14B)
Mistral 7B
Mistral Nemo (12B)Mistral Large (123B)Mixtral 8x7B (47B)Mixtral 8x22B (141B)
CodeLlama 7BCodeLlama 13BCodeLlama 34BCodeLlama 70BStarCoder2 3BStarCoder2 7BStarCoder2 15BCodeGemma 2BCodeGemma 7B LLaVA 1.5 7BLLaVA 1.5 13BLLaVA NeXT 8B Phi 3 Vision Chameleon 7BChameleon 30B
SD2.1SDXL
SDXL TurboSD3 medium
SSD 1B
OpenJourney 4ModelScope T2V
AnimateDiffI2VGen XL
SVD
SVD XT
100
101
102
103
104
Energy consumption (J)
3.2x 2.5x
2.4x
2.6x
2.5x
2.5x
2.7x 2.8x 2.1x 2.9x 2.3x
3.2x
3.3x
3.3x
2.3x 1.8x 2.0x
2.3x
3.4x 2.7x 2.1x 4.1x 2.4x
2.0x 1.8x 1.9x 2.1x 2.1x
1.9x 1.2x 1.2x 2.0x 1.0x 1.1x 1.5x 1.2x
1.1x
1.1x
1.1x 1.1x
Energy Consumption Per Generation (H100)
(b) NVIDIA H100
Figure 3: Per-request energy consumption across various generative AI models. Black and orange
represents text and vision modalities, respectively. Solid bars are energy measurements, whereas
dimmed bars behind each solid bar are estimations based on the GPU’s TDP, with numbers showing
the ratio of overestimation. Note the log scale Y-axis.
Metrics. Energy consumption (Joules) reported by the ML.ENERGY Benchmark is a fundamental
quantity that can be used to derive other useful metrics.
• Average power draw (Watts): Average power draw can be calculated by dividing total energy
consumption by the time taken to run the benchmark. This is useful for power provisioning.
• Monetary cost ($): Monetary cost can be calculated by multiplying energy consumption by the
cost of electricity in the region and time frame in which the benchmark was run.
• Operational carbon emissions (gCO2e): This quantity estimates the greenhouse gas emissions
associated with the electricity consumed. It can be calculated by multiplying energy consumption
by the carbon intensity of the particular region and time frame in which the benchmark was run.
4 Results Highlight
In this section, we highlight notable results from the ML.ENERGY Benchmark; the full set of
results is available on the ML.ENERGY Leaderboard.3 The most recent iteration of the benchmark
and leaderboard presents energy measurements across 40 models and 6 tasks (See Appendix A
for a full list). We ran the benchmark on NVIDIA A100 (40 GB) and H100 (80 GB) GPUs,
each using AWS p4d.24xlarge and p5.48xlarge instances, respectively, and used vLLM [34] and
Diffusers [68] as the inference runtime. In the following, we first present energy measurement results
and discuss implications (Section 4.1), and then provide deeper understanding by showing how model
architecture choices affect their energy consumption (Section 4.2). Then, we present the energy
savings opportunities from our automated optimization recommendations (Section 4.3).
4.1 Energy Measurements
Significant variation in energy consumption. The solid bars in Figure 3 (A100 GPUs in Figure 3a
and H100 in Figure 3b) show the per-request energy consumption of various generative AI models
across different tasks. First, energy consumption varies widely across models. In particular, Diffusion
models generally consume energy that is on par with larger LLMs (e.g., Mistral Large (123B)). This
is mainly because Diffusion models (1) draw higher power in general (more in Section 4.2) and (2)
3https://ml.energy/leaderboard
6
---
[ref_id=chung2025] Page 6
---
[ref_id=mlperfpower2024] The host then integrates
the power over the indicated interval and divides by the
number of inferences to calculate the energy per inference.
---
[ref_id=mlperfpower2024] Fig. 3: ML system components within the MLPerf Power measurement scope are outlined in green.
specific parts of the workload, ensures comparability across
different systems, and provides insight into the energy ef-
ficiency of the core ML computations. To achieve this in
tiny systems, we use hardware pins to signal the start and
end of inference. In larger systems, we use software-based
timestamps to demarcate the execution phase. For training
workloads, we parse performance logs to determine the start
and stop times of the run.
Third, unlike evaluating overall system performance, the
execution phase is more important than end-to-end runtime
in power measurement considerations. The execution phase
represents the core ML computations, which are typically the
most energy-intensive part of the workload. It also provides
the most relevant power measurement data to draw actionable
insights to improve the energy efficiency of ML systems where
it matters most. For inference tasks we measure the power
during the actual inference computations. For training tasks,
we focus on the power consumed during the training iterations
alone. Any of the preceding phases including data assimilation,
data setup, offline and online pre-processing steps, are not
accounted for. This approach, combined with full system
power measurement (as explained in our first principle) and
precise alignment with workload phases, forms the foundation
of MLPerf Power’s methodology across all segments, from the
smallest IoT devices to the largest datacenter installations.
Fourth, we ensure comprehensive data collection by im-
plementing a minimum measurement duration. If a workload
finishes executing before the 60-second mark, it is run in a loop
until this threshold is reached. For workloads that take more
than 60 seconds, we collect power data until the workload
is completed. We then average the power over the duration of
valid samples to report. This approach ensures that we capture
the system’s full power consumption during execution.
Finally, we employ a unified approach to evaluating en-
ergy efficiency on different scales and types of systems.
For throughput benchmarks, such as datacenter and offline
edge inference [70], we measure throughput in Samples/s and
power consumption in Watts. We calculate energy efficiency
as (Samples/s)/(Watts), yielding Samples/Joule. For latency
benchmarks such as tiny inference [5], we use the inverse of
energy in 1/Joules. We treat these two metrics as comparable,
despite their different units, because the benchmarks fix dif-
ferent execution factors and thus require different performance
evaluations. This standardized approach allows for meaningful
comparisons across the diverse range of systems.
B. MLPerf Inference Setup and Operation
Despite the vast difference in the scale of ML inference
systems, the core principles of measurement remain consistent,
with adaptations made to address the unique challenges of each
size of the system. For tiny inference systems, which often
function as always-on detectors like wake-word recognizers or
presence detectors, the energy per inference is the key metric.
These systems align well with the single-stream scenario in
MLPerf Inference, which is the time to process one sample.
The energy measurement setup for systems in the Tiny
division is illustrated in Figure 4a. To accurately measure
such low-power devices, we utilize an I/O Manager that sits
between the host and the System Under Test (SUT). The I/O
Manager is implemented with an Arduino UNO board that
captures timing information with resolution that the host (a
Windows, Linux, or Mac) cannot. The I/O Manager, along
with the level shifter, also electrically isolates the SUT from
the host to avoid parasitic powering from the host’s signal
lines, skewing the measurements. The I/O Manager provides
a USB connection to the host and connects to the SUT’s Uni-
versal Asynchronous Receiver-Transmitter (UART) through an
isolating level shifter, ensuring minimal power transfer.
To measure the energy, the host issues an infer command,
which is relayed to the SUT via the I/O manager and includes
a number of inferences to be performed. The SUT signals the
beginning and end of the inference activity by toggling the
Timestamp pin. This timing information is captured by the
external energy monitor along with the current and voltage
waveforms and transmitted to the host. The host then integrates
the power over the indicated interval and divides by the
number of inferences to calculate the energy per inference.
For larger-scale inference systems, we rely on a client-
server architecture where the SUT acts as the client, and
a separate system, called the Director, serves as the server.
This setup allows for more complex measurement scenar-
ios and better control over the benchmarking process. The
process begins with an NTP (Network Time Protocol) sync
between the SUT and the Director to align their timestamp
references. The Director then initiates communication with a
SPEC-approved power analyzer through PTD (Power-Thermal
---
[ref_id=caravaca2025] 4
These measurements focus on the total energy consumed
throughout the entire inference process.
---
[ref_id=caravaca2025] 4
These measurements focus on the total energy consumed
throughout the entire inference process. As such, we do not
analyze token generation speed or break down the energy
consumption by individual phases of inference. Specifically,
we do not measure the energy used during the prefill and
decode phases separately. Our reasoning is based on the
continuous batching mechanism used by vLLM, where a query
can enter the prefill stage while another is in the decode stage.
However, by designing specific scenarios, we can still gain
insight into each phase: when using inputs with many tokens
and few outputs, we primarily capture the energy usage of
the prefill stage; conversely, when using minimal input and
generating many output tokens, we effectively capture the
energy consumption of the decode phase.
C. LLM Selection
In this paper, we aimed for a comprehensive selection of
LLMs to support the development of a generalist model that
performs reliably across diverse architectures. We focused on
state-of-the-art open-source models, prioritizing popularity and
coverage across different model sizes. This process resulted in
a set of 55 root LLMs, listed in Annex A.
To further investigate how specific architectural factors, such
as the number of layers, affect energy consumption, we created
additional model variants by systematically modifying one
characteristic at a time. This allowed us to (i) analyze the
impact of individual features on energy usage and (ii) refine
our estimation model to better capture architectural effects.
Through this procedure, the total number of evaluated models
increased to 155.
D. Experiment design
For each selected LLM, we performed measurements across
a grid of input and output token sizes, enabling us to capture
their interaction effects. These measurements were conducted
for both single prompts and batched prompts, with all prompts
in a batch configured to the same input and output lengths to
ensure accurate per-prompt comparisons.
The grid was limited to token values below 1,000, following
Perez-Ramirez et al. [56], who showed that publicly available
datasets of open-ended instructions, problem-solving tasks,
and code generation rarely exceed 1,000 tokens—even at the
99th percentile. Similar patterns were observed for average re-
sponse lengths. We therefore consider this threshold sufficient
to capture the majority of common LLM usage scenarios.
This setup does not cover all possible use cases. To address
this, we conducted additional inference experiments using a
broader range of batch sizes with a reduced token grid. Since
some applications require longer context windows, we also
included experiments with input lengths extending to tens of
thousands of tokens, allowing us to capture such scenarios
more accurately. These complementary tests provide a broader
view of LLM behavior.
We further repeated measurements across different GPU
configurations, specifically NVIDIA V100, T4, L4, A100, and
H100. These GPUs vary in capabilities, memory, bandwidth,
and computational power (TFLOPs). Incorporating this di-
versity enables us to model LLM energy consumption while
accounting for the impact of underlying hardware.
E. Elements to Evaluate
Based on our experimental design, we aim to examine
several features and factors that may influence energy con-
sumption.
1) Content length: Includes both input and output tokens.
The amount of text processed or generated can have a
significant impact.
2) Batch size: Refers to the number of samples processed
simultaneously, which can affect efficiency and resource
usage.
3) Architectural details: Covers model size as well as more
specific aspects such as the number of layers, hidden
dimensions, and other structural properties.
4) Quantized models: Models that use reduced precision
representations to lower computational demands.
5) Hardware differences: Considers the impact of using
different types of GPUs, as well as the effect of scaling
the number of devices.
IV. DATA EXPLORATION AND VARIABLES
EXPLAINABILITY
In this section, we explore some of the metrics of the dataset
we have collected, which already gives an idea on how the
architecture of these models and the selected hardware defines
how these models consume energy.
We have made more than 32,500 different measurements
which accounts for almost one million prompts, using 21
different GPU configurations, with a total of 149 different
models.
A. Content length: Input and Output Tokens
Due to the transformers’ nature, it is clear that the amount
of tokens generated will determine the energy consumed, i.e.,
the inferring process is repeated for each token. However, also
having longer prompts fed into the transformer means that
bigger matrix operations need to be performed.
In Figure 1, we show how input and output tokens affect
the GPU’s energy consumption per prompt across nine models
using an NVIDIA A100 80GB accelerator. The results reveal
two key points: (i) both input tokens (Tinput) and output tokens
(Tout) contribute to energy consumption in a linear or near-
linear manner, and (ii) output tokens have a much stronger
impact than input tokens. Although the figure presents only
nine models, the same patterns are observed across all other
models we evaluated.
Using the model facebook/opt-30b as a reference, we
observe that a prompt P with 100 input and 100 output tokens,
denoted as P1(100Tinput, 100Tout), consumes approximately
0.0137 Wh of energy. When the prompt length increases
to 900 input tokens while maintaining 100 output tokens
(P2(900Tinput, 100Tout)), the energy consumption rises to
0.08 Wh. Conversely, with a short input and a much longer
---
[ref_id=ebert2024] However, to calculate the overall
energy consumption for inferences, the total number of inferences
would need to be available as well.
---
[ref_id=ebert2024] AI, Climate, and Regulation: From Data Centers to the AI Act Conference’17, July 2017, Washington, DC, USA
Recital 109). Hence, there is a palpable incentive for companies to
avoid provider status.
Concerning HRAI systems, pursuant to Art. 25(1), deployers can
become providers if they market an existing HRAI system under
their name or trademark, substantially modify an HRAI system, or
change the intended purpose of a non-high-risk AI system such
that it falls under one of the high-risk sectors (e.g., employment;
life- or health insurance; education). Specifically, if a deployer uses
a GPAI system, such as ChatGPT, in a high-risk setting, for example,
by harnessing it for resume screening in hiring, they automatically
assume the responsibilities of a provider of an HRAI system (Art.
25(1)(c)).
An existing HRAI system can be altered. If the modification is
substantial, the modifying entity becomes a new provider (Article
25(1)(b)). It is unclear, however, what precisely constitutes a "sub-
stantial modification" that would trigger provider status for the
modifying entity. A formal interpretation suggests that any change
to the model could be deemed substantial, based on Art. 3(23), which
defines substantial modification as any unplanned change affect-
ing compliance or intended purpose. On the other hand, a—more
convincing—material interpretation would claim that provider sta-
tus should only apply if the modification increases the model’s
risk in a nonnegligible way. This aligns with the AI Act’s focus on
risk mitigation and also the language in Article 3(23) according to
which any significant modification must affect compliance with the
high-risk rules of the Act (or change the purpose).
For GPAI models, Recitals 97, 109, and 111 suggest that any
entity performing even minimal fine-tuning of a GPAI model is
automatically classified as the provider of a new model, including
all associated responsibilities [4]. For minor modifications this is
disproportionate, even if Recital 109 states that obligations are
limited to the fine-tuning itself [4]. A solution could be an analogy
with Article 25(1)(b) so that provider status would only be triggered
by a substantial modification made through fine-tuning, rather than
any minor changes [4].
This is particularly important for SMEs using powerful mod-
els (GPAI models with systemic risk): if they become providers,
they need to comply with the much more stringent obligations in
Article 55 concerning evaluation and risk management, including
environmental risk.
5.2 Legislative History and Intent
In the original Commission proposal of April 2021, the AI Act only
included minimal references to environmental effects, mostly as a
potential benefit to climate change mitigation (see above, 2.), and
in the section on voluntary commitments [63]. The General Ap-
proach adopted by the Council in December 2022 continued this
narrow framing. However, the momentum changed, particularly
with the position of the European Parliament (EP), published in
June 2023. The suggested EP sustainability amendments to the AI
Act introduce environmental principles for AI development, prefer-
ential funding for eco-friendly AI, mandatory energy and resource
consumption reporting, sustainability risk assessments (SIAs) for
foundation models, and Commission-led guidance on environmen-
tal impact measurement and review [33]. During the final trilogue
negotiations, several of these amendments were dropped (e.g., the
principle; explicit SIAs). However, simultaneously, the impact of
fundamental rights was strengthened, and environmental protec-
tion listed as one such right that must be considered in a range of
provisions [33, 63]. This is supported by the mention of environ-
mental protection as a key policy goal of the AI Act in Article 1
and Recitals 1, 2 and 8.
5.3 Transparency
The first climate-related obligation in the AI Act concerns trans-
parency and reporting, however not with respect to data centers,
but concerning providers of high-risk and GPAI models [4]. Yet,
the rules come with significant ambiguities and loopholes. In the
following, we detail the six most important ones.
1) For high-risk AI systems, pursuant to Article 11(1) providers
must document the computational resources utilized during the
development, training, testing, and validation stages, as outlined in
Annex IV(2) which does, however, not include the energy consump-
tion directly [4]. This omission hinders the capacity to evaluate and
compare the environmental impact of such systems accurately. As
a result, the environmental footprint must be estimated indirectly
based on the recorded computational resources.
2) The AI Act requires providers of general-purpose AI models
to meet transparency obligations. Article 53(1)(a) mandates that
providers maintain up-to-date technical documentation, including
the details outlined in Annex XI. This annex requires the reporting
of energy consumption, whether known or estimated, while esti-
mates may be based on the computational resources used. However,
this requirement exhibits a significant gap as it only covers the
energy used during the model’s development phase, but leaves out
the inference phase [4]. Recent research has shown that energy con-
sumption during inference often exceeds that of the development
phase very significantly over time [55, 79].
To bridge this gap, we propose an alternative interpretation,
based on the information provided to downstream actors (see also
[4]). As a result of the AI Act, providers must supply downstream
developers and relevant authorities with technical information on
how to incorporate GPAI models into AI systems (Articles 53(1)(a)
and (b), together with Annex XI and Annex XII). While energy
consumption is not explicitly referenced in these provisions, they
could reasonably be understood to include details about the com-
putational resources required for inference because downstream
providers need this information to properly allocate resources, e.g.,
purchasing computing power for operating the model. As a side-
effect, this information could be used to calculate energy consump-
tion for individual inferences. However, to calculate the overall
energy consumption for inferences, the total number of inferences
would need to be available as well. While the typical energy costs of
inferences should therefore be mandatorily disclosed by providers,
deployers should be compelled to divulge information on the num-
ber of inferences, as well, e.g., on an aggregate monthly level.
3) Open-source (OS) GPAI models are largely excluded from
transparency requirements unless they present a systemic risk,
as outlined in Articles 2(12) and 53(2) [4]. The idea is that OS
models, by definition, already disclose certain types of informa-
tion. Hence, Recital 102 lists information on parameters, including
weights, model architecture, and model usage as a prerequisite for
---
[ref_id=luccioni2023] Training time was computed as the total number of hardware hours, which is different from the
"wall time" of ML model training, since most models were trained on multiple units at once. For instance, if training a
1For instance, methane is 28 times more potent than CO2 based on its 100-year global warming potential, so energy generation emitting 1 gram of
methane per kWh will emit 28 grams of CO2eq per kWh. Manuscript pending review
---
[ref_id=johnson2026] Their key finding was that task-specific fine-tuned models are
significantly more energy-efficient than general-purpose generative models, a result with important implications for
deployment strategy. They also established that image generation tasks consume dramatically more energy than
text-based tasks, with Stable Diffusion XL consuming nearly one smartphone charge worth of energy per generation. The TokenPowerBench benchmark (Samsi et al., 2024) provided granular measurements of energy consumption
per token across model sizes and hardware configurations.
---
[ref_id=claen2023] Like the concept proposed in this paper, the majority of carbon-aware ap-
proaches aims at consuming cleaner energy from the public grid [7, 8, 11, 13, 14]. For example, Google defers delay-tolerant workloads during periods when power
generation is associated with high carbon intensity [8], which describes the
amount of greenhouse gas emissions per unit of consumed energy (gCO2/kWh). Although CI/CD workflows are sometimes used as exemplary use cases in eval-
uation scenarios [7], none of these works explicity adresses the oportunities and
challenges arrising when implementing carbon-awareness in CI/CD services.
---
[ref_id=inoue2019] We use two types of GPUs for this experiment, NVIDIA Tesla V100
and Tesla T4, which are available on the Amazon Elastic Compute Cloud (Amazon EC2). Also,
the MLPerf inference benchmark [22] is used for load generation and time measurement. The GPU
inference servers are set up using NVIDIA’s implementation of the MLPerf inference benchmark v0.5,
which is publicly available on GitHub [3].
---
[ref_id=shumba2024] However, the
methodology would remain the same for other tasks. (𝑤𝑘 ) applicable to Africa’s generation fleet are lower than the global
averages underlying the Water Resource Institute benchmark of
4.807 L/kWh [36]. As shown in Table 2, Africa-specific 𝑤𝑘 values
differ from global averages for three key fuels: (i) natural gas, where
Africa’s predominantly CCGT fleet [9, 43] yields 𝑤𝑘 = 0.795 L/kWh
versus a global average of ∼1.58 L/kWh that includes simple-cycle
plants;
---
[ref_id=haase2025] see e.g., Aschen-
brenner (2024). Empirical estimates suggest that inference for current LLMs consumes between 0.5 and 1.3
kWh per million tokens, resulting in 150-300 gCO2e under a typical energy mix (Samsi et al. 2023;
---
[ref_id=shehabi2024] Concurrently, total GHG emissions for that same electricity grid mix 
would be 61 billion kilograms of CO2 equivalent. In 2023, energy consumption by a data center 
translates to national average of 4.52 L/kWh of indirect water consumption, along with 0.34 kg/
kWh emissions. In comparison, the average water intensity factor for electricity use in the U.S.
---
[ref_id=inoue2019] 0
5
10
15
20
0 0.2 0.4 0.6 0.8 1
Mean Latency [msec]
Normalized Load ρ
Simulation
φ0(λ,α,τ0) φ1(λ,α,τ0)
(a) Tesla V100, Mixed precision (Table 1 (a)).
0
5
10
15
20
0 0.2 0.4 0.6 0.8 1
Mean Latency [msec]
Normalized Load ρ
Simulation
φ0(λ,α,τ0) φ1(λ,α,τ0) (b) Tesla P4, INT8 (Table 1 (b)).
Figure 4: The mean latency E[W ] and its upper bound (in milliseconds).
of GPU-based inference servers. We use two types of GPUs for this experiment, NVIDIA Tesla V100
and Tesla T4, which are available on the Amazon Elastic Compute Cloud (Amazon EC2). Also,
the MLPerf inference benchmark [22] is used for load generation and time measurement. The GPU
inference servers are set up using NVIDIA’s implementation of the MLPerf inference benchmark v0.5,
which is publicly available on GitHub [3].
Fig. 4 shows simulation results for the mean latency E[W ] and its upper bounds φ0(λ,α,τ0) and
φ1(λ,α,τ0) given in (41) and (42) (recall that the normalized load ρ is deﬁned in (27)). We observe
that the combination (43) of these upper bounds quite well approximates the exact curve of E[W ]. In
particular, except for small values of ρ, E[W ] takes fairly close values to φ1(λ,α,τ0). The reasons for
this remarkable accuracy of approximation can be explained as follows. Recall that the upper bound
φ1(λ,α,τ0) is obtained by replacing the idle probability π0 with its trivial lower bound 0. In Fig. 5, the
server utilization 1 −π0 is plotted as a function of the normalized load ρ. As a reference, we also plot
its upper bound min(1,λ(α + τ0)) (cf. (39)). From this ﬁgure, we see that the server utilization takes
a value close to 1 even for a moderate value of ρ, which is quite diﬀerent from ordinary single-server
queues, where the server utilization is equal to the traﬃc intensity. This phenomenon comes from
the fact that the server’s processing speed largely increases as the batch size increases, so that the
system is overloaded for small batch sizes even under a moderate load level ρ. Because of this behavior
of the server utilization, the upper bound φ1(λ,α,τ0) is a good approximation to the mean latency
E[W ] for a wide range of ρ. On the other hand, for small ρ, the upper bound φ0(λ,α,τ0) is a good
approximation to E[W ]. Note that φ0(λ,α,τ0) is obtained by replacing the mean batch size E[B] with
its trivial lower bound 1. Therefore, E[W ] ≃φ0(λ,α,τ0) implies that the mean batch size E[B] ≃ 1,
i.e., the server does not suﬃciently leverage its batch-processing capability in such a region.
We next discuss the energy eﬃciency using the linear model (17) considered in Section 3.2. Recall
that the average energy eﬃciency η is deﬁned as (18), which represents the mean number of jobs
processed with unit energy. In Fig. 6, simulation results for η and its lower bound (40) are plotted
as functions of the normalized load ρ. From this ﬁgure, we observe that the energy eﬃciency can
be largely enhanced by letting the server adequately loaded. Also, the energy-eﬃciency η is well-
approximated by the lower bound (40) except for small values of ρ. Fig. 7 shows the energy-latency
tradeoﬀ, where the relation between η and the mean latency E[W ] is plotted with parameter ρ. In
this ﬁgure, we also plot approximation curves obtained by combining (40) and (43). We see that the
14
---
[ref_id=chung2025] 4
3000 requests 
……
……
……
……
3000
Waiting
requests
Running 
requests
Steady state (server fully utilized) 
LLM Inference Server
Request
Time
Max
batch size
Figure 2: LLM inference server and per-request energy accounting. The steady state is defined as the
period when batch size is saturated at the server’s maximum configured batch size, and measurements
during the steady state represent that of a well-utilized serving system during long-term deployment.
3 The ML.ENERGY Benchmark
The ML.ENERGY Benchmark is a comprehensive tool for measuring and optimizing the inference
energy consumption of generative AI models, built upon our core design principles (Section 2).
Here, we describe the overall flow of the ML.ENERGY Benchmark (Section 3.1), which includes
service-aware energy measurement and accounting (Section 3.2) and automated optimization recom-
mendations (Section 3.3). Finally, we describe extension points of the ML.ENERGY Benchmark that
allows users to easily benchmark their customized application scenarios (Section 3.4).
3.1 Benchmark Flow
Figure 1 provides an overview of the usage flow of the ML.ENERGY Benchmark. 1 First, the
generative model to benchmark and the request dataset (set of inputs) to use are selected, alongside
with the set of configurations to sweep (e.g., GPU model, parallelism configuration, maximum
batch size). 2 Then the ML.ENERGY Benchmark runs configurations independently on designated
hardware, and measures the time and energy consumption of each configuration using Zeus [2],
a library that provides programmatic energy measurement (Section 3.2). 3 After benchmarking
is complete, users can specify a latency target based on their application requirements. 4 Given
that, the ML.ENERGY Benchmark constructs the time–energy Pareto frontier, and recommends the
energy-optimal configuration while satisfying the latency target (Section 3.3).
3.2 Energy Measurement and Service-Aware Energy Accounting
Our goal is to provide per-request energy measurements (Section 2.3) that are representative of
real-world deployments (Section 2.2). However, a realistic serving system batches together the
generation of multiple requests (e.g., iteration-level batching [71] for LLM text generation), making
the energy consumption of a single request dependent on all other requests being processed at the
same time. Therefore, we implement measurement and energy accounting methods that capture the
batching behavior of different types of models.
Diffusion models. We begin with the relatively more straightforward case of diffusion models,
which are used for text-to-image, text-to-video, and image-to-video generation. Diffusion models are
typically batched as a whole, meaning that the energy consumption of a single request is:
Energyrequest = Energybatch B (1)
where the batch consists of B image or video generation requests.
LLM text generation. Request-level energy accounting is less straightforward for LLM inference,
because iteration-level batching [71] is an essential optimization in any realistic LLM serving
system [34]. Figure 2 shows how requests are served by a serving system implementing iteration-
level batching and how the ML.ENERGY Benchmark performs energy accounting. Because the
4
---
[ref_id=lei2026] 2025. The ML.ENERGY
Benchmark: Toward Automated Inference Energy Measurement and
Optimization. arXiv:2505.06371 [cs.LG] https://arxiv.org/abs/2505.
---
[ref_id=claen2023] 2.2 Carbon-Aware Computing
Due to an increasingly critical public perception of unsustainable business prac-
tices and the fact that carbon pricing mechanisms, such as emission trading
systems or carbon taxes, are being implemented on a global scale [6], the IT in-
dustry is actively striving to increase the utilization of low-carbon energy within
datacenters. Carbon-aware computing aims to reduce the emissions linked to
computing by adjusting flexible workloads in terms of both timing [7–9] and
geographic locations [10–12] to align with clean energy sources.
Like the concept proposed in this paper, the majority of carbon-aware ap-
proaches aims at consuming cleaner energy from the public grid [7, 8, 11, 13, 14].
For example, Google defers delay-tolerant workloads during periods when power
generation is associated with high carbon intensity [8], which describes the
amount of greenhouse gas emissions per unit of consumed energy (gCO2/kWh).
Although CI/CD workflows are sometimes used as exemplary use cases in eval-
uation scenarios [7], none of these works explicity adresses the oportunities and
challenges arrising when implementing carbon-awareness in CI/CD services.
Besides optimizing for grid carbon intensity, recent works also try to better
exploit renewable energy fluctuations directly. For example, GreenSlot [15] is a
scheduler that predicts the near-future availability of solar energy and schedules
workload to maximize green energy consumption while also meeting job submis-
sion deadlines. Similarly, Cucumber [16] is an admission control policy which
accepts low-priority workloads on underutilized infrastructure, only if they can
be computed using excess energy. Zheng et al. [10] explore workload migration
on underutilized data centers as a measure to reduce curtailment.
3 Opportunities and Challenges
In this section, we discuss ways in which existing CI/CD services can be made
more carbon-aware and debate what challenges arise in doing so. After that,
we look into the possibilities of utilizing additional user-supplied information to
further improve carbon-aware scheduling.
3.1 Leveraging Temporal Flexibility vs. Fail Fast
The fail fast concept is a fundamental concept of CI/CD. It involves providing
fast feedback to developers on whether their code changes meet the requirements
or not. This helps to identify issues early in the development process, which can
save time and resources in the long run.
Many carbon-aware scheduling strategies involve shifting workloads to times
when there is a greener energy mix or when there is renewable excess energy
available. However, as the fail fast concept demands workflows to be executed as
soon and as fast as possible, it strongly conflicts with one of the most important
properties of jobs suitable for carbon-aware computing: Temporal flexibility. This
conflict highlights the need for a careful analysis of which jobs are eligible and to
3
---
[ref_id=shehabi2024] 2024 United States Data Center Energy Usage Report 57 
centers and other end users depends on the power plants supplying their electricity, influenced 
by the fuel mix and efficiency managed by the balancing authorities. The U.S. Energy 
Information Administration (EIA) gathers and disseminates detailed data on U.S. power plants, 
thereby enhancing our understanding of the U.S. electricity generation portfolio and its 
environmental impact. We used detailed electricity interchange data between balancing 
authorities from the EIA hourly electric grid monitor (EIA 930 2024) and combined it with power 
plant-level electricity generation (EIA 923 2024), water consumption (EIA 2024), and GHG data 
(EPA 2024) to estimate the environmental impact associated with a unit of supplied electricity 
for each balancing authority. The detailed methodology, intensity factors, and related scripts 
can be found in Siddik et al. (2024). 
The water
 and emissions associated with electricity use can be quantified using water 
consumption intensity, which measures the volume of water consumed per unit of electricity 
used, and GHG emission intensity, which measures the mass of GHG per unit of electricity 
used. Each county is assigned a balancing authority based on its geographic location, linking 
the environmental impact of electricity use to the end users. Figure 5.10 illustrates the spatial 
variation of the annual average water consumption intensity and GHG emission intensity 
factors across U.S. counties, derived from the balancing authorities governing those areas. 
This visualization reveals significant, yet uneven, variability across different regions of the 
country.  
Figure 5.10.  Water consumption and GHG emission intensity factors of electricity use by 
county. 
As noted earlier, U.S. data centers consumed approximately 176 TWh in 2023. The total 
indirect water footprint of U.S. data centers is nearly 800 billion liters, attributed to water 
consumed indirectly through electricity use, based on the regional electricity grid mix for U.S. 
data center locations. Concurrently, total GHG emissions for that same electricity grid mix 
would be 61 billion kilograms of CO2 equivalent. In 2023, energy consumption by a data center 
translates to national average of 4.52 L/kWh of indirect water consumption, along with 0.34 kg/
kWh emissions. In comparison, the average water intensity factor for electricity use in the U.S. 
overall is 4.35 L/kWh, while the emission factor is 0.35 kg/kWh of CO₂ equivalent.  
It is important to note that the methodology used here to calculate indirect water and emission 
impacts does not incorporate any power purchase agreements between individual data center 
facilities and their electricity providers or on-site “behind the meter” generation, which could
---
[ref_id=shumba2024] COMPASS ’25, July 22–25, 2025, Toronto, ON, Canada Noah Shumba, Opelo Tshekiso, Pengfei Li, Giulia Fanti, and Shaolei Ren
GabonCongoRwandaMoroccoTunisiaEgyptLibyaNamibiaEthiopiaAlgeriaS. AfricaUSGlobal0.00
0.04
0.08
0.12
0.16
0.20Water Consumption (L)
Rainforest Savanna Desert Steppe Mediter-
ranean
Offsite Water (L) Onsite Water (L) Leakage (L)
(a) Llama-3-70B
GabonCongoRwandaMoroccoTunisiaEgyptLibyaNamibiaEthiopiaAlgeriaS. AfricaUSGlobal0.0
0.5
1.0
1.5
2.0
2.5
3.0
3.5Water Consumption (L)
Rainforest Savanna Desert Steppe Mediter-
ranean
Offsite Water (L) Onsite Water (L) Leakage (L) (b) GPT-4
Figure 2: Water consumption across 11 selected countries for writing a medium-length email (250 tokens) using Llama-3-70B
and GPT-4, respectively.
Finally, we emphasize some limitations of our methodology. First,
our models are themselves simplifications of the actual water usage,
which has been boiled down to national levels; in reality there are
substantial variations by region and time. Second, we only estimate
the water usage during the model inference time, excluding the wa-
ter footprint associated with idle power. Even under our modeling
assumptions, it is challenging to obtain precise data on the energy
fuel mix and the electricity water intensity in Africa. Moreover, the
actual energy consumption of LLM inference may vary depending
on the (possibly customized) optimization techniques used by real
systems, particularly for the proprietary GPT-4 model. As such,
our results should be regarded as first-order estimates rather than
precise representations. We encourage AI model developers and
data center operators to enhance transparency regarding their most
recent water usage, especially in African countries facing water
scarcity.
4.2 Results
To demonstrate the utility of our dataset, we use it to estimate the
water consumption of two LLMs, i.e., Meta’s Llama-3-70B and Ope-
nAI’s GPT-4, following the method in [23]. The tasks we evaluate
are to write a comprehensive 10-page report and a medium-length
email, as shown by Figures 2 and 3.3 Our results indicated that
writing a 10-page report using Llama-3-70B and GPT-4 in Africa
could consume approximately as much as 0.66 liters and 59 liters
of water, respectively.
When comparing the water usage of these models between vari-
ous African countries, the United States and the global averages,
we observed the following: First, 9 of the 11 selected African coun-
tries have a lower water consumption than the global average. In
addition, Algeria, South Africa, and Tunisia even have a lower wa-
ter consumption than the U.S. average. This may be surprising, as
Africa is commonly viewed as a water-scarce and dry continent.
The underlying reason is that the per-fuel water intensity factors
3We did not evaluate additional tasks because the numbers would simply scale linearly
as a function of the energy consumption of each task for each model. However, the
methodology would remain the same for other tasks.
(𝑤𝑘 ) applicable to Africa’s generation fleet are lower than the global
averages underlying the Water Resource Institute benchmark of
4.807 L/kWh [36]. As shown in Table 2, Africa-specific 𝑤𝑘 values
differ from global averages for three key fuels: (i) natural gas, where
Africa’s predominantly CCGT fleet [9, 43] yields 𝑤𝑘 = 0.795 L/kWh
versus a global average of ∼1.58 L/kWh that includes simple-cycle
plants; (ii) hydropower, where Africa’s deep, high-head reservoirs
yield 𝑤𝑘 = 5.32 L/kWh [39] versus global estimates of ∼22 L/kWh
[27]; and (iii) nuclear, where cooling technology differences yield
1.515 versus∼2.12 L/kWh globally.
Four of our selected countries (Algeria, Tunisia, Egypt, and Libya)
rely primarily on CCGT gas, which has the lowest 𝑤𝑘 among ther-
mal fuels. Two countries (South Africa and Morocco) rely on coal
(𝑤𝑘 = 2.008), which is higher than gas but still below the global
weighted average. Even with higher onsite WUE and PUE values
typical of African data centers [3], the offsite advantage keeps to-
tal water consumption below the global reference for 9 of the 11
countries.
Second, the results in Figs. 2 and 3 indicate a strong relationship
between the electricity fuel mix and water consumption. Ethiopia
and Republic of Congo are the only countries exceeding the global
average, driven by their heavy reliance on hydroelectric power
(95.7% and 99.6% respectively [37]), which has the highest water
intensity due to reservoir evaporation [27, 39]. Countries with mod-
erate hydro shares, such as Namibia, Rwanda, and Gabon, also
approach the global average, highlighting the disproportionate im-
pact of hydro on water usage. In contrast, gas-dominated countries
(e.g., Algeria, Tunisia, and Egypt) exhibit the lowest water consump-
tion, while coal-based systems fall in between. Overall, variation in
water consumption is more strongly linked to electricity fuel mix
than to climate, with hydroelectric share emerging as the primary
driver.
Regarding leakage, countries in desert regions (e.g., Libya and
Egypt) exhibit higher leakage rates despite having lower overall
water consumption than the global average. This highlights the role
of water infrastructure inefficiencies in exacerbating water losses.
Regions such as the Steppe and Savanna have elevated leakage
---
[ref_id=ngoho2026] Ma, Ruofan Wu, Oh Jun Kweon, Yuxuan Xia, Zhiyu Wu, and Mosharaf Chowd-
hury. The ML.ENERGY benchmark: Toward automated inference energy measurement and optimization, 2025. URL http://arxiv.org/abs/2505.06371.
---
[ref_id=lin2023] A fine tuning model is also presented to improve
the output quality of the quantized model. The Edge TPU’s average inference time is 0.554 s per image,
which is faster than the Jetson TX2 inference time of 0.88 s per image. In addition, the power consumption is
reduced to 2 W compared to Jetson TX2’s 7.5 W.
---
[ref_id=iea2025] Building energy management systems (BEMS) have been around for decades, used mainly in commercial buildings and large residential developments. As the computational power of these systems has increased over time, BEMS have gained accuracy in optimising energy consumption based on weather forecasts and occupancy data, among other factors. AI is now enabling a new generation of BEMS that surpass the performance of legacy systems. AI-powered BEMS can process a far greater number of data points and undergo regular retraining, ensuring heating, ventilation and air conditioning (HVAC) controls are calibrated more frequently to better pre-empt user needs. Machine learning algorithms can use real-
---
[ref_id=iea2025] time weather, occupancy and indoor temperature data to map the physical properties of a building, which in turn enables AI models to discover thermodynamic equations that most accurately forecast the future needs of occupants. Since AI-enhanced BEMS rely on cloudcomputing resources, these systems can make better use of external data points, such as electricity prices, grid frequency, weather forecasts, solar irradiance, outdoor air quality and local traffic density. All of this allows AI-enabled BEMS to deliver more comfortable energy services with less energy and lower costs.
---
[ref_id=iea2025] Buildings consume half of the electricity generated globally, but they remain largely passive consumers with little ability to adjust in response to grid conditions or price signals. As a result, they place a substantial burden on power systems: the sector contributes to 70% of peak electricity demand on average in advanced economies, and this share is set to increase
---
[ref_id=iea2025] in the near future with the electrification of heat, increased cooling access and EV charging. Consumption patterns in buildings are particularly misaligned with renewable generation, and in the early evening, electricity demand surges to levels as high as twice the night-time average. During heat or cold waves, consumption from buildings can become a major threat to grid stability.
---
[ref_id=luccioni2024] In Figure 3, we plot the mean query emissions for each model on a dataset-by-dataset basis. We can see that for the two _discriminative_ tasks, sentiment analysis (which includes SST 2, Rotten Tomatoes and IMDB datasets) and question answering (which encompasses SciQ, SQuAD and SQuAD v2) there is a clear distinction between task-specific discriminative models (in blue), which have less emissions than both multi-purpose sequence-to-sequence (in yellow) and decoder-only generative models (in green). Given that the y axis in Figure 3 is in logarithmic scale, this indicates that the difference is several orders of magnitude - e.g. with the most efficient task-specific models emit 0.3g of _𝐶𝑂_ 2 _𝑒𝑞_ per 1,000 inferences for extractive question answering on a dataset like SciQ, multi-purpose models emit 10g for the same task. This result follows intuitions derived from the model structures: while a task-specific model trained on binary text classification will carry out a softmax on a two-category vector to predict a class, a multi-purpose model will _generate_ ‘positive’ or ‘negative’, which logically requires more energy because the prediction is based on the model’s entire vocabulary. For the _generative_ task, summarization (represented by the SAMsum, XSum and CNN-Daily Mail datasets), the task-specific and multi-purpose models are closer in terms of emissions: task-specific sequence-to-sequence models
---
[ref_id=luccioni2024] generate 4-10g of _𝐶𝑂_ 2 _𝑒𝑞_ for 1,000 inferences, while multi-purpose models emit 20-30g for the same task. The difference appears to mostly come from model size – all of the task-specific summarization models we looked at were 600 million parameters at most, compared to the larger multi-purpose architectures, which attained the 11 billion parameters.
---
[ref_id=iea2025] At the same time, AI is also energy intensive. Globally, data centres consumed around 1.5% of electricity consumption in 2024. AI is only one of a range of workloads that data centres perform, but in anticipation of growing demand for AI-related services, investment in data
---
[ref_id=iea2025] centres is growing rapidly (see Chapter 5) and the size of the largest data centres is increasing. In terms of power draw, a conventional data centre may be around 10-25 megawatts (MW) in size. A hyperscale, AI-focused data centre can have a capacity of 100 MW or more, consuming as much electricity annually as 100 000 households. AI-focused data centres are increasing in size to accommodate larger and larger models and growing demand for AI services. Historically, data centres have been highly concentrated in spatial terms, posing significant challenges to local grids given their substantial power draw.
---
[ref_id=rubei2025] Pinned-PDF table grid rubei2025:pdf5:table0 (physical page 5); row and column numbers follow PDF cell geometry.
Original parsed table region (verbatim pipe-delimited source extraction; no numeric normalization):
|**Model**|Llama3 8B - Instruct|
|---|---|
|**Snippets**|1,000|
|**PETs**|3|
|**Custom Prompts**|5|
|**Repetitions**|5|
|**Pause**|10 seconds|
|**Metrics (Performance)**|Energy Consumption, Execution Time|
|**Metrics (Accuracy)**|Exact Match, Edit Distance|




r0: c0[parsed]='**Model**' | c1[parsed]='Llama3 8B - Instruct'
r1: c0[parsed]='**Snippets**' | c1[parsed]='1,000'
r2: c0[parsed]='**PETs**' | c1[parsed]='3'
r3: c0[parsed]='**Custom Prompts**' | c1[parsed]='5'
r4: c0[parsed]='**Repetitions**' | c1[parsed]='5'
r5: c0[parsed]='**Pause**' | c1[parsed]='10 seconds'
r6: c0[parsed]='**Metrics (Performance)**' | c1[parsed]='Energy Consumption, Execution Time'
r7: c0[parsed]='**Metrics (Accuracy)**' | c1[parsed]='Exact Match, Edit Distance'

Return STRICT JSON with the following keys, in this order:
- explanation          (1–3 sentences explaining how the context supports the answer AND how you use the answer_unit; or "is_blank")
- answer               (short sentence in natural language)
- answer_value         (string with ONLY the numeric or categorical value in the requested unit, or "is_blank")
- ref_id               (list of document ids from the context used as evidence; or "is_blank")



[ref_id=luccioni2024]
(Selective recovery [T_off_passage_child_descent]: luccioni2024:sec6:p7:s121, p.6)
Mean and standard deviation of energy per 1,000 queries for the ten tasks examined in our analysis. We can also observe that there is a large variation in the amount of energy used, from the least energy-intensive
task, text classification, with mean consumption of 0.002 KwH per 1,000 inferences, to the most energy-intensive one,
image generation, whose mean consumption is 2.9kWh. This means that the different models examined in our study
can vary by a factor of over 1450 in terms of the energy required to perform the same number of inferences.
[/ref_id=luccioni2024]

[ref_id=husom2024]
(Selective recovery [T_off_passage_child_descent]: husom2024:sec9:p13:s299, p.9)
Our ablation study reveals
that hardware configuration has minimal impact once
model type is known, indicating that energy optimization
should prioritize model selection and response length
control over hardware choices. 4.3.5 RQ5 (variability in energy consumption for the same
prompt across multiple executions and different models)
gemma_2bgemma_7bgemma2_2bllama3_8bllama3.2_1b
phi_2b
qwen2_7b
laptop2
0.00000
0.00005
0.00010
0.00015energy_consumption_llm (kWh)
(a) Variation in energy consump-
tion per prompt for the same
prompt run multiple times on
seven models. gemma_2bgemma_7bgemma2_2bllama3_8bllama3.2_1b
phi_2b
qwen2_7b
laptop2
2
3
4energy_per_token (kWh)
1e 7
(b) Variation in energy consump-
tion per token for the same
prompt run multiple times on
seven models.
[/ref_id=husom2024]

JSON Answer:
~~~~~~~~
