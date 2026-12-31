"""Turns the second reading of the applied corrections (review/fixcheck/fc_*.jsonl) into table corrections.

  python tools/recheck_apply.py [--write]

A second set of readers read every correction of translation/fixes (see review/FIXCHECK.md) and
wrote one line per correction they did not agree with:
  {"id": n, "verdict": "replace", "ko": <whole new text>, "why": ...}   use this text instead
  {"id": n, "verdict": "revert", "why": ...}                            the text before the correction was right
  {"id": n, "verdict": "unsure", "why": ...}                            a decision is needed

Reads
  review/fixcheck/fc_*.jsonl       the findings (summary lines are skipped)
  review/fixcheck/decisions.jsonl  what was decided by hand after reading them:
      {"id": n, "action": "skip", "why": ...}             the finding is not applied here
      {"id": n, "sub": [[a, b], ...], "why": ...}         apply the reader's text after replacing a by b
      {"ns": ..., "key": ..., "ko": ..., "why": ...}      a row the readers pointed to that has no finding of its own
  review/rows_index.jsonl          review id -> table keys
  review/overrides.jsonl           a "revert" must be a "drop" line there (review_apply.py then leaves the row alone)
  work/en.jsonl                    the game's English table
  translation/upstream/ko-KR.jsonl, translation/fixes/review.jsonl   the text before this step

Writes (with --write)
  translation/fixes/review2.jsonl  applied after review.jsonl and before terms.jsonl (file name order)

Every "revert" and "unsure" line needs a decision; the tool stops when one has none.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from review_apply import ROOT, check, fit_to_source, load   # noqa: E402


def main(argv):
    en = {(r['ns'], r['key']): r for r in load(os.path.join(ROOT, 'work', 'en.jsonl'))}
    index = {r['id']: [tuple(k) for k in r['keys']] for r in load(os.path.join(ROOT, 'review', 'rows_index.jsonl'))}
    current = {(r['ns'], r['key']): r['text'] for r in load(os.path.join(ROOT, 'translation', 'upstream', 'ko-KR.jsonl'))}
    for o in load(os.path.join(ROOT, 'translation', 'fixes', 'review.jsonl')):
        current[(o['ns'], o['key'])] = o['ko']
    dropped = {o['id'] for o in load(os.path.join(ROOT, 'review', 'overrides.jsonl')) if o['action'] == 'drop'}
    decisions, extra = {}, []
    for o in load(os.path.join(ROOT, 'review', 'fixcheck', 'decisions.jsonl')):
        if 'id' in o:
            decisions[o['id']] = o
        else:
            extra.append(o)

    out, problems = {}, []
    count = dict(replace=0, revert=0, unsure=0, skipped=0, same=0, extra=0)

    def add(k, ko, why, rid, typ):
        if k not in en:
            problems.append('%s: key %s/%s is not in the game' % (rid, k[0], k[1]))
            return
        old = current.get(k, '')
        ko = fit_to_source(en[k]['text'], old, ko)
        if ko == old:
            count['same'] += 1
            return
        reason = check(en[k]['text'], old, ko, by_hand=True)
        if reason:
            problems.append('%s: %s' % (rid, reason))
            return
        out[k] = {'ns': k[0], 'key': k[1], 'en_hash': en[k]['hash'], 'ko': ko, 'old': old,
                  'sev': 'minor', 'type': typ, 'why': why, 'chunk': 'recheck', 'id': rid}

    for path in sorted(glob.glob(os.path.join(ROOT, 'review', 'fixcheck', 'fc_*.jsonl'))):
        for o in load(path):
            if 'verdict' not in o:
                continue                     # the summary line of the file
            rid, verdict = o['id'], o['verdict']
            d = decisions.get(rid)
            if rid not in index:
                problems.append('%s: unknown review id (%s)' % (rid, os.path.basename(path)))
                continue
            if d and d.get('action') == 'skip':
                count['skipped'] += 1
                continue
            if verdict == 'unsure':
                problems.append('%s: unsure, needs a line in decisions.jsonl' % rid)
                continue
            if verdict == 'revert':
                if rid not in dropped:
                    problems.append('%s: revert, needs a drop line in review/overrides.jsonl or a skip in decisions.jsonl' % rid)
                count['revert'] += 1
                continue
            ko = o['ko']
            for a, b in (d or {}).get('sub', []):
                if a not in ko:
                    problems.append('%s: %r is not in the text' % (rid, a))
                ko = ko.replace(a, b)
            count['replace'] += 1
            for k in index[rid]:
                add(k, ko, o.get('why', ''), rid, 'recheck')
    for o in extra:
        count['extra'] += 1
        add((o['ns'], o['key']), o['ko'], o.get('why', ''), 0, 'recheck')

    print('second reading: replace %d, revert %d (dropped in overrides.jsonl), skipped by hand %d, extra rows %d'
          % (count['replace'], count['revert'], count['skipped'], count['extra']))
    print('table rows written: %d (already equal to the current text: %d)' % (len(out), count['same']))
    if problems:
        print('PROBLEMS (%d), nothing was written:' % len(problems))
        for p in problems:
            print('  ' + p)
        return 1
    if '--write' in argv:
        path = os.path.join(ROOT, 'translation', 'fixes', 'review2.jsonl')
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            for k in sorted(out):
                f.write(json.dumps(out[k], ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
