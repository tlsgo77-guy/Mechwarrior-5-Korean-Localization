"""Makes a short list of names and titles read the same in the whole table.

  python tools/unify_terms.py [--write]

The reviewers reported the same names written in several ways. translation/terms.jsonl lists
the cases that can be settled mechanically:
  {"en": <regex the English text must match, "" = any row>, "from": [<variants>], "to": <form to use>, "why": ...}
  ("start": true = a variant counts only at the start of a word, for short names that are part of other words)
  ("not": <regex> = rows whose English text matches it are left alone)
  ("read": <Hangul> = how `to` is spoken when it is not written in Hangul, "나크" for NARC; the particle is fitted to it)
A variant is replaced only in rows whose English text matches (case is ignored). A particle that follows the
replaced word is adjusted when the final sound changes (은/는, 이/가, 을/를, 과/와, 으로/로, 이라고/라고 ...).

Reads  work/en.jsonl, translation/upstream/ko-KR.jsonl, translation/fixes/review.jsonl, review2.jsonl and review3.jsonl,
       translation/keep_english.jsonl
Writes translation/fixes/terms.jsonl  (with --write; the name sorts after review.jsonl, so it is applied last)
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# (form after a final consonant, form after a vowel); 으로/로 and what follows it is handled apart (rieul)
PARTICLES = [('은', '는'), ('이', '가'), ('을', '를'), ('과', '와'), ('이라', '라'), ('이여', '여'),
             ('과의', '와의'), ('과는', '와는'), ('과도', '와도'),
             ('이라고', '라고'), ('이라면', '라면'), ('이라는', '라는'), ('이라도', '라도'), ('이라서', '라서'),
             ('이란', '란'), ('이나', '나'), ('이다', '다'), ('이고', '고'), ('이며', '며'), ('이든', '든'),
             ('이랑', '랑'), ('이야', '야'), ('이지', '지'), ('이죠', '죠'), ('이에요', '예요')]
RO_TAILS = ['', '서', '써', '는', '도', '의', '부터', '서의', '서는']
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


def replace(text, variants, to, start=False, read=None):
    """Replaces every variant by `to` and fits the particle that follows.

    One pass over the text with the variants and `to` itself as alternatives, longest first: a place
    that already has `to` is left alone, and a variant that contains `to` (퓨질리어스 for 퓨질리어)
    or that `to` contains (기병대 for 기갑기병대) is matched as a whole.
    start: a variant counts only where no Hangul syllable stands before it (닉, but not 피닉스).
    """
    new_f = final_consonant(read or to)
    forms = sorted({p for pair in PARTICLES for p in pair} | {ro + t for ro in ('으로', '로') for t in RO_TAILS},
                   key=len, reverse=True)
    words = sorted(set(variants) | {to}, key=len, reverse=True)
    rx = re.compile(('(?<![가-힣])' if start else '') + '(' + '|'.join(re.escape(w) for w in words) + ')(?:([\'"’”」』]?)(' + '|'.join(forms) + ')' + AFTER + ')?')

    def one(m):
        # quote: a closing quotation mark between the word and its particle ('고트다머룽 조직'을)
        word, quote, tail = m.group(1), m.group(2) or '', m.group(3) or ''
        if word == to:
            return m.group(0)
        old_f = final_consonant(word)
        if not tail or old_f is None or new_f is None:
            return to + quote + tail
        ro = re.match('(으로|로)(.*)$', tail)
        if ro and ro.group(2) in RO_TAILS:
            if ro.group(1) == ('로' if old_f in (0, 8) else '으로'):
                return to + quote + ('로' if new_f in (0, 8) else '으로') + ro.group(2)
            return to + quote + tail
        if bool(old_f) == bool(new_f):
            return to + quote + tail
        for with_f, without_f in PARTICLES:
            if tail == (with_f if old_f else without_f):
                return to + quote + (with_f if new_f else without_f)
        return to + quote + tail

    return rx.sub(one, text)


def main(argv):
    en = {(r['ns'], r['key']): r for r in load(os.path.join(ROOT, 'work', 'en.jsonl'))}
    table = {(r['ns'], r['key']): r['text'] for r in load(os.path.join(ROOT, 'translation', 'upstream', 'ko-KR.jsonl'))}
    hashes = {(r['ns'], r['key']): r['hash'] for r in load(os.path.join(ROOT, 'translation', 'upstream', 'ko-KR.jsonl'))}
    for name in ('review.jsonl', 'review2.jsonl', 'review3.jsonl'):          # the fix files that are applied before terms.jsonl
        for o in load(os.path.join(ROOT, 'translation', 'fixes', name)):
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
            if rule['en'] and not re.search(rule['en'], en[k]['text'], re.I):      # also ALL CAPS headings and lower-case mentions
                continue
            if rule.get('not') and re.search(rule['not'], en[k]['text'], re.I):
                continue
            new = replace(text, rule['from'], rule['to'], rule.get('start', False), rule.get('read'))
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
