# Kịch bản demo và bảo vệ bài cuối kì

## Chuẩn bị trước buổi trình bày

Mở http://127.0.0.1:8000 khi backend đang chạy và kiểm tra website hiện 4.699 abstract. Nếu cần khởi động lại, chạy `.\.runtime\python\python.exe -m server` từ thư mục gốc dự án. Tìm tiếng Anh không cần Internet khi dữ liệu và artifacts đã được tạo; dịch tiếng Việt qua MyMemory cần Internet. Chuẩn bị sẵn `README.md`, báo cáo PDF, confusion matrix và hai file metrics NB/KNN.

## Luồng trình bày đề xuất

1. **Nêu bài toán:** tìm abstract y khoa tiếng Anh theo nội dung, kết hợp phân loại và truy xuất. Kho gồm năm nhóm bệnh; tiêu đề là phần suy ra từ abstract.
2. **Giải thích dữ liệu:** nguồn có 14.438 dòng; lọc nội dung đa nhãn để làm bài toán đơn nhãn, giới hạn quy mô còn 4.699; chia 70/15/15 có phân tầng, seed 42.
3. **Demo truy vấn:** bấm chủ đề Tim mạch hoặc nhập `điều trị tăng huyết áp`. Chỉ ra bản dịch tiếng Anh, nhóm NB gợi ý và các kết quả KNN. Thử nút sửa bản dịch. Có thể nhập trực tiếp `coronary artery disease hypertension blood pressure treatment` nếu không dùng dịch.
4. **Giải thích kết quả:** nhãn gợi ý đến từ NB; thứ tự tài liệu đến từ cosine. Điểm cosine không phải xác suất đúng. Mở một abstract để xem nội dung đầy đủ.
5. **Demo gợi ý tài liệu:** bấm `Tìm tài liệu tương tự`; giải thích rằng hệ thống dùng abstract vừa chọn làm truy vấn và loại chính nó khỏi kết quả.
6. **Demo bộ lọc:** chọn nhóm hoặc bấm `Tìm trong nhóm này`. Chỉ rõ mặc định tìm toàn kho để lỗi phân loại NB không khóa mất tài liệu.
7. **Demo input không phù hợp:** nhập `xyzzyqwerty !!!`; hệ thống yêu cầu mô tả tiếng Anh thay vì tự gán nhãn từ class prior.
8. **Đưa kết quả thực nghiệm:** NB Accuracy 77,76%, Macro F1 0,7804; KNN tỷ lệ cùng nhãn top 5 là 64,08% trên tập truy vấn test. Gọi đúng đây là chỉ số proxy theo nhãn nguồn.
9. **Phân tích giới hạn:** lớp bệnh lý chung yếu; bản dịch thuật ngữ cần kiểm tra, dịch vụ dịch có hạn mức và cần Internet; không có đánh giá mức liên quan chuyên môn bởi con người, không có toàn văn/DOI, chưa kiểm tra trực quan đầy đủ trên nhiều màn hình.

## Câu hỏi nên giải thích được

- Vì sao TF-IDF giúp giảm ảnh hưởng của từ xuất hiện phổ biến? Vì sao chuẩn hóa L2?
- NB học prior và xác suất từ theo lớp thế nào? Alpha smoothing dùng để làm gì?
- KNN ở đây làm truy xuất láng giềng, không phải một classifier bỏ phiếu theo nhãn.
- Vì vector đã chuẩn hóa, tích vô hướng tương đương cosine như thế nào?
- Vì sao fit vocabulary/IDF trên tập tham chiếu, không fit trên test hoặc từng truy vấn?
- Vì sao dùng validation để chọn NB và để test đánh giá sau cùng?
- Vì sao kết quả cùng nhãn chưa chứng minh tài liệu liên quan tới đúng câu hỏi?
- Vì sao không tự động lọc cứng theo nhãn NB?

## Ví dụ cần phân tích trung thực

Trong kiểm tra HTTP đã lưu, truy vấn `Crohn disease inflammatory bowel colon` được NB gán nhóm tiêu hóa nhưng tài liệu top 1 mang nhãn bệnh lý chung. Đọc abstract thật qua web trước khi nhận xét: khác nhãn không tự động đồng nghĩa sai chủ đề, cũng không đủ chứng minh đúng chủ đề. Dùng ví dụ này để phân biệt phân loại với truy xuất và nêu giới hạn của phép đo cùng nhãn.

Nếu chạy server trong terminal, nhấn `Ctrl+C` để dừng. Nếu sao chép dự án sang máy khác mà thiếu artifacts/dữ liệu, chạy `python run_pipeline.py` trước buổi demo. Không cần tạo script bấm đúp.
