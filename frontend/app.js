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

const categoryNames = new Map();
const percent = new Intl.NumberFormat('vi-VN', {style: 'percent', maximumFractionDigits: 1});

function probabilityChart(prediction) {
  const chart = element('div', 'nb-chart');
  const entries = Object.entries(prediction.probabilities).sort((a, b) => b[1] - a[1]);
  const more = element('details', 'nb-more');
  more.append(element('summary', '', `Xem thêm ${entries.length - 3} chuyên mục`));
  entries.forEach(([id, value], index) => {
    const row = element('div', 'nb-row');
    const name = categoryNames.get(id) || id;
    const bar = element('progress');
    bar.max = 1;
    bar.value = value;
    bar.setAttribute('aria-label', name);
    const label = value > 0 && value < 0.0005 ? '<0,1%' : percent.format(value);
    row.append(element('span', '', name), bar, element('span', '', label));
    (index < 3 ? chart : more).append(row);
  });
  if (entries.length > 3) chart.append(more);
  chart.append(element('small', '', 'Các thanh thể hiện xác suất mô hình gán cho từng chuyên mục, khác với độ chính xác trên tập kiểm thử.'));
  return chart;
}

function explainKnn(result, rank, similar) {
  const {terms, shared_count, remaining} = result.explanation;
  const panel = element('details', 'knn-detail');
  panel.append(element('summary', '', `Vì sao KNN xếp đoạn này thứ ${rank}?`));
  const reference = similar ? 'Đoạn gốc' : 'Truy vấn';
  panel.append(element('p', '', `${reference} và đoạn này có ${shared_count} từ chung trong bộ từ vựng. KNN nhân hai trọng số TF-IDF đã chuẩn hóa L2 của từng từ rồi cộng lại để tính cosine. Điểm cao hơn được xếp trước.`));
  const table = element('table', 'knn-weights');
  const header = table.createTHead().insertRow();
  for (const title of ['Từ chung', reference, 'Kết quả', 'Đóng góp']) header.append(element('th', '', title));
  const body = table.createTBody();
  for (const item of terms) {
    const row = body.insertRow();
    row.append(element('th', '', item.term));
    for (const value of [item.query_weight, item.document_weight, item.contribution]) {
      row.insertCell().textContent = value.toFixed(5);
    }
  }
  const footer = table.createTFoot();
  function total(label, value) {
    const row = footer.insertRow();
    const title = element('th', '', label);
    title.colSpan = 3;
    row.append(title);
    row.insertCell().textContent = value.toFixed(5);
  }
  if (shared_count > terms.length) total(`${shared_count - terms.length} từ còn lại`, remaining);
  total('Tổng điểm cosine', result.similarity);
  panel.append(table, element('small', '', 'Sắp xếp theo mức đóng góp giảm dần. Các số hiển thị đã làm tròn.'));
  return panel;
}

function render(data, similar = false) {
  $('search-output').hidden = false;
  $('results-title').textContent = similar ? 'Các đoạn tương tự' : 'Tài liệu liên quan';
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
    const info = element('div', 'nb-heading');
    const inSuggested = data.category_filter === data.prediction.category;
    info.append(element('span', '', 'Naive Bayes dự đoán: '), element('strong', '', data.prediction.category_vi));
    const scope = data.category_filter ? 'Đang lọc: ' + $('category').querySelector(`option[value="${CSS.escape(data.category_filter)}"]`).textContent : 'Tìm trong tất cả chuyên mục';
    info.append(element('small', '', scope));
    const filter = element('button', '', inSuggested ? 'Tìm trong tất cả chuyên mục →' : 'Tìm trong nhóm này →');
    filter.type = 'button';
    filter.onclick = () => { $('category').value = inSuggested ? '' : data.prediction.category; runSearch(); };
    $('suggestion').append(info);
    if (!similar) info.append(filter);
    $('suggestion').append(probabilityChart(data.prediction));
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
    const keywords = result.explanation?.terms.map(item => item.term) ||
      (analysis?.focus || data.search_query).split(/\s+/).filter(term => term.length > 2).slice(0, 12);
    highlightTerms(preview, keywords);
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
      highlightTerms(text, keywords);
      passage.append(element('strong', '', 'Đoạn khớp · '), text);
      card.append(passage);
    }
    if (data.mode === 'knn' && result.explanation) {
      card.append(explainKnn(result, i + 1, similar));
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
  const cited = new Set(data.cited_numbers ?? Array.from(data.answer.matchAll(/\[(\d+)\]/g), m => Number(m[1])));
  const sources = data.citations.filter(source => cited.has(source.number));
  const panel = $('rag-panel');
  panel.hidden = false;
  panel.classList.toggle('insufficient', data.abstained);
  $('rag-title').textContent = data.abstained ? 'Chưa đủ bằng chứng' : 'Câu trả lời từ tài liệu';
  $('rag-generator').textContent = data.abstained ? 'Không tạo câu trả lời' :
    data.generator.used === 'ollama' ? `Ollama · ${data.generator.model}` : 'Trích xuất có nguồn';
  $('rag-answer').replaceChildren();
  $('rag-sources').replaceChildren();
  const show = source => openDocument(source.id, source.passage || source.excerpt);
  for (const part of data.answer.split(/(\[\d+\])/g)) {
    const source = sources.find(s => part === `[${s.number}]`);
    if (!source) {
      $('rag-answer').append(part);
      continue;
    }
    const link = element('button', 'citation', part);
    link.setAttribute('aria-label', `Mở nguồn ${source.number} · ${source.title}`);
    link.onclick = () => show(source);
    $('rag-answer').append(link);
  }
  const fallback = data.generator.fallback_reason ? ` · ${data.generator.fallback_reason}` : '';
  $('rag-meta').textContent = `${modeNames[data.retrieval.mode]} · ${data.retrieval.count} đoạn tìm thấy · ${sources.length} nguồn được trích dẫn · ${data.elapsed_ms.toFixed(0)} ms${fallback}`;
  $('rag-disclaimer').textContent = data.disclaimer;
  if (sources.length) $('rag-sources').append(element('strong', '', 'Nguồn được trích dẫn'));
  for (const source of sources) {
    const origin = source.origin === 'upload' ? ' · Tải lên' : '';
    const button = element('button', 'rag-source', `[${source.number}] ${source.title} · ${source.category_vi}${origin}`);
    button.type = 'button';
    button.onclick = () => show(source);
    $('rag-sources').append(button);
  }
  $('results-title').textContent = data.abstained ? 'Các đoạn tìm thấy để đối chiếu' : 'Toàn bộ kết quả truy xuất';
}

function highlightTerms(node, terms) {
  if (!terms.length) return;
  const words = new Set(terms.map(t => t.toLocaleLowerCase('vi')));
  const parts = node.textContent.split(/([\p{L}\p{M}\d_-]+)/gu);
  node.replaceChildren(...parts.map(part => words.has(part.toLocaleLowerCase('vi')) ? element('mark', '', part) : part));
}

function revealResults() {
  const output = $('search-output');
  output.focus({preventScroll: true});
  output.scrollIntoView({block: 'start'});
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
    $('upload-status').textContent = `Đã lập chỉ mục cho ${result.chunks} đoạn từ ${result.filename}. Bây giờ có thể đặt câu hỏi và chọn Trả lời RAG.`;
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
    revealResults();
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
  $('search-output').hidden = true;
  clearRag();
  message('Đang kiểm tra bằng chứng trong các nguồn tìm thấy…');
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
    revealResults();
    message('');
  } catch (error) { message(error.message || 'Không tạo được câu trả lời RAG.', true); }
  finally {
    busy = false;
    $('search-button').disabled = false;
    $('rag-button').disabled = false;
    $('rag-button').replaceChildren(document.createTextNode('Trả lời RAG '), element('span', '', '✦'));
  }
}

async function openDocument(id, passage = '') {
  const request = ++documentRequest;
  try {
    const data = await api(`/api/documents/${encodeURIComponent(id)}`);
    if (request !== documentRequest) return;
    currentDocument = data;
    $('document-title').textContent = data.title;
    $('document-title').lang = corpusLanguage;
    $('document-category').textContent = data.category_vi;
    $('derived-title').textContent = data.title_is_derived ? 'Tiêu đề được suy ra từ nội dung.' : '';
    const content = $('document-abstract');
    content.textContent = data.abstract;
    const start = passage ? data.abstract.indexOf(passage) : -1;
    if (start >= 0) {
      content.replaceChildren(data.abstract.slice(0, start), element('mark', '', passage), data.abstract.slice(start + passage.length));
    }
    $('document-source').textContent = `Nguồn: ${data.source} · Chuyên mục gốc: ${data.source_category || data.category} · ${data.id}`;
    if (!$('document-dialog').open) $('document-dialog').showModal();
    $('document-dialog').scrollTop = 0;
    if (start >= 0) content.querySelector('mark').scrollIntoView({block: 'center'});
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
    categoryNames.set(category.id, category.name);
    for (const target of ['category', 'upload-category']) {
      const option = element('option', '', category.name);
      option.value = category.id;
      $(target).append(option);
    }
  });
  renderUploads({uploads: meta.uploads, uploaded_documents: meta.uploaded_documents});
}).catch(() => { $('doc-count').textContent = 'Chưa kết nối'; message('Chưa kết nối được máy chủ. Hãy kiểm tra máy chủ đã chạy rồi tải lại trang.', true); });
