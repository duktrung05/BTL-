'use strict';

const $ = (id) => document.getElementById(id);
let currentDocument = null;
let corpusLanguage = 'vi';
let busy = false;
let documentRequest = 0;
let advanced = false;
let baseCount = null;
let totalCount = null;
const modeNames = {knn: 'KNN', keyword: 'Từ khóa mở rộng', semantic: 'Ngữ nghĩa', hybrid: 'Hybrid'};
const modeNotes = {
  knn: 'KNN xếp hạng theo cosine giữa truy vấn và từng đoạn trong kho gốc. Điểm càng gần 1, hai vector TF-IDF càng giống nhau.',
  keyword: 'Tìm theo TF-IDF và ưu tiên các cụm từ phù hợp với câu hỏi.',
  semantic: 'Xếp hạng theo ngữ nghĩa và mức khớp cụm từ quan trọng trong tiêu đề, đoạn liên quan.',
  hybrid: 'Xếp hạng bằng RRF, dựa trên thứ hạng của kết quả trong hai cách tìm.'
};

function updateCount() {
  const count = advanced ? totalCount : baseCount;
  if (count !== null) $('doc-count').textContent = count.toLocaleString('vi-VN');
}

function setFlow(useRag) {
  if (busy || advanced === useRag) return;
  advanced = useRag;
  $('classic-flow').setAttribute('aria-pressed', String(!advanced));
  $('rag-flow').setAttribute('aria-pressed', String(advanced));
  for (const id of ['upload-panel', 'mode-field', 'sources-field', 'rag-button']) $(id).hidden = !advanced;
  $('limit').parentElement.hidden = advanced;
  $('how-it-works').hidden = advanced;
  if ($('category').value === 'predicted') $('category').value = '';
  $('predicted').hidden = $('predicted').disabled = advanced;
  $('query-label').textContent = advanced ? 'Bạn muốn hỏi gì từ tài liệu?' : 'Bạn đang quan tâm đến chủ đề nào?';
  $('flow-help').textContent = advanced
    ? 'Tìm nguồn trong kho gốc và tài liệu tải lên, hoặc chọn Trả lời RAG để nhận câu trả lời có trích dẫn.'
    : 'Naive Bayes gợi ý chuyên mục. KNN tìm các đoạn gần nhất trong kho gốc theo độ tương đồng TF-IDF.';
  $('search-button').classList.toggle('secondary', advanced);
  $('search-button').replaceChildren(advanced ? 'Tìm nguồn ' : 'Tìm tài liệu ', element('span', '', '↗'));
  $('search-output').hidden = true;
  clearRag();
  message('');
  updateCount();
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(path, options) {
  const response = await fetch(path, options);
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
  const analysis = data.query_analysis;
  const focus = $('query-focus');
  focus.replaceChildren();
  if (analysis && !similar) {
    const fields = [
      ['Chủ đề', [...analysis.topics, analysis.subtype].filter(Boolean)],
      ['Đối tượng', analysis.audiences],
      ['Cần tìm', analysis.purposes],
      ['Bối cảnh', analysis.context],
      ['Không ưu tiên', analysis.excluded]
    ];
    for (const [label, values] of fields) {
      if (!values.length) continue;
      if (focus.childNodes.length) focus.append(' · ');
      focus.append(element('strong', '', label + ': '), values.join(', '));
    }
  }
  focus.hidden = !focus.childNodes.length;
  $('suggestion').replaceChildren();
  if (data.mode === 'knn' && data.prediction) {
    const info = element('div');
    const inSuggested = data.category_filter === data.prediction.category;
    info.append(element('span', '', 'Naive Bayes dự đoán: '), element('strong', '', data.prediction.category_vi));
    const scope = data.category_filter ? 'Đang lọc: ' + $('category').querySelector(`option[value="${CSS.escape(data.category_filter)}"]`).textContent : 'Tìm trong tất cả chuyên mục';
    info.append(element('small', '', `Điểm mô hình ${(data.prediction.probability * 100).toFixed(1)}% · ${scope}`));
    const filter = element('button', '', inSuggested ? 'Tìm trong tất cả chuyên mục →' : 'Tìm trong nhóm này →');
    filter.type = 'button';
    filter.onclick = () => { $('category').value = inSuggested ? '' : data.prediction.category; runSearch(); };
    $('suggestion').append(info);
    if (!similar) $('suggestion').append(filter);
    $('suggestion').hidden = false;
  } else {
    $('suggestion').hidden = data.mode !== 'knn';
    if (data.mode === 'knn') $('suggestion').textContent = 'Naive Bayes chưa xác định được chuyên mục cho truy vấn này.';
  }
  $('result-method').textContent = data.mode === 'knn' ? 'KNN · TF-IDF / COSINE' : 'NGUỒN TRUY XUẤT';
  $('result-count').textContent = `${modeNames[data.mode]} · ${data.count} kết quả · ${data.elapsed_ms.toFixed(0)} ms`;
  $('result-note').textContent = modeNotes[data.mode];
  $('results').replaceChildren();
  for (const [i, result] of data.results.entries()) {
    const card = element('article', 'result-card');
    const top = element('div', 'card-top');
    const hybrid = data.mode === 'hybrid';
    const score = element('span', 'score', hybrid ? 'RRF ' : (result.relevance_score !== undefined ? 'Xếp hạng ' : 'Cosine '));
    const value = hybrid ? result.rrf_score : (result.relevance_score ?? result.similarity);
    score.append(element('strong', '', value.toFixed(hybrid ? 4 : 3)));
    const tag = element('span', 'tag', result.category_vi);
    if (result.origin === 'upload') tag.append(element('span', 'upload-badge', 'Tải lên'));
    top.append(tag, score);
    const title = element('button', 'result-title', result.title);
    title.type = 'button';
    title.lang = corpusLanguage;
    title.onclick = () => openDocument(result.id);
    const preview = element('p', 'preview', result.preview + (result.preview.length >= 420 ? '…' : ''));
    preview.lang = corpusLanguage;
    const bottom = element('div', 'card-bottom');
    const detail = element('button', 'text-button', 'Đọc nội dung ↗');
    detail.type = 'button';
    detail.onclick = () => openDocument(result.id);
    bottom.append(element('span', '', `${String(i + 1).padStart(2, '0')} / ${result.title_is_derived ? 'Tiêu đề suy ra từ nội dung' : 'Đoạn kiến thức'}`), detail);
    card.append(top, title, preview);
    if (result.match?.text) {
      const passage = element('blockquote', 'matched-passage');
      const text = element('span', '', result.match.text);
      text.lang = corpusLanguage;
      passage.append(element('strong', '', 'Đoạn khớp · '), text);
      card.append(passage);
    }
    card.append(bottom);
    $('results').append(card);
  }
  if (!data.count) $('results').append(element('p', 'muted', 'Chưa tìm thấy tài liệu. Hãy thử đổi truy vấn hoặc nhóm chủ đề.'));
  message(similar ? 'Đang xem các tài liệu tương tự; đã loại chính tài liệu vừa chọn.' : '');
}

function clearRag() {
  $('rag-panel').hidden = true;
  $('rag-answer').textContent = '';
  $('rag-sources').replaceChildren();
}

function renderRag(data) {
  $('rag-panel').hidden = false;
  $('rag-answer').textContent = data.answer;
  $('rag-generator').textContent = data.generator.used === 'ollama' ? `Ollama · ${data.generator.model}` : 'Trích xuất có nguồn';
  const fallback = data.generator.fallback_reason ? ` · fallback: ${data.generator.fallback_reason}` : '';
  $('rag-meta').textContent = `${data.citations.length} nguồn · ${data.retrieval.mode} · ${data.elapsed_ms.toFixed(0)} ms${fallback}`;
  $('rag-disclaimer').textContent = data.disclaimer;
  $('rag-sources').replaceChildren();
  for (const source of data.citations) {
    const origin = source.origin === 'upload' ? ' · Tải lên' : '';
    const button = element('button', 'rag-source', `[${source.number}] ${source.title} · ${source.category_vi}${origin}`);
    button.type = 'button';
    button.onclick = () => openDocument(source.id);
    $('rag-sources').append(button);
  }
}

function fileBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error('Không đọc được tệp.'));
    reader.onload = () => resolve(String(reader.result).split(',', 2)[1]);
    reader.readAsDataURL(file);
  });
}

function renderUploads(data) {
  $('upload-count').textContent = `${data.uploaded_documents.toLocaleString('vi-VN')} đoạn`;
  $('upload-list').replaceChildren();
  for (const upload of data.uploads) {
    const info = element('span', '', `${upload.filename} · ${upload.chunks} đoạn · ${upload.characters.toLocaleString('vi-VN')} ký tự`);
    const remove = element('button', '', 'Xóa');
    remove.type = 'button';
    remove.onclick = async () => {
      if (!confirm(`Xóa toàn bộ dữ liệu đã nhập từ ${upload.filename}?`)) return;
      try {
        const result = await api(`/api/uploads/${encodeURIComponent(upload.upload_id)}`, {method: 'DELETE'});
        totalCount = result.documents;
        updateCount();
        await loadUploads();
        $('upload-status').textContent = `Đã xóa ${result.deleted_chunks} đoạn.`;
      } catch (error) { $('upload-status').textContent = error.message; }
    };
    const row = element('div', 'upload-item');
    row.append(info, remove);
    $('upload-list').append(row);
  }
}

async function loadUploads() {
  renderUploads(await api('/api/uploads'));
}

async function uploadDocument() {
  const file = $('upload-file').files[0];
  if (!file) { $('upload-status').textContent = 'Hãy chọn một tệp.'; return; }
  if (file.size > 5_000_000) { $('upload-status').textContent = 'Tệp vượt quá giới hạn 5 MB.'; return; }
  $('upload-button').disabled = true;
  $('upload-status').textContent = 'Đang đọc, chia đoạn và cập nhật chỉ mục…';
  try {
    const result = await api('/api/uploads', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        filename: file.name,
        content_base64: await fileBase64(file),
        category: $('upload-category').value
      })
    });
    $('upload-file').value = '';
    totalCount = result.documents;
    updateCount();
    $('upload-status').textContent = `Đã thêm ${result.chunks} đoạn từ ${result.filename}. Bây giờ có thể đặt câu hỏi và chọn Trả lời RAG.`;
    await loadUploads();
  } catch (error) { $('upload-status').textContent = error.message || 'Không upload được tài liệu.'; }
  finally { $('upload-button').disabled = false; }
}

async function runSearch(similarId = null) {
  if (busy) return;
  const query = $('query').value.trim();
  if (!similarId && !query) { message('Hãy nhập chủ đề hoặc nội dung muốn tìm.', true); $('query').focus(); return; }
  busy = true;
  $('search-button').disabled = true;
  $('search-button').textContent = 'Đang tìm…';
  $('search-output').hidden = true;
  clearRag();
  message('Đang tìm tài liệu liên quan…');
  try {
    const mode = advanced ? $('search-mode').value : 'knn';
    const k = advanced ? $('sources-limit').value : $('limit').value;
    const params = new URLSearchParams({ q: query, k, category: $('category').value, lang: 'vi', mode });
    const path = similarId ? `/api/similar?${new URLSearchParams({ id: similarId, k, mode })}` : `/api/search?${params}`;
    const data = await api(path);
    render(data, Boolean(similarId));
  } catch (error) { message(error.message || 'Không kết nối được máy chủ.', true); }
  finally {
    busy = false;
    $('search-button').disabled = false;
    $('search-button').replaceChildren(advanced ? 'Tìm nguồn ' : 'Tìm tài liệu ', element('span', '', '↗'));
  }
}

async function runRag() {
  if (busy || !advanced) return;
  const query = $('query').value.trim();
  if (!query) { message('Hãy nhập câu hỏi cần trả lời.', true); $('query').focus(); return; }
  busy = true;
  $('search-button').disabled = true;
  $('rag-button').disabled = true;
  $('rag-button').textContent = 'Đang tạo câu trả lời…';
  $('search-output').hidden = false;
  clearRag();
  message('Đang truy xuất nguồn và tạo câu trả lời có citation…');
  try {
    const payload = {
      q: query,
      k: Number($('sources-limit').value),
      category: $('category').value,
      lang: 'vi',
      mode: $('search-mode').value,
      generator: 'auto'
    };
    const data = await api('/api/answer', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    render(data.retrieval);
    renderRag(data);
    message('');
  } catch (error) { message(error.message || 'Không tạo được câu trả lời RAG.', true); }
  finally {
    busy = false;
    $('search-button').disabled = false;
    $('rag-button').disabled = false;
    $('rag-button').replaceChildren(document.createTextNode('Trả lời RAG '), element('span', '', '✦'));
  }
}

async function openDocument(id) {
  const request = ++documentRequest;
  try {
    const data = await api(`/api/documents/${encodeURIComponent(id)}`);
    if (request !== documentRequest) return;
    currentDocument = data;
    $('document-title').textContent = data.title;
    $('document-title').lang = corpusLanguage;
    $('document-category').textContent = data.category_vi;
    $('derived-title').textContent = data.title_is_derived ? 'Tiêu đề được suy ra từ nội dung.' : '';
    $('document-abstract').textContent = data.abstract;
    $('document-source').textContent = `Nguồn: ${data.source} · Chuyên mục gốc: ${data.source_category || data.category} · ${data.id}`;
    if (!$('document-dialog').open) $('document-dialog').showModal();
  } catch (error) { message(error.message, true); }
}

$('classic-flow').addEventListener('click', () => setFlow(false));
$('rag-flow').addEventListener('click', () => setFlow(true));
$('search-form').addEventListener('submit', (event) => { event.preventDefault(); runSearch(); });
$('rag-button').addEventListener('click', runRag);
$('upload-button').addEventListener('click', uploadDocument);
$('query').addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); advanced ? runRag() : runSearch(); }
});
document.querySelectorAll('[data-query]').forEach((button) => {
  button.addEventListener('click', () => { if (busy) return; $('query').value = button.dataset.query; $('category').value = ''; runSearch(); });
});
$('close-dialog').addEventListener('click', () => $('document-dialog').close());
$('document-dialog').addEventListener('click', (event) => { if (event.target === $('document-dialog')) { const rect = event.target.getBoundingClientRect(); if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) event.target.close(); } });
$('similar-button').addEventListener('click', () => {
  if (!currentDocument || busy) return;
  $('query').value = currentDocument.abstract;
  $('category').value = '';
  $('document-dialog').close();
  runSearch(currentDocument.id);
});

api('/api/meta').then((meta) => {
  corpusLanguage = meta.language;
  $('category-count').textContent = `${meta.categories.length} chuyên mục`;
  baseCount = meta.base_documents;
  totalCount = meta.documents;
  updateCount();
  for (const option of $('search-mode').options) option.disabled = !meta.search_modes.includes(option.value);
  $('search-mode').value = meta.search_modes.includes('hybrid') ? 'hybrid' : 'keyword';
  const day = (value) => value ? new Intl.DateTimeFormat('vi-VN', {timeZone: 'UTC'}).format(new Date(value)) : 'chưa có';
  const dates = [`Bản dữ liệu ${day(meta.snapshot_created_at)}`, `chỉ mục từ khóa ${day(meta.index_updated_at.keyword)}`];
  if (meta.index_updated_at.semantic) dates.push(`chỉ mục ngữ nghĩa ${day(meta.index_updated_at.semantic)}`);
  $('source-dates').textContent = dates.join(' · ');
  meta.categories.forEach((category) => {
    for (const target of ['category', 'upload-category']) {
      const option = element('option', '', category.name);
      option.value = category.id;
      $(target).append(option);
    }
  });
  renderUploads({uploads: meta.uploads, uploaded_documents: meta.uploaded_documents});
}).catch(() => { $('doc-count').textContent = 'Chưa kết nối'; message('Chưa kết nối được máy chủ. Hãy kiểm tra máy chủ đã chạy rồi tải lại trang.', true); });
