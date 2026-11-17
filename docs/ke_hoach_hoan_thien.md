# Kế hoạch hoàn thiện bài cuối kì

## Mục tiêu và phạm vi đã chốt

Ứng dụng Naive Bayes và KNN để gợi ý nhóm bệnh, tìm abstract y khoa tiếng Anh trên web chạy tại máy. Dùng dataset và code hiện có. Không thêm chatbot, tài khoản, database hay dịch vụ cloud.

## Các chặng thực hiện

| Chặng | Công việc | Đầu ra và điều kiện hoàn thành |
|---|---|---|
| 1. Môi trường và dữ liệu | Có Python chạy được; tải dữ liệu; làm sạch, chia tập, audit; chạy lại NB | Dữ liệu thật, manifest, kết quả tests và báo cáo NB mới |
| 2. KNN | TF-IDF + cosine; lấy top-k, lọc nhóm tùy chọn; xử lý không có từ phù hợp; loại tự khớp khi đánh giá | Chỉ mục tìm kiếm, kiểm thử xếp hạng và báo cáo truy xuất trên tập giữ riêng |
| 3. Web | Backend nối NB và KNN; trang nhập truy vấn tiếng Anh; ví dụ, nhãn gợi ý, kết quả và xem abstract | Chạy từ trình duyệt; model nạp một lần; không huấn luyện trong mỗi lượt tìm |
| 4. Kiểm chứng | Unit/integration tests; chạy API thật; kiểm tra giao diện; kiểm tra dữ liệu, số liệu báo cáo | Kết quả thực thi và giới hạn được ghi rõ |
| 5. Bàn giao | Hướng dẫn lệnh terminal, sơ đồ luồng, báo cáo cuối và kịch bản demo | Người dùng mở web đã chạy sẵn và trình bày được vai trò hai thuật toán |

## Thiết kế tối thiểu

- Backend Python standard library, giữ Count/TF-IDF và Multinomial NB hiện có.
- KNN tìm láng giềng theo cosine trên vector TF-IDF chuẩn hóa L2; không cần thêm bộ phân loại KNN.
- NB gợi ý nhãn, KNN mặc định tìm toàn kho; người dùng có thể lọc theo nhãn.
- Một trang HTML/CSS/JavaScript; dữ liệu và model lưu thành file.
- Dữ liệu bài nộp là abstract; không mô tả là kho toàn văn hoặc tài liệu tiếng Việt.

## Đánh giá

Bổ sung sau khi hoàn thiện luồng chính: nhận truy vấn tiếng Việt, dịch qua MyMemory sang tiếng Anh, hiển thị bản dịch có thể sửa, rồi dùng NB/KNN như cũ. Dịch cần Internet; xử lý rõ lỗi dịch vụ/hạn mức. Không thêm mô hình dịch hoặc thư viện ML vào runtime ứng dụng.

- NB: chọn cấu hình trên validation; fit lại train + validation; đánh giá test; Accuracy, Macro F1 và confusion matrix.
- KNN: dùng test làm truy vấn, train + validation làm kho đánh giá, fit vocabulary/IDF trên kho đó. Báo cáo tỷ lệ kết quả cùng nhãn nguồn chỉ là proxy, không phải đánh giá mức liên quan chuyên môn.
- Ví dụ truy vấn theo chủ đề và phân tích lỗi phục vụ trình bày; không tự tuyên bố nhãn đã được chuyên gia xác nhận.
- Web: kiểm tra tìm, lọc, mở abstract, truy vấn rỗng/ngoài từ vựng, thông báo lỗi.

## Trạng thái lúc lập kế hoạch

Code NB và báo cáo cũ đã có. KNN/web chưa có. Checkout chưa có JSONL dữ liệu; Python chưa gọi được qua PATH. Các chặng chỉ được ghi hoàn thành sau khi có bằng chứng chạy. Kết quả cuối và các giới hạn sẽ ghi tại `docs/bao_cao_hoan_thien.md`.
