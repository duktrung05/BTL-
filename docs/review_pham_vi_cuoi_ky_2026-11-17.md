# Review dự án theo phạm vi bài cuối kì

Ngày review: 17/11/2026.

## 1. Phạm vi dùng để đánh giá

Người dùng xác nhận đề tài ứng dụng hai thuật toán trong gợi ý và tìm tài liệu y khoa, có web demo tìm kiếm. Review này hiểu hai thuật toán là **Naive Bayes và KNN**, theo README của dự án. Tên thư mục `kmean` không phải bằng chứng rằng đề tài yêu cầu K-Means; code hiện tại không triển khai K-Means.

Mục tiêu vừa đủ: người dùng nhập một đoạn mô tả/truy vấn tiếng Anh; hệ thống gợi ý nhóm bệnh bằng Naive Bayes, tìm các abstract tương tự bằng KNN trên vector TF-IDF với độ tương tự cosine, rồi hiển thị kết quả trên web. Tài liệu hiện có là abstract tiếng Anh, không phải kho bài báo toàn văn hay dữ liệu tiếng Việt.

**Kết luận:** cấu trúc và quy mô code hiện tại phù hợp làm nền cho bài cuối kì. Phần Naive Bayes đã có thực nghiệm; phần truy xuất và web còn thiếu so với phạm vi đã xác nhận. Cần hoàn thành luồng đó trước khi mở rộng công nghệ hoặc mô hình.

## 2. Những gì đã kiểm tra trong checkout hiện tại

| Hạng mục | Bằng chứng | Đánh giá |
|---|---|---|
| Tải dữ liệu | `backend/scripts/download_huggingface.py` | Có code tải hai CSV và chuyển đổi sang JSONL; chưa tải lại trong lần review |
| Tiền xử lý | `backend/scripts/prepare_dataset.py` | Có chuẩn hóa, khử trùng, loại nội dung có nhiều nhãn, giới hạn mỗi lớp và chia train/validation/test |
| Vector hóa và phân loại | `backend/ml/simple_ml.py` | Tự cài Count/TF-IDF và Multinomial Naive Bayes bằng Python standard library |
| Chọn mô hình | `backend/ml/train_nb.py` | Fit vectorizer trên train khi chọn cấu hình; chọn bằng validation; sau đó fit lại trên train + validation và đánh giá test |
| Thực nghiệm đã lưu | `backend/reports/nb_experiments.json` | Có 27 cấu hình thuộc ba họ đặc trưng |
| Đánh giá đã lưu | `backend/reports/nb_test_metrics.json`, `confusion_matrix.csv` | Accuracy 0,777620; Macro F1 0,780375; 549/706 dự đoán đúng |
| Suy luận CLI | `backend/ml/predict_nb.py` | Có code nạp model và dự đoán văn bản nhập vào |
| KNN/truy xuất | Danh sách file và README | Chưa triển khai |
| API và web | Danh sách file và README | Chưa triển khai |
| Dữ liệu chạy thực nghiệm | `backend/data/raw/`, `backend/data/processed/` | Chỉ có `.gitkeep`; chưa có JSONL và manifest trong checkout này |

Đã tính lại Accuracy và Macro F1 từ confusion matrix bằng PowerShell, khớp số liệu JSON khi làm tròn. Đây là kiểm tra tính nhất quán giữa các báo cáo đã lưu, **không phải chạy lại model**.

Không tìm thấy lệnh Python trên PATH và các vị trí cài đặt đã kiểm tra. Lần review này chưa chạy unit tests, suy luận artifact, tải dữ liệu hay huấn luyện lại. Tài liệu ngày 09/11 có ghi nhận kiểm thử trước đây; không xem các kết quả đó là kiểm chứng runtime ngày 17/11. Không kiểm chứng trực tuyến nguồn dữ liệu và giấy phép trong lần này.

## 3. Các vấn đề cần ưu tiên

### A. Chưa hoàn thành hai đầu ra chính của đề tài

`README.md` xác nhận KNN, API và website chưa triển khai. Naive Bayes đang phân loại abstract; nó chưa thay thế được chức năng tìm tài liệu tương tự. Vì người dùng xác nhận phải có web demo, phần web thuộc phạm vi cần hoàn thành.

Đề xuất cách dùng hai thuật toán dễ trình bày:

- **Naive Bayes:** dự đoán và gợi ý một trong năm nhóm bệnh cho truy vấn/abstract.
- **KNN:** tìm k abstract gần truy vấn nhất trong không gian TF-IDF, dùng cosine để xếp hạng. Đây là truy xuất láng giềng gần nhất; không cần xây thêm một bộ phân loại KNN nếu đề cương không yêu cầu.
- **Web:** hiển thị nhóm gợi ý và danh sách abstract tìm được. Tìm trên toàn kho mặc định, cho phép người dùng lọc nhóm nếu cần. Không bắt buộc lọc cứng theo nhãn NB vì một dự đoán sai có thể làm mất tài liệu liên quan.

Không cần ghép NB và cosine thành một công thức điểm phức tạp chỉ để chứng minh có hai thuật toán. Mỗi thuật toán nên có đầu vào, đầu ra và vai trò rõ ràng.

### B. Chưa có đủ đầu vào để chạy lại thực nghiệm tại checkout này

Code huấn luyện đọc trực tiếp `train.jsonl`, `validation.jsonl`, `test.jsonl`, nhưng các file đó chưa có. Hướng dẫn README còn dùng `/home/dev/btl`, `make` và `python3`, chưa phù hợp trực tiếp với máy Windows hiện tại.

Trước khi nộp, cần một đường chạy rõ ràng từ chuẩn bị dữ liệu đến demo. Có thể dùng notebook để làm thực nghiệm và Python để phục vụ web; không cần duy trì cả notebook và một pipeline huấn luyện thứ hai nếu chúng trùng công việc. Loại trừ dữ liệu khỏi Git là hợp lý, nhưng cần hướng dẫn tạo lại hoặc bộ dữ liệu demo đi kèm bài nộp theo quy định môn học.

### C. Văn bản không có đặc trưng vẫn bị gán nhãn

`SparseTextVectorizer.transform()` có thể trả vector rỗng khi không nhận ra token trong bộ từ vựng. `predict_nb.py` truyền vector đó vào classifier mà không kiểm tra; điểm dự đoán lúc này chỉ còn class prior. Vì vậy nội dung toàn ký hiệu hoặc từ ngoài bộ từ vựng vẫn nhận một nhóm bệnh dù không có tín hiệu văn bản để phân loại.

Nên kiểm tra văn bản trống và vector rỗng, trả thông báo nhập mô tả tiếng Anh phù hợp. Với KNN cũng cần xử lý trường hợp không có độ tương tự dương, tránh đưa ra danh sách tùy ý khi mọi điểm bằng 0. Đây là sửa nhỏ phục vụ demo.

### D. Cần giải thích giới hạn dữ liệu và kết quả

- Báo cáo audit đã lưu ghi 4.699 mẫu thuộc năm lớp; lớp tiêu hóa có 699 mẫu, các lớp còn lại có 1.000. Không nên mô tả là cân bằng hoàn toàn.
- Báo cáo cũ ghi loại 6.140 bản ghi do cùng nội dung có nhiều nhãn. Cần trình bày quyết định này vì nó thu hẹp bài toán thành phân loại đơn nhãn trên tập đã lọc.
- Code gộp hai split nguồn rồi chia lại. Kết quả là thực nghiệm trên tập chia nội bộ, không nên đối chiếu trực tiếp như cùng thiết lập benchmark gốc.
- F1 lớp `General pathological conditions` đã lưu chỉ khoảng 0,554; confusion matrix ghi 33/150 mẫu của lớp này bị dự đoán sang thần kinh. Nên đọc một số mẫu sai và phân tích thay vì chỉ đưa chỉ số tổng.
- `audit_dataset.py` luôn ghi `manual_review_status: PENDING`, không đọc kết quả điền trong CSV để xác định trạng thái. Giá trị đó không tự chứng minh đã hoặc chưa hoàn thành kiểm tra thủ công ngoài công cụ. Checkout này cũng chưa có CSV review để đối chiếu.

## 4. Phạm vi nên giữ và có thể giản lược

| Phần | Mức vừa đủ cho đề tài |
|---|---|
| Dữ liệu | Giữ dataset, năm nhãn và quy mô thực nghiệm hiện có; mô tả rõ bước lọc/chia |
| Naive Bayes | Giữ implementation hiện tại nếu nhóm giải thích được công thức; chưa có lý do phải viết lại chỉ để đổi thư viện |
| Thực nghiệm NB | Giữ 27 cấu hình và bảng so sánh đã có; chưa cần thêm thuật toán hay mở rộng grid |
| KNN | Tìm láng giềng trực tiếp trên TF-IDF; top 5 mặc định là mức demo đề xuất |
| Lưu trữ | File dữ liệu và artifact đủ cho quy mô này; chưa cần database riêng |
| Web | Một trang gồm ô truy vấn, nút tìm, nhóm bệnh gợi ý và danh sách kết quả; title cần được ghi rõ là suy ra nếu dùng trường title hiện có |
| Backend | Một ứng dụng Python nhỏ phục vụ model và tìm kiếm; không cần tách nhiều dịch vụ |
| Kiểm chứng | Kiểm thử hiện có, kiểm tra truy vấn rỗng/ngoài từ vựng, đối chiếu top-k và chạy thử luồng web hoàn chỉnh |

Không cần thêm LLM/chatbot, RAG, embedding lớn, vector database, đăng nhập, quản trị, triển khai cloud hay nâng dependency chỉ để làm mới dự án. Website nên tập trung vào tìm abstract; dữ liệu hiện tại không có DOI/PMID để hứa hẹn liên kết bài gốc cho từng kết quả.

## 5. Đánh giá và điều kiện hoàn thành

Phân loại và truy xuất cần được đánh giá riêng:

- **NB:** giữ Accuracy, Macro F1, confusion matrix; bổ sung vài ví dụ đúng/sai có giải thích. Chưa cần tối ưu thêm điểm số trước khi hoàn thành KNN và web.
- **KNN:** tạo một tập truy vấn kiểm tra nhỏ, ví dụ 15–20 truy vấn phủ năm nhóm, đọc và ghi tiêu chí liên quan cho kết quả top 5. Nếu dùng Precision@5 thì phải có đánh giá mức liên quan; cùng nhóm bệnh chỉ là tín hiệu thay thế, không đủ chứng minh hai abstract cùng chủ đề cụ thể. Không đưa chính abstract truy vấn vào kết quả khi dùng một tài liệu trong kho làm truy vấn thử.
- **Web:** chạy được tìm kiếm, xem abstract, xem nhãn gợi ý; thông báo rõ khi nhập thiếu hoặc không có đặc trưng phù hợp. Dùng cùng vectorizer đã fit để biến đổi kho và truy vấn; không fit lại trên mỗi truy vấn. Khi đánh giá trên truy vấn giữ riêng, không fit vocabulary/IDF trên tập truy vấn đó.

Bài có thể chốt khi: tải/chuẩn bị được dữ liệu, tái tạo được kết quả NB, có KNN và đánh giá nhỏ, web chạy đủ luồng, báo cáo giải thích được hai thuật toán cùng giới hạn của chúng. Không thể kết luận đủ điểm hay đúng toàn bộ rubric khi chưa có đề cương chấm cụ thể.

Lần review này chỉ bổ sung tài liệu nhận xét; không thay đổi code, model hoặc các báo cáo thực nghiệm hiện có.
