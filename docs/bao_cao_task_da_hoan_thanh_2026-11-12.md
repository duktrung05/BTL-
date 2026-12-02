# BÁO CÁO CHI TIẾT CÁC CÔNG VIỆC ĐÃ HOÀN THÀNH

**Dự án:** Phân loại và truy xuất bản tóm tắt nghiên cứu y khoa  
**Ngày lập và kiểm chứng:** 12/11/2026  
**Đối tượng đọc:** Người quản lý, giảng viên, thành viên dự án không chuyên công nghệ

## 1. Dự án hiện đã làm được gì?

Dự án đã có bộ dữ liệu được xử lý theo quy trình thống nhất và một chương trình có thể đọc đoạn tóm tắt nghiên cứu y khoa bằng tiếng Anh, sau đó xếp đoạn văn vào một trong năm nhóm bệnh. Chương trình đã được thử nghiệm, có mô hình được lưu để dùng lại và có báo cáo kết quả để đối chiếu.

Ví dụ, với đoạn văn nói về bệnh động mạch vành và điều trị nhồi máu cơ tim, chương trình hiện trả về nhóm **bệnh tim mạch**. Đây là chức năng phân loại chủ đề tài liệu; đối tượng được phân loại là văn bản nghiên cứu.

Trên bộ kiểm tra gồm **706 tài liệu**, chương trình xếp đúng **549 tài liệu**, đạt **77,76%**. Có **157 tài liệu bị phân loại sai**, nên kết quả vẫn cần được cải thiện.

Phần đã hoàn thành tập trung vào **chuẩn bị dữ liệu và xây dựng mô hình phân loại ban đầu**. Chức năng tìm tài liệu tương tự, phần kết nối cho ứng dụng và giao diện website chưa được triển khai. Vì vậy, chưa thể kết luận toàn bộ hệ thống đã hoàn thành.

### Cách hiểu chữ “đã hoàn thành” trong báo cáo

Một công việc được đánh dấu hoàn thành khi có mã nguồn hoặc sản phẩm đầu ra tương ứng và có bằng chứng đối chiếu. Trạng thái này được xét theo phạm vi từng công việc, không đồng nghĩa mọi mục tiêu chất lượng của toàn dự án đã đạt.

Báo cáo được lập từ mã nguồn, dữ liệu, mô hình và báo cáo có trong thư mục dự án. Lịch sử Git hiện chỉ có một bản ghi tổng hợp, mã `414a0de`, ngày 09/11/2026, nội dung `update`. Không đủ thông tin để xác nhận ai đã thực hiện từng thay đổi hoặc thời gian thực hiện từng task. Do đó, phần “cách thực hiện” dưới đây mô tả giải pháp đã có trong dự án; phần 6 ghi riêng những việc trợ lý trực tiếp thực hiện trong lần lập báo cáo này.

## 2. Danh sách công việc và trạng thái

Các mã CV dưới đây được đặt để tiện theo dõi báo cáo, không phải mã từ một hệ thống quản lý task có sẵn.

| Mã | Công việc | Trạng thái | Kết quả dễ hiểu |
|---|---|---|---|
| CV01 | Chọn dữ liệu và thống nhất nhóm phân loại | Hoàn thành | Sử dụng dữ liệu có sẵn năm nhóm bệnh |
| CV02 | Xây dựng công cụ tải dữ liệu | Hoàn thành phần triển khai | Có dữ liệu gốc và chương trình tải, chuyển đổi tự động |
| CV03 | Chuẩn hóa và xử lý bản ghi không phù hợp | Hoàn thành xử lý tự động | Còn 8.298 bản ghi sau bước làm sạch |
| CV04 | Chọn quy mô thực nghiệm và chia dữ liệu | Hoàn thành | 4.699 tài liệu được chia thành ba tập có vai trò riêng |
| CV05 | Kiểm tra chất lượng dữ liệu tự động | Hoàn thành trong phạm vi kiểm tra | Không trùng mã; không phát hiện trùng nội dung giữa các tập |
| CV06 | Chuyển văn bản thành dữ liệu máy tính xử lý được | Hoàn thành | Có ba cách biểu diễn văn bản để so sánh |
| CV07 | Xây dựng, thử nghiệm và chọn mô hình phân loại | Hoàn thành | Có 27 cấu hình thử nghiệm; đã chọn mô hình cuối |
| CV08 | Đánh giá kết quả và xác định nhóm còn yếu | Hoàn thành đánh giá định lượng | Có điểm tổng thể, điểm từng nhóm và bảng nhầm lẫn |
| CV09 | Lưu mô hình và tạo chức năng dự đoán | Hoàn thành qua dòng lệnh | Có thể nạp mô hình và phân loại đoạn văn mới |
| CV10 | Bổ sung kiểm thử và hướng dẫn vận hành | Hoàn thành trong phạm vi hiện có | 9 kiểm thử đạt; có lệnh chạy và tài liệu hướng dẫn |
| CV11 | Chuẩn bị danh sách kiểm tra nhãn bằng tay | Hoàn thành bước chuẩn bị | Có 100 mẫu; việc con người xác nhận nhãn chưa hoàn thành |

## 3. Chi tiết từng công việc đã hoàn thành

### CV01 — Chọn nguồn dữ liệu và thống nhất nhóm phân loại

**Mục đích:** Có bộ tài liệu mẫu với nhóm bệnh đi kèm để máy tính học cách phân loại. Nếu thiếu nhóm đúng để đối chiếu, sẽ khó đo được chương trình làm tốt đến đâu.

**Cách thực hiện:** Dự án sử dụng bộ `TimSchopf/medical_abstracts`. Theo hồ sơ trong dự án, bộ gốc có 14.438 bản ghi bằng tiếng Anh. Năm nhóm có sẵn được giữ nguyên thay vì tự chia lại thành sáu chuyên khoa như phạm vi được nhắc trong README.

| Nhãn trong dữ liệu | Diễn giải tiếng Việt |
|---|---|
| Cardiovascular diseases | Bệnh tim mạch |
| Digestive system diseases | Bệnh hệ tiêu hóa |
| General pathological conditions | Các tình trạng bệnh lý chung |
| Neoplasms | Khối u |
| Nervous system diseases | Bệnh hệ thần kinh |

**Kết quả và giá trị:** Cả khâu xử lý dữ liệu, huấn luyện và chấm điểm đều dùng chung một hệ thống năm nhóm. Điều này giúp tránh việc mỗi bước hiểu tên nhóm theo một cách khác nhau.

**Điểm cần hiểu:** Các nhóm trên là nhóm bệnh của bộ dữ liệu, không hoàn toàn tương đương các khoa khám bệnh. Thông tin nguồn và giấy phép CC BY-SA 3.0 được ghi nhận từ tài liệu nội bộ; lần lập báo cáo này không kiểm chứng lại nguồn trực tuyến.

**Bằng chứng:** `README.md`, `backend/data/DATA_DICTIONARY.md`, bảng ánh xạ nhãn trong `backend/scripts/download_huggingface.py`.

### CV02 — Xây dựng công cụ tải và lưu dữ liệu

**Mục đích:** Đưa dữ liệu về máy theo cách có thể chạy lại, giảm thao tác tải và ghép thủ công.

**Cách thực hiện:** Chương trình được viết để tải hai tệp bảng dữ liệu từ kho của tác giả được ghi trong dự án, chuyển từng dòng về cùng một cấu trúc rồi hợp nhất thành một tệp. Cách lấy hai tệp lớn giảm số lượt gọi so với cách lấy lần lượt từng nhóm nhỏ qua dịch vụ dữ liệu.

Chương trình có cơ chế chờ và thử lại khi gặp lỗi tải; khi máy chủ trả thời gian chờ dạng số, chương trình sử dụng giá trị đó. Dữ liệu được ghi vào tệp tạm trước khi thay thế tệp kết quả, giúp tránh để lại một tệp chính bị ghi dở nếu việc tải thất bại.

Mỗi bản ghi lưu dấu vết về phần dữ liệu nguồn và vị trí dòng, nhờ đó có thể truy ngược khi cần kiểm tra một trường hợp cụ thể.

**Kết quả và giá trị:** Có dữ liệu gốc trong `backend/data/raw/medical_abstracts.jsonl` và công cụ để tái tạo bước tải. Người vận hành không phải tự ghép hàng nghìn dòng.

**Giới hạn kiểm chứng:** Đã kiểm tra mã nguồn và kiểm thử chuyển đổi dữ liệu; không tải lại qua mạng trong lần lập báo cáo này. Vì vậy, chưa xác nhận khả năng truy cập máy chủ ở thời điểm hiện tại.

**Bằng chứng:** `backend/scripts/download_huggingface.py`, `backend/tests/test_download_huggingface.py`.

### CV03 — Làm sạch dữ liệu và xử lý nội dung có nhãn xung đột

**Mục đích:** Tránh cho chương trình học từ tài liệu thiếu thông tin, bản sao hoặc cùng một nội dung nhưng được yêu cầu đưa ra các đáp án khác nhau.

**Cách thực hiện:** Quy trình thống nhất cách biểu diễn ký tự và khoảng trắng; kiểm tra tên nhóm hợp lệ; loại tiêu đề dưới 10 ký tự hoặc nội dung dưới 80 ký tự; kiểm tra trùng nội dung và mã tài liệu nếu có.

Có hai tình huống được xử lý riêng:

- **Tiêu đề suy ra bị giống nhau:** Nguồn không có trường tiêu đề riêng, nên chương trình suy ra tiêu đề từ phần đầu văn bản. Nhiều bài có thể bắt đầu bằng “BACKGROUND”. Chương trình không dùng riêng tiêu đề suy ra này để kết luận hai bài là bản sao, tránh loại nhầm các nội dung khác nhau.
- **Cùng nội dung thuộc nhiều nhãn:** Nếu một nhóm nội dung giống nhau mang nhiều nhãn, chương trình loại toàn bộ nhóm đó khỏi bài toán hiện tại. Như vậy, đáp án không bị quyết định tùy ý bởi thứ tự đọc dữ liệu.

**Kết quả:** Theo thống kê xử lý đã lưu, từ **14.438 bản ghi**, có **6.140 bản ghi** bị loại do nội dung xuất hiện dưới nhiều nhãn, còn **8.298 bản ghi** trước bước giới hạn số lượng mỗi nhóm. Đây là số bản ghi bị loại, không phải số nhóm nội dung xung đột.

**Ý nghĩa và đánh đổi:** Dữ liệu phù hợp hơn với yêu cầu mỗi văn bản nhận một nhãn. Tuy nhiên, tài liệu nói về nhiều nhóm bệnh có thể hợp lý về mặt nội dung; việc loại bỏ không có nghĩa tất cả các bản ghi đó sai. Kết quả đánh giá sau này phản ánh bộ dữ liệu đã lọc, không đại diện trực tiếp cho toàn bộ dữ liệu gốc.

**Bằng chứng:** `backend/scripts/prepare_dataset.py`, `backend/data/processed/summary.json`, các kiểm thử về tiêu đề suy ra và nhãn xung đột.

### CV04 — Chọn quy mô thực nghiệm và chia thành ba tập dữ liệu

**Mục đích:** Kiểm soát quy mô chạy thử, hạn chế một nhóm có quá nhiều tài liệu và dành riêng dữ liệu để đánh giá mô hình.

**Cách thực hiện:** Giới hạn tối đa 1.000 tài liệu cho mỗi nhóm, sau đó chia riêng trong từng nhóm theo tỷ lệ gần 70%–15%–15%. Cách chọn ngẫu nhiên dùng một giá trị cố định, gọi là `seed = 42`, để cùng đầu vào và quy trình có thể tạo lại cách chia.

Ba tập có thể hiểu như quá trình học và thi:

| Tập | Vai trò | Số lượng |
|---|---|---:|
| Train — tập học | Tài liệu để mô hình học đặc điểm của từng nhóm | 3.289 |
| Validation — tập chọn phương án | Bài kiểm tra thử để so sánh các cách xây dựng mô hình | 704 |
| Test — tập kiểm tra cuối | Bài thi riêng để chấm mô hình đã được chọn | 706 |
| **Tổng** | | **4.699** |

| Nhóm bệnh | Tập học | Tập chọn phương án | Tập kiểm tra cuối | Tổng |
|---|---:|---:|---:|---:|
| Tim mạch | 700 | 150 | 150 | 1.000 |
| Tiêu hóa | 489 | 104 | 106 | 699 |
| Bệnh lý chung | 700 | 150 | 150 | 1.000 |
| Khối u | 700 | 150 | 150 | 1.000 |
| Thần kinh | 700 | 150 | 150 | 1.000 |
| **Tổng** | **3.289** | **704** | **706** | **4.699** |

**Kết quả và giá trị:** Cả ba tập đều có đủ năm nhóm bệnh. Bộ dữ liệu chưa cân bằng hoàn toàn vì nhóm tiêu hóa chỉ còn 699 bản ghi; chương trình không tạo thêm bản sao để nâng nhóm này lên 1.000.

Từ 8.298 bản ghi đã làm sạch, có 3.599 bản ghi không được chọn do giới hạn quy mô thực nghiệm. Cần phân biệt số này với 6.140 bản ghi bị loại ở bước xử lý nhãn xung đột.

**Bằng chứng:** `backend/data/processed/summary.json`, các tệp `train.jsonl`, `validation.jsonl`, `test.jsonl`.

### CV05 — Kiểm tra dữ liệu tự động và lưu dấu đối chiếu

**Mục đích:** Tránh trường hợp cùng một tài liệu xuất hiện ở cả tập học và tập thi, khiến điểm số trông cao hơn khả năng xử lý văn bản mới thực tế.

**Cách thực hiện:** Công cụ kiểm tra mã tài liệu, trường thông tin bắt buộc, tên tập chứa bản ghi, phân bố các nhóm và nội dung trùng giữa các tập. Công cụ cũng thống kê độ dài văn bản, tạo bảng và biểu đồ phân bố.

Mỗi tệp dữ liệu được lưu một mã kiểm tra SHA-256, có thể hiểu là “dấu vân tay” của tệp. Khi tính lại và thấy khớp, có thể xác nhận nội dung tệp giống với bản đã được ghi nhận trong hồ sơ đối chiếu.

**Kết quả kiểm chứng ngày 12/11/2026:** Ba tệp dữ liệu khớp mã kiểm tra đã lưu; có đủ 4.699 bản ghi; không trùng mã; không phát hiện nội dung trùng giữa các tập theo quy tắc chuẩn hóa của công cụ; các trường bắt buộc và tên tập khớp.

**Giới hạn:** Kiểm tra này tìm bản trùng sau khi chuẩn hóa chữ và dấu. Nó chưa chứng minh rằng không có hai đoạn diễn đạt khác nhau nhưng cùng ý nghĩa, và không xác nhận tính đúng đắn chuyên môn của nhãn bệnh.

**Bằng chứng:** `backend/scripts/audit_dataset.py`, `backend/reports/data_audit.json`, `backend/data/processed/dataset_manifest.json`.

### CV06 — Chuyển văn bản thành thông tin để mô hình tính toán

**Mục đích:** Máy tính cần một cách biểu diễn đoạn văn bằng con số trước khi có thể học và so sánh các nhóm tài liệu.

**Cách thực hiện:** Dự án xây dựng ba cách biểu diễn:

| Phương án | Giải thích dễ hiểu |
|---|---|
| NB-1: đếm từng từ | Ghi nhận mỗi từ xuất hiện bao nhiêu lần |
| NB-2: chấm trọng số từng từ | Cân nhắc cả mức xuất hiện trong bài và mức phổ biến trong bộ dữ liệu để làm nổi bật từ có khả năng phân biệt |
| NB-3: chấm trọng số từ và cặp từ | Xét thêm hai từ đứng cạnh nhau, giúp giữ một phần thông tin cụm từ |

Cách chấm trọng số ở hai phương án sau có tên TF-IDF. Có thể hình dung một từ xuất hiện trong gần như mọi bài thường ít giúp phân biệt chủ đề hơn một từ tập trung ở một số bài nhất định. Đây là ví dụ giải thích cơ chế, không phải quy tắc gán nhãn cố định.

**Kết quả và giá trị:** Có công cụ biểu diễn văn bản dùng được cho cả lúc học và lúc dự đoán. Bộ từ vựng của mô hình cuối có **13.622 đặc trưng**; với cấu hình được chọn, các đặc trưng là từ đơn.

Phần tính toán được triển khai bằng các thành phần có sẵn của Python, giúp chạy trong môi trường không có các thư viện máy học thường dùng như NumPy hoặc scikit-learn.

**Bằng chứng:** `backend/ml/simple_ml.py`, `backend/ml/train_nb.py`, mô hình đã lưu.

### CV07 — Xây dựng mô hình và so sánh 27 cấu hình

**Mục đích:** Chọn cách phân loại dựa trên kết quả đo được, thay vì chọn một cấu hình theo cảm tính.

**Cách thực hiện:** Dự án sử dụng Naive Bayes, một phương pháp thống kê học mối liên hệ giữa từ ngữ và nhóm tài liệu. Có thể hình dung chương trình học xem các kiểu từ ngữ thường xuất hiện trong nhóm nào, rồi dùng những dấu hiệu đó để đánh giá đoạn văn mới.

Quy trình thử **3 cách biểu diễn văn bản × 3 mức lọc từ hiếm × 3 mức điều chỉnh xác suất = 27 cấu hình**. Mức lọc từ hiếm quyết định một từ phải xuất hiện trong tối thiểu bao nhiêu tài liệu mới được giữ lại. Mức điều chỉnh xác suất giúp xử lý trường hợp một từ chưa từng xuất hiện trong một nhóm khi học.

Các cấu hình được chấm trên tập chọn phương án bằng chỉ số Macro F1 — điểm tổng hợp coi mỗi nhóm bệnh có vai trò ngang nhau. Sau khi chọn cấu hình, chương trình học lại trên tập học cộng tập chọn phương án, tổng cộng **3.993 tài liệu**, rồi chấm trên **706 tài liệu kiểm tra cuối**.

**Kết quả:** Cấu hình được chọn là **NB-2, TF-IDF từ đơn**, giữ từ xuất hiện trong ít nhất hai tài liệu (`min_df = 2`), mức điều chỉnh `alpha = 0,1`. Macro F1 trên tập chọn phương án là **0,792570**, tương đương khoảng **79,26/100 điểm**.

**Giá trị:** Có hồ sơ đủ 27 lần thử để giải thích tại sao cấu hình này được chọn. Tập kiểm tra cuối không được dùng trong bước lựa chọn cấu hình của mã huấn luyện.

**Giới hạn kết luận:** NB-2 chỉ nhỉnh hơn phương án NB-1 tốt nhất khoảng 0,17 điểm trên thang 100 ở tập chọn phương án. Chưa có thử nghiệm qua nhiều cách chia ngẫu nhiên để khẳng định NB-2 luôn tốt hơn.

**Bằng chứng:** `backend/ml/train_nb.py`, `backend/reports/nb_experiments.json`, `backend/reports/nb_test_metrics.json`.

### CV08 — Đánh giá chất lượng và xác định điểm còn yếu

**Mục đích:** Biết mức độ làm đúng và những nhóm đang bị nhầm để có cơ sở cải thiện.

**Cách thực hiện:** So sánh nhóm do mô hình dự đoán với nhãn có sẵn của từng tài liệu kiểm tra. Kết quả được tổng hợp thành điểm toàn bộ, điểm từng nhóm và bảng cho biết nhóm này bị nhầm sang nhóm nào.

| Chỉ số | Kết quả | Cách đọc |
|---|---:|---|
| Accuracy — tỷ lệ đúng | **77,76%** | Đúng 549 trong 706 tài liệu kiểm tra |
| Macro Precision | **78,03%** | Tính độ đúng của các lần gán vào từng nhóm, rồi lấy trung bình đều năm nhóm |
| Macro Recall | **78,29%** | Tính khả năng tìm đúng tài liệu thuộc từng nhóm, rồi lấy trung bình đều năm nhóm |
| Macro F1 | **78,04/100** | Điểm kết hợp Precision và Recall theo từng nhóm, rồi lấy trung bình đều |

Ví dụ, Precision của nhóm tim mạch trả lời “Trong các bài được gọi là tim mạch, bao nhiêu bài đúng nhãn tim mạch?”. Recall trả lời “Trong các bài thực sự mang nhãn tim mạch, mô hình tìm đúng bao nhiêu bài?”. F1 là điểm kết hợp hai khía cạnh này, không phải một tỷ lệ đúng thứ hai.

| Nhóm | Số bài nhận đúng / số bài kiểm tra của nhóm | Điểm F1 trên thang 100 |
|---|---:|---:|
| Tim mạch | 131/150 | 84,24 |
| Tiêu hóa | 92/106 | 88,89 |
| Bệnh lý chung | 77/150 | 55,40 |
| Khối u | 132/150 | 85,44 |
| Thần kinh | 117/150 | 76,22 |

**Phát hiện chính:** Nhóm bệnh lý chung có kết quả thấp nhất. Trong 150 bài của nhóm này, 33 bài bị xếp sang nhóm thần kinh. Đây là điểm cần ưu tiên khi đọc và phân tích các trường hợp sai. Nhận định nhóm này có nội dung rộng hoặc giao thoa với nhóm khác hiện chỉ là giả thuyết, cần kiểm tra từng bài để xác nhận.

**Kết quả bàn giao:** Có bảng chỉ số, bảng nhầm lẫn, hình minh họa bảng nhầm lẫn và danh sách từ có sức phân biệt giữa các nhóm. Danh sách từ hỗ trợ hiểu xu hướng chung của mô hình, chưa phải lời giải thích đầy đủ cho từng dự đoán riêng lẻ.

**Giới hạn:** Điểm trên được đo bằng nhãn của bộ dữ liệu đã lọc và cách chia hiện tại. Chưa có kết quả kiểm tra trên nguồn dữ liệu độc lập hoặc văn bản tiếng Việt.

**Bằng chứng:** Các tệp `nb_test_metrics.json`, `classification_report.csv`, `confusion_matrix.csv`, `confusion_matrix.svg`, `nb_discriminative_terms.json` trong `backend/reports/`.

### CV09 — Lưu mô hình và cung cấp chức năng dự đoán

**Mục đích:** Sử dụng lại kết quả đã học mà không phải chạy lại 27 cấu hình mỗi lần cần phân loại một đoạn văn.

**Cách thực hiện:** Bộ chuyển đổi văn bản, bộ phân loại và thông tin cấu hình được lưu chung trong một tệp mô hình. Chương trình dự đoán nạp tệp này, nhận nội dung nhập trực tiếp hoặc đọc từ tệp văn bản, rồi trả về nhóm dự đoán và các giá trị xác suất do mô hình tính cho năm nhóm.

**Kết quả kiểm chứng:** Với câu `coronary artery disease and myocardial infarction treatment`, mô hình trả về `Cardiovascular diseases`, tức bệnh tim mạch.

**Giá trị:** Đã có chức năng cốt lõi có thể trình diễn và dùng làm nền tảng kết nối ứng dụng sau này. Hiện người vận hành sử dụng bằng cách gõ lệnh; chưa có màn hình để người dùng cuối nhập văn bản và bấm nút.

Các giá trị xác suất là đầu ra tính toán của mô hình; dự án chưa có đánh giá riêng để xác nhận mức độ phù hợp của chúng với tỷ lệ đúng thực tế.

**Bằng chứng:** `backend/artifacts/naive_bayes_model.pkl`, `backend/ml/predict_nb.py`, lệnh `make predict` trong `Makefile`.

### CV10 — Kiểm thử và hướng dẫn chạy lại

**Mục đích:** Giảm nguy cơ sửa một phần rồi làm hỏng chức năng đã có; giúp người tiếp nhận biết cách chạy quy trình.

**Cách thực hiện:** Có chín kiểm thử tự động cho việc ánh xạ nhóm bệnh, chuyển đổi dữ liệu, đọc bảng nguồn, xử lý trùng, loại văn bản ngắn, xử lý tiêu đề suy ra, xử lý nhãn xung đột, chia tập, biểu diễn văn bản, phân loại và tính chỉ số. Một kiểm thử có thể bao phủ nhiều hành vi liên quan.

Tài liệu README giải thích cấu trúc và cách vận hành. `Makefile` gom các bước thường dùng thành lệnh ngắn, chẳng hạn kiểm thử, tải dữ liệu, chuẩn bị dữ liệu, kiểm tra dữ liệu, huấn luyện và dự đoán.

**Kết quả kiểm chứng ngày 12/11/2026:** Chạy `make test` thành công, **9/9 kiểm thử đạt**.

**Giới hạn:** Chín kiểm thử này xác nhận các tình huống đã viết sẵn. Chưa có kiểm thử toàn bộ luồng website, kiểm thử chịu tải hoặc kiểm thử đầy đủ các tình huống lỗi mạng. Chất lượng phân loại được đánh giá riêng bằng bộ 706 tài liệu, không suy ra từ số kiểm thử đạt.

**Bằng chứng:** `backend/tests/`, `README.md`, `Makefile`.

### CV11 — Chuẩn bị danh sách rà soát nhãn bằng tay

**Mục đích:** Tạo đầu vào để con người đọc mẫu tài liệu và nhận xét nhãn có hợp lý hay không, bổ sung cho các kiểm tra tự động.

**Cách thực hiện:** Quy trình tạo tệp gồm mã tài liệu, nhóm bệnh, tiêu đề, trích đoạn nội dung và vị trí nguồn; có cột để điền kết quả xác nhận nhãn và ghi chú.

**Kết quả:** Đã có danh sách **100 mẫu** trong `manual_label_review.csv`.

**Ranh giới hoàn thành:** Chỉ bước tạo danh sách đã hoàn thành. Khi kiểm tra ngày 12/11/2026, chưa dòng nào được điền kết quả hoặc ghi chú; báo cáo dữ liệu cũng ghi `PENDING`, nghĩa là đang chờ. Chưa có bằng chứng cho thấy đã hoàn tất rà soát nhãn thủ công.

**Bằng chứng:** `backend/data/processed/manual_label_review.csv`, `backend/reports/data_audit.json`.

## 4. Những vấn đề đã được xử lý bằng giải pháp cụ thể

| Vấn đề | Giải pháp đã triển khai | Tác dụng |
|---|---|---|
| Lấy dữ liệu qua nhiều lượt gọi nhỏ có thể gặp giới hạn truy cập | Tải hai tệp nguồn, có cơ chế chờ và thử lại | Giảm số lượt truy cập cần thiết |
| Tải thất bại giữa chừng có thể để lại tệp chưa hoàn chỉnh | Ghi tệp tạm trước khi thay tệp kết quả | Hạn chế dùng nhầm dữ liệu tải dở |
| Nhiều bài có cùng câu mở đầu | Không dùng riêng tiêu đề suy ra để loại trùng | Giữ lại bài khác nội dung nhưng giống câu mở đầu |
| Cùng nội dung có nhiều nhãn | Loại toàn bộ nhóm nội dung xung đột | Không chọn đáp án tùy theo thứ tự đọc |
| Chênh lệch số bài giữa các nhóm | Giới hạn tối đa 1.000 bài mỗi nhóm | Giảm mức chênh lệch, dù chưa cân bằng hoàn toàn |
| Điểm đánh giá có thể bị tăng do học lại bài đã thấy | Chia ba tập và kiểm tra trùng giữa các tập | Tách vai trò học, chọn phương án và chấm cuối |
| Không biết nên chọn cấu hình nào | So sánh 27 cấu hình theo cùng thước đo | Có căn cứ đo được cho quyết định lựa chọn |
| Môi trường không có thư viện máy học chuyên dụng | Dùng các thành phần có sẵn của Python | Quy trình hiện tại vẫn chạy được |

## 5. Những phần chưa hoàn thành

| Công việc còn lại | Hiện trạng | Kết quả cần có để xem là hoàn thành |
|---|---|---|
| Rà soát nhãn thủ công | Có 100 mẫu, chưa có kết quả điền | Có nhận xét từng mẫu và kết luận tổng hợp |
| Phân tích sâu các trường hợp phân loại sai | Có số liệu nhầm lẫn | Có các ví dụ sai đã đọc, nhóm nguyên nhân và hướng xử lý có căn cứ |
| Tìm tài liệu tương tự bằng KNN | Chưa có phần triển khai | Trả về danh sách tài liệu gần nội dung truy vấn và có cách đánh giá chất lượng tìm kiếm |
| API — phần kết nối chức năng với ứng dụng | Chưa triển khai | Ứng dụng có thể gửi văn bản và nhận kết quả theo định dạng thống nhất |
| Website | Có thư mục dự kiến, chưa có mã chức năng | Có màn hình nhập nội dung, xem nhóm dự đoán và kết quả tìm kiếm |
| Kiểm tra toàn bộ trải nghiệm sử dụng | Chưa có luồng ứng dụng đầy đủ | Kiểm tra từ thao tác người dùng đến kết quả hiển thị |

Thứ tự tiếp tục hợp lý là rà soát nhãn và đọc mẫu phân loại sai; triển khai tìm kiếm tương tự; tạo phần kết nối; xây dựng giao diện; cuối cùng kiểm tra toàn bộ luồng sử dụng. Đây là đề xuất bước tiếp theo, không phải các công việc đã thực hiện trong lần lập báo cáo.

Không quy đổi tiến độ thành một tỷ lệ phần trăm tổng thể vì chưa có danh sách yêu cầu đầy đủ kèm trọng số hoặc thời lượng được thống nhất.

## 6. Những việc trợ lý trực tiếp thực hiện để lập báo cáo này

Ngày 12/11/2026, trợ lý đã thực hiện các việc sau:

1. Đọc README, báo cáo hiện trạng trước đó và lịch sử Git để xác định phạm vi có thể xác nhận.
2. Đối chiếu mã tải dữ liệu, làm sạch, chia tập, kiểm tra dữ liệu, huấn luyện, dự đoán và các kiểm thử với mô tả trong tài liệu.
3. Kiểm tra sự hiện diện của dữ liệu gốc, dữ liệu đã xử lý, mô hình và các báo cáo kết quả.
4. Chạy lại `make test`: chín kiểm thử đều đạt.
5. Tính lại dấu kiểm tra của ba tập dữ liệu, đối chiếu số dòng và xác nhận khớp hồ sơ đã lưu.
6. Kiểm tra mã bản ghi, trường bắt buộc, tên tập và nội dung trùng giữa các tập: không phát hiện lỗi trong các điều kiện này.
7. Nạp mô hình hiện có và dự đoán lại toàn bộ 706 mẫu kiểm tra: đúng 549 mẫu; năm chỉ số tổng hợp và các chỉ số từng nhóm khớp báo cáo đã lưu.
8. Xác nhận báo cáo chứa đủ 27 cấu hình thử nghiệm và mô hình cuối có 13.622 đặc trưng.
9. Chạy ví dụ về động mạch vành, nhồi máu cơ tim: kết quả là nhóm tim mạch.
10. Kiểm tra danh sách 100 mẫu rà soát thủ công và xác nhận chưa có kết quả điền.
11. Viết báo cáo này và lưu kết quả kiểm chứng vào `docs/kiem_chung_bao_cao_2026-11-12.json`.

Lần này không tải lại dữ liệu hoặc huấn luyện lại toàn bộ 27 cấu hình. Các kết quả huấn luyện đã lưu có thời điểm 05/11/2026. Việc dự đoán lại dùng để kiểm tra tính nhất quán của mô hình hiện có, không dùng để chọn lại cấu hình. Mã chức năng, dữ liệu và mô hình được giữ nguyên.

## 7. Tài liệu và sản phẩm để bàn giao

Các đường dẫn dưới đây tính từ thư mục gốc dự án. Người đọc không chuyên có thể bắt đầu bằng báo cáo này; các tệp còn lại phục vụ người cần kiểm tra chi tiết.

| Sản phẩm | Vị trí | Mục đích |
|---|---|---|
| Báo cáo dành cho người không chuyên | `docs/bao_cao_task_da_hoan_thanh_2026-11-12.md` | Hiểu việc đã làm, cách làm, kết quả và phần còn lại |
| Kết quả kiểm chứng mới | `docs/kiem_chung_bao_cao_2026-11-12.json` | Đối chiếu các số liệu được chạy kiểm tra lại |
| Hướng dẫn vận hành | `README.md`, `Makefile` | Biết các bước và lệnh sử dụng |
| Định nghĩa thông tin dữ liệu | `backend/data/DATA_DICTIONARY.md` | Hiểu ý nghĩa từng trường thông tin |
| Dữ liệu đã chuẩn bị | `backend/data/processed/` | Dùng để học, chọn mô hình và kiểm tra |
| Kiểm tra chất lượng dữ liệu | `backend/reports/data_audit.json` | Xem kiểm tra trùng, phân bố nhóm và trạng thái rà soát |
| Lịch sử thử nghiệm | `backend/reports/nb_experiments.json` | Xem 27 cấu hình và cấu hình được chọn |
| Kết quả phân loại | `backend/reports/nb_test_metrics.json` | Xem chỉ số toàn bộ và từng nhóm |
| Bảng nhầm lẫn | `backend/reports/confusion_matrix.csv` | Xem nhóm nào bị nhầm sang nhóm nào |
| Mô hình sử dụng lại | `backend/artifacts/naive_bayes_model.pkl` | Phân loại văn bản mới mà không học lại |
| Danh sách rà soát nhãn | `backend/data/processed/manual_label_review.csv` | Điền kết quả kiểm tra thủ công còn thiếu |

## 8. Giải thích nhanh các thuật ngữ

| Thuật ngữ | Ý nghĩa trong báo cáo |
|---|---|
| Abstract | Đoạn tóm tắt nội dung một nghiên cứu |
| Nhãn / category | Nhóm bệnh được gán cho một tài liệu |
| Mô hình | Bộ quy tắc và giá trị thống kê học được từ dữ liệu để phân loại văn bản mới |
| Huấn luyện | Cho chương trình học từ các tài liệu đã có nhãn |
| Cấu hình | Các lựa chọn điều chỉnh cách chương trình học và xử lý văn bản |
| Đặc trưng | Dấu hiệu bằng số rút ra từ văn bản, chẳng hạn trọng số của một từ |
| Naive Bayes | Phương pháp phân loại dựa trên xác suất và thống kê từ ngữ |
| TF-IDF | Cách chấm trọng số từ dựa trên mức xuất hiện trong bài và mức phổ biến trong tập tài liệu |
| KNN | Phương pháp tìm các mục gần nhau; dự kiến dùng để lấy tài liệu có nội dung tương tự |
| API | Cách để giao diện hoặc chương trình khác gửi yêu cầu và nhận kết quả |
| CLI / dòng lệnh | Cách sử dụng phần mềm bằng cách gõ lệnh thay vì bấm trên giao diện |
| Artifact mô hình | Tệp lưu thành quả đã học để sử dụng lại |
| Kiểm thử tự động | Các tình huống kiểm tra được viết sẵn, có đáp án mong đợi để phát hiện lỗi |
