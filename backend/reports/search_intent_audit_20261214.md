# Kiểm tra truy xuất theo ý định câu hỏi — 14/12/2026

22 câu truy vấn gửi qua /api/search ở cả ba chế độ với k=3, trên 7.000 đoạn gốc và 3 đoạn tải lên. Một lượt đọc tiêu đề và đoạn trích để xác định vị trí đầu tiên đáp ứng câu hỏi. Đây là đánh giá phát triển, chưa phải nhãn liên quan độc lập hay thẩm định nội dung y khoa.

| # | Câu hỏi | Chủ đề chính API nhận | Từ khóa | Ngữ nghĩa | Hybrid | Nhận xét |
|---:|---|---|---:|---:|---:|---|
| 1 | Tôi bị đau chân ngã bong gân | bong gân | 1 | 1 | 1 | Bài đầu nói trực tiếp về bong gân ở chân. |
| 2 | Theo MED13-HEN, hen phế quản thường nặng hơn vào lúc nào? | MED13-HEN, hen phế quản | 1 | 1 | 1 | Cả ba lấy đúng hồ sơ hen và đoạn HEN-2 nêu thời điểm. |
| 3 | Nhãn hồ sơ thử nghiệm của tài liệu MED13-DTD là gì? | MED13-DTD | 1 | 1 | 1 | Cả ba trả đúng hồ sơ đái tháo đường với nhãn M13-NOI-TIET. |
| 4 | Tài liệu MED13-ZZ99 có nhãn hồ sơ gì? | MED13-ZZ99 | Rỗng ✓ | Rỗng ✓ | Rỗng ✓ | Cả ba trả rỗng cho mã giả. |
| 5 | Nguyên nhân viêm xoang là gì? | viêm xoang | 1 | 1 | 1 | Đoạn đầu của từng chế độ đều có nguyên nhân viêm xoang. |
| 6 | Không bị sốt nhưng tôi bị đau họng, nguyên nhân là gì? | đau họng | × | × | × | Các đoạn nghiêng về triệu chứng kèm sốt hoặc bối cảnh hậu COVID. Chưa giải thích phù hợp với mô tả không sốt. |
| 7 | Tôi bị đau đầu kèm buồn nôn | đau đầu, buồn nôn | 3 | 1 | 1 | Ngữ nghĩa và hybrid có đoạn mô tả đồng thời hai triệu chứng. Ở từ khóa, hai đoạn đầu liệt kê tác dụng của gừng hoặc vitamin C, hạng 3 mô tả hai triệu chứng trong cùng tình trạng. |
| 8 | Hay bị ợ nóng sau khi ăn thì làm sao? | ợ nóng | 1 | 1 | 1 | Từ khóa đưa lên bài về antacid. Ngữ nghĩa và hybrid đưa lên đoạn nói về ợ nóng sau bữa ăn trong bài về mật ong. Chấm độ liên quan của đoạn, chưa thẩm định khuyến cáo. |
| 9 | dau lung khi ngoi lau | dau lung | 1 | 1 | 1 | Bài cho dân văn phòng giải thích đau lưng liên quan ngồi lâu. |
| 10 | Chọn kem nền cho da dầu | kem nền | × | × | × | Bài kem nền BB đúng loại sản phẩm nhưng đoạn trả về thiếu tiêu chí cho da dầu. |
| 11 | Dấu hiệu viêm da tiếp xúc do mỹ phẩm | viêm da tiếp xúc | × | × | × | Các đoạn liệt kê tên bệnh trong dịch vụ da liễu hoặc bài khác, thiếu biểu hiện do mỹ phẩm. |
| 12 | Người bị tiểu đường nên ăn gì? | tiểu đường | × | 2 | 1 | Đoạn về người già chỉ khuyên tìm hiểu ăn gì. Ngữ nghĩa hạng 2 và hybrid hạng 1 có thông tin cụ thể về thực phẩm cho người tiểu đường. |
| 13 | Cách phòng ngừa sốt xuất huyết ở trẻ em | sốt xuất huyết | 2 | 3 | 3 | Từ khóa hạng 2 nêu biện pháp tránh muỗi cho trẻ. Ngữ nghĩa và hybrid hạng 3 ghép đúng biện pháp và đối tượng ngay trong đoạn. |
| 14 | Tôi muốn tìm hiểu vì sao tóc rụng sau sinh | tóc rụng | × | × | × | Nội dung nghiêng sang rụng tóc hậu COVID hoặc bối cảnh khác, thiếu nguyên nhân sau sinh. |
| 15 | Huyết áp cao có biểu hiện gì? | huyết áp cao | 3 | × | × | Từ khóa hạng 3 có thông tin trực tiếp về khả năng không có triệu chứng rõ. Các đoạn còn lại tập trung vào nguyên nhân, biến chứng hoặc vắc xin. |
| 16 | Thiếu sắt và thiếu canxi khác nhau thế nào? | thiếu sắt, thiếu canxi | × | × | × | Các đoạn bàn riêng về bổ sung sắt hoặc canxi, chưa giúp phân biệt hai tình trạng. |
| 17 | Làm sao phân biệt cảm lạnh và cúm? | cảm lạnh, cúm | × | × | × | Các đoạn chủ yếu về dinh dưỡng, phòng ngừa hoặc sự giống nhau. Chưa có điểm phân biệt. |
| 18 | Đục thủy tinh thể có dấu hiệu gì? | đục thủy tinh thể | 2 | 2 | 2 | Hạng 1 nói về điều trị. Hạng 2 liên hệ đục thủy tinh thể với nhìn mờ, đoạn ngữ nghĩa và hybrid mô tả rõ hơn. |
| 19 | Vì sao bị nổi mề đay? | nổi mề đay | 2 | 2 | 2 | Hạng 1 nói về diễn biến sau sinh. Hạng 2 nêu các tác nhân trong bài về trẻ em. |
| 20 | Kem chống nắng nào phù hợp cho da nhạy cảm? | kem chống nắng, da nhạy cảm | 1 | 1 | 1 | Đúng sản phẩm và loại da ngay ở hạng 1. |
| 21 | Trong tài liệu MED13-THA, nhãn hồ sơ thử nghiệm là gì? | MED13-THA | 1 | 1 | 1 | Cả ba lấy đúng hồ sơ MED13-THA. Bộ phân tích không còn coi “trong” là chủ đề. |
| 22 | Mất ngủ kéo dài ảnh hưởng gì đến trí nhớ? | mất ngủ kéo dài, trí nhớ | 1 | 1 | 1 | Đoạn đầu nêu mất ngủ liên quan đến trí nhớ kém và vai trò của giấc ngủ đối với trí nhớ. |

## Tóm tắt 21 câu cần tìm nội dung

| Chế độ | Đúng ở hạng 1 | Có đoạn đúng trong top 3 |
|---|---:|---:|
| Từ khóa | 9/21 | 14/21 |
| Ngữ nghĩa | 10/21 | 14/21 |
| Hybrid | 11/21 | 14/21 |
