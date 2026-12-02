"""Convert positive passages to labeled documents; split by normalized source title.

article_id identifies sections in this source, not necessarily whole articles.
Use the title as a conservative article grouping key. Discard passages shared by
multiple titles/categories, rather than allowing duplicates across split groups.
The negative passage does not inherit the positive's metadata and is not indexed.
"""
import argparse
import csv
import hashlib
import json
import random
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

DATASET = 'mtue29/vietnamese-medical-dataset'
REVISION = '5dedcb22d80295e6e645d10eff5cdc42e66a9487'
CATEGORY_NAMES = {
    'phong_benh_song_khoe': 'Phòng bệnh và sống khỏe',
    'me_va_be': 'Mẹ và bé',
    'khoe_dep': 'Khỏe đẹp',
    'dinh-duong': 'Dinh dưỡng',
    'tin_tuc_suc_khoe': 'Tin tức sức khỏe',
    'nguoi_cao_tuoi': 'Người cao tuổi',
    'gioi_tinh': 'Giới tính và sinh sản',
}


def clean(text):
    return ' '.join(unicodedata.normalize('NFC', str(text or '')).split())


def fingerprint(text):
    normalized = re.sub(r'[\W_]+', ' ', clean(text).casefold()).strip()
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()


def convert_record(raw, row_number):
    meta = raw.get('meta')
    if not isinstance(meta, dict):
        raise ValueError('missing_metadata')
    title, text = clean(meta.get('title')), clean(raw.get('positive'))
    source_category = clean(meta.get('category'))
    category = source_category.split('/')[0]
    category = {'nguoi-cao-tuoi': 'nguoi_cao_tuoi'}.get(category, category)
    if len(title) < 10 or not 80 <= len(text) <= 20000:
        raise ValueError('invalid_text_length')
    if not category:
        raise ValueError('missing_category')
    return {
        'id': 'VI_' + fingerprint(text)[:24], 'title': title, 'title_is_derived': False,
        'abstract': text, 'category': category,
        'category_name': CATEGORY_NAMES.get(category, category.replace('_', ' ').replace('-', ' ').capitalize()),
        'source_category': source_category, 'source_group': fingerprint(title),
        'anchor': clean(raw.get('anchor')), 'source_section_id': meta.get('article_id'),
        'source_row': row_number, 'source_split': 'train', 'source': DATASET,
        'source_revision': REVISION, 'url': f'https://huggingface.co/datasets/{DATASET}',
        'license': 'Apache-2.0 (declared by dataset publisher)', 'language': 'vi',
        'authors': [], 'keywords': [], 'pmid': None, 'doi': None, 'year': None,
    }


def collect(stream):
    passages, rejected, conflicts = {}, Counter(), set()
    title_labels = defaultdict(set)
    total = 0
    for number, line in enumerate(stream):
        if not line.strip():
            continue
        total += 1
        # Malformed JSON is a corrupt download, not an ignorable record.
        raw = json.loads(line)
        try:
            row = convert_record(raw, number)
        except ValueError as error:
            rejected[str(error)] += 1
            continue
        key = row['id']
        title_labels[row['source_group']].add(row['category'])
        if key in passages:
            previous = passages[key]
            if (previous['source_group'], previous['category']) != (row['source_group'], row['category']):
                conflicts.add(key)
            rejected['duplicate_positive'] += 1
        else:
            passages[key] = row
    conflicting_titles = {title for title, labels in title_labels.items() if len(labels) > 1}
    rows = []
    for key, row in passages.items():
        if key in conflicts or row['source_group'] in conflicting_titles:
            rejected['ambiguous_or_shared_passage'] += 1
        else:
            rows.append(row)
    return rows, rejected, total


def split_and_sample(rows, maximum=1000, seed=42, minimum_groups=20):
    if maximum < 3:
        raise ValueError('max-per-category must be at least 3')
    categories = defaultdict(lambda: defaultdict(list))
    for row in rows:
        categories[row['category']][row['source_group']].append(row)
    rng = random.Random(seed)
    output, excluded = [], {}
    for category, groups in sorted(categories.items()):
        if len(groups) < max(3, minimum_groups):
            excluded[category] = {'groups': len(groups), 'passages': sum(map(len, groups.values()))}
            continue
        keys = sorted(groups)
        rng.shuffle(keys)
        train_end = min(len(keys) - 2, max(1, int(len(keys) * .7)))
        validation_end = min(len(keys) - 1, train_end + max(1, int(len(keys) * .15)))
        caps = [max(1, int(maximum * .7)), max(1, int(maximum * .15))]
        caps.append(maximum - sum(caps))
        partitions = (keys[:train_end], keys[train_end:validation_end], keys[validation_end:])
        for split, selected, cap in zip(('train', 'validation', 'test'), partitions, caps):
            candidates = sorted((row for key in selected for row in groups[key]), key=lambda row: row['id'])
            rng.shuffle(candidates)
            output.extend({**row, 'split': split} for row in candidates[:cap])
    return output, excluded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output-dir', type=Path, default=Path('data/processed'))
    parser.add_argument('--max-per-category', type=int, default=1000)
    parser.add_argument('--min-groups', type=int, default=20)
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    with args.input.open(encoding='utf-8') as stream:
        rows, rejected, total = collect(stream)
    selected, excluded = split_and_sample(rows, args.max_per_category, args.seed, args.min_groups)
    if len({row['category'] for row in selected}) < 2:
        raise ValueError('Need at least two categories with enough independent source articles')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for split in ('all', 'train', 'validation', 'test'):
        path = args.output_dir / f'{split}.jsonl'
        temporary = path.with_suffix('.part')
        with temporary.open('w', encoding='utf-8') as stream:
            for row in selected:
                if split == 'all' or row['split'] == split:
                    stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        temporary.replace(path)
    summary = {
        'source': DATASET, 'source_revision': REVISION, 'input_triplets': total,
        'unique_clean_passages': len(rows), 'output_records': len(selected),
        'rejected': dict(rejected), 'excluded_small_categories': excluded,
        'available_categories': dict(Counter(row['category'] for row in rows)),
        'by_category': dict(Counter(row['category'] for row in selected)),
        'by_split': dict(Counter(row['split'] for row in selected)), 'seed': args.seed,
        'split_policy': 'Group by normalized article title, stratify by top-level source category; 70/15/15 groups, then cap passages per split',
        'label_policy': 'Original website top-level categories, not disease diagnoses',
        'negative_policy': 'Excluded: negative passages have no independent source metadata',
    }
    (args.output_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (args.output_dir / 'manual_label_review.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['id', 'category', 'title', 'abstract_preview', 'label_valid', 'review_notes'])
        writer.writeheader()
        counts = Counter()
        for row in selected:
            if counts[row['category']] < 20:
                writer.writerow({'id': row['id'], 'category': row['category'], 'title': row['title'], 'abstract_preview': row['abstract'][:500]})
                counts[row['category']] += 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
