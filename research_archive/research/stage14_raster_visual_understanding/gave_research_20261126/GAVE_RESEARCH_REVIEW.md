# Đánh giá đề xuất GAVE và hướng phát triển phần Chart/Figure

Ngày: 2026-11-26. Đây là research, không phải development: không cài đặt, không chạy model mới, không gọi API trả phí.

Nguồn đối chiếu:
- `validity_audit_20261125/`, `fusion_20261125/`, `evidence_reasoning_20261126/`
- `data/raw/train_QA.csv`, `data/raw/test_Q.csv`, `data/raw/Score.py`
- README và LICENSE của các repository upstream, đọc trực tiếp ngày 2026-11-26

## 1. Kết luận ngắn

1. **Nguyên lý của GAVE đúng một phần, nhưng giả định trung tâm của nó không khớp với dữ liệu.** Phần lớn lỗi Qwen đã đo được là lỗi ngữ nghĩa: binding trục, chọn subplot, kiểu đáp án, suy luận phía sau. Lỗi đo số chiếm phần nhỏ. Geometry chỉ sửa được nhóm đo số.
2. **Trần lợi ích của raster đối với điểm WattBot rất thấp.** Điểm chính thức hiện tại là 0.843, mục tiêu 0.96, khoảng cách 0.117.
   - Câu chỉ trả lời được bằng hình: 5/245 câu train, khoảng 2%. 17/245 câu có cờ `Figure`.
   - Trên 5 câu figure-only của train, cách trả lời trực tiếp (D) hiện **đúng cả 5** (q511, q410, q264, q565, q566).
   - Kể cả perception hoàn hảo cũng chỉ thu hồi được khoảng ≤0.01–0.02 điểm. GAVE đầy đủ không thể là đòn bẩy chính để đạt 0.96.
3. **Ví dụ "plextract = phần geometry của GAVE" đúng về ý tưởng, nhưng không dùng nguyên được.**
   - LineFormer **không có license**.
   - plextract không nêu hỗ trợ log axis, dual axis, legend hay tên series. Đây đúng là những chỗ Qwen đang sai.
   - ChartRecover và Fovea không có license; Fovea cần GPT‑5.4‑mini trả phí và LoRA chưa xác minh.
   - Chỉ **ChartDete/CACHED (MIT, cả code lẫn weights)** và **PP‑OCRv5 (Apache‑2.0)** là sạch để tái sử dụng.
4. **Thứ tự ưu tiên đề xuất:**
   1. Đo xem khoảng cách 0.117 nằm ở đâu.
   2. Nối đường raster rẻ nhất: tự chọn figure + A1‑E0/D làm evidence → native LLM, đánh giá paired.
   3. Sửa lỗi ngữ nghĩa bằng tín hiệu xác định và nhất quán (màu legend, crop subplot, so sánh hai cách đọc).
   4. Chỉ thêm geometry hẹp (bar, stacked bar, step) khi bước 2 chứng minh raster thực sự quyết định câu trả lời.

## 2. Phân loại các failure trong bảng của prompt GAVE

| Case | Loại lỗi thật | Geometry có sửa được không | Trạng thái hiện tại |
|---|---|---|---|
| D10 | Đọc sai giá trị y trên đường | **Có** (calibration + trace) | E0 vẫn sai (10 J; đúng là ~21 J) |
| D14 | Binding trục kép (Facebook đọc theo trục phải) | **Không trực tiếp.** Đây là lỗi ngữ nghĩa; cần tín hiệu binding (mũi tên/màu trục, màu legend) | D và A1 **cùng sai, cùng giá trị 0.5** |
| D17 | Vị trí bước chuyển | Có (trace pixel cho 22.97 s) | E0 đã đúng (22 s, sát biên) |
| H08 | Gán nhầm subplot (dài/ngắn) | **Không.** Cần crop theo subcaption và suy luận ngữ nghĩa | D và A1 **cùng sai** |
| H16 | Phạm vi stacked bar (một đoạn vs tổng) | Có, nếu phát hiện được từng đoạn và nhóm đúng | D đúng (32); A1 sai |
| D16 | Paddle ghi đè giá trị đúng | Không liên quan; đã sửa bằng cách bỏ Paddle | Đã sửa |
| D06 | Output bị cắt cụt | Không liên quan (độ dài prompt/output) | E0 ổn |
| D24 | Downstream từ chối sai | Không. Lỗi reasoning/provenance | Còn |
| D21, H09, H14 | Kiểu đáp án sai, evidence đúng | Không cần geometry; tách reasoning là đủ | Đã sửa bằng A1‑S/E0 hoặc D |
| q511 | Quan hệ định tính | Không cần | D/A1 đều đúng |
| NH01 (mới) | Giá trị stacked sai | Có | Còn |
| NH04 (mới) | Binding series theo năm | Không. Lỗi ngữ nghĩa | Còn |

Tổng hợp:
- Geometry giúp trực tiếp **khoảng 4 case**: D10, H16, NH01, và D17 (đã sửa).
- Lỗi ngữ nghĩa mà geometry không sửa: **D14, H08, NH04**. Đây chính là các lỗi "ngớ ngẩn" bạn nhận thấy.
- Kiểu đáp án và reasoning: 4–5 case, đã hoặc có thể sửa bằng thiết kế tách perception khỏi reasoning (H1).

## 3. Tín hiệu không cần gold: hai cách đọc độc lập

So sánh D (trả lời trực tiếp) với A1 (evidence + đáp án) trên các câu chart dương tính (dev 24 + holdout 18):

| | Đồng ý và đúng | Đồng ý nhưng sai | Bất đồng |
|---|---:|---:|---:|
| Dev | 16 | 1 (D14) | 7 |
| Holdout | 13 | 1 (H08) | 4 |

- Khi hai cách đọc đồng ý, **29/31 đúng (94%)**.
- Trong 11 ca bất đồng, có 10 ca ít nhất một bên đúng; chỉ D10 là cả hai cùng sai.
- Hai ca "đồng ý nhưng sai" đều là lỗi binding/subplot: thiên lệch có hệ thống của **cùng một model**. Tự kiểm tra nhất quán không bắt được loại này. Muốn bắt cần **một nguồn tín hiệu khác bản chất**, ví dụ màu pixel, vị trí legend, subcaption, chứ không phải thêm một lần hỏi Qwen.
- Lưu ý mẫu nhỏ và tập dev đã bị lộ; đây chỉ là chẩn đoán.

## 4. Kiểm chứng các repository (đọc trực tiếp ngày 2026-11-26)

| Thành phần | License | Weights | Môi trường | Làm được gì | Đánh giá |
|---|---|---|---|---|---|
| **ChartDete / CACHED** | MIT (code và weights; dữ liệu train CC BY‑NC‑SA) | HF `Pengyu965/ChartDete`: `checkpoint.pth` (18 lớp) + `bar_checkpoint.pth`, khoảng 3.1 GB | torch 1.13.1+cu117, mmcv‑full 1.7.2, mmdet 2.x, Python 3.8 | plot_area, x/y tick, tick label, legend patch/label/area, value_label, axis area; bar (detector riêng). **Không có line/point, không OCR, không calibration** | **Dùng được.** Thành phần cấu trúc tốt nhất |
| **PP‑OCRv5** | Apache‑2.0 | Có | PaddleOCR 3.x (đã có môi trường paddle legacy) | Đọc tick label, legend, value label kèm bbox | **Dùng được** |
| LineFormer | **Không có license** (issue #12 mở từ 06/2026) | Google Drive | torch 1.13.1, mmdet bản vendored, mmcv không pin | Line instance theo **pixel**; điểm báo cáo cao trên các dataset chuẩn; không nêu log/dual axis/step/tên series | **Rủi ro pháp lý**; chỉ dùng tham khảo cho đến khi có license |
| plextract (extract-line-chart-data) | MIT | Không ghi rõ | Python 3.10, torch 1.13.1, mmdet 2.28.2, phụ thuộc fork LineFormer (không license) | ChartDete → OCR → LineFormer → hiệu chỉnh pixel→giá trị; không nêu linear/log, legend hay series | Tham khảo logic calibration; không dùng làm pipeline chính |
| ChartRecover | Không có license (404) | Không có link | mmdet 3.3, torch 2.1 | Script bar/scatter, có file correct_coordinates | **Không dùng** |
| Fovea | Không có license (404) | LoRA chưa xác minh | Orchestrator GPT‑5.4‑mini (trả phí) + Qwen2.5‑VL‑7B fine‑tune | locate‑then‑measure; chỉ trục tuyến tính; dữ liệu tổng hợp | **Không dùng.** Chỉ mượn ý tưởng "chọn candidate rồi đo" |
| Nemotron graphic elements v1 | NVIDIA Open Model License | Tải được (git‑lfs) | PyTorch, YOLOX | **Chỉ các lớp chữ**: title, tick label, legend label/title, value/marker label. Không có plot area, tick mark, bar | Dự phòng cho value_label |
| ChartAgent (ACL 2026) | Không tìm thấy code công bố | — | Agent lặp nhiều bước | SOTA trên ChartBench/ChartX; +17.31% trên chart không có nhãn số | Không tái sử dụng được trực tiếp |

Lưu ý môi trường: CACHED và LineFormer đều cần torch 1.13 với mmcv/mmdet 1.x–2.x, không tương thích với venv VLM (torch 2.7, transformers 5.3). Bắt buộc dùng **process và venv riêng**, giao tiếp qua file hoặc JSON.

## 5. Nhận xét về prompt GAVE

**Điểm đúng:**
- Nguyên tắc "VLM lo ngữ nghĩa, geometry lo đo đạc".
- Giữ PP‑Chart2Table ngoài đường mặc định.
- Native LLM là nơi ra đáp án cuối và citation.
- Đòi provenance thật và cờ validation phải tương ứng với một kiểm tra thật.
- Cấm hard‑code; tách oracle khỏi runtime.
- Phải kiểm tra request serialize thật.
- Có bước tự chọn figure, mảnh còn thiếu lớn nhất của toàn bộ hướng raster.

**Điểm cần sửa:**
1. **Tiền đề "Qwen không đủ cho đo số và không gian" chỉ đúng một phần.** Lỗi khó nhất là binding ngữ nghĩa (mục 2–3), mà `semantic_binding_valid` trong prompt chưa gắn với kiểm tra độc lập nào. Thiếu thiết kế cụ thể cho binding thì GAVE sẽ đo rất chính xác một đối tượng sai.
2. **Phạm vi quá lớn so với lợi ích đo được.** Prompt bao gồm tự chọn figure, OCR, detector, calibration, binding, validation, recovery và tích hợp end‑to‑end, cộng nhiều model ngoài với môi trường xung đột. Trong khi đó trần lợi ích chỉ khoảng 1–2 điểm. Điều này mâu thuẫn với "không còn thời gian".
3. **Bảng failure làm phồng lợi ích kỳ vọng**: chỉ khoảng 4/12 case là việc của geometry.
4. **Thang ±0.1% của WattBot**: giá trị đo từ hình hầu như không bao giờ khớp scalar gold. Geometry có giá trị chủ yếu cho argmax/argmin/thứ tự (q410, q566), gold dạng khoảng (q565) và quan hệ. Nên giới hạn phép đo vào các loại này.
5. **"Không mở lại screening" nhưng lại tích hợp 4–6 họ model ngoài** là một vòng screening trá hình.
6. **Holdout mới chỉ có 6–12 hình**, không đủ để thấy cải thiện vài phần trăm.

**Nhận xét kèm theo (CACHED + LineFormer + plextract):** đúng hướng ở chỗ dùng model chuyên biệt thay vì tự viết OpenCV, và nhận xét "chỉ cần 4 năng lực, không screening" là hợp lý. Cần sửa ba chỗ:
- "LineFormer ưu tiên" vướng license.
- plextract không xử lý log axis, dual axis hay tên series.
- Bảng năng lực thiếu đúng thứ đang hỏng nhất: **tín hiệu binding ngữ nghĩa độc lập với Qwen**.

## 6. Hướng phát triển đề xuất (theo kỳ vọng giá trị)

**Bước 0 — đo khoảng cách 0.117 nằm ở đâu (không cần GPU).** Phân loại lỗi của BD_C2_V trên các câu train/dev đã chấm thành: retrieval miss, chọn sai đoạn bằng chứng, reasoning/tính toán, đơn vị, NA/abstention, citation, figure. Nếu nhóm figure chỉ chiếm 1–2 lỗi, dừng đầu tư geometry và chuyển sang Stage 15 (reasoning/citation).

**Bước 1 — đường raster tối thiểu end‑to‑end (rẻ nhất, cho câu trả lời quyết định):**
- Tự chọn figure bằng `ref_id` đã retrieve + caption + tham chiếu "Figure N" trong văn bản + inventory raster/vector có sẵn.
- Đo tỷ lệ chọn đúng figure trên 17 câu có cờ `Figure`, dùng gold figure chỉ để chấm.
- Đưa evidence A1‑E0 (và câu trả lời D như một quan sát phụ, gắn nhãn rõ) thành snippet `[ref_id=…; source_type=raster_figure]` vào request BD_C2_V. Bộ composer offline đã có ở `repro/stage15/raster_evidence_context.py`.
- Paired eval trên khoảng 24 câu tốn khoảng $0.02–0.11, cần bạn cho phép.

**Bước 2 — sửa lỗi ngữ nghĩa bằng tín hiệu khác bản chất (rẻ, nhắm đúng D14/H08/NH04):**
- *Ghép màu legend ↔ series:* lấy mẫu màu legend patch (dùng bbox của CACHED, hoặc Qwen chỉ ra mục legend). Kiểm tra pixel màu đó có nằm trên đường hoặc cột được đọc không. Kiểm tra này xác định và độc lập với Qwen.
- *Binding trục kép:* tìm màu hoặc mũi tên gắn với từng trục, kết hợp kiểm tra miền giá trị (ví dụ series đọc theo trục trái phải nằm trong khoảng tick trái). Nếu cả hai trục đều cho giá trị hợp lệ thì đánh dấu **không chắc chắn** thay vì chọn bừa.
- *Subplot:* crop từng panel cùng subcaption ((a)/(b)); hỏi Qwen theo từng panel; native LLM nhận evidence gắn nhãn panel.
- *Hai cách đọc:* D và E0 bất đồng → gắn cờ `uncertain` trong evidence, không tự chọn. Đồng ý không có nghĩa là đúng (mục 3).

**Bước 3 — geometry hẹp, chỉ khi Bước 1 chứng minh raster quyết định câu trả lời:**
- Bar và stacked bar trước (q410, q566, q565, H16, NH01): CACHED bar detector + PP‑OCRv5 tick label → calibration tuyến tính/log bằng RANSAC trên nhiều tick → cộng các đoạn cùng cột.
- Đầu ra là argmax/thứ tự/tổng, kèm sai số bằng |slope|·pixel.
- Line/step: dùng lại `repro/stage13/raster_classical.py` (trace theo màu; đã đo đúng P08 đến 0.1 s). LineFormer chỉ thêm vào khi có license và khi có case cần tách đường chồng nhau.
- Mỗi phép đo phải kèm binding đã qua Bước 2; nếu không có binding, chỉ trả về như ứng viên.

**Không làm:** ChartRecover, Fovea, ChartAgent agent loop, Paddle Chart2Table mặc định, thêm biến thể prompt dài (E1 đã bị cắt cụt), mở lại screening VLM.

## 7. Câu hỏi cần quyết định
1. Cho phép paired native eval khoảng $0.11 cho Bước 1? Đây là thông tin quyết định duy nhất về giá trị thật của raster.
2. Có bảng phân loại lỗi BD_C2_V nào mới hơn để làm Bước 0 không, hay cần dựng từ các run Stage 12–13?
