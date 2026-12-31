"""Makes a short list of names and titles read the same in the whole table.

  python tools/unify_terms.py [--write]

The reviewers reported the same names written in several ways. translation/terms.jsonl lists
the cases that can be settled mechanically:
  {"en": <regex the English text must match, "" = any row>, "from": [<variants>], "to": <form to use>, "why": ...}
A variant is replaced only in rows whose English text matches. A particle that follows the
replaced word is adjusted when the final sound changes (은/는, 이/가, 을/를, 과/와, 으로/로).

Reads  work/en.jsonl, translation/upstream/ko-KR.jsonl, translation/fixes/review.jsonl,
       translation/keep_english.jsonl
Writes translation/fixes/terms.jsonl  (with --write; the name sorts after review.jsonl, so it is applied last)
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTICLES = [('은', '는'), ('이', '가'), ('을', '를'), ('과', '와'), ('으로', '로'), ('이라', '라'), ('이여', '여')]
AFTER = r'(?=[\s.,!?…:;)\]\'"」』]|$)'


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def final_consonant(word):
    """0 = none, 8 = rieul, other = some other final consonant; None when the last character is not Hangul."""
    code = ord(word[-1]) - 0xAC00
    if not 0 <= code < 11172:
        return None
    return code % 28


def replace(text, variant, to, token='\0'):
    """Replaces variant by token (standing for `to`) and fits the particle that follows."""
    old_f, new_f = final_consonant(variant), final_consonant(to)

    def particle(m):
        tail = m.group(1) or ''
        if not tail or old_f is None or new_f is None:
            return token + tail
        if tail in ('로', '으로'):
            if tail == ('로' if old_f in (0, 8) else '으로'):
                return token + ('로' if new_f in (0, 8) else '으로')
            return token + tail
        if bool(old_f) == bool(new_f):
            return token + tail
        for with_f, without_f in PARTICLES:
            if tail == (with_f if old_f else without_f):
                return token + (with_f if new_f else without_f)
        return token + tail

    forms = sorted({p for pair in PARTICLES for p in pair}, key=len, reverse=True)
    rx = re.compile(re.escape(variant) + '(?:(' + '|'.join(forms) + ')' + AFTER + ')?')
    return rx.sub(particle, text)


def main(argv):
    en = {(r['ns'], r['key']): r for r in load(os.path.join(ROOT, 'work', 'en.jsonl'))}
    table = {(r['ns'], r['key']): r['text'] for r in load(os.path.join(ROOT, 'translation', 'upstream', 'ko-KR.jsonl'))}
    hashes = {(r['ns'], r['key']): r['hash'] for r in load(os.path.join(ROOT, 'translation', 'upstream', 'ko-KR.jsonl'))}
    for o in load(os.path.join(ROOT, 'translation', 'fixes', 'review.jsonl')):
        if (o['ns'], o['key']) in en and o['en_hash'] == en[(o['ns'], o['key'])]['hash']:
            table[(o['ns'], o['key'])] = o['ko']
            hashes[(o['ns'], o['key'])] = o['en_hash']
    for o in load(os.path.join(ROOT, 'translation', 'changed_ok.jsonl')):
        hashes[(o['ns'], o['key'])] = o['en_hash']
    keep = [(o['ns'], re.compile(o['key_re'])) for o in load(os.path.join(ROOT, 'translation', 'keep_english.jsonl'))]
    rules = load(os.path.join(ROOT, 'translation', 'terms.jsonl'))

    out = {}
    counts = [0] * len(rules)
    for k in sorted(en):
        if k not in table or hashes.get(k) != en[k]['hash']:
            continue          # the row is not shown anyway
        if any(k[0] == ns and rx.search(k[1]) for ns, rx in keep):
            continue
        text = table[k]
        used = []
        for i, rule in enumerate(rules):
            if rule['en'] and not re.search(rule['en'], en[k]['text']):
                continue
            new = text
            new = new.replace(rule['to'], '\0')      # the wanted form may contain a variant
            for variant in rule['from']:
                new = replace(new, variant, rule['to'])
            new = new.replace('\0', rule['to'])
            if new != text:
                counts[i] += 1
                used.append(rule['to'])
                text = new
        if text != table[k]:
            out[k] = {'ns': k[0], 'key': k[1], 'en_hash': en[k]['hash'], 'ko': text, 'old': table[k],
                      'sev': 'minor', 'type': 'term', 'why': 'unified: ' + ', '.join(used), 'chunk': 'terms'}

    for rule, n in zip(rules, counts):
        print('%5d  %s <- %s' % (n, rule['to'], ' | '.join(rule['from'])))
    print('rows changed: %d' % len(out))
    if '--write' in argv:
        path = os.path.join(ROOT, 'translation', 'fixes', 'terms.jsonl')
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            for k in sorted(out):
                f.write(json.dumps(out[k], ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
