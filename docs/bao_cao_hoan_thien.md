# Báo cáo hoàn thiện MedFind

Ngày chạy xác nhận: 17/11/2026. Phạm vi: bài cuối kì, Naive Bayes + KNN và web tìm abstract tiếng Anh tại máy.

## Kết quả triển khai

| Chặng trong kế hoạch | Trạng thái | Bằng chứng |
|---|---|---|
| Python, dữ liệu và NB | Hoàn thành chạy | Python portable 3.11.9; 14.438 dòng tải thật; 4.699 dòng sau xử lý; audit PASS; 27 cấu hình NB chạy lại |
| KNN | Hoàn thành chạy | `ml/retrieval.py`, `ml/build_search.py`; chỉ mục 4.699 abstract; đánh giá 706 truy vấn test trên kho 3.993 mẫu |
| Backend và web | Đã triển khai, HTTP đã kiểm tra | `service.py`, `server.py`, `frontend/`; tìm, lọc, xem abstract, gợi ý tương tự, xử lý lỗi |
| Kiểm chứng | Đạt các kiểm tra tự động | 27/27 tests; hash manifest khớp; suy luận lại 706 test; 10 truy vấn HTTP tiếng Anh dữ liệu thật |
| Bàn giao | Đã có | README, lệnh terminal, kịch bản demo, kế hoạch và báo cáo này |
| Kiểm tra trực quan trình duyệt | Chưa xác nhận | Công cụ Windows dừng vì không xác định được URL hiện tại; không tuyên bố đã kiểm tra giao diện trực quan |

## Kết quả thuật toán

NB chọn cấu hình bằng validation Macro F1: TF-IDF unigram, `min_df=2`, `alpha=0.1`. Huấn luyện cuối dùng 3.993 mẫu train + validation; test 706 mẫu. Accuracy 0,777620, Macro Precision 0,780306, Macro Recall 0,782918, Macro F1 0,780375; đúng 549/706. Suy luận artifact đã được kiểm tra lại và khớp metrics đã ghi.

KNN dùng TF-IDF unigram `min_df=2`, chuẩn hóa L2 và cosine; trả top 5. Fit vocabulary/IDF trên train + validation; test chỉ là truy vấn đánh giá. Trung bình tỷ lệ tài liệu cùng nhãn trong top 5 là 0,640793; tỷ lệ top 1 cùng nhãn là 0,694051. Đây là chỉ số thay thế theo nhãn nguồn, chưa phải đánh giá mức liên quan của con người. Sau đánh giá, chỉ mục demo mở rộng kho lên 4.699 abstract nhưng giữ nguyên vocabulary/IDF.

## Các kiểm tra đã chạy

- 27 unit/integration tests bao phủ chuyển đổi dữ liệu, khử trùng/nhãn xung đột, chia tập, NB, metrics, đối chiếu cosine với công thức trực tiếp, lọc và loại tự khớp, không trả kết quả cosine bằng 0, từ chối query ngoài từ vựng, không học token từ dữ liệu giữ riêng, HTTP, dịch Việt-Anh, cache, giới hạn byte và lỗi mạng/hạn mức dịch.
- Tải thật hai CSV tác giả; chuẩn bị dữ liệu và audit: không trùng ID hoặc nội dung chuẩn hóa giữa các tập. Không kiểm tra trùng lặp ngữ nghĩa.
- Chạy lại đủ 27 cấu hình NB, chọn cùng cấu hình như báo cáo cũ; kiểm tra suy luận cả 706 mẫu test.
- `verify_project.py` xác nhận hash ba tập khớp manifest; model và chỉ mục nạp được; 10 truy vấn HTTP thật có top 5; xem chi tiết, tìm tương tự không tự trả lại tài liệu gốc, bộ lọc đúng nhãn; input trống/ký hiệu/từ ngoài từ vựng trả lỗi 400.
- JavaScript qua `node --check`. Frontend phục vụ được qua HTTP; chưa có bằng chứng thao tác JavaScript trên trình duyệt thật.
- 5 truy vấn tiếng Việt qua dịch vụ MyMemory thật đều trả đủ 5 tài liệu: tăng huyết áp, loét dạ dày, ung thư vú, động kinh và bệnh gan. Bản dịch và dự đoán được lưu trong `backend/reports/vietnamese_queries.json`; đây là kiểm tra chức năng, không phải đánh giá đầy đủ chất lượng dịch.

## File và cách chạy

Không dùng launcher bấm đúp. Mở http://127.0.0.1:8000 khi server đã chạy. Khởi động bằng `.\.runtime\python\python.exe -m server` từ thư mục gốc; gọi `run_pipeline.py` bằng Python 3.11+ để tái tạo kết quả. Chạy tests bằng `python -m unittest discover -s tests -v` tại `backend/`. Web chỉ dùng standard library; công cụ tạo PDF dùng dependency riêng trong `tools/`.

Nguồn bằng chứng: `backend/reports/nb_experiments.json`, `nb_test_metrics.json`, `data_audit.json`, `knn_metrics.json`, `knn_test_queries.csv`, `verification.json`, `demo_queries.json`; manifest và dữ liệu trong `backend/data/processed/`.

## Giới hạn khi viết báo cáo môn học

- Đã bổ sung dịch truy vấn Việt-Anh bằng MyMemory trước NB/KNN. Dịch cần Internet và gửi nội dung truy vấn đến nhà cung cấp; có hạn mức 500 byte/lượt và hạn mức ẩn danh theo ngày. Đây là lớp hỗ trợ nhập liệu, không thay hai thuật toán chính. Bản dịch hiện trên web và có thể sửa lại; abstract vẫn tiếng Anh. Chi tiết kiểm tra thực tế nằm trong `backend/reports/vietnamese_queries.json`.

- Năm nhóm bệnh, dữ liệu tiếng Anh, abstract thay vì bài toàn văn; title suy ra từ phần đầu nội dung.
- Gộp split nguồn và chia lại nội bộ; loại 6.140 dòng nhãn xung đột, giới hạn số mẫu mỗi lớp. Không trình bày như đánh giá toàn bộ benchmark gốc.
- Chưa có chuyên gia kiểm tra nhãn hoặc độ liên quan. File mẫu kiểm tra nhãn đã được tạo, chưa được con người hoàn thành; không tự đổi trạng thái thành đã review.
- F1 NB lớp bệnh lý chung khoảng 0,554. Không tuyên bố mô hình tối ưu hoặc độ chính xác đảm bảo cho mọi truy vấn.
- Kiểm tra browser bị công cụ chặn ở bước nhận diện URL; responsive layout được viết trong CSS nhưng chưa kiểm chứng trực quan trên desktop/mobile.
- Hoàn thành phạm vi chức năng và thực nghiệm tự động đã chốt. Cần người dùng kiểm tra màn hình thực tế trước buổi nộp; không bảo đảm điểm số khi chưa có rubric của giảng viên.
