"""Validate and normalize queries for the Vietnamese corpus, without network I/O."""

import unicodedata
import re
import math
from collections import Counter


def prepare_query(query, language="auto"):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Hãy nhập chủ đề hoặc nội dung muốn tìm.")
    if len(query) > 20_000:
        raise ValueError("Truy vấn tối đa 20.000 ký tự.")
    if language not in {"auto", "vi"}:
        raise ValueError("Kho tài liệu tiếng Việt: hãy chọn auto hoặc vi.")
    return unicodedata.normalize("NFC", query).strip()


def _fold(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.casefold()).replace('đ', 'd')
                   if not unicodedata.combining(c))


_CODE = r'[a-z0-9]+(?:-[a-z0-9]+)+'
_SOURCE_REFERENCE = re.compile(
    rf'\b(?:theo|tài liệu|tai lieu|hồ sơ|ho so|văn bản|van ban)\s+({_CODE})(?![\w-])',
    re.IGNORECASE,
)


class QueryAnalyzer:
    """Extract explicit topics from the query and corpus titles, without diagnosing.

    Phrase recognition is corpus based. Rules identify question wording, locations
    and context; unknown phrases fall back to the original query.
    """

    INTENTS = ('cách điều trị', 'điều trị', 'cách phòng ngừa', 'phòng ngừa',
               'triệu chứng', 'dấu hiệu', 'nguyên nhân', 'chăm sóc', 'bổ sung',
               'bao lâu', 'ăn gì', 'kiêng gì', 'làm gì', 'xử lý', 'vì sao', 'tại sao',
               'làm thế nào', 'làm sao', 'cách chữa', 'cách khắc phục', 'phòng tránh',
               'uống thuốc gì', 'dùng thuốc gì', 'thuốc nào', 'chữa', 'trị',
               'biểu hiện', 'khác nhau', 'phân biệt', 'so sánh', 'chọn',
               'ảnh hưởng gì đến', 'ảnh hưởng đến', 'tác động đến', 'phù hợp',
               'thường nặng hơn', 'nặng hơn', 'vào lúc nào', 'nhãn hồ sơ thử nghiệm', 'nhãn hồ sơ')
    LOCATIONS = ('cổ chân', 'bàn chân', 'đầu gối', 'ngón chân', 'ngón tay',
                 'cổ tay', 'bàn tay', 'bụng dưới', 'dạ dày', 'chân', 'tay',
                 'bụng', 'ngực', 'lưng', 'cổ', 'mắt', 'tai', 'mũi', 'họng', 'da')
    CONTEXTS = ('sau khi ăn', 'sau sinh', 'mang thai', 'sau phẫu thuật',
                'va chạm', 'ngã', 'té', 'tai nạn', 'chơi thể thao')
    FILLER = set('tôi mình em bạn bị có ở và hay hoặc nhưng kèm cùng của về cho các những một để là gì như thế nào cách bệnh gây đang rất nhiều xin hỏi giúp với cần nên biết sau khi do vì từ vừa thì trong'.split())

    def __init__(self, documents):
        self.document_count = len(documents)
        self.phrases = Counter()
        self.bodies = [' ' + ' '.join(re.findall(r'\w+', unicodedata.normalize('NFC', row['abstract'].casefold()))) + ' '
                       for row in documents.values()]
        self.folded_bodies = [_fold(body) for body in self.bodies]
        self.phrase_cache = {}
        for row in documents.values():
            words = re.findall(r'\w+', row['title'].casefold())
            self.phrases.update(set(_fold(' '.join(words[i:i+n]))
                                    for n in range(1, 6) for i in range(len(words)-n+1)))

    def known_phrase(self, phrase):
        folded = _fold(phrase)
        if self.phrases.get(folded):
            return True
        if len(phrase.split()) < 2:
            return False
        if phrase not in self.phrase_cache:
            bodies = self.folded_bodies if phrase == folded else self.bodies
            self.phrase_cache[phrase] = any(' ' + phrase + ' ' in body for body in bodies)
            if len(self.phrase_cache) > 1024:
                self.phrase_cache.pop(next(iter(self.phrase_cache)))
        return self.phrase_cache[phrase]

    def analyze(self, query):
        if len(query) > 500:
            return dict(primary_keys=[], locations=[], context=[], intents=[], negated=[],
                        retrieval_query=query, method='original_long_query', operator='all',
                        intent_type='other', required_topics=[], conditions=[])
        references = list(_SOURCE_REFERENCE.finditer(query))
        if references:
            remainder = _SOURCE_REFERENCE.sub(' ', query).strip(' ,.:;?!')
            result = self.analyze(remainder)
            result.update(source_identifiers=list(dict.fromkeys(m[1].upper() for m in references)),
                          retrieval_query=query, method='explicit_source_reference')
            return result
        words = re.findall(r'\w+', query.casefold())
        folded = [_fold(w) for w in words]
        accented = words != folded
        filler = {w if accented else _fold(w) for w in self.FILLER}
        def is_filler(position):
            return (words[position] if accented else folded[position]) in filler
        consumed, negative_positions = set(), set()
        result = dict(primary_keys=[], locations=[], context=[], intents=[], negated=[],
                      method='corpus_phrases_and_rules', operator='any' if any(w in {'hay', 'hoac'} for w in folded) else 'all',
                      intent_type='other', required_topics=[], conditions=[])
        # Preserve identifiers such as QX-19 exactly for uploaded vocabulary.
        if re.search(r'\b\w+-\w+\b', query):
            result.update(retrieval_query=query, method='original_identifier_query')
            return result
        def find(phrases, field=None, consume=True):
            selected = set()
            for phrase in phrases:
                parts = _fold(phrase).split()
                for start in range(len(words)-len(parts)+1):
                    positions = set(range(start, start+len(parts)))
                    matches = (words[start:start+len(parts)] == phrase.split() if accented
                               else folded[start:start+len(parts)] == parts)
                    if matches and not (positions & (consumed | selected)):
                        if field:
                            result[field].append(' '.join(words[start:start+len(parts)]))
                        selected.update(positions)
                        if consume:
                            consumed.update(positions)
        # Consume conversational phrases as units, keeping their individual
        # words available in other contexts such as "tìm hiểu" in a title.
        find(('tôi muốn tìm hiểu', 'muốn tìm hiểu', 'tìm hiểu', 'người bị', 'hay bị'))
        find(self.INTENTS, 'intents')
        intent_text = ' '.join(result['intents'])
        if any(value in intent_text for value in ('phân biệt', 'khác nhau', 'so sánh')):
            result['intent_type'] = 'comparison'
        elif any(value in intent_text for value in ('ảnh hưởng', 'tác động')):
            result['intent_type'] = 'effect'
        elif any(value in intent_text for value in ('nguyên nhân', 'vì sao', 'tại sao')):
            result['intent_type'] = 'cause'
        elif any(value in intent_text for value in ('dấu hiệu', 'triệu chứng', 'biểu hiện')):
            result['intent_type'] = 'symptom'
        elif any(value in intent_text for value in ('chọn', 'phù hợp')):
            result['intent_type'] = 'suitability'
        elif any(value in intent_text for value in ('thường nặng hơn', 'nặng hơn', 'vào lúc nào', 'bao lâu')):
            result['intent_type'] = 'timing'
        elif any(value in intent_text for value in ('phòng ngừa', 'phòng tránh')):
            result['intent_type'] = 'prevention'
        elif any(value in intent_text for value in ('điều trị', 'chữa', 'trị', 'xử lý', 'khắc phục', 'thuốc')):
            result['intent_type'] = 'treatment'
        elif any(value in intent_text for value in ('ăn gì', 'kiêng gì', 'bổ sung')):
            result['intent_type'] = 'diet'
        elif 'chăm sóc' in intent_text:
            result['intent_type'] = 'care'
        else:
            result['intent_type'] = 'other'
        # Location words remain available inside topics such as "đau bụng".
        find(self.LOCATIONS, 'locations', consume=False)
        find(self.CONTEXTS, 'context')
        find(re.findall(r'\b\d+\s+(?:ngày|tuần|tháng|năm|giờ)\b', query.casefold()), 'context')
        # These expressions express uncertainty, not a negative symptom.
        for expression in ('khong biet', 'khong ro', 'khong hieu', 'chua biet'):
            parts = expression.split()
            for start in range(len(words)-len(parts)+1):
                if folded[start:start+len(parts)] == parts:
                    consumed.update(range(start, start+len(parts)))
        # Preserve arbitrary activity context, e.g. "đau ngực khi chạy bộ".
        for start in range(1, len(words)):
            if folded[start] not in {'khi', 'luc'} or start in consumed:
                continue
            if not any(i not in consumed and not is_filler(i)
                       for i in range(start)):
                continue
            end = start + 1
            while end < len(words) and folded[end] not in {'va', 'nhung', 'kem', 'hay', 'hoac'} and end not in consumed:
                end += 1
            if end > start+1:
                result['context'].append(' '.join(words[start:end]))
                consumed.update(range(start, end))
        for i, word in enumerate(folded):
            if word in {'khong', 'chua'} and i not in consumed:
                j = i + 1
                if j < len(words) and folded[j] in {'bi', 'co'}:
                    j += 1
                end = j
                while end < len(words) and folded[end] not in {'nhung', 'va', 'kem', 'hay', 'hoac'}:
                    end += 1
                if j < end:
                    result['negated'].append(' '.join(words[i:end]))
                    negative_positions.update(range(i, end))
        location_phrases = {_fold(p) for p in self.LOCATIONS}
        blocked = consumed | negative_positions
        location_positions = set()
        for location in result['locations']:
            parts = _fold(location).split()
            for start in range(len(words)-len(parts)+1):
                if folded[start:start+len(parts)] == parts:
                    location_positions.update(range(start, start+len(parts)))
        for n in range(5, 0, -1):
            for start in range(len(words)-n+1):
                positions = set(range(start, start+n))
                phrase = ' '.join(folded[start:start+n])
                if (positions & blocked or any(is_filler(i) for i in range(start, start+n))
                        or phrase in location_phrases or not self.known_phrase(' '.join(words[start:start+n]))
                        or (n == 1 and self.phrases[phrase] < 2)):
                    continue
                if n == 1:
                    left, right = start, start+1
                    while left > 0 and folded[left-1] not in {'va', 'kem', 'cung', 'hay', 'hoac', 'nhung'}:
                        left -= 1
                    while right < len(words) and folded[right] not in {'va', 'kem', 'cung', 'hay', 'hoac', 'nhung'}:
                        right += 1
                    unexplained = [i for i in range(left, right) if i not in blocked | location_positions and not is_filler(i)]
                    if len(unexplained) != 1:
                        continue
                result['primary_keys'].append((' '.join(words[start:start+n]), start))
                blocked.update(positions)
        ordered = sorted(result['primary_keys'], key=lambda item: item[1])
        connectors = set()
        for (key, start), (_, next_start) in zip(ordered, ordered[1:]):
            connectors.update(folded[i] for i in range(start + len(key.split()), next_start)
                              if i not in consumed)
        result['operator'] = 'any' if connectors & {'hay', 'hoac'} else 'all'
        result['primary_keys'] = [p for p, _ in ordered]
        if any(i not in blocked | location_positions and not is_filler(i) for i in range(len(words))):
            # Do not throw away an unknown qualifier merely because part of the
            # query happens to match a familiar corpus phrase.
            result['primary_keys'] = []
        for name in ('locations', 'context', 'intents', 'negated'):
            result[name] = list(dict.fromkeys(result[name]))
        if result['primary_keys']:
            # Words denoting a location should not outweigh the problem itself.
            # Corpus rarity supplies the weights, rather than a disease list.
            location_words = set(_fold(' '.join(self.LOCATIONS)).split())
            weights = {}
            for key in result['primary_keys']:
                content = [w for w in _fold(key).split() if w not in location_words]
                weights[key] = max(1., sum(math.log(1 + self.document_count / max(1, self.phrases[w]))
                                          for w in content) ** 2)
            if connectors & {'va', 'kem', 'cung', 'hay', 'hoac'} or result['intent_type'] in {'comparison', 'effect'}:
                # Explicitly joined concerns remain peers; rarity is not evidence
                # that one symptom is less important than another.
                weights = {key: 1. for key in weights}
            total = sum(weights.values())
            result['key_weights'] = {key: value / total for key, value in weights.items()}
            largest = max(weights.values())
            result['focus_keys'] = [key for key, value in weights.items()
                                    if result['operator'] == 'any' or value >= .5 * largest]
            result['supporting_keys'] = [key for key in weights if key not in result['focus_keys']]
            result['required_topics'] = result['focus_keys']
            result['conditions'] = result['supporting_keys'] + result['context'] + result['negated']
            result['matching_policy'] = 'weighted_topics'
            parts = result['primary_keys'] + result['locations'] + result['context'] + result['intents']
            result['retrieval_query'] = ' '.join(dict.fromkeys(parts))
        else:
            result['retrieval_query'] = query
            result['method'] = 'original_fallback'
            result['required_topics'] = []
            result['conditions'] = result['context'] + result['negated']
        return result
