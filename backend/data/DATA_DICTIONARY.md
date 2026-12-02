# Dữ liệu MedFind tiếng Việt

Nguồn mặc định: `mtue29/vietnamese-medical-dataset`, revision `5dedcb22d80295e6e645d10eff5cdc42e66a9487`.

| Trường processed | Ý nghĩa |
|---|---|
| `id` | `VI_` + 24 ký tự đầu SHA-256 của nội dung chuẩn hóa |
| `title` | `meta.title`, tiêu đề bài chứa đoạn |
| `title_is_derived` | `false`, dùng tiêu đề từ nguồn |
| `abstract` | `positive`: đoạn kiến thức tiếng Việt, không phải abstract khoa học |
| `category` | Cấp đầu của `meta.category`, dùng làm nhãn NB; alias `nguoi-cao-tuoi` được chuẩn hóa thành `nguoi_cao_tuoi` |
| `category_name` | Tên chuyên mục để hiển thị tiếng Việt |
| `source_category` | Nguyên đường dẫn chuyên mục từ nguồn |
| `source_group` | SHA-256 của tiêu đề chuẩn hóa; khóa nhóm khi chia tập |
| `source_section_id` | `meta.article_id`; nguồn có thể đặt ID khác nhau cho từng phần cùng bài |
| `anchor` | Tiêu đề mục/câu hỏi tham khảo; không tự coi là truy vấn độc lập của người dùng |
| `source_row` | Số dòng JSONL, bắt đầu từ 0 |
| `source_split` | `train` của nguồn; không phải split thực nghiệm của MedFind |
| `source`, `source_revision`, `url` | Dataset, revision, URL dataset; không có URL bài gốc riêng |
| `language` | `vi` |
| `license` | Apache-2.0 theo khai báo của người phát hành dataset |
| `split` | train/validation/test do MedFind chia theo nhóm bài |
| `authors`, `keywords` | Danh sách rỗng, nguồn không cung cấp |
| `pmid`, `doi`, `year` | null, nguồn không cung cấp |

Không gán metadata của `positive` cho `negative`. Cùng đoạn lặp trong nhiều triplet chỉ giữ một lần; đoạn dùng chung giữa nhiều nhóm bài/nhãn bị loại. Chuyên mục là nhãn website, không phải chẩn đoán. `manual_label_review.csv` là phiếu rà soát còn trống, không phải bằng chứng đã kiểm chứng nhãn.
