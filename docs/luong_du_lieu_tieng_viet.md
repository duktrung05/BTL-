# Luồng dữ liệu MedFind tiếng Việt

Dự án chỉ vận hành trên nguồn `mtue29/vietnamese-medical-dataset`, revision `5dedcb22d80295e6e645d10eff5cdc42e66a9487`. Câu hỏi được chuẩn hóa Unicode NFC rồi tìm trực tiếp trong kho tiếng Việt.

## Chuẩn bị và huấn luyện

1. `download_vietnamese.py` tải nguồn và đối chiếu SHA-256.
2. `prepare_vietnamese.py` lấy `positive`, giữ tiêu đề/chuyên mục nguồn, loại trùng và xung đột; chia train/validation/test theo nhóm tiêu đề bài.
3. `audit_dataset.py` kiểm tra nhãn ngôn ngữ, ID, trùng nội dung và rò rỉ nhóm bài; xuất manifest và thống kê.
4. `ml.train_nb` chọn cấu hình Naive Bayes trên validation rồi đánh giá test.
5. `ml.build_search` tạo chỉ mục TF-IDF/KNN. `ml.build_semantic` tạo hai chỉ mục MiniLM đa ngôn ngữ hỗ trợ tiếng Việt.
6. `verify_project.py` kiểm tra hash dữ liệu, dự đoán NB trên test và API tìm kiếm/RAG.

Từ thư mục gốc: `python run_pipeline.py --semantic`. Máy đã có dữ liệu và model thì tìm kiếm, trả lời trích xuất chạy offline.

## Khi tra cứu

`frontend` → `server.py` → `SearchService` → chuẩn hóa câu hỏi → TF-IDF, ngữ nghĩa hoặc Hybrid → gợi ý chuyên mục NB → kết quả và nguồn. RAG dùng các đoạn được truy xuất để trả lời có citation. Tài liệu upload đi vào chỉ mục bổ sung qua luồng ingest hiện hành.

API giữ `lang=auto` và `lang=vi` cho cùng luồng tiếng Việt; không gọi dịch vụ dịch. `abstract` là tên trường nội bộ chứa đoạn kiến thức tiếng Việt. Bộ truy vấn đánh giá nằm ở `backend/data/evaluation/retrieval_queries.json`; kết quả ở `backend/reports/retrieval_review/`.

## Ngăn nạp nhầm dữ liệu

Audit, huấn luyện và lập chỉ mục từ chối tập trống hoặc bất kỳ dòng nào thiếu `language=vi`. Backend kiểm tra toàn bộ kho và nhãn ngôn ngữ của model, thay vì suy đoán từ tài liệu đầu tiên. Chỉ mục ngữ nghĩa được đối chiếu chữ ký corpus và revision model.

Ngày 02/12/2026, dữ liệu, artifacts, bộ chấm, báo cáo và PDF của luồng tiếng Anh đã được chuyển ra ngoài repo hoạt động, vào `../_archive/english-flow-retired-20261202/`. Không có bước nào trong pipeline đọc thư mục này. Git giữ lịch sử để truy vết; thư mục lưu trữ có `manifest.json` liệt kê các mục đã chuyển.

Các chỉ số cùng nhãn KNN và đồng xuất hiện cụm từ chỉ là proxy; kiểm tra API không thay thế đánh giá độ liên quan bởi người độc lập. Xem `backend/reports/verification.json` để biết kết quả kiểm tra runtime mới nhất.
