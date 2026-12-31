"""Cuts the Korean table into review chunks (English source next to the Korean).

  python tools/review_chunks.py <en.jsonl> <ko.jsonl> <out dir> [--tokens 42000]

Input files are dumps made by locres.py. Output, all in <out dir>:
  rows.jsonl          every review row: id, namespace/keys it stands for, en, ko, kind
  chunk_NNN.jsonl     what a reviewer reads: {"id", "en", "ko"[, "key"][, "n"]}
  changed_NNN.jsonl   rows whose English source changed after they were translated
  index.tsv           chunk name, row count, estimated tokens

Rows with the same English and the same Korean are reviewed once ("n" = how many
table entries share them). Rows without Hangul are left to mechanical checks.
The chunks contain the game's English text, so <out dir> belongs under work/.
"""
import json
import os
import re
import sys

HANGUL = re.compile('[\uac00-\ud7a3]')
GUID = re.compile('^[0-9A-F]{32}$')


def load(path):
    rows = {}
    order = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            o = json.loads(line)
            k = (o['ns'], o['key'])
            rows[k] = (o['hash'], o['text'])
            order.append(k)
    return rows, order


def est_tokens(en, ko):
    return len(en) / 3.6 + len(ko) / 1.3 + 22


def main(argv):
    if len(argv) < 4:
        print(__doc__)
        return 2
    target = 42000
    if '--tokens' in argv:
        target = int(argv[argv.index('--tokens') + 1])
    en, _ = load(argv[1])
    ko, _ = load(argv[2])
    out = argv[3]
    os.makedirs(out, exist_ok=True)

    groups = {}
    for k, (h, text) in ko.items():
        if k not in en or not HANGUL.search(text):
            continue
        eh, etext = en[k]
        kind = 'ok' if eh == h else 'changed'
        g = groups.setdefault((kind, etext, text), [])
        g.append(k)

    def sort_key(item):
        (kind, etext, text), keys = item
        named = sorted(k for k in keys if not GUID.match(k[1]))
        if named:
            return (0, named[0][0], named[0][1])
        return (1, etext.lower(), '')

    items = sorted(groups.items(), key=sort_key)
    rows = []
    for i, ((kind, etext, text), keys) in enumerate(items, 1):
        named = sorted(k for k in keys if not GUID.match(k[1]))
        rows.append({'id': i, 'kind': kind, 'keys': [list(k) for k in sorted(keys)],
                     'hint': (named[0][0] + '/' + named[0][1]) if named else '',
                     'en': etext, 'ko': text})
    with open(os.path.join(out, 'rows.jsonl'), 'w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

    index = []

    def emit(prefix, subset, limit):
        n = 0
        cur, size = [], 0
        def flush():
            nonlocal n, cur, size
            if not cur:
                return
            n += 1
            name = '%s_%03d.jsonl' % (prefix, n)
            with open(os.path.join(out, name), 'w', encoding='utf-8', newline='\n') as f:
                for r in cur:
                    o = {'id': r['id'], 'en': r['en'], 'ko': r['ko']}
                    if r['hint']:
                        o['key'] = r['hint']
                    if len(r['keys']) > 1:
                        o['n'] = len(r['keys'])
                    f.write(json.dumps(o, ensure_ascii=False) + '\n')
            index.append((name, len(cur), int(size)))
            cur, size = [], 0
        for r in subset:
            t = est_tokens(r['en'], r['ko'])
            if cur and size + t > limit:
                flush()
            cur.append(r)
            size += t
        flush()

    emit('chunk', [r for r in rows if r['kind'] == 'ok'], target)
    emit('changed', [r for r in rows if r['kind'] == 'changed'], target * 0.6)
    with open(os.path.join(out, 'index.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for name, cnt, size in index:
            f.write('%s\t%d\t%d\n' % (name, cnt, size))
    print('%d review rows (%d changed), %d files, about %d tokens' % (
        len(rows), sum(1 for r in rows if r['kind'] == 'changed'), len(index), sum(s for _, _, s in index)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
