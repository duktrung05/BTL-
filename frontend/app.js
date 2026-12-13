'use strict';

const $ = (id) => document.getElementById(id);
let currentDocument = null;
let corpusLanguage = 'vi';
let busy = false;
let documentRequest = 0;
let ragMode = 'keyword';
const modeNames = {keyword: 'Từ khóa', semantic: 'Ngữ nghĩa', hybrid: 'Hybrid'};
const modeNotes = {
  keyword: 'Xếp hạng theo cosine giữa các vector TF-IDF.',
  semantic: 'Ưu tiên nội dung và tiêu đề bám sát chủ đề bạn hỏi, kết hợp độ tương đồng ngữ nghĩa.',
  hybrid: 'Kết hợp tìm từ khóa và ngữ nghĩa, sau đó ưu tiên tài liệu bám sát chủ đề bạn hỏi.'
};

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
  $('suggestion').replaceChildren();
  if (data.prediction || data.query_purpose) {
    const info = element('div');
    if (data.query_purpose) {
      info.append(element('span', '', 'Mục đích tra cứu: '), element('strong', '', data.query_purpose.label));
    }
    if (data.prediction) {
      const p = data.prediction;
      const status = p.suggestion_status === 'uncertain' ? 'Chưa đủ rõ; ' : '';
      info.append(element('small', '', `${status}NB ước lượng chuyên mục nguồn: ${p.category_vi} · điểm ${(p.probability * 100).toFixed(1)}%. Chuyên mục nguồn không phân loại bệnh/làm đẹp.`));
      if (p.allow_quick_filter) {
        const filter = element('button', '', `Lọc chuyên mục nguồn: ${p.category_vi} →`);
        filter.type = 'button';
        filter.onclick = () => { $('category').value = p.category; runSearch(); };
        $('suggestion').append(filter);
      }
    }
    $('suggestion').prepend(info);
    $('suggestion').hidden = false;
  } else $('suggestion').hidden = true;
  $('result-count').textContent = `${modeNames[data.mode]} · ${data.count} kết quả · ${data.elapsed_ms.toFixed(0)} ms`;
  const understood = data.query_analysis;
  const interpretation = [];
  const intentNames = {
    comparison: 'So sánh các chủ đề',
    effect: 'Tác động giữa các chủ đề',
    cause: 'Nguyên nhân',
    symptom: 'Dấu hiệu hoặc triệu chứng',
    suitability: 'Mức độ phù hợp',
    timing: 'Thời điểm hoặc thời gian',
    prevention: 'Phòng ngừa',
    treatment: 'Điều trị hoặc xử lý',
    diet: 'Ăn uống hoặc bổ sung',
    care: 'Chăm sóc',
  };
  if (intentNames[understood?.intent_type]) interpretation.push(`Yêu cầu: ${intentNames[understood.intent_type]}`);
  if (understood?.source_identifiers?.length) interpretation.push(`Mã tài liệu: ${understood.source_identifiers.join(', ')}`);
  const focusKeys = understood?.focus_keys || understood?.primary_keys;
  if (focusKeys?.length) interpretation.push(`Trọng tâm: ${focusKeys.join(', ')}`);
  if (understood?.supporting_keys?.length) interpretation.push(`Thông tin bổ sung: ${understood.supporting_keys.join(', ')}`);
  if (understood?.locations?.length) interpretation.push(`Vị trí: ${understood.locations.join(', ')}`);
  if (understood?.context?.length) interpretation.push(`Hoàn cảnh: ${understood.context.join(', ')}`);
  if (understood?.intents?.length) interpretation.push(`Bạn muốn tìm: ${understood.intents.join(', ')}`);
  if (understood?.negated?.length) interpretation.push(`Phủ định trong câu: ${understood.negated.join(', ')}`);
  $('result-note').textContent = interpretation.length ? interpretation.join(' · ') : modeNotes[data.mode];
  $('results').replaceChildren();
  for (const [i, result] of data.results.entries()) {
    const card = element('article', 'result-card');
    const top = element('div', 'card-top');
    const hybrid = data.mode === 'hybrid';
    const focused = result.relevance_score !== undefined;
    const score = element('span', 'score', focused ? 'Điểm xếp hạng ' : hybrid ? 'RRF ' : 'Cosine ');
    score.append(element('strong', '', (focused ? result.relevance_score : hybrid ? result.rrf_score : result.similarity).toFixed(3)));
    const tag = element('span', 'tag', `Chuyên mục nguồn: ${result.category_vi}`);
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
        $('doc-count').textContent = result.documents.toLocaleString('vi-VN');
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
    $('doc-count').textContent = result.documents.toLocaleString('vi-VN');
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
    const params = new URLSearchParams({ q: query, k: $('limit').value, category: $('category').value, lang: 'vi', mode: $('search-mode').value });
    const path = similarId ? `/api/similar?${new URLSearchParams({ id: similarId, k: $('limit').value, mode: $('search-mode').value })}` : `/api/search?${params}`;
    const data = await api(path);
    render(data, Boolean(similarId));
  } catch (error) { message(error.message || 'Không kết nối được máy chủ.', true); }
  finally {
    busy = false;
    $('search-button').disabled = false;
    $('search-button').replaceChildren(document.createTextNode('Tìm tài liệu '), element('span', '', '↗'));
  }
}

async function runRag() {
  if (busy) return;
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
      k: Math.min(Number($('limit').value), 8),
      category: $('category').value,
      lang: 'vi',
      mode: ragMode,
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

$('search-form').addEventListener('submit', (event) => { event.preventDefault(); runSearch(); });
$('rag-button').addEventListener('click', runRag);
$('upload-button').addEventListener('click', uploadDocument);
$('query').addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); runSearch(); }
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
  $('doc-count').textContent = meta.documents.toLocaleString('vi-VN');
  for (const option of $('search-mode').options) option.disabled = !meta.search_modes.includes(option.value);
  ragMode = meta.search_modes.includes('hybrid') ? 'hybrid' : 'keyword';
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
