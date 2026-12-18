'use strict';

const byId = id => document.getElementById(id);
const integer = n => n.toLocaleString('vi-VN');
const number = n => n.toLocaleString('vi-VN', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const pct = n => n == null ? '—' : number(100 * n) + '%';
const methods = {knn: 'KNN', predicted: 'KNN lọc theo NB', keyword: 'Từ khóa mở rộng', semantic: 'Ngữ nghĩa', hybrid: 'Hybrid'};

function node(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function metrics(target, values) {
  for (const [label, value] of Object.entries(values)) {
    const card = document.createElement('div');
    card.append(node('span', label), node('strong', pct(value)));
    byId(target).append(card);
  }
}

function table(target, headings, rows) {
  const grid = document.createElement('table');
  const header = grid.createTHead().insertRow();
  for (const label of headings) {
    const th = node('th', label);
    th.scope = 'col';
    header.append(th);
  }
  const body = grid.createTBody();
  for (const [name, ...values] of rows) {
    const row = body.insertRow();
    const th = node('th', name);
    th.scope = 'row';
    row.append(th);
    for (const value of values) row.insertCell().textContent = value;
  }
  byId(target).append(grid);
  return body;
}

function classification(nb, matrix) {
  const m = nb.test_metrics;
  const keys = nb.class_order;
  const labels = keys.map(key => nb.category_names[key]);
  byId('nb-description').textContent = `Huấn luyện trên ${integer(nb.final_training_records)} đoạn, kiểm thử trên ${integer(nb.test_records)} đoạn thuộc ${keys.length} chuyên mục. Accuracy là tỷ lệ dự đoán đúng. Các điểm Macro tính trung bình đều giữa các lớp.`;
  metrics('nb-metrics', {Accuracy: m.accuracy, 'Macro F1': m.macro_f1, 'Macro Precision': m.macro_precision, 'Macro Recall': m.macro_recall});
  function draw() {
    const metric = byId('metric').value;
    const chart = byId('class-bars');
    chart.replaceChildren();
    keys.forEach((key, i) => {
      const stats = nb.per_class[key];
      const row = document.createElement('div');
      const bar = document.createElement('progress');
      bar.max = 1;
      bar.value = stats[metric];
      bar.setAttribute('aria-label', labels[i]);
      row.append(node('span', labels[i]), bar, node('strong', pct(stats[metric])), node('small', stats.support + ' mẫu'));
      chart.append(row);
    });
    byId('metric-note').textContent = {
      precision: 'Trong các đoạn được dự đoán thuộc lớp này, bao nhiêu đoạn có nhãn đúng?',
      recall: 'Trong các đoạn thực sự thuộc lớp này, mô hình nhận ra được bao nhiêu?',
      f1: 'F1 là trung bình điều hòa của Precision và Recall. Điểm giảm khi một trong hai chỉ số thấp.'
    }[metric];
  }
  byId('metric').onchange = draw;
  draw();
  if (!matrix) return;
  byId('matrix-panel').hidden = false;
  const body = table('matrix', ['Thật ↓ / Dự đoán →', ...keys.map((_, i) => i + 1)],
    matrix.map((row, i) => [`${i + 1}. ${labels[i]}`, ...row]));
  const maxError = Math.max(1, ...matrix.flatMap((row, i) => row.filter((_, j) => j !== i)));
  let largest = 0;
  matrix.forEach((row, i) => row.forEach((n, j) => {
    const cell = body.rows[i].cells[j + 1];
    cell.title = `${labels[i]} → ${labels[j]} · ${n} mẫu`;
    if (i === j) cell.className = 'correct';
    else if (n) {
      cell.style.backgroundColor = `rgba(219, 139, 60, ${0.06 + 0.7 * n / maxError})`;
      if (n > largest) {
        largest = n;
        byId('confusion-note').textContent = `Cặp nhầm nhiều nhất theo một chiều là “${labels[i]}” sang “${labels[j]}” với ${n} mẫu.`;
      }
    }
  }));
}

function compare(report) {
  const {summary, rows, documents} = report;
  const modes = Object.keys(summary);
  byId('compare-description').textContent = `${rows.length} câu hỏi kiểm thử trên cùng ${integer(documents)} đoạn gốc. Một đoạn được tính là khớp nếu chứa đủ các nhóm từ đã định trước cho câu hỏi. Tập thử nhỏ và được chấm tự động, nên kết quả chỉ mang tính tham khảo.`;
  const body = table('comparison', ['Phương pháp', 'Precision@5', 'Recall@10', 'MRR@10'],
    modes.map(k => [methods[k], pct(summary[k].precision_at_5), pct(summary[k].recall_at_10), number(summary[k].mrr_at_10)]));
  ['precision_at_5', 'recall_at_10', 'mrr_at_10'].forEach((metric, col) => {
    const best = Math.max(...modes.map(k => summary[k][metric]));
    modes.forEach((k, i) => {
      if (summary[k][metric] === best) body.rows[i].cells[col + 1].className = 'correct';
    });
  });
  const delta = (summary.predicted.precision_at_5 - summary.knn.precision_at_5) * 100;
  byId('difference').textContent = `Khi lọc theo Naive Bayes, Precision@5 của KNN ${delta === 0 ? 'không đổi' : (delta > 0 ? 'tăng ' : 'giảm ') + number(Math.abs(delta)) + ' điểm phần trăm'} trên tập thử này. Ô xanh đánh dấu điểm cao nhất từng cột.`;
  table('cases', ['Truy vấn', ...modes.map(k => methods[k])],
    rows.map(row => [row.query, ...modes.map(k => Math.round(row.metrics[k].precision_at_5 * 5) + '/5')]));
}

async function loadReports() {
  const response = await fetch('/api/evaluation');
  if (!response.ok) throw new Error();
  const {nb, matrix, knn, comparison} = await response.json();
  const missing = [];
  for (const [id, data, label] of [['classification', nb, 'Naive Bayes'], ['neighbors', knn, 'KNN'], ['compare', comparison, 'so sánh truy xuất']]) {
    if (!data) {
      byId(id).hidden = true;
      document.querySelector(`a[href="#${id}"]`).hidden = true;
      missing.push(label);
    }
  }
  if (nb) classification(nb, matrix);
  if (knn) {
    byId('knn-description').textContent = `Dùng ${integer(knn.test_queries)} đoạn kiểm thử làm truy vấn, tìm trên ${integer(knn.reference_documents)} đoạn tham chiếu bằng TF-IDF và cosine.`;
    metrics('knn-metrics', {'Top 1 cùng chuyên mục': knn.top1_same_label_rate, 'Same Label@5': knn.same_label_at_5});
  }
  if (comparison) compare(comparison);
  byId('report-status').textContent = missing.length ? 'Thiếu báo cáo ' + missing.join(', ') + '.' : '';
}

loadReports().catch(() => {
  byId('report-status').textContent = 'Không đọc được báo cáo. Hãy kiểm tra máy chủ và tải lại trang.';
});
