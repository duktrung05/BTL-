"""Optional report generation; the web application itself needs no third-party packages."""

import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "backend" / "reports"
OUT = ROOT / "output" / "pdf"
OUT.mkdir(parents=True, exist_ok=True)
for name, filename in (("Arial", "arial.ttf"), ("Arial-Bold", "arialbd.ttf")):
    pdfmetrics.registerFont(TTFont(name, str(Path("C:/Windows/Fonts") / filename)))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial", boldItalic="Arial-Bold")
styles = getSampleStyleSheet()
for name in ("Normal", "BodyText", "Title", "Heading1", "Heading2", "Heading3"):
    styles[name].fontName = "Arial"
    styles[name].textColor = colors.HexColor("#183e37")
styles["BodyText"].fontSize = 10
styles["BodyText"].leading = 16
styles["BodyText"].spaceAfter = 9
styles["Title"].fontName = "Arial-Bold"
styles["Title"].fontSize = 27
styles["Title"].leading = 35
styles["Title"].alignment = TA_LEFT
styles["Heading1"].fontSize = 19
styles["Heading1"].leading = 27
styles["Heading1"].spaceAfter = 15
styles["Heading2"].fontName = "Arial-Bold"
styles["Heading2"].fontSize = 12
styles["Heading2"].leading = 18
styles["Heading2"].spaceBefore = 13
styles["Heading2"].spaceAfter = 7
styles.add(ParagraphStyle(name="Cell", fontName="Arial", fontSize=9, leading=14, textColor=colors.HexColor("#183e37")))
styles.add(ParagraphStyle(name="SmallReport", fontName="Arial", fontSize=8, leading=12, textColor=colors.HexColor("#617365"), spaceAfter=8))


def p(text, style="BodyText"):
    return Paragraph(text, styles[style])


def table(rows, widths):
    cells = [[p(escape(str(value)), "Cell") for value in row] for row in rows]
    result = Table(cells, colWidths=widths, hAlign="LEFT", repeatRows=1)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e4eddd")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f7f9f4"), colors.white]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("LINEBELOW", (0, 0), (-1, 0), .5, colors.HexColor("#b8cbb0")),
    ]))
    return result


def footer(canvas, document):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#dce3d7"))
    canvas.line(20*mm, 18*mm, 190*mm, 18*mm)
    canvas.setFont("Arial", 8)
    canvas.setFillColor(colors.HexColor("#718077"))
    canvas.drawString(20*mm, 12*mm, "MedFind | Bài cuối kì | Kiểm chứng 17/11/2026")
    canvas.drawRightString(190*mm, 12*mm, str(document.page))
    canvas.restoreState()


def main():
    nb = json.loads((REPORTS / "nb_test_metrics.json").read_text(encoding="utf-8"))
    knn = json.loads((REPORTS / "knn_metrics.json").read_text(encoding="utf-8"))
    verification = json.loads((REPORTS / "verification.json").read_text(encoding="utf-8"))
    story = [
        p("KẾ HOẠCH VÀ KẾT QUẢ HOÀN THIỆN", "SmallReport"),
        Spacer(1, 8*mm), p("MedFind<br/>Gợi ý và tìm<br/>abstract y khoa", "Title"),
        Spacer(1, 6*mm),
        p("Ứng dụng <b>Naive Bayes + KNN</b> trên website chạy tại máy. Nhận truy vấn tiếng Việt qua bước dịch MyMemory trực tuyến hoặc tìm trực tiếp bằng tiếng Anh. Phạm vi dành cho báo cáo môn học: dữ liệu, thuật toán, thực nghiệm và luồng tìm kiếm."),
        p("1. Kế hoạch đã thực hiện", "Heading2"),
        table([
            ["Chặng", "Đầu ra", "Trạng thái"],
            ["1. Môi trường, dữ liệu", "Python portable; tải, làm sạch, chia tập; huấn luyện lại NB", "Đã chạy"],
            ["2. Truy xuất KNN", "TF-IDF + cosine; top-k; đánh giá trên truy vấn test", "Đã chạy"],
            ["3. Web demo", "Nhập truy vấn, gợi ý nhóm, lọc, đọc abstract, tìm tương tự", "Đã triển khai; HTTP đạt"],
            ["4. Kiểm chứng", "Tests, hash dữ liệu, suy luận NB, HTTP dữ liệu thật", "Đạt tự động; browser chưa xác nhận"],
            ["5. Bàn giao", "Lệnh terminal, README, kịch bản demo, báo cáo", "Đã có"],
        ], [34*mm, 96*mm, 40*mm]),
        Spacer(1, 6*mm),
        p("Không mở rộng sang chatbot, LLM, tài khoản, database hoặc cloud. Backend và web dùng Python standard library; bộ tạo PDF là công cụ riêng.", "SmallReport"),
        PageBreak(),
        p("2. Dữ liệu và luồng xử lý", "Heading1"),
        p("Nguồn được tải thật từ CSV của Medical Abstracts TC Corpus, có 14.438 dòng. Loại 6.140 dòng có nội dung xuất hiện dưới nhiều nhãn; còn 8.298 dòng, sau đó giới hạn tối đa 1.000/lớp để có 4.699 abstract."),
        table([
            ["Nhóm", "Train", "Validation", "Test"],
            ["Tim mạch", 700, 150, 150], ["Tiêu hóa", 489, 104, 106],
            ["Bệnh lý chung", 700, 150, 150], ["Khối u", 700, 150, 150], ["Thần kinh", 700, 150, 150],
            ["Tổng", 3289, 704, 706],
        ], [77*mm, 29*mm, 35*mm, 29*mm]),
        p("Chuẩn bị một lần", "Heading2"),
        p("Dữ liệu nguồn → chuẩn hóa, khử trùng → chia có phân tầng, seed 42 → chọn NB bằng validation → fit lại train + validation → đánh giá test → lưu model và chỉ mục tìm kiếm."),
        p("Mỗi lượt tìm trên web", "Heading2"),
        p("Truy vấn tiếng Việt → MyMemory dịch sang tiếng Anh → vector TF-IDF → NB gợi ý nhóm bệnh; KNN tìm k abstract gần nhất theo cosine → hiển thị kết quả và bản dịch có thể sửa. Truy vấn tiếng Anh đi thẳng vào TF-IDF. Bộ lọc nhóm là tùy chọn; model không học lại theo từng truy vấn."),
        p("Vai trò hai thuật toán", "Heading2"),
        p("<b>Naive Bayes:</b> nội dung thuộc nhóm bệnh nào?<br/><b>KNN:</b> những abstract nào gần nội dung đang tìm? Chức năng tìm tương tự dùng abstract vừa chọn làm truy vấn và loại chính tài liệu đó."),
        p("Giới hạn dữ liệu: tiếng Anh, abstract thay vì toàn văn, tiêu đề suy ra từ nội dung; không có DOI/PMID riêng. Tập được lọc và chia lại nội bộ, không dùng kết quả như cùng thiết lập benchmark gốc.", "SmallReport"),
        PageBreak(),
        p("3. Kết quả thực nghiệm", "Heading1"),
        p("Naive Bayes", "Heading2"),
        p("Chạy lại đủ 27 cấu hình. Chọn TF-IDF unigram, min_df=2, alpha=0.1 theo Macro F1 validation. Mô hình cuối học trên 3.993 mẫu; test 706 mẫu."),
        table([
            ["Chỉ số test", "Giá trị"],
            ["Accuracy", f"{nb['test_metrics']['accuracy']:.6f} (549/706 đúng)"],
            ["Macro Precision", f"{nb['test_metrics']['macro_precision']:.6f}"],
            ["Macro Recall", f"{nb['test_metrics']['macro_recall']:.6f}"],
            ["Macro F1", f"{nb['test_metrics']['macro_f1']:.6f}"],
        ], [85*mm, 85*mm]),
        p("KNN / cosine", "Heading2"),
        p("Fit TF-IDF và lập kho đánh giá bằng train + validation. Dùng 706 abstract test làm truy vấn, không đưa chính truy vấn vào kho. Sau đánh giá, kho demo mở rộng lên 4.699 abstract, giữ nguyên vocabulary/IDF."),
        table([
            ["Chỉ số thay thế theo nhãn nguồn", "Giá trị"],
            ["Tỷ lệ cùng nhãn trung bình trong top 5", f"{knn['same_label_at_5']:.6f}"],
            ["Tỷ lệ top 1 cùng nhãn", f"{knn['top1_same_label_rate']:.6f}"],
            ["Số tài liệu trong kho đánh giá", knn["reference_documents"]],
            ["Số truy vấn test", knn["test_queries"]],
        ], [120*mm, 50*mm]),
        Spacer(1, 5*mm),
        p("<b>Cách diễn giải:</b> cùng nhãn nguồn chỉ là proxy cho truy xuất, không phải đánh giá liên quan bởi con người. Lớp bệnh lý chung có F1 NB khoảng 0,554; cần phân tích ví dụ lỗi, không chỉ báo cáo điểm tổng."),
        PageBreak(),
        p("4. Kiểm chứng và demo", "Heading1"),
        p("Bằng chứng thực thi", "Heading2"),
        p("• 27/27 unit/integration tests đạt; có kiểm tra dịch, cache và lỗi dịch vụ.<br/>• Hash ba tập dữ liệu khớp manifest; audit không có trùng ID hoặc nội dung chuẩn hóa giữa các tập.<br/>• Đã suy luận lại toàn bộ 706 mẫu test, metrics NB khớp artifact.<br/>• 10 truy vấn HTTP tiếng Anh với dữ liệu thật: tìm, lọc, xem chi tiết, gợi ý tương tự; input trống/ngoài từ vựng bị từ chối.<br/>• 5 truy vấn tiếng Việt gọi dịch vụ dịch thật, mỗi truy vấn trả đủ 5 kết quả; chi tiết ở vietnamese_queries.json."),
        p("Kịch bản dùng trên Windows", "Heading2"),
        p("1. Mở http://127.0.0.1:8000 khi backend đang chạy.<br/>2. Nhập điều trị tăng huyết áp hoặc bấm chủ đề mẫu.<br/>3. Xem bản dịch tiếng Anh, nhóm NB gợi ý và kết quả KNN.<br/>4. Mở abstract, tìm tài liệu tương tự; thử bộ lọc/sửa bản dịch.<br/>5. Nhập xyzzyqwerty !!! để kiểm tra thông báo lỗi.<br/>6. Nếu chạy server trong terminal, nhấn Ctrl+C để dừng."),
        p("Giới hạn cần nói rõ", "Heading2"),
        p("Dịch tiếng Việt cần Internet, gửi nội dung tới MyMemory; tối đa 500 byte UTF-8/lượt và có hạn mức theo ngày. Nên nhập có dấu, kiểm tra bản dịch thuật ngữ. Abstract giữ tiếng Anh. Kiểm tra browser chưa hoàn thành vì công cụ Windows dừng ở bước nhận diện URL; chưa xác nhận thao tác JavaScript/bố cục trên browser thật. Chưa có chuyên gia kiểm tra nhãn hoặc mức liên quan."),
        p("Đọc thêm và tái tạo", "Heading2"),
        p("README.md; docs/kich_ban_demo.md; docs/bao_cao_hoan_thien.md. Chạy python run_pipeline.py để tái tạo pipeline. Khởi động lại server bằng Python -m server tại backend/. Kết quả có tại backend/reports/; dữ liệu/model có sẵn tại máy cho demo offline. Không dùng script bấm đúp."),
        p("Nguồn: TimSchopf/medical_abstracts; sebischair/Medical-Abstracts-TC-Corpus; dữ liệu khai báo CC BY-SA 3.0. Dịch: mymemory.translated.net/doc/spec.php. Số liệu: nb_test_metrics.json, knn_metrics.json, verification.json, vietnamese_queries.json.", "SmallReport"),
    ]
    output = OUT / "ke_hoach_va_ket_qua_medfind.pdf"
    SimpleDocTemplate(str(output), pagesize=(210*mm, 297*mm), rightMargin=20*mm, leftMargin=20*mm, topMargin=22*mm, bottomMargin=25*mm, title="MedFind - Kế hoạch và kết quả hoàn thiện", author="MedFind course project").build(story, onFirstPage=footer, onLaterPages=footer)
    print(output)


if __name__ == "__main__":
    main()
