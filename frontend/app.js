'use strict';

const $ = (id) => document.getElementById(id);
let currentDocument = null;
let busy = false;
let documentRequest = 0;

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(path) {
  const response = await fetch(path);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Không thể xử lý yêu cầu.');
  return data;
}

function message(text, error = false) {
  $('message').textContent = text;
  $('message').className = error ? 'message error' : 'message';
}

function render(data, similar = false) {
  $('search-output').hidden = false;
  $('translation-info').replaceChildren();
  $('translation-info').hidden = !data.translation?.translated;
  if (data.translation?.translated) {
    const translated = element('p', '', data.search_query);
    translated.lang = 'en';
    const edit = element('button', 'text-button', 'Sửa bản dịch để tìm lại →');
    edit.type = 'button';
    edit.onclick = () => { $('query').value = data.search_query; $('input-language').value = 'en'; $('query').focus(); };
    const source = data.translation.engine === 'Medical glossary vi-en'
      ? 'Chuyển câu triệu chứng ngắn sang từ khóa y khoa bằng bảng thuật ngữ tại máy.'
      : 'Dịch qua MyMemory. Hãy kiểm tra thuật ngữ; bản dịch có thể chưa chính xác.';
    $('translation-info').append(element('strong', '', 'Đang tìm bằng từ khóa tiếng Anh'), element('small', '', `Truy vấn gốc: ${data.query}`), translated, element('small', '', source), edit);
  }
  $('suggestion').replaceChildren();
  if (data.prediction) {
    const info = element('div');
    info.append(element('span', '', 'Nhóm bệnh được gợi ý: '), element('strong', '', data.prediction.category_vi));
    info.append(element('small', '', `Naive Bayes · điểm dự đoán ${(data.prediction.probability * 100).toFixed(1)}% · bạn có thể tìm trên tất cả nhóm`));
    const filter = element('button', '', 'Tìm trong nhóm này →');
    filter.type = 'button';
    filter.onclick = () => { $('category').value = data.prediction.category; runSearch(); };
    $('suggestion').append(info, filter);
    $('suggestion').hidden = false;
  } else $('suggestion').hidden = true;
  $('result-count').textContent = `${data.count} kết quả · ${data.elapsed_ms.toFixed(0)} ms`;
  $('results').replaceChildren();
  for (const [i, result] of data.results.entries()) {
    const card = element('article', 'result-card');
    const top = element('div', 'card-top');
    const score = element('span', 'score', 'Cosine ');
    score.append(element('strong', '', result.similarity.toFixed(3)));
    top.append(element('span', 'tag', result.category_vi), score);
    const title = element('button', 'result-title', result.title);
    title.type = 'button';
    title.lang = 'en';
    title.onclick = () => openDocument(result.id);
    const preview = element('p', 'preview', result.preview + (result.preview.length >= 420 ? '…' : ''));
    preview.lang = 'en';
    const bottom = element('div', 'card-bottom');
    const detail = element('button', 'text-button', 'Đọc abstract ↗');
    detail.type = 'button';
    detail.onclick = () => openDocument(result.id);
    bottom.append(element('span', '', `${String(i + 1).padStart(2, '0')} / ${result.title_is_derived ? 'Tiêu đề suy ra từ nội dung' : 'Abstract'}`), detail);
    card.append(top, title, preview, bottom);
    $('results').append(card);
  }
  if (!data.count) $('results').append(element('p', 'muted', 'Chưa có kết quả phù hợp với bộ lọc. Hãy chọn tất cả nhóm bệnh hoặc đổi mô tả.'));
  message(similar ? 'Đang xem các tài liệu tương tự; đã loại chính tài liệu vừa chọn.' : '');
}

async function runSearch(similarId = null) {
  if (busy) return;
  const query = $('query').value.trim();
  if (!similarId && !query) { message('Hãy nhập chủ đề hoặc nội dung muốn tìm.', true); $('query').focus(); return; }
  busy = true;
  $('search-button').disabled = true;
  $('search-button').textContent = 'Đang tìm…';
  $('search-output').hidden = true;
  message('Đang tìm tài liệu liên quan…');
  try {
    const params = new URLSearchParams({ q: query, k: $('limit').value, category: $('category').value, lang: $('input-language').value });
    const path = similarId ? `/api/similar?${new URLSearchParams({ id: similarId, k: $('limit').value })}` : `/api/search?${params}`;
    const data = await api(path);
    render(data, Boolean(similarId));
  } catch (error) { message(error.message || 'Không kết nối được máy chủ.', true); }
  finally {
    busy = false;
    $('search-button').disabled = false;
    $('search-button').replaceChildren(document.createTextNode('Tìm tài liệu '), element('span', '', '↗'));
  }
}

async function openDocument(id) {
  const request = ++documentRequest;
  try {
    const data = await api(`/api/documents/${encodeURIComponent(id)}`);
    if (request !== documentRequest) return;
    currentDocument = data;
    $('document-title').textContent = data.title;
    $('document-title').lang = 'en';
    $('document-category').textContent = data.category_vi;
    $('derived-title').textContent = data.title_is_derived ? 'Tiêu đề được suy ra từ phần đầu abstract.' : '';
    $('document-abstract').textContent = data.abstract;
    $('document-source').textContent = `Nguồn: ${data.source} · Nhãn: ${data.category} · ${data.id}`;
    if (!$('document-dialog').open) $('document-dialog').showModal();
  } catch (error) { message(error.message, true); }
}

$('search-form').addEventListener('submit', (event) => { event.preventDefault(); runSearch(); });
$('query').addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); runSearch(); }
});
document.querySelectorAll('[data-query]').forEach((button) => {
  button.addEventListener('click', () => { if (busy) return; $('query').value = button.dataset.query; $('category').value = ''; $('input-language').value = 'vi'; runSearch(); });
});
$('close-dialog').addEventListener('click', () => $('document-dialog').close());
$('document-dialog').addEventListener('click', (event) => { if (event.target === $('document-dialog')) { const rect = event.target.getBoundingClientRect(); if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) event.target.close(); } });
$('similar-button').addEventListener('click', () => {
  if (!currentDocument || busy) return;
  $('query').value = currentDocument.abstract;
  $('input-language').value = 'en';
  $('category').value = '';
  $('document-dialog').close();
  runSearch(currentDocument.id);
});

api('/api/meta').then((meta) => {
  $('doc-count').textContent = meta.documents.toLocaleString('vi-VN');
  meta.categories.forEach((category) => { const option = element('option', '', category.name); option.value = category.id; $('category').append(option); });
}).catch(() => { $('doc-count').textContent = 'Chưa kết nối'; message('Chưa kết nối được máy chủ. Hãy kiểm tra máy chủ đã chạy rồi tải lại trang.', true); });
