# Ba bộ tài liệu thử RAG

Mỗi tệp JSON là một bộ gồm 3 bản ghi có `title`, `category`, `content`. Có thể tải từng tệp ở mục **Thêm tài liệu riêng vào RAG** trên giao diện MedFind. Các đoạn là bản tóm tắt tiếng Việt để kiểm thử, không phải hướng dẫn chẩn đoán hay điều trị.

| Bộ | Tệp | Câu hỏi thử | Điều cần thấy trong câu trả lời hoặc nguồn |
|---|---|---|---|
| Tăng huyết áp | `01_tang_huyet_ap.json` | Vì sao cần đo huyết áp dù không có triệu chứng? | Nguồn upload nói tăng huyết áp thường không có triệu chứng; đo huyết áp để phát hiện. |
| Đái tháo đường | `02_dai_thao_duong.json` | Vì sao cần kiểm tra định kỳ mắt, thận, thần kinh và bàn chân ở người đái tháo đường? | Nguồn upload nhắc tới phát hiện biến chứng sớm. |
| Chăm sóc thai kỳ | `03_cham_soc_thai_ky.json` | Trong chăm sóc trước sinh của WHO, khi nào cần đo huyết áp, cân nặng và chỉ số khối cơ thể? | Nguồn upload nêu đo ở mỗi lần tiếp xúc trong thai kỳ. |

Khi thử, để bộ lọc chuyên mục ở **Tất cả**, chọn **Trả lời RAG** và kiểm tra phần nguồn có tên tệp vừa tải lên. Bộ sinh mặc định là trích xuất nên câu trả lời có thể sao lại một câu liên quan, kèm citation `[n]`; hãy đối chiếu citation với nội dung nguồn. Các câu hỏi trong bảng đã được kiểm tra với chế độ Hybrid, 8 nguồn và bộ sinh trích xuất. Câu hỏi ngắn, chung chung có thể khiến bộ sinh chọn câu từ kho gốc dù đã truy xuất được tệp upload.

Nguồn để đối chiếu nội dung:

- [WHO — Hypertension](https://www.who.int/news-room/fact-sheets/detail/hypertension)
- [WHO — Diabetes](https://www.who.int/news-room/fact-sheets/detail/diabetes)
- [WHO — Antenatal care interventions](https://www.who.int/teams/maternal-newborn-child-adolescent-health-and-ageing/handbooks/programme-manager-s-handbook-mncah/recommendations-on-interventions-along-life-course/maternal/)
- [WHO — Daily iron and folic acid supplementation during pregnancy](https://www.who.int/tools/elena/interventions/daily-iron-pregnancy)
