"""Corpus based topic matching to rerank dense candidates without fitting a model."""

import math
import re
import unicodedata
from collections import Counter, defaultdict


def tokens(text):
    text = unicodedata.normalize('NFD', text.casefold()).replace('đ', 'd')
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return re.findall(r'\w+', text)


# Remove conversational wording and question intent, retaining disease/symptom words.
QUERY_PREFIXES = (
    'trieu chung', 'nguyen nhan', 'cach phong ngua', 'cach dieu tri',
    'dieu tri', 'phong ngua', 'tim hieu', 'cho toi biet', 'toi bi',
)
STOP = set('toi minh ban bi la gi va hay hoac cua ve cho cac nhung mot de nhu the nao cach o trong'.split())


class FocusRanker:
    def __init__(self, documents):
        self.documents = documents
        self.postings = defaultdict(dict)
        self.source_codes = defaultdict(set)
        self.texts, self.titles = {}, {}
        self.accented_texts, self.accented_titles = {}, {}
        for identifier, row in documents.items():
            source_text = ' '.join((identifier, row.get('filename', ''), row['title'], row['abstract']))
            for code in re.findall(r'(?<![\w-])[a-z0-9]+(?:-[a-z0-9]+)+(?![\w-])', source_text, re.I):
                self.source_codes[code.upper()].add(identifier)
            title = tokens(row['title'])
            body = tokens(row['abstract'])
            self.titles[identifier] = ' ' + ' '.join(title) + ' '
            self.texts[identifier] = ' ' + ' '.join(body) + ' '
            self.accented_texts[identifier] = ' ' + ' '.join(re.findall(r'\w+', unicodedata.normalize('NFC', row['abstract'].casefold()))) + ' '
            self.accented_titles[identifier] = ' ' + ' '.join(re.findall(r'\w+', unicodedata.normalize('NFC', row['title'].casefold()))) + ' '
            counts = Counter(body)
            counts.update(title * 3)
            for term, count in counts.items():
                self.postings[term][identifier] = count
        self.idf = {t: math.log(1 + len(documents) / len(rows)) for t, rows in self.postings.items()}

    def query_terms(self, query):
        original = re.findall(r'\w+', unicodedata.normalize('NFC', query.casefold()))
        folded = [' '.join(tokens(term)) for term in original]
        removed = set()
        for phrase in QUERY_PREFIXES:
            parts = phrase.split()
            for start in range(len(folded)-len(parts)+1):
                if folded[start:start+len(parts)] == parts:
                    removed.update(range(start, start+len(parts)))
        accented = any(a != b for a, b in zip(original, folded))
        return [original[i] if accented else term for i, term in enumerate(folded) if i not in removed and term not in STOP]

    def candidates(self, query, category=None, exclude_id=None, k=20):
        terms = self.query_terms(query)
        scores = defaultdict(float)
        for term in set(terms):
            folded = ' '.join(tokens(term))
            for identifier, count in self.postings.get(folded, {}).items():
                row = self.documents[identifier]
                if identifier != exclude_id and (not category or row['category'] == category):
                    scores[identifier] += self.idf[folded] * count / (count + 2)
        def key(identifier):
            coverage, phrase, title = self.features(terms, identifier)
            return (- (.4 * coverage + .3 * phrase + .3 * title), -scores[identifier], identifier)
        return sorted(scores, key=key)[:k]

    def features(self, terms, identifier):
        if not terms:
            return 0., 0., 0.
        accented = any(' '.join(tokens(t)) != t for t in terms)
        title = (self.accented_titles if accented else self.titles)[identifier]
        text = title + (self.accented_texts if accented else self.texts)[identifier]
        weights = {t: self.idf.get(' '.join(tokens(t)), math.log(1 + len(self.documents))) for t in set(terms)}
        total = sum(weights.values()) or 1
        coverage = sum(w for t, w in weights.items() if ' ' + t + ' ' in text) / total
        pairs = [' ' + ' '.join(terms[i:i+2]) + ' ' for i in range(len(terms)-1)]
        phrase = sum(p in text for p in pairs) / len(pairs) if pairs else coverage
        title_coverage = sum(w for t, w in weights.items() if ' ' + t + ' ' in title) / total
        return coverage, phrase, title_coverage

    @staticmethod
    def context_phrases(analysis):
        phrases = set()
        for context in analysis.get('context', []):
            if len(context.split()) < 2:
                continue
            phrase = re.sub(r'^(?:khi|lúc|luc) ', '', context)
            phrases.add(phrase)
            if phrase.endswith((' lâu', ' lau')):
                activity = phrase.rsplit(' ', 1)[0]
                phrases.update(activity + suffix for suffix in (
                    (' nhiều', ' quá lâu') if context != ' '.join(tokens(context)) else (' nhieu', ' qua lau')))
            if phrase in {'sau khi ăn', 'sau khi an'}:
                phrases.add('sau bữa ăn' if 'ă' in phrase else 'sau bua an')
        return phrases

    def context_support(self, phrases, identifiers):
        """Find topic candidates that also cover an explicit activity or timing."""
        scores = {}
        for phrase in phrases:
            accented = phrase != ' '.join(tokens(phrase))
            titles = self.accented_titles if accented else self.titles
            bodies = self.accented_texts if accented else self.texts
            pattern = ' ' + phrase + ' '
            for identifier in identifiers:
                strength = 1. if pattern in titles[identifier] else .7 if pattern in bodies[identifier] else 0.
                if strength:
                    scores[identifier] = max(strength, scores.get(identifier, 0.))
        return scores

    def passage(self, terms, row, context_phrases=()):
        """Keep excerpts grounded in original text and near the question's terms."""
        text = self.documents[row['id']]['abstract']
        weights = {t: self.idf.get(' '.join(tokens(t)), 1.) for t in terms}
        pairs = [' ' + ' '.join(terms[i:i+2]) + ' ' for i in range(len(terms)-1)]
        def score(value):
            accented = any(' '.join(tokens(t)) != t for t in terms)
            words = re.findall(r'\w+', unicodedata.normalize('NFC', value.casefold())) if accented else tokens(value)
            value = ' ' + ' '.join(words) + ' '
            context_match = any(' ' + phrase + ' ' in value for phrase in context_phrases)
            return (sum(w for t, w in weights.items() if ' ' + t + ' ' in value)
                    + sum(p in value for p in pairs) + 3 * context_match)
        best = row.get('match')
        best_score = score(best['text']) if best else -1.
        for start in range(0, len(text), 500):
            end = min(start + 800, len(text))
            value = text[start:end]
            current = score(value)
            if current > best_score:
                best_score = current
                best = {'start': start, 'end': end, 'text': value}
        return best

    def rerank(self, query, rows, k, *, analysis=None, context_scores=None):
        terms = self.query_terms(query)
        if not terms or len(terms) > 32:
            return rows[:k]
        result = []
        support = {}
        def contains(phrase, identifier, title_only=False):
            accented = tokens(phrase) != re.findall(r'\w+', phrase)
            title = (self.accented_titles if accented else self.titles)[identifier]
            body = (self.accented_texts if accented else self.texts)[identifier]
            pattern = ' ' + ' '.join(re.findall(r'\w+', phrase) if accented else tokens(phrase)) + ' '
            return pattern in (title if title_only else title + body)
        for row in rows:
            if analysis and analysis['primary_keys']:
                # Extracted phrases are relevance signals, not an exact AND query.
                matches = [contains(key, row['id']) for key in analysis['primary_keys']]
                if not any(matches) and not analysis.get('source_identifiers'):
                    continue
            coverage, phrase, title = self.features(terms, row['id'])
            support[row['id']] = .4 * coverage + .4 * phrase + .2 * title
            cosine = row.get('semantic_similarity', row.get('similarity', 0.))
            score = .3 * cosine + .25 * coverage + .25 * phrase + .2 * title
            if analysis and analysis['primary_keys']:
                def fraction(field, title_only=False):
                    values = analysis[field]
                    if field == 'primary_keys' and analysis.get('key_weights'):
                        return sum(analysis['key_weights'][value] for value in values
                                   if contains(value, row['id'], title_only))
                    return sum(contains(value, row['id'], title_only) for value in values) / len(values) if values else 0.
                core = .65 * fraction('primary_keys') + .35 * fraction('primary_keys', title_only=True)
                location = .7 * fraction('locations', title_only=True) + .3 * fraction('locations')
                score = .25 * cosine + .45 * core + .2 * location + .05 * fraction('context') + .05 * fraction('intents')
            if 'rrf_score' in row:
                score = .95 * score + .05 * min(1., row['rrf_score'] * 30.5)
            if context_scores:
                score += (1 - score) * .65 * context_scores.get(row['id'], 0.)
            result.append({**row, 'relevance_score': round(score, 6)})
        # Once a topic is supported, omit substantially weaker matches instead
        # of filling the requested count with documents about a shared body part.
        strongest = max(support.values(), default=0.)
        if not (analysis and analysis['primary_keys']) and len(terms) >= 2 and strongest >= .25:
            result = [row for row in result if support[row['id']] >= .65 * strongest]
        if analysis and analysis['primary_keys'] and result:
            # Matching a topic incidentally is weaker than an article about it.
            best = max(row['relevance_score'] for row in result)
            result = [row for row in result if row['relevance_score'] >= .75 * best]
        result = sorted(result, key=lambda r: (-r['relevance_score'], r['id']))[:k]
        context_phrases = self.context_phrases(analysis or {})
        for row in result:
            match = self.passage(terms, row, context_phrases)
            if match:
                row['match'] = match
        return result

    def allowed_ids(self, analysis):
        """Limit candidates to the main topics, without requiring every phrase."""
        if analysis.get('source_identifiers'):
            return set().union(*(self.source_codes.get(code, ()) for code in analysis['source_identifiers']))
        keys = analysis.get('focus_keys') or analysis.get('primary_keys')
        if not keys:
            return None
        allowed = set()
        for identifier in self.documents:
            for key in keys:
                accented = tokens(key) != re.findall(r'\w+', key)
                title = (self.accented_titles if accented else self.titles)[identifier]
                body = (self.accented_texts if accented else self.texts)[identifier]
                phrase = ' ' + ' '.join(re.findall(r'\w+', key) if accented else tokens(key)) + ' '
                if phrase in title + body:
                    allowed.add(identifier)
                    break
        return allowed
