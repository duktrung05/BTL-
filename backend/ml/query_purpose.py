"""Conservative query-purpose signals, separate from editorial NB categories.

This is a rule and corpus-context classifier, not a diagnosis model. Ambiguous
skin/hair concerns remain unspecified unless the question expresses a purpose.
"""

import re
import unicodedata
from functools import lru_cache
from ml.query import _fold


def normalized(text, *, fold=True):
    text = _fold(text) if fold else unicodedata.normalize('NFC', text.casefold())
    return ' ' + ' '.join(re.findall(r'\w+', text)) + ' '


class QueryPurposeClassifier:
    MEDICAL = ('triệu chứng', 'dấu hiệu', 'điều trị', 'chữa', 'thuốc', 'xét nghiệm',
               'chẩn đoán', 'bệnh', 'viêm', 'nhiễm trùng', 'đau', 'sốt', 'ngứa',
               'khó thở', 'buồn nôn', 'nôn', 'chảy máu', 'mẩn đỏ', 'phát ban',
               'vết thương', 'chấn thương', 'kích ứng', 'sưng', 'bong gân',
               'gãy xương', 'trật khớp', 'cấp cứu')
    BEAUTY = ('làm đẹp', 'trang điểm', 'makeup', 'làm trắng', 'dưỡng trắng',
              'kem nền', 'che khuyết điểm', 'son môi', 'phấn phủ', 'mascara',
              'nhuộm tóc', 'tạo kiểu tóc', 'sơn móng', 'nail', 'uốn tóc')
    SKIN_CARE = ('mụn', 'chăm sóc da', 'dưỡng da', 'kem dưỡng', 'kem chống nắng',
                 'chăm sóc tóc', 'rụng tóc', 'nám', 'nếp nhăn', 'dầu gội')
    WELLNESS = ('dinh dưỡng', 'thực phẩm', 'bổ sung', 'vitamin', 'canxi',
                'chăm sóc trẻ', 'chăm sóc bé', 'trẻ sơ sinh', 'tập thể dục')

    def __init__(self, documents):
        self.medical_topics = set()
        boundaries = {'la', 'co', 'o', 'va', 'duoc', 'cho', 'bang', 'theo', 'voi',
                      'nhan', 'vien', 'ly', 'nay', 'do', 'nhung', 'cac', 'mot',
                      'nang', 'hon', 'nhe', 'nhieu', 'it', 'khac', 'thuong', 'xuyen',
                      'cua', 've', 'nhu', 'cham', 'soc', 'bi', 'ngay', 'sau', 'trong'}
        pattern = re.compile(r'\b(?:benh|dieu tri|trieu chung|chan doan)\s+((?:\w+\s+){0,4}\w+)')
        for row in documents.values():
            text = normalized(row['title'] + '. ' + row['abstract'])
            for match in pattern.finditer(text):
                words = []
                for word in match.group(1).split():
                    if word in boundaries:
                        break
                    words.append(word)
                    if len(words) >= 2:
                        self.medical_topics.add(' '.join(words))

    def classify(self, query, analysis):
        # The context of a complaint is not necessarily the requested purpose.
        accented = _fold(query) != unicodedata.normalize('NFC', query.casefold())
        text = normalized(query, fold=not accented)
        for phrase in analysis.get('negated', []) + analysis.get('context', []):
            text = text.replace(normalized(phrase, fold=not accented), ' ')
        context_pattern = r'\b(?:sau khi|khi dùng|do dùng)\b' if accented else r'\b(?:sau khi|khi dung|do dung)\b'
        text = re.split(context_pattern, text, maxsplit=1)[0]
        result = self._classify(text, accented)
        return {key: list(value) if isinstance(value, list) else value for key, value in result.items()}

    @lru_cache(maxsize=512)
    def _classify(self, text, accented):
        def signals(phrases, candidate=text):
            return [phrase for phrase in phrases if normalized(phrase, fold=not accented) in candidate]
        medical_text = text
        if not accented:
            # Unaccented "da dau" can mean oily skin, not the symptom "đau".
            for phrase in (' da dau ', ' toc dau ', ' dau goi '):
                medical_text = medical_text.replace(phrase, ' ')
        medical, beauty = signals(self.MEDICAL, medical_text), signals(self.BEAUTY)
        skin, wellness = signals(self.SKIN_CARE), signals(self.WELLNESS)
        if skin and not medical and signals(('mua', 'chọn', 'lựa chọn', 'gợi ý')):
            beauty += skin
        tokens = _fold(text).split()
        topics = [' '.join(tokens[i:i+n]) for n in range(2,6) for i in range(len(tokens)-n+1)
                  if ' '.join(tokens[i:i+n]) in self.medical_topics]
        if medical and beauty:
            key, label = 'mixed', 'Sức khỏe và làm đẹp'
        elif medical:
            key, label = 'medical', 'Tra cứu bệnh, triệu chứng hoặc điều trị'
        elif beauty:
            key, label = 'beauty', 'Làm đẹp và mỹ phẩm'
        elif skin:
            key, label = 'unclear', 'Chăm sóc da/tóc — chưa rõ điều trị hay làm đẹp'
        elif wellness:
            key, label = 'wellness', 'Chăm sóc sức khỏe và dinh dưỡng'
        elif topics:
            key, label = 'medical', 'Tra cứu bệnh, triệu chứng hoặc điều trị'
        else:
            key, label = 'unclear', 'Chưa rõ mục đích tra cứu'
        return {'id': key, 'label': label, 'method': 'rules_and_corpus_context',
                'medical_signals': medical, 'beauty_signals': beauty,
                'corpus_topics': sorted(set(topics), key=lambda t:(-len(t.split()), t))[:3],
                'used_for_filtering': False}
