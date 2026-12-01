# MedFind - Gợi ý và tìm abstract y khoa

Bài cuối kì ứng dụng **Naive Bayes + KNN** trên dataset `TimSchopf/medical_abstracts`. Website chạy tại máy, tìm trong **4.699 abstract tiếng Anh** thuộc năm nhóm bệnh. Có thể nhập tiếng Việt hoặc tiếng Anh; một số câu triệu chứng ngắn được chuyển sang từ khóa bằng bảng thuật ngữ tại máy, còn truy vấn tiếng Việt khác được dịch qua MyMemory trước khi xử lý bằng NB/KNN. Không yêu cầu GPU hay API key.

## Mở demo

Khi backend đang chạy, mở <http://127.0.0.1:8000> để sử dụng ngay.

1. Mở địa chỉ trên trong trình duyệt.
2. Nhập truy vấn tiếng Việt có dấu hoặc tiếng Anh, chọn ngôn ngữ nếu cần, rồi chọn **Tìm tài liệu**. Các nút chủ đề mẫu dùng truy vấn tiếng Việt.
3. Xem nhóm bệnh NB gợi ý và các abstract KNN tìm được; bấm **Đọc abstract** hoặc **Tìm tài liệu tương tự**.

Dùng Python 3.11+ đã cài và các lệnh terminal bên dưới. Lần chuẩn bị đầu cần Internet để tải dữ liệu và mô hình ngữ nghĩa nếu bật chế độ bổ sung. Sau khi chuẩn bị, tìm bằng tiếng Anh hoạt động offline; dịch truy vấn tiếng Việt qua MyMemory cần Internet.

Cổng mặc định là 8000. Dừng server chạy trong terminal bằng `Ctrl+C`.

## Luồng hoạt động

```text
Chuẩn bị một lần:
CSV nguồn -> chuẩn hóa, loại trùng/nhãn xung đột -> chia train/validation/test
          -> chọn NB trên validation -> fit lại train + validation -> đánh giá test
          -> fit TF-IDF cho KNN -> đánh giá truy xuất -> lưu model và chỉ mục

Mỗi lượt tìm:
Web -> truy vấn tiếng Việt -> bảng thuật ngữ ngắn / MyMemory dịch sang tiếng Anh
    -> truy vấn tiếng Anh -> TF-IDF -> Naive Bayes gợi ý nhóm bệnh
                                  -> KNN/cosine tìm top-k -> web hiển thị kết quả
```

- **Naive Bayes** phân loại nội dung truy vấn vào nhóm bệnh.
- **KNN** tìm k láng giềng gần nhất theo cosine của vector TF-IDF chuẩn hóa L2. Postings giúp tính nhanh điểm cosine chính xác, không thay thuật toán bằng tìm kiếm xấp xỉ.
- Mặc định tìm toàn kho; lọc nhóm do người dùng chọn. NB không tự loại tài liệu ngoài nhóm gợi ý.
- Chọn một abstract để tìm tương tự sẽ loại chính abstract đó khỏi kết quả.
- Model được nạp khi khởi động; không huấn luyện hay fit IDF mỗi lần tìm.

## Truy vấn tiếng Việt

- Chọn `Tự nhận diện`, `Tiếng Việt` hoặc `English`. Nhận diện tự động dựa trên dấu tiếng Việt và một số cụm từ phổ biến; nếu nhận diện sai, chọn ngôn ngữ bằng tay. Nên viết có dấu.
- Ví dụ: `điều trị tăng huyết áp` được dịch thành `treatment of hypertension`, sau đó cùng bản dịch này được đưa vào cả NB và KNN.
- Web hiển thị bản dịch và nút sửa để tìm lại bằng tiếng Anh. Abstract kết quả giữ nguyên tiếng Anh.
- Sáu câu triệu chứng đơn giản (`đau bụng`, `đau đầu`, `đau ngực`, `khó thở`, `tiêu chảy`, `buồn nôn`, có thể kèm `tôi bị`) dùng bảng thuật ngữ tại máy, hỗ trợ cả dạng không dấu. Ví dụ `tôi bị đau bụng` → `abdominal pain`; không suy ra bệnh từ bảng thuật ngữ. Câu có vị trí, thời gian, phủ định hoặc nhiều triệu chứng vẫn đi qua dịch vụ để giữ toàn bộ nội dung.
- MyMemory nhận các truy vấn tiếng Việt khác. Đây là dịch vụ trực tuyến; không chạy mô hình dịch trong backend. Backend kiểm tra bản dịch có giữ sáu thuật ngữ trên khi chúng xuất hiện trong câu gốc; nếu mất thuật ngữ, thử bản dịch thay thế khớp toàn bộ câu gốc hoặc báo lỗi trước NB/KNN. Kiểm tra này không bảo đảm ý nghĩa, phủ định hay mọi thuật ngữ y khoa đều được dịch đúng.
- API giới hạn 500 byte UTF-8 mỗi truy vấn dịch; hạn mức ẩn danh theo tài liệu nhà cung cấp là 5.000 ký tự/ngày. Bản dịch thành công được cache trong bộ nhớ tiến trình (tối đa 128 câu); không tự ghi lịch sử truy vấn ra file. Khi mất mạng hoặc hết hạn mức, web báo lỗi và cho phép dùng tiếng Anh, không âm thầm tìm bằng các token tiếng Việt.
- Nguồn: [đặc tả API MyMemory](https://mymemory.translated.net/doc/spec.php), [hạn mức sử dụng](https://mymemory.translated.net/doc/usagelimits.php).

## Phạm vi dữ liệu

Nguồn: [Medical Abstracts trên Hugging Face](https://huggingface.co/datasets/TimSchopf/medical_abstracts), CSV từ [repository tác giả](https://github.com/sebischair/Medical-Abstracts-TC-Corpus). Giấy phép dữ liệu được khai báo là CC BY-SA 3.0; ghi nguồn khi sử dụng và tuân thủ điều kiện giấy phép.

14.438 dòng nguồn -> loại 6.140 dòng có cùng nội dung xuất hiện dưới nhiều nhãn -> 8.298 dòng -> giới hạn tối đa 1.000/lớp -> **4.699 dòng**.

| Nhóm | Train | Validation | Test |
|---|---:|---:|---:|
| Tim mạch | 700 | 150 | 150 |
| Tiêu hóa | 489 | 104 | 106 |
| Bệnh lý chung | 700 | 150 | 150 |
| Khối u | 700 | 150 | 150 |
| Thần kinh | 700 | 150 | 150 |
| **Tổng** | **3.289** | **704** | **706** |

Chia lại có phân tầng, seed 42; giữ split/dòng nguồn để truy vết. Đây là thiết lập nội bộ sau lọc và chia lại, không phải split benchmark gốc. Chỉ mục phục vụ demo chứa cả 4.699 abstract; kho đánh giá KNN chỉ có train + validation.

Nguồn chứa abstract, không có bài toàn văn, PMID/DOI/năm xuất bản riêng. Trường tiêu đề được suy ra từ phần đầu abstract, không bảo đảm là tiêu đề bài báo gốc. Nội dung và nhãn là tiếng Anh.

## Kết quả đã kiểm chứng

Thực nghiệm NB/KNN và truy xuất ngữ nghĩa/hybrid được cập nhật ngày 24/11/2026. Kiểm tra lại ngày 01/12/2026: 41/41 tests đạt; dự đoán NB trên 706 mẫu test, 36 chỉ số tổng hợp truy xuất và API ba chế độ đều được đối chiếu thành công. PDF và báo cáo trong `docs/` là tài liệu lịch sử; phần đánh giá truy xuất bên dưới phản ánh bản bổ sung mới.

| Phần | Kết quả |
|---|---|
| Audit | PASS; không trùng ID hay nội dung chuẩn hóa giữa các tập |
| Unit/integration tests | 41/41 đạt, gồm dịch, cosine, chia đoạn và hybrid RRF |
| NB: Accuracy test | 0,777620 (549/706 mẫu) |
| NB: Macro F1 test | 0,780375 |
| KNN: tỷ lệ cùng nhãn trung bình trong top 5 | 0,640793 |
| KNN: top 1 cùng nhãn | 0,694051 |
| Kiểm tra HTTP với dữ liệu thật | 10 truy vấn; tìm, lọc, xem chi tiết, gợi ý tương tự và từ chối input rỗng/ngoài từ vựng |

Đã chạy lại toàn bộ 27 cấu hình NB. Cấu hình chọn: TF-IDF unigram, `min_df=2`, `alpha=0.1`. Vocabulary/IDF chỉ học từ train khi chọn cấu hình; sau đó mô hình cuối fit trên train + validation, không dùng test để chọn tham số.

KNN dùng 706 abstract test làm truy vấn, 3.993 abstract train + validation làm kho và tập fit TF-IDF. Các chỉ số cùng nhãn là **proxy**, chưa phải Precision@5 theo đánh giá liên quan của con người. Chưa có chuyên gia kiểm tra toàn bộ nhãn/chất lượng tìm kiếm. Ngày 18/11/2026 đã kiểm tra trên Chrome luồng `tôi bị đau bụng` → `abdominal pain`, nguồn bảng thuật ngữ tại máy và nhóm gợi ý `Hệ tiêu hóa`; không coi đây là xác minh toàn bộ giao diện hay độ liên quan tài liệu.

Sửa lỗi dịch ngày 18/11/2026: MyMemory thực tế trả `I'm studying` cho `tôi bị đau bụng`. Đã bổ sung bảng thuật ngữ và chặn bản dịch mất thuật ngữ trước khi tìm; **35/35 unit/integration tests đạt**. Chi tiết và giới hạn: [báo cáo sửa lỗi](docs/sua_loi_dich_2026-11-18.md).

Kết quả chi tiết: `backend/reports/nb_test_metrics.json`, `knn_metrics.json`, `verification.json`, confusion matrix và các CSV. Kết quả truy xuất theo nhãn đã chấm ở `backend/reports/retrieval_review/full_review_metrics.json`. `demo_queries.json` và các trace chi tiết được sinh tại máy, không đưa lên Git.

## Chạy từ terminal

Chế độ từ khóa và Naive Bayes chỉ dùng **Python standard library, Python 3.11+**. Ngữ nghĩa/hybrid cần cài thêm phụ thuộc như hướng dẫn bên dưới.

```powershell
# Tại thư mục chứa README, dùng Python đã cài
python run_pipeline.py
cd backend
python -m server
```

Chỉ tải lại dữ liệu nguồn khi muốn: `python run_pipeline.py --refresh`.

Repo chỉ lưu code, cấu hình và báo cáo. Dữ liệu, model `.pkl` và chỉ mục tìm kiếm được tạo lại bằng `run_pipeline.py` sau khi clone; các file sinh ra này không đưa lên Git.

Chạy kiểm thử từ thư mục gốc:

```powershell
python -m unittest discover -s backend\tests -v
```

## Cấu trúc code

```text
backend/
  ml/             # TF-IDF, NB, KNN, huấn luyện và tạo chỉ mục
  scripts/        # tải, chuẩn bị, audit và xác minh kết quả
  tests/          # thuật toán, dữ liệu, service và HTTP
  service.py      # kết nối NB với tìm kiếm
  server.py       # API và phục vụ frontend
  data/           # dữ liệu raw/processed, không đưa vào Git
  artifacts/      # model NB và chỉ mục KNN
  reports/        # số liệu, bảng và biểu đồ
frontend/         # một trang HTML/CSS/JavaScript
tools/            # tạo PDF, không phải dependency của web
docs/             # kế hoạch, review và báo cáo hoàn thiện
output/pdf/       # kế hoạch và kết quả dạng PDF
```

## API phục vụ demo

- `GET /api/health`, `GET /api/meta`
- `GET /api/search?q=...&k=5&category=...&lang=auto` (`category` tùy chọn, `k` từ 1 đến 20; `lang` là auto/vi/en)
- `GET /api/documents/<id>`
- `GET /api/similar?id=...&k=5`

Quy mô đã chốt là demo môn học trên máy cá nhân. Kế hoạch ở `docs/ke_hoach_hoan_thien.md`, hướng dẫn trình bày ở `docs/kich_ban_demo.md`.

## Tìm kiếm ngữ nghĩa và hybrid

MedFind có ba chế độ: Từ khóa (TF-IDF + cosine), Ngữ nghĩa (MiniLM + cosine theo đoạn) và Hybrid (RRF, Top 20 mỗi nhánh, hằng số 60). Word embeddings biểu diễn từng từ/token. Sentence embeddings tổng hợp biểu diễn có ngữ cảnh của một đoạn, nên phù hợp để so khoảng cách giữa truy vấn và đoạn. Cả ba chế độ vẫn dùng cùng luồng Việt → Anh cho truy vấn tiếng Việt. Naïve Bayes phân loại theo chủ đề và chỉ lọc khi người dùng chọn nhóm.

Bản tìm kiếm từ khóa dùng Python chuẩn. Để bật hai chế độ bổ sung trên máy hỗ trợ AVX2, cài phụ thuộc và xây chỉ mục:

```powershell
# Từ thư mục gốc, dùng Python 3.11+ có pip.
python -m pip install -r backend/requirements-semantic.txt
python run_pipeline.py --semantic
cd backend
python -m server
```

Nếu đã có dữ liệu processed và chỉ mục từ khóa thì từ thư mục `backend` chỉ cần `python -m ml.build_semantic --download`. Lần tải đầu cần Internet. Build tải các tệp từ revision đã ghim và kiểm tra SHA-256. Demo tự hiện các chế độ đang có. Sau khi build dữ liệu hoặc chỉ mục, khởi động lại server. API cũ mặc định `mode=keyword`, hỗ trợ thêm `mode=semantic` và `mode=hybrid` cho cả `/api/search` và `/api/similar`. Kết quả dense có vị trí và nội dung đoạn, kết quả hybrid có `rrf_score` cùng thứ hạng trong từng nhánh.

### Tái chạy đánh giá

Từ thư mục `backend`:

```powershell
python -m ml.train_nb
python -m ml.diagnose_nb
python -m ml.evaluate_search
```

Thí nghiệm dùng 10 truy vấn validation và 20 test trên cùng kho train + validation (3.993 abstract). `reports/retrieval_review/query_trace.jsonl` lưu thứ hạng và ID theo nhánh. `metrics.json` báo cáo chỉ số pilot theo quy tắc đồng xuất hiện cụm thuật ngữ. `review_pool.csv` gộp Top 10 theo mỗi truy vấn và ẩn tên hệ thống. Nhập điểm 0 (không liên quan), 1 (liên quan một phần), 2 (đáp ứng trực tiếp) và lý do vào bản sao CSV. Dùng `--judgments <file.csv>` để tính chỉ số đối với các truy vấn đã chấm đủ toàn bộ pool. Recall của bộ chấm dùng mẫu số là số abstract liên quan đã biết trong pool. Không dùng các chỉ số pilot để kết luận về độ chính xác lâm sàng.

Đã chấm đủ **734/734 cặp** trên 30 truy vấn: 493 điểm 0, 150 điểm 1 và 91 điểm 2. Bộ nhãn ở `backend/data/evaluation/full_judgments.csv`; báo cáo tổng hợp và kết quả từng truy vấn ở `backend/reports/retrieval_review/`. Đây là một lượt chấm bởi Codex, chưa có chuyên gia hay người chấm độc lập thứ hai. Điểm 1 hoặc 2 được coi là liên quan khi tính chỉ số nhị phân.

| Phương pháp | Test Precision@5 | Test MRR@10 | Test Recall@10 trong pool |
|---|---:|---:|---:|
| TF-IDF unigram | 0,390 | 0,559 | 0,612 |
| TF-IDF thêm bigram | 0,350 | 0,529 | 0,523 |
| TF-IDF tách gạch nối | 0,400 | 0,553 | 0,585 |
| MiniLM toàn abstract | 0,380 | 0,689 | 0,578 |
| MiniLM chia đoạn | 0,380 | 0,688 | 0,538 |
| Hybrid RRF | 0,450 | 0,645 | 0,585 |

Hybrid đạt Precision@5 cao nhất trong thí nghiệm này; MiniLM toàn abstract dẫn MRR@10 và TF-IDF unigram dẫn Recall@10 trong pool. Tái chạy với bộ nhãn có sẵn từ thư mục `backend` (xuất vào thư mục riêng để giữ báo cáo đã lưu):

```powershell
python -m ml.evaluate_search --judgments data/evaluation/full_judgments.csv --output reports/retrieval_review/rerun
```

Các thử nghiệm tiền xử lý và chia đoạn mới ở mức cơ bản; chưa khảo sát nhiều kích thước đoạn/mức chồng lấn, chưa có word embeddings riêng như Word2Vec/FastText. RAG chưa được triển khai thành chức năng sinh câu trả lời.

RAG ở mức nguyên lý dùng kết quả truy xuất làm ngữ cảnh cho mô hình sinh câu trả lời và trích nguồn. Demo MedFind xuất danh sách abstract và đoạn khớp để người đọc mở nguồn. Kết quả phục vụ tra cứu học thuật và không thay thế tư vấn hoặc chẩn đoán y khoa.

Tham chiếu [model card MiniLM](https://huggingface.co/sentence-transformers/multi-qa-MiniLM-L6-cos-v1), [RRF](https://doi.org/10.1145/1571941.1572114) và [RAG](https://arxiv.org/abs/2005.11401).
