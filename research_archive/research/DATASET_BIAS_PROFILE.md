# Phân bố và bias của dữ liệu câu hỏi WattBot 2026

Tính trực tiếp ngày 14/11/2026 từ `data/raw/train_QA.csv`, `test_Q.csv` và
`metadata.csv`; số liệu đầy đủ và regex nằm trong `DATASET_DISTRIBUTION.json`.
Không dùng 11 câu pilot để đại diện cho dataset. Không đọc đáp án, gold refs,
supporting materials; nhãn bằng chứng chỉ đọc ở 196 ID development, không ở
49 ID frozen validation. Với test chỉ dùng các trường câu hỏi/đơn vị/cohort công
khai, không đọc hay suy đoán nhãn ẩn.

## 1. Phân bố thực tế của toàn bộ câu hỏi gốc

| Thuộc tính công khai | Train, n=245 | Test, n=317 | Tổng, n=562 |
|---|---:|---:|---:|
| Cohort 2025 | 92 (37,6%) | 212 (66,9%) | 304 (54,1%) |
| Cohort 2026 | 153 (62,4%) | 105 (33,1%) | 258 (45,9%) |
| Có answer_unit cụ thể | 151 (61,6%) | 235 (74,1%) | 386 (68,7%) |
| answer_unit = is_blank | 94 (38,4%) | 82 (25,9%) | 176 (31,3%) |
| Có cụm “True or False” | 48 (19,6%) | 46 (14,5%) | 94 (16,7%) |
| answer_unit = percent | 27 (11,0%) | 50 (15,8%) | 77 (13,7%) |
| answer_unit = multiplier | 29 (11,8%) | 15 (4,7%) | 44 (7,8%) |
| Trung vị độ dài câu, từ theo regex | 22 | 20 | 21 |

Không có ID trùng, không có câu trùng nguyên văn sau khi chuẩn hóa chữ thường/
khoảng trắng trong mỗi split hoặc giữa train–test. Điều này **không loại trừ**
câu gần nghĩa, cùng số liệu, cùng tài liệu hoặc cùng mẫu hỏi.

`Cohort` là metadata cohort câu hỏi, **không phải** năm xuất bản tài liệu.
`answer_unit` có đơn vị là một chỉ báo nhu cầu xuất giá trị/đơn vị, không phải
nhãn chắc chắn “câu số”. Đặc biệt, `is_blank` ở cột đơn vị **không phải NA**.

## 2. Nhãn bằng chứng: số liệu thật, nhưng chỉ cho development

| Nhãn | Số câu /196 | Tỷ lệ |
|---|---:|---:|
| Quote | 157 | 80,1% |
| Table | 31 | 15,8% |
| Math | 22 | 11,2% |
| CrossPaper | 14 | 7,1% |
| Figure | 12 | 6,1% |
| Reconcile | 9 | 4,6% |
| is_NA | 5 | 2,6% |

Đây là nhãn **đa lựa chọn**: một câu có thể vừa Quote, vừa Math, vừa CrossPaper;
không cộng các tỷ lệ để tạo một phân bố 100%. Quote không đồng nghĩa với chỉ
tra một câu văn. Không có cơ sở dùng các tỷ lệ này làm phân bố nhãn của test.

## 3. Những bias chính và hàm ý

**Lệch miền và nguồn tài liệu.** Đây là closed-corpus scientific QA về tác động
môi trường/hạ tầng AI, không phải phân bố truy vấn chatbot phổ thông. Trên 562
câu, từ khóa AI/ML/model xuất hiện ở 307 câu (54,6%), năng lượng/điện/công suất
240 (42,7%), carbon/emissions 118 (21,0%), nước 61 (10,9%), data center 94
(16,7%). Đây là các nhóm regex chồng lấp, không phải phân loại chủ đề thủ công;
chẳng hạn “model” không bảo đảm mọi trường hợp đều là mô hình AI.

**Lệch lựa chọn nguồn và thời gian.** Metadata của 122 tài liệu có 114 paper,
8 report; 85 được ghi là preprint (69,7%), 29 peer-reviewed (23,8%), 8 “no”
(6,6%). Có 53 tài liệu mang năm 2025–2026 (43,4%). Đây là metadata có sẵn,
chưa kiểm chứng độc lập tình trạng xuất bản. Không thể coi mọi con số là một
đồng thuận khoa học: phải giữ nguồn, năm, phạm vi đo và tư cách “company claim”.
Chưa đo mức tập trung câu hỏi trên từng paper vì phân tích này không đọc gold refs.

**Lệch train–test đã đo được.** Tỷ trọng cohort 2026 giảm 29,3 điểm phần trăm từ
train sang test, trong khi câu có đơn vị cụ thể tăng 12,5 điểm phần trăm.
Multiplier giảm mạnh nhưng percent tăng. Vì vậy tối ưu cho nhiều câu so sánh hệ
số trong development chưa chắc là ưu tiên tối ưu cho test. Mối liên hệ giữa
cohort, độ khó và khả năng LLM từng thấy câu hỏi vẫn là giả thuyết, chưa được đo.

**Lệch dạng bằng chứng và mất cân bằng NA.** Trong development, Quote phổ biến;
Figure, CrossPaper, Reconcile và NA ít. Tổng điểm có thể che lỗi của các nhóm
hiếm. Riêng pilot có 2/11 câu NA (18,2%) và 3/11 CrossPaper (27,3%), cao hơn
rõ rệt 5/196 và 14/196 của development. Pilot còn được phân tích/tuning nhiều
lần, nên 0.845455 không phải ước lượng độc lập về generalization.

**Lệch do cách tạo benchmark và chấm điểm.** `CONTRIBUTE_QUESTIONS.md` yêu cầu
câu hỏi được kiểm tra từ nguồn, đáp án là số/thuật ngữ/Boolean và không trích
đáp án ngay trong câu hỏi. Câu hỏi cộng đồng đóng góp chỉ vào train, không vào
test. Đây là quy tắc tiếp nhận, không chứng minh nguồn gốc của mọi câu hiện có.
Benchmark ưu tiên câu trả lời có thể chấm chính xác; không đại diện cho năng lực
tổng hợp khoa học dài, tư vấn mở hoặc toàn bộ miền AI sustainability.

## 4. Cách dùng số liệu này

Giữ điểm chính thức không trọng số làm kết quả chính; báo cáo thêm theo cohort,
dạng đầu ra và nhãn bằng chứng ở development. Khóa sample trước khi đổi pipeline,
không chọn lại chỉ vì thấy kết quả kém. Có thể báo cáo thêm phép tái trọng số
theo cohort test công khai, nhưng phải ghi là phân tích độ nhạy, **không phải**
dự đoán Kaggle: chưa biết phân bố bằng chứng/NA và độ khó của test.

Sample nghiên cứu 64 câu đã khóa trước phân tích bias này được giữ nguyên; không
âm thầm lấy lại mẫu để khớp test. Cần tách lỗi answerability khỏi lỗi API, và
tách recall paper khỏi việc đã lấy đủ bảng, toán hạng, phạm vi và nguồn thực sự.
