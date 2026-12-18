# MedFind — Tra cứu kiến thức y khoa tiếng Việt

Luồng chính của MedFind là **tìm kiếm tài liệu bằng Naive Bayes và KNN**. Naive Bayes dự đoán chuyên mục; KNN trả về các đoạn có vector TF-IDF gần truy vấn nhất theo cosine. **RAG nâng cao** là chức năng bổ sung để hỏi đáp có nguồn và tra cứu thêm tài liệu tải lên. Nguồn mặc định là [mtue29/vietnamese-medical-dataset](https://huggingface.co/datasets/mtue29/vietnamese-medical-dataset).

Đây là tra cứu đoạn bài viết sức khỏe, không phải tìm abstract nghiên cứu hay hệ thống chẩn đoán. RAG trích xuất ngoại tuyến hoặc dùng Ollama cục bộ. Khi thiếu bằng chứng, hệ thống báo rõ và giữ riêng các đoạn đã tìm thấy để đối chiếu.

## Chạy demo

Python 3.11+; cài dependency nhỏ để hỗ trợ đọc PDF upload:

```bash
python -m pip install -r backend/requirements.txt
python run_pipeline.py
cd backend
python -m server
```

Mở <http://127.0.0.1:8000>. Lần chuẩn bị đầu tải khoảng 1,04 GB dữ liệu; sau đó tìm kiếm tiếng Việt chạy offline. Dừng server bằng `Ctrl+C`.

- Nhập tiếng Việt có dấu, ví dụ `chăm sóc trẻ sơ sinh`, `thực phẩm giàu vitamin`, `điều trị tăng huyết áp`.
- Trong **Tìm kiếm · Naive Bayes + KNN**, mặc định KNN tìm toàn kho gốc. Chọn **Theo dự đoán Naive Bayes** để tự động giới hạn KNN vào chuyên mục dự đoán cho mỗi truy vấn, hoặc chọn trực tiếp một chuyên mục. Điểm Naive Bayes mô tả dự đoán chuyên mục; điểm cosine mô tả độ giống giữa hai vector.
- Mở biểu đồ Naive Bayes để xem xác suất của từng chuyên mục. Mở **Vì sao KNN xếp đoạn này…** để xem tích hai trọng số TF-IDF đã chuẩn hóa L2 cho từng từ chung. Tám từ đóng góp cao nhất được liệt kê riêng, phần còn lại được cộng gộp.
- Chọn **Chữ lớn** khi trình chiếu. Mở **Đánh giá mô hình** ở đầu trang để xem điểm theo lớp, ma trận nhầm lẫn và so sánh truy xuất.
- Đọc nội dung hoặc tìm tài liệu tương tự; hệ thống loại chính đoạn vừa chọn khỏi kết quả tương tự.
- Chuyển sang **RAG nâng cao** để chọn phương pháp truy xuất và số nguồn. **Tìm nguồn** chỉ hiển thị kết quả; **Trả lời RAG** tạo câu trả lời có trích dẫn bằng chính phương pháp đã chọn.
- Không gọi MyMemory cho kho tiếng Việt. API nhận `lang=auto` hoặc `lang=vi`; `lang=en` trả lỗi rõ ràng.
- Chưa có chuyển truy vấn không dấu thành có dấu; nên nhập có dấu.

## Dữ liệu và cách chuyển đổi

Theo dataset card, dữ liệu được lấy từ bài viết của Nhà thuốc Long Châu. Kho được ghim ở revision `5dedcb22d80295e6e645d10eff5cdc42e66a9487`; downloader kiểm tra SHA-256 của tệp gốc. Giấy phép **Apache-2.0 do người phát hành dataset khai báo**; lưu nguồn và revision để truy vết.

Nguồn có **463.422 dòng triplet**, không phải 463.422 bài viết độc lập:

| Trường nguồn | Cách dùng |
|---|---|
| `positive` | Nội dung đoạn, lưu ở trường nội bộ `abstract` để giữ tương thích API |
| `meta.title` | Tiêu đề bài gốc; nhiều đoạn có thể chung tiêu đề |
| `meta.category` | Giữ nguyên ở `source_category`; lấy cấp đầu làm nhãn `category`, hợp nhất `nguoi-cao-tuoi` vào `nguoi_cao_tuoi` |
| `meta.article_id` | Giữ ở `source_section_id`; không mặc định đây là mã toàn bài |
| `anchor` | Giữ để tham khảo; không nối vào nội dung huấn luyện |
| `negative` | Không lập chỉ mục vì không có metadata riêng đáng tin cậy |

Pipeline đọc toàn bộ nguồn rồi:

1. Chuẩn hóa Unicode NFC và khoảng trắng; giữ đoạn dài 80–20.000 ký tự.
2. Loại các lần lặp của cùng `positive`. Loại đoạn trùng xuất hiện ở nhiều tiêu đề/nhãn và tiêu đề có nhãn cấp đầu xung đột.
3. Nhóm theo dấu vân tay của **tiêu đề chuẩn hóa**, vì các phần cùng bài có thể mang `article_id` khác nhau. Đây là cách nhóm bảo thủ; nguồn không có URL bài riêng để xác nhận chính xác mọi nhóm.
4. Chỉ giữ chuyên mục có ít nhất 20 nhóm bài. Chia các nhóm trong mỗi chuyên mục khoảng 70/15/15, seed 42.
5. Lấy mẫu tối đa 1.000 đoạn/chuyên mục, theo hạn mức từng split (700/150/150). Chuyên mục nhỏ có thể ít hơn. Không lấy các dòng đầu tiên làm mẫu.
6. Audit ID, nội dung và nhóm bài không trùng giữa các split.

Xem số liệu thực tế tại `backend/data/processed/summary.json`, manifest và `backend/reports/data_audit.json`. Có thể đổi quy mô bằng `python run_pipeline.py --max-per-category 2000`; dùng `--refresh` để tải lại đúng revision.

Nhãn là các chuyên mục biên tập của website, có thể chồng lấn về nội dung; không phải bộ nhãn bệnh chuẩn. File `manual_label_review.csv` dành cho rà soát; pipeline không tự coi nhãn đã được chuyên gia kiểm chứng.

## Mô hình và đánh giá

`SparseTextVectorizer` giữ ký tự Unicode tiếng Việt, chuyển về chữ thường và tách theo token chữ/số. Với tiếng Việt đây chủ yếu là token âm tiết; chưa dùng bộ phân đoạn từ chuyên dụng. Có unigram và bigram để thử nghiệm.

Naive Bayes thử 27 cấu hình:

- Count unigram, TF-IDF unigram, TF-IDF unigram + bigram.
- `min_df`: 2, 3, 5; `alpha`: 0.1, 0.5, 1.0.
- Chọn theo Macro F1 trên validation; vocabulary/IDF chỉ học từ train ở bước này.
- Fit lại cấu hình tốt nhất trên train + validation, rồi đánh giá test.

KNN dùng cosine chính xác trên vector TF-IDF chuẩn hóa L2. Vocabulary/IDF học từ train + validation. Khi đánh giá, chỉ mục chỉ chứa train + validation và dùng các đoạn test làm truy vấn; sau đó kho demo được mở rộng bằng các đoạn test mà không fit lại IDF. Model và chỉ mục được nạp lúc khởi động, không fit mỗi lượt tìm.

Báo cáo đánh giá kho tiếng Việt nằm trong `backend/reports/`: `nb_experiments.json`, `nb_test_metrics.json`, `knn_metrics.json`, `verification.json`. Tỷ lệ cùng nhãn top-k là chỉ số gián tiếp về độ liên quan. Kết quả Naive Bayes được đo trên các đoạn đầy đủ, còn truy vấn ngắn của người dùng có thể cho kết quả khác.

Các số liệu trong phần này áp dụng cho kho tiếng Việt. Bộ nhãn `full_judgments.csv` và báo cáo `retrieval_review/` thuộc thí nghiệm tiếng Anh.

### Trang đánh giá

Trang `/evaluation` đọc các báo cáo ngoại tuyến qua `GET /api/evaluation`. Chạy lại phép so sánh sau khi thay chỉ mục bằng lệnh sau trong thư mục `backend`.

```bash
python -m ml.compare_demo
```

Lệnh ghi `reports/demo_comparison.json` bằng cùng tập câu hỏi test trong `data/evaluation/retrieval_queries_vi.json` và cùng kho gốc, loại tài liệu tải lên. Hai chế độ ngữ nghĩa và Hybrid chỉ được đo khi đã có chỉ mục MiniLM. KNN lọc theo dự đoán vẫn dùng toàn kho làm mẫu số cho Recall@10. Một đoạn được tính là khớp khi nội dung đáp ứng mọi nhóm mẫu của câu hỏi. Điểm này chỉ ước lượng mức liên quan trên tập nhỏ và khác với tỷ lệ trùng nhãn chuyên mục của KNN.

## Kết quả chuẩn bị dữ liệu

Đã đọc đủ 463.422 triplet, thu được 223.289 đoạn sạch không xung đột; lấy mẫu **7.000 đoạn thuộc 7 chuyên mục**, mỗi chuyên mục 1.000 đoạn. Split: **4.900 train / 1.050 validation / 1.050 test**. Audit không phát hiện trùng nội dung hoặc nhóm bài giữa các split.

| Chỉ số | Kết quả |
|---|---:|
| NB cấu hình chọn | TF-IDF unigram + bigram, min_df=2, alpha=0.1 |
| NB validation Macro F1 | 0,678907 |
| NB test Accuracy | 0,659048 |
| NB test Macro F1 | 0,656136 |
| KNN tỷ lệ cùng nhãn trung bình top 5 | 0,535238 |
| KNN top 1 cùng nhãn | 0,555238 |

Các chuyên mục: Dinh dưỡng; Giới tính và sinh sản; Khỏe đẹp; Mẹ và bé; Người cao tuổi; Phòng bệnh và sống khỏe; Tin tức sức khỏe. Đây là bài toán khác dữ liệu tiếng Anh cũ nên không so trực tiếp hai mức Accuracy. Chuyên mục “Phòng bệnh và sống khỏe” còn khó phân biệt (test F1 khoảng 0,397); gợi ý NB chỉ hỗ trợ định hướng, không tự giới hạn kết quả.

## Nhận diện trọng tâm câu hỏi trong luồng nâng cao

Chế độ chính `knn` dùng truy vấn đã chuẩn hóa và chỉ mục TF-IDF gốc, không mở rộng từ đồng nghĩa, cộng điểm theo quy tắc hay gọi bộ sinh. Các bước dưới đây áp dụng cho `keyword`, `semantic` và `hybrid`.

Trước khi tìm, `backend/ml/query_intent.py` ghép cụm dài nhất trong từ điển tiếng Việt. Ví dụ, “nhức đầu gối” khớp “đau đầu gối”, không khớp “đau đầu”. Hệ thống tách chủ đề, đối tượng, mục đích, bối cảnh và cụm bị phủ định. Ví dụ “Bố tôi 70 tuổi bị tiểu đường, gần đây hay nhức đầu nhưng không sốt, do đâu?” ưu tiên nguyên nhân đau đầu ở người cao tuổi, giữ đái tháo đường làm bối cảnh và hạ điểm các bài tập trung vào sốt.

Nhánh TF-IDF tìm bằng câu hỏi đã xử lý phủ định và, khi có đủ thông tin, một biến thể gồm trọng tâm cùng một số cách gọi khác. Các ứng viên trùng ID giữ cosine cao nhất. Nhánh ngữ nghĩa bổ sung trọng tâm vào câu đưa qua MiniLM. Cả hai nhánh ưu tiên cụm khớp trong tiêu đề hơn nội dung, giảm điểm khi lệch đối tượng hoặc gặp cụm phủ định. Hybrid gộp hai danh sách sau khi xếp lại. Điểm xếp hạng có thể lớn hơn 1.

API trả thêm `query_analysis` trong kết quả tìm kiếm (với RAG là `retrieval.query_analysis`). Câu hỏi gửi bộ sinh vẫn là câu gốc đã chuẩn hóa. Đây là các quy tắc theo cụm từ có dấu, chưa hiểu được mọi cách diễn đạt hay phạm vi phủ định. Truy vấn không nhận diện được, văn bản dài hơn 1.000 ký tự và chức năng tìm bài tương tự dùng cách tìm gốc. Mở rộng các nhóm trong `TOPICS`, `AUDIENCES`, `PURPOSES` rồi khởi động lại backend; không cần dựng lại chỉ mục.

## Ngữ nghĩa và Hybrid (tùy chọn)

Chế độ ngữ nghĩa dùng [paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), phiên bản ONNX AVX2 được ghim revision và SHA-256. Mô hình dùng mean pooling, vector 384 chiều; giới hạn mỗi đầu vào 128 token. Hybrid gộp top 20 mỗi nhánh theo RRF, hằng số 60. Chỉ mục cũ khác corpus/model revision bị từ chối.

Khi tìm ngữ nghĩa, hệ thống lấy thêm ứng viên từ chỉ mục từ khóa, chấm điểm ngữ nghĩa cho các ứng viên này rồi xếp lại theo mức khớp thuật ngữ và cụm từ trong tiêu đề/đoạn liên quan. Điểm “Xếp hạng” trên giao diện là điểm tổng hợp, không phải xác suất hay cosine thuần. Cách này giúp truy vấn triệu chứng có cụm quan trọng như “bong gân chân” không bị các bài chỉ trùng “chân” lấn át; chất lượng vẫn phụ thuộc dữ liệu và chưa có đánh giá độ liên quan do chuyên gia chấm.

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements-semantic.txt
python run_pipeline.py --semantic
cd backend
python -m server
```

Nếu đã có dữ liệu processed, có thể chỉ chạy `python -m ml.build_semantic --download` từ `backend`. Khởi động lại server sau khi build. Khi không có chỉ mục ngữ nghĩa, luồng chính vẫn hoạt động và RAG dùng Từ khóa mở rộng.

## Luồng RAG

`POST /api/answer` thực hiện lần lượt: chuẩn hóa câu hỏi tiếng Việt, truy xuất Hybrid (hoặc TF-IDF nếu chưa có chỉ mục ngữ nghĩa), tạo context có đánh số, sinh câu trả lời và kiểm tra citation. Mặc định hệ thống dùng bộ sinh trích xuất offline nên chạy được mà không cần khóa API hay Internet.

Bộ lọc bằng chứng kiểm tra các đoạn gồm tối đa ba câu liên tiếp trước khi gọi bộ sinh. Hệ thống đối chiếu chủ đề, đối tượng, từ đồng nghĩa, mã định danh và dấu hiệu trả lời các ý như thời điểm hoặc chi phí. Ngưỡng khớp từ sau chuẩn hóa là 50% khi có chủ đề hoặc đối tượng bắt buộc, 85% nếu thiếu các tín hiệu đó. Đây là quy tắc kinh nghiệm, có thể bỏ sót cách diễn đạt khác hoặc giữ câu chỉ gần đúng chủ đề.

Nếu thiếu bằng chứng, API trả `abstained=true`, `generator.used="none"` và danh sách trích dẫn rỗng. Các ứng viên vẫn nằm trong `retrieval.results`. Khi có câu trả lời, `cited_numbers` chỉ ra nguồn thực sự dùng trong `citations`. Bấm số trích dẫn để xem phần `passage` được tô sáng trong văn bản gốc.

### Thêm dữ liệu riêng

Mở **Thêm tài liệu riêng vào RAG** trên giao diện, chọn tệp rồi bấm **Thêm vào RAG**. Hệ thống hỗ trợ TXT, Markdown, CSV, JSON, JSONL và PDF tối đa 5 MB. CSV/JSON cần một trường nội dung tên `content`, `text`, `abstract`, `positive` hoặc `body`.

Luồng ingest là: kiểm tra tệp → trích xuất văn bản → chia đoạn có overlap → gợi ý/chọn chuyên mục → lưu `backend/data/uploads/documents.jsonl` → tạo chỉ mục TF-IDF riêng → hợp nhất kết quả với kho gốc. Vì chỉ mục upload học vocabulary riêng, thuật ngữ chưa từng xuất hiện trong tập train vẫn truy xuất được. Không cần chạy lại `train_nb.py`; Naive Bayes chỉ hỗ trợ gợi ý chuyên mục.

File gốc không được giữ lại. Dữ liệu văn bản đã trích xuất tồn tại qua lần restart và có thể xóa theo từng lượt upload trên giao diện. Khi MiniLM khả dụng, hệ thống cũng tạo embedding theo chunk cho dữ liệu upload ngay lúc ingest; Hybrid hợp nhất cả nhánh từ khóa và ngữ nghĩa của kho gốc lẫn kho mới.

Có thể bật LLM Ollama cục bộ bằng biến môi trường; chế độ `auto` sẽ tự quay về trích xuất nếu Ollama không sẵn sàng hoặc trả citation không hợp lệ:

```bash
export MEDFIND_OLLAMA_MODEL=qwen2.5:3b
# Tùy chọn, mặc định là http://127.0.0.1:11434
export MEDFIND_OLLAMA_URL=http://127.0.0.1:11434
cd backend
python -m server
```

Backend chỉ cho LLM sử dụng context đã truy xuất và yêu cầu mỗi nhận định có citation dạng `[1]`. Câu trả lời vẫn chỉ mang tính tham khảo, không thay thế chẩn đoán hoặc tư vấn chuyên môn.

Bộ truy vấn pilot tiếng Việt nằm ở `backend/data/evaluation/retrieval_queries_vi.json`. Sau khi build cả hai chỉ mục ngữ nghĩa:

```bash
cd backend
python -m ml.evaluate_search
```

Kết quả được ghi vào `reports/retrieval_review_vi/`. Bộ đánh giá dùng sự đồng xuất hiện của các cụm từ để ước lượng độ liên quan. Để đánh giá bằng nhãn thủ công, chấm `review_pool.csv` rồi dùng `--judgments <file.csv>`. Các nhãn phải trỏ tới tài liệu thuộc kho tiếng Việt.

## Kiểm tra và API

```bash
cd backend
python -m unittest discover -s tests -v
python scripts/verify_project.py
```

- `GET /api/health`, `GET /api/meta`
- `GET /api/search?q=...&k=5&lang=vi&mode=knn` (thêm `category=predicted` để lọc theo Naive Bayes)
- `GET /api/documents/<id>`
- `GET /api/similar?id=...&k=5&mode=knn`
- `POST /api/answer` với JSON `{"q":"...","k":5,"mode":"hybrid","generator":"auto"}`
- `GET /api/uploads`
- `POST /api/uploads` với JSON `{"filename":"note.txt","content_base64":"...","category":""}`
- `DELETE /api/uploads/<upload_id>`

`category` tùy chọn; `k` từ 1 đến 20 cho tìm kiếm và 1 đến 8 cho RAG. `/api/search` và `/api/similar` mặc định dùng `knn` trên kho gốc. Để tìm thêm tài liệu tải lên, chỉ định `keyword`, `semantic` hoặc `hybrid` tùy chỉ mục sẵn có. API trả `search_query` đã chuẩn hóa. `generator` gồm `auto`, `extractive`, `ollama`; Ollama chỉ khả dụng khi cấu hình model. API `/api/meta` cung cấp số đoạn, danh sách chuyên mục động, nguồn, ngôn ngữ, trạng thái RAG và chỉ số đánh giá Naive Bayes.

## Cấu trúc chính

```text
run_pipeline.py                       # pipeline mặc định tiếng Việt
backend/scripts/download_vietnamese.py # tải nguồn đã ghim + kiểm tra checksum
backend/scripts/prepare_vietnamese.py  # chuyển triplet, loại trùng, chia theo bài
backend/scripts/audit_dataset.py       # kiểm tra nội dung và nhóm bài giữa các tập
backend/ml/                           # vectorizer, NB, KNN, ngữ nghĩa, đánh giá
backend/ml/rag.py                     # context, sinh câu trả lời và kiểm citation
backend/ml/ingestion.py               # parse, chia đoạn và lưu dữ liệu upload
backend/service.py                    # kết nối tìm kiếm, phân loại và RAG
backend/server.py                     # HTTP API và frontend
frontend/                             # giao diện tra cứu tiếng Việt
```

Pipeline phục vụ kho tiếng Việt. `ml/query.py` chuẩn hóa truy vấn. `verify_project.py` kiểm chứng các chế độ tìm kiếm dựa trên chỉ mục đã tạo.
