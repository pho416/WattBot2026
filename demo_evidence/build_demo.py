"""Build the evidence demo: data.js, pages/*.jpg and pdf/*.pdf next to this file.

Needs: pip install pymupdf
Usage: python demo_evidence/build_demo.py [--papers data/papers]

Queries, retrieved documents and the three samples come from the frozen log of the submitted run
(FINAL_PREDICTIONS.jsonl). Highlight positions are looked up again in the PDF that the answer cites.
"""
import argparse
import csv, json, shutil
from pathlib import Path
import pymupdf

OUT = Path(__file__).resolve().parent
REPO = OUT.parent
_ap = argparse.ArgumentParser(description="Build the evidence demo")
_ap.add_argument("--papers", type=Path, default=REPO/"data/papers", help="folder with the corpus PDFs, named <doc_id>.pdf")
PAPERS = _ap.parse_args().papers
R = pymupdf.Rect

# marks: ("text", s, k) highlights s; ("row", y0, y1, x0, x1, k) boxes a table row or bar; ("rowtext", s, y, k) highlights s near y; k=1 marks the key value
CASES = [
 dict(id="q010", kind="Đoạn văn", vi="Năm 2024, trung tâm dữ liệu chiếm bao nhiêu phần trăm lượng điện tiêu thụ toàn cầu?",
  ans="1,5%", why="Con số nằm ngay trong một câu của báo cáo IEA.",
  ev=[dict(doc="iea2025", page=14, note="Báo cáo ghi trực tiếp: trung tâm dữ liệu chiếm khoảng 1,5% điện năng thế giới năm 2024.",
     marks=[("text","Data centres accounted for around 1.5% of the world’s electricity consumption in 2024",0),("text","around 1.5%",1)])]),
 dict(id="q005", kind="Bảng", vi="Với GPT-3 chạy ở trung tâm dữ liệu tại Arizona, bao nhiêu yêu cầu của người dùng thì tiêu thụ hết một chai nước 500 ml?",
  ans="16,7 yêu cầu", why="Phải đọc đúng hàng Arizona và đúng cột “# of Requests for 500ml Water”.",
  ev=[dict(doc="li2025b", page=5, note="Bảng 1: hàng Arizona, cột cuối “# of Requests for 500ml Water” = 16.7.",
     marks=[("text","Table 1:",0),("text","# of Requests",0),("text","for 500ml",0),("row",139,148.5,88,522,0),("text","16.7",1)])]),
 dict(id="q165", kind="Bảng, đổi đơn vị", vi="Khi huấn luyện một mô hình cỡ Llama-3.1 tại Altoona, Iowa, chi phí sức khỏe ước tính là bao nhiêu USD?",
  ans="2.510.000 USD", why="Bảng ghi 2,51 triệu USD, câu hỏi cần đơn vị USD nên phải đổi: 2,51 × 1.000.000.",
  ev=[dict(doc="han2024", page=11, note="Bảng 3: hàng Altoona, IA ghi 2.51 (1.84, 3.17), đơn vị triệu USD.",
     marks=[("text","Table 3",0),("rowtext","Health Cost",588,0),("row",624,632,108,524,0),("text","2.51",1)])]),
 dict(id="q328", kind="Bảng, tính toán", vi="Bao nhiêu lần huấn luyện Meena thì tốn tổng năng lượng bằng một lần huấn luyện GPT-3?",
  ans="5,55 lần", why="Không có sẵn đáp án: lấy hai số trong cùng một hàng rồi chia, 1.287 ÷ 232 ≈ 5,55.",
  ev=[dict(doc="patterson2021", page=6, note="Bảng 4, hàng Energy Consumption (MWh): Meena 232, GPT-3 1.287.",
     marks=[("rowtext","Meena",242,0),("text","GPT-3",0),("row",539.5,551.5,37,578,0),("rowtext","232",540,1),("rowtext","1,287",540,1)])]),
 dict(id="q254", kind="Đúng / sai, hai nguồn", vi="Đúng hay sai: các trung tâm dữ liệu AI mới thường dùng làm mát bằng không khí vì mật độ công suất máy chủ cao?",
  ans="Sai", why="Tài liệu nói ngược lại: làm mát bằng chất lỏng. Nguồn thứ hai xác nhận.",
  ev=[dict(doc="li2025b", page=3, note="Câu gốc: trung tâm dữ liệu mới dành cho huấn luyện AI thường dùng làm mát bằng chất lỏng do mật độ công suất cao.",
      marks=[("text","new data centers dedicated to AI training often",0),("text","rely on liquid cooling due to the high server power densities",1)]),
      dict(doc="chen2025grid", page=3, note="Bảng so sánh: trung tâm dữ liệu thường dùng làm mát không khí, trung tâm dữ liệu AI dùng chất lỏng hoặc kết hợp.",
      marks=[("text","Primarily air cooling",0),("text","Liquid cooling (direct-to-chip, immersion) or hybrid cooling",1)])]),
 dict(id="q002", kind="Đoạn văn, hai nguồn", vi="Con số nổi tiếng “năm chiếc ô tô” về khí thải AI thực ra dựa trên quá trình nào, vốn ít khi được thực hiện?",
  ans="Neural architecture search (NAS) – tìm kiếm kiến trúc mạng", why="Hai bài báo cùng dẫn con số này về NAS.",
  ev=[dict(doc="luccioni2025c", page=4, note="Con số được tính cho NAS, một quá trình hiếm khi chạy so với huấn luyện thông thường.",
      marks=[("text","neural architecture search (NAS)",1),("text","about five times the emissions of a car during its lifetime",0),("text","less frequently than the average AI model training workload",0)]),
      dict(doc="dodge2022", page=3, note="Nguồn thứ hai: Strubell và cộng sự tính khí thải khi huấn luyện Transformer bằng NAS, tương đương năm chiếc ô tô.",
      marks=[("text","quantified the emissions produced by training a Transformer model with Neural Architecture search",0),("text","Neural Architecture search",1),("text","five cars",1)])]),
 dict(id="q349", kind="Đoạn văn, đối chiếu biểu đồ", vi="Trong tổng chi phí phát triển Gemini Ultra, bao nhiêu phần trăm dành cho nhân sự nghiên cứu và phát triển (tính cả cổ phần)?",
  ans="49%", why="Đáp án lấy từ câu văn ở trang 7. Biểu đồ ở trang 9 ghi cùng con số, dùng để đối chiếu.",
  ev=[dict(doc="cottier2024", page=7, note="Câu gốc: Gemini Ultra có tỷ lệ chi phí nhân sự R&D cao nhất, 49%.",
      marks=[("text","Gemini Ultra has the highest fraction of R&D staff cost at 49%",0),("text","cost at 49%",1)]),
      dict(doc="cottier2024", page=9, note="Hình 6b: thanh Gemini 1.0 Ultra, phần nhân sự R&D ghi 49%.",
      marks=[("rowtext","R&D staff (including equity)",300,0),("row",382,404,150,467,2),("rowtext","49%",390,1)])]),
 dict(id="q013", kind="Không có đáp án", vi="Năm 2023, mỗi phiên sử dụng ChatGPT tiêu thụ bao nhiêu gallon nước?",
  ans="Không đủ bằng chứng để trả lời", why="Tài liệu chỉ có lượng nước cho mỗi yêu cầu GPT-3, không có số cho mỗi phiên ChatGPT năm 2023.",
  ev=[dict(doc="li2025b", page=5, near=True, note="Số liệu gần nhất: “Water for Each Request” của GPT-3. Không phải mỗi phiên, không phải ChatGPT 2023, nên không dùng được.",
     marks=[("text","Table 1:",0),("text","Water for Each Request",1)])]),
]

rows = {}
for line in open(REPO/"frozen/submission_evidence_completion_20261203/FINAL_PREDICTIONS.jsonl", encoding="utf-8"):
    x = json.loads(line); rows[x["question_id"]] = x
sub = {r["id"]: r for r in csv.DictReader(open(REPO/"frozen/submission_final_20261203/submission_final.csv", encoding="utf-8-sig"))}
docs = json.load(open(REPO/"demo/data.json", encoding="utf-8"))["docs"]
(OUT/"pages").mkdir(exist_ok=True); (OUT/"pdf").mkdir(exist_ok=True)

def locate(pg, m):
    if m[0] == "row":  return [R(m[3], m[1], m[4], m[2])]
    if m[0] == "rowtext": return [r for r in pg.search_for(m[1]) if abs(r.y0-m[2]) < 6][:1]
    return pg.search_for(m[1])
out = []
for c in CASES:
    x, s = rows[c["id"]], sub[c["id"]]; rc = x["receipt"]
    evs = []
    for e in c["ev"]:
        src = PAPERS/f"{e['doc']}.pdf"; d = pymupdf.open(src); pg = d[e["page"]-1]; W, H = pg.rect.width, pg.rect.height
        img = f"pages/{e['doc']}_p{e['page']}.jpg"
        pg.get_pixmap(dpi=220).save(OUT/img, jpg_quality=88)
        if not (OUT/"pdf"/src.name).exists(): shutil.copy2(src, OUT/"pdf"/src.name)
        marks = []
        for m in e["marks"]:
            found = locate(pg, m)
            if not found: raise SystemExit(f"KHÔNG TÌM THẤY {c['id']} {e['doc']} p{e['page']} {m}")
            for r in found: marks.append(dict(x=r.x0/W, y=r.y0/H, w=r.width/W, h=r.height/H, k=m[-1], t=str(m[1])))
        evs.append(dict(doc=e["doc"], page=e["page"], pages=len(d), img=img, ratio=H/W, note=e["note"], near=e.get("near", False), marks=marks))
    # chỉ dùng tài liệu có thật trong trích dẫn của bài nộp (trừ minh họa "gần đúng")
    for e in evs: assert e["near"] or e["doc"] in s["ref_id"], (c["id"], e["doc"])
    seen = rc["visible_ref_ids"]
    out.append(dict(id=c["id"], kind=c["kind"], vi=c["vi"], en=s["question"], ans=c["ans"], why=c["why"], raw=s["answer_value"], unit=s["answer_unit"],
        queries=[q for q in rc["prv_planner"]["final_queries"] if q != s["question"]], seen=seen, votes=[v["parsed"]["answer_value"] for v in x["samples"]],
        cited=[] if s["ref_id"] == "is_blank" else [e for e in docs if f"'{e}'" in s["ref_id"]], ev=evs))
(OUT/"data.js").write_text("window.DEMO="+json.dumps(dict(docs={k: v["t"] for k, v in docs.items()}, cases=out), ensure_ascii=False)+";", encoding="utf-8")
print("OK", len(out), "câu;", {c["id"]: [len(e["marks"]) for e in c["ev"]] for c in out})
