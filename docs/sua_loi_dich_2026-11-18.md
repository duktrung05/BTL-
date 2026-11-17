# Sửa lỗi truy vấn tiếng Việt — 18/11/2026

## Lỗi đã tái hiện

Gửi `tôi bị đau bụng` đến `/api/search?lang=vi` trên server đang chạy trả `search_query: I'm studying`, nhóm gợi ý `Neoplasms`, điểm 0,304945. Gọi trực tiếp MyMemory cùng câu, mã hóa UTF-8 đúng, cũng trả `I'm studying` trong `responseData.translatedText`.

Danh sách `matches` của dịch vụ có bản ghi nguồn `tôi bị đau bụng`, bản dịch sai `I'm studying`, `quality: 100`, `match: 0.99`, `created-by: MateCat`. Đây là dữ liệu phản hồi thực tế tại thời điểm kiểm tra, không phải cam kết rằng dịch vụ luôn trả như vậy. Backend cũ tin nguyên bản dịch và cache thành công trong tiến trình, sau đó đưa cùng câu sai vào cả NB và KNN.

Tài liệu API giải thích `mt=1` bật bản dịch máy trong kết quả, không phải chỉ nhận bản dịch máy hay bảo đảm bản dịch đúng: <https://mymemory.translated.net/doc/spec.php>.

## Thay đổi

- Dùng bảng sáu thuật ngữ cho toàn bộ câu triệu chứng đơn giản: đau bụng → abdominal pain, đau đầu → headache, đau ngực → chest pain, khó thở → shortness of breath, tiêu chảy → diarrhea, buồn nôn → nausea. Hỗ trợ một số tiền tố ngắn và dạng không dấu. Không dùng thay thế một phần câu rồi bỏ các chi tiết khác.
- Với câu khác qua MyMemory, kiểm tra các thuật ngữ đã biết còn trong bản dịch. Khi thiếu, chỉ xét bản dịch thay thế có đoạn nguồn khớp toàn bộ truy vấn và đúng cặp vi/en. Không có bản dịch phù hợp thì trả lỗi 503 trước phân loại/tìm kiếm; không cache kết quả bị từ chối.
- Web hiển thị truy vấn gốc, từ khóa tiếng Anh và nguồn chuyển ngữ thực tế. Metadata phản ánh cả bảng thuật ngữ và dịch vụ trực tuyến.
- Khởi động lại server dự án tại 127.0.0.1:8000 để nạp code mới và bỏ cache cũ.

## Xác minh

- `python -m unittest discover -s backend/tests -v`: 35/35 đạt bằng Python portable của dự án. Bao gồm lỗi dịch bị chặn trước NB/KNN, phản hồi HTTP 503, bản dịch thay thế sai đoạn nguồn/cặp ngôn ngữ, thiếu một trong nhiều triệu chứng, lỗi mạng, cache và giữ câu có phủ định/thời gian/vị trí khi chuyển cho dịch vụ.
- API với model/chỉ mục thật: `tôi bị đau bụng` → `abdominal pain`, engine `Medical glossary vi-en`, gợi ý `Digestive system diseases` / `Hệ tiêu hóa`, điểm 0,407715, trả đủ 5 tài liệu.
- Chrome: đã tải lại code mới, nhập đúng câu và gửi tìm kiếm; quan sát truy vấn gốc, `abdominal pain`, thông báo dùng bảng thuật ngữ, gợi ý `Hệ tiêu hóa` và 5 kết quả trong cây accessibility. Screenshot xác nhận khối từ khóa mới hiển thị.
- `backend/scripts/verify_vietnamese.py` kiểm tra HTTP với 5 chủ đề cũ và 3 câu triệu chứng, lưu kết quả trong `backend/reports/vietnamese_queries.json`. PASS chỉ xác nhận các điều kiện phần mềm được nêu trong script; không phải đánh giá ngữ nghĩa toàn bộ bản dịch hay độ liên quan tài liệu.

## Giới hạn còn lại

Bảng thuật ngữ chỉ có sáu triệu chứng. Kiểm tra bản dịch dựa trên từ/cụm từ, không chứng minh đúng toàn bộ ý nghĩa, phủ định, thời gian hay các thuật ngữ ngoài bảng. Câu phức tạp vẫn phụ thuộc MyMemory.

NB là mô hình gợi ý nhóm tài liệu; KNN/TF-IDF so khớp từ, không phải hệ chẩn đoán. Với `abdominal pain`, kết quả đầu hiện là abstract về động mạch chủ bụng thuộc nhóm tim mạch. Bộ lọc mặc định tìm tất cả nhóm nên điều này vẫn có thể xảy ra. Không sửa nhãn hay ép thứ hạng để làm đẹp ví dụ; chưa thực hiện đánh giá độ liên quan bằng người hoặc huấn luyện lại mô hình.
