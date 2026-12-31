"""Turns the reviewers' findings (review/findings/*.jsonl) into table corrections.

  python tools/review_apply.py [--write]

Reads
  work/review/chunks/rows.jsonl   the rows the reviewers saw (id, keys, English, Korean)
  work/review/chunks/index.tsv    which chunk files exist
  work/en.jsonl                   the game's English table (for the source hashes)
  review/findings/<chunk>.jsonl   one file per chunk, written by a reviewer
  review/overrides.jsonl          decisions made by hand after reading a finding:
                                  {"id": n, "action": "drop", "why": ...}  do not apply
                                  {"id": n, "action": "use", "ko": ..., "why": ...}  apply this text instead
                                  {"id": n, "action": "accept", "sub": [[a, b], ...], "why": ...}  apply the
                                  reviewer's text although it was held back, after replacing a by b in it
  translation/keep_english.jsonl  rows that are shown in English on purpose (their findings are not applied)

Writes (only with --write; without it only the summary is printed)
  translation/fixes/review.jsonl    corrections that passed the checks
  translation/changed_ok.jsonl      rows whose English changed and whose Korean a reviewer judged still right
  review/not_applied.jsonl          findings that were not applied, each with the reason
  review/summary.tsv                counts per chunk
  review/rows_index.jsonl           review id -> table keys (no game text)

A finding is applied only when its replacement text keeps the placeholders and tags of the
English text, is a whole string and is not marked uncertain by the reviewer.
"""
import collections
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLACEHOLDER = re.compile(r'\{[^{}\r\n]*\}')
TAG = re.compile(r'</?[A-Za-z][A-Za-z0-9_.]*>|</>')
HANGUL = re.compile('[\uac00-\ud7a3]')
TYPES = {'meaning', 'omission', 'addition', 'placeholder', 'untranslated', 'term', 'typo', 'style'}
UNSURE = re.compile(r'불확실')


def read_jsonl(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding='utf-8-sig') as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if line:
                rows.append((n, line))
    return rows


def load(path):
    return [json.loads(line) for _, line in read_jsonl(path)]


def marks(text):
    return sorted(PLACEHOLDER.findall(text)), sorted(TAG.findall(text))


def edge_space(text):
    lead = text[:len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    return lead, trail


def fit_to_source(en, old, fix):
    """Line ends and outer white space as the English text has them."""
    if '\r\n' in en and '\n' not in en.replace('\r\n', ''):
        fix = fix.replace('\r\n', '\n').replace('\n', '\r\n')
    elif '\r' not in en:
        fix = fix.replace('\r\n', '\n')
    lead, trail = edge_space(en)
    if edge_space(fix) != (lead, trail):
        fix = lead + fix.strip() + trail
    return fix


def check(en, old, fix, by_hand=False):
    """Returns the reason a replacement text cannot be used, or ''.
    by_hand: a person read the row; only the checks that protect the display remain."""
    if not isinstance(fix, str) or not fix.strip():
        return 'no replacement text'
    if '(불확실)' in fix:
        return 'replacement text carries the uncertain mark'
    if fix == old:
        return 'replacement equals the current text'
    ep, et = marks(en)
    fp, ft = marks(fix)
    if ep != fp:
        return 'placeholders differ from the English: %s / %s' % (ep, fp)
    if et != ft:
        return 'tags differ from the English: %s / %s' % (et, ft)
    if '\ufffd' in fix or '\0' in fix:
        return 'bad character'
    if by_hand:
        return ''
    if HANGUL.search(old) and not HANGUL.search(fix) and re.search('[A-Za-z]{3}', fix):
        return 'replacement has no Hangul'
    if len(old) >= 40 and len(fix) < 0.45 * len(old) and len(fix) < 0.45 * len(en):
        return 'replacement much shorter than the row (a fragment?)'
    if abs(fix.count('\n') - en.count('\n')) > 0 and fix.count('\n') != old.count('\n'):
        return 'line breaks differ from the English and from the current text'
    return ''


def main(argv):
    write = '--write' in argv
    chunks_dir = os.path.join(ROOT, 'work', 'review', 'chunks')
    rows = {r['id']: r for r in load(os.path.join(chunks_dir, 'rows.jsonl'))}
    en_hash = {(r['ns'], r['key']): r['hash'] for r in load(os.path.join(ROOT, 'work', 'en.jsonl'))}
    keep_rules = [(o['ns'], re.compile(o['key_re'])) for o in load(os.path.join(ROOT, 'translation', 'keep_english.jsonl'))]
    overrides = {o['id']: o for o in load(os.path.join(ROOT, 'review', 'overrides.jsonl'))}

    def kept_english(keys):
        return all(any(ns == rns and rx.search(key) for rns, rx in keep_rules) for ns, key in keys)

    chunk_ids = {}
    with open(os.path.join(chunks_dir, 'index.tsv'), encoding='utf-8') as f:
        for line in f:
            name = line.split('\t')[0]
            if name.endswith('.jsonl'):
                chunk_ids[name[:-6]] = [json.loads(l)['id'] for l in open(os.path.join(chunks_dir, name), encoding='utf-8') if l.strip()]

    fixes, changed_ok, not_applied, summary = [], [], [], []
    missing_files, bad_lines = [], []
    total = collections.Counter()
    for chunk in sorted(chunk_ids):
        ids = set(chunk_ids[chunk])
        path = os.path.join(ROOT, 'review', 'findings', chunk + '.jsonl')
        c = collections.Counter(rows=len(ids))
        if not os.path.exists(path):
            missing_files.append(chunk)
            summary.append((chunk, c))
            continue
        seen = {}
        for n, line in read_jsonl(path):
            try:
                o = json.loads(line)
                if not isinstance(o, dict) or o.get('id') not in ids:
                    raise ValueError('id not in this chunk')
            except ValueError as e:
                bad_lines.append('%s line %d: %s' % (chunk, n, e))
                c['bad'] += 1
                continue
            seen[o['id']] = o      # a later line for the same row wins
        is_changed = chunk.startswith('changed_')
        if is_changed:
            c['no_verdict'] = len(ids - set(seen))
        for rid in sorted(seen):
            o, row = seen[rid], rows[rid]
            if is_changed and o.get('verdict') == 'ok' and 'fix' not in o:
                c['ok'] += 1
                if not kept_english(row['keys']):
                    for ns, key in row['keys']:
                        changed_ok.append({'ns': ns, 'key': key, 'en_hash': en_hash[(ns, key)], 'chunk': chunk, 'id': rid})
                continue
            c['findings'] += 1
            sev = o.get('sev') if o.get('sev') in ('major', 'minor') else 'minor'
            c[sev] += 1
            typ = o.get('type') if o.get('type') in TYPES else 'other'
            why = str(o.get('why', ''))
            fix = o.get('fix')
            reason = ''
            over = overrides.get(rid)
            if kept_english(row['keys']):
                reason = 'row is shown in English on purpose (translation/keep_english.jsonl)'
            elif over and over['action'] == 'drop':
                reason = 'dropped by hand: ' + over.get('why', '')
            elif over and over['action'] in ('use', 'accept'):
                if over['action'] == 'use':
                    fix = over['ko']
                for a, b in over.get('sub', []):
                    if a not in fix:
                        raise SystemExit('override %d: %r is not in the text' % (rid, a))
                    fix = fix.replace(a, b)
                why = why + ' / by hand: ' + over.get('why', over['action'])
                reason = check(row['en'], row['ko'], fit_to_source(row['en'], row['ko'], fix), by_hand=True)
            elif UNSURE.search(why):
                reason = 'reviewer marked it uncertain'
            else:
                reason = check(row['en'], row['ko'], fit_to_source(row['en'], row['ko'], fix) if isinstance(fix, str) else fix)
            if reason:
                c['not_applied'] += 1
                not_applied.append({'chunk': chunk, 'id': rid, 'keys': row['keys'], 'sev': sev, 'type': typ,
                                    'reason': reason, 'why': why, 'old': row['ko'], 'fix': fix})
                continue
            c['applied'] += 1
            fix = fit_to_source(row['en'], row['ko'], fix)
            for ns, key in row['keys']:
                fixes.append({'ns': ns, 'key': key, 'en_hash': en_hash[(ns, key)], 'ko': fix, 'old': row['ko'],
                              'sev': sev, 'type': typ, 'why': why, 'chunk': chunk, 'id': rid})
        summary.append((chunk, c))
        total.update(c)

    print('chunks: %d, findings files missing: %d %s' % (len(chunk_ids), len(missing_files), ' '.join(missing_files)))
    print('rows reviewed: %d' % total['rows'])
    print('findings: %d (major %d, minor %d)' % (total['findings'], total['major'], total['minor']))
    print('  applied: %d rows of the review -> %d table rows' % (total['applied'], len(fixes)))
    print('  not applied: %d' % total['not_applied'])
    for reason, n in collections.Counter(re.sub(r':.*', '', x['reason']) for x in not_applied).most_common():
        print('    %5d  %s' % (n, reason))
    print('changed rows judged still right: %d -> %d table rows; changed rows without a verdict: %d'
          % (total['ok'], len(changed_ok), total['no_verdict']))
    print('unreadable lines: %d' % len(bad_lines))
    for b in bad_lines[:20]:
        print('  ' + b)
    if not write:
        return 0

    def dump(path, items):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            for o in items:
                f.write(json.dumps(o, ensure_ascii=False) + '\n')

    fixes.sort(key=lambda o: (o['ns'], o['key']))
    changed_ok.sort(key=lambda o: (o['ns'], o['key']))
    dump(os.path.join(ROOT, 'translation', 'fixes', 'review.jsonl'), fixes)
    dump(os.path.join(ROOT, 'translation', 'changed_ok.jsonl'), changed_ok)
    dump(os.path.join(ROOT, 'review', 'not_applied.jsonl'), not_applied)
    dump(os.path.join(ROOT, 'review', 'rows_index.jsonl'),
         [{'id': i, 'kind': rows[i]['kind'], 'keys': rows[i]['keys']} for i in sorted(rows)])
    cols = ['rows', 'findings', 'major', 'minor', 'applied', 'not_applied', 'ok', 'no_verdict', 'bad']
    with open(os.path.join(ROOT, 'review', 'summary.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('chunk\t' + '\t'.join(cols) + '\n')
        for chunk, c in summary:
            f.write(chunk + '\t' + '\t'.join(str(c[x]) for x in cols) + '\n')
        f.write('total\t' + '\t'.join(str(total[x]) for x in cols) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
