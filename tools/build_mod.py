"""Builds the Korean mod for MechWarrior 5: Mercenaries into build/MW5KR.

  python tools/build_mod.py [--game <game folder>] [--out <folder>] [--check]

What it does
  1. reads the English text table (en/Game.locres) from the installed game's pak (read only)
  2. composes the Korean table for exactly that game version:
       translation/upstream/ko-KR.jsonl   the community translation (text dump of its Game.locres)
       translation/changed_ok.jsonl       rows whose English changed but whose Korean was checked and still fits
       translation/added.jsonl            rows the community table does not have
       translation/fixes/*.jsonl          corrections, applied in file name order
       translation/keep_english.jsonl     rows that are left out on purpose (the game shows its English text)
     A row is only used when it was written for the English text the game has now
     (same source hash); otherwise the row is left out and the game shows English there.
     Two repairs are made to community rows without a correction file:
       - a row without Hangul that differs from the English is left out: these are numbers, dates
         and debug texts that a spreadsheet changed ('1/2' -> '46024', '(1)' -> '-1', ' - ' -> '-')
       - spaces at the start and end of a row are put back as the English has them
         ('Author: ' is joined with what follows it)
  3. writes build/MW5KR/Paks/MW5KR.pak (the table + the Hangul fonts in mod/fonts) and mod.json

--check composes and validates the table and prints the report, but writes nothing.
The report is also written to build/report.txt.
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locres  # noqa: E402
import pak  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_GAME = r'C:\Program Files (x86)\Steam\steamapps\common\MechWarrior 5 Mercenaries'
GAME_PAK = r'MW5Mercs\Content\Paks\MW5Mercs-WindowsNoEditor.pak'
EN_TABLE = 'MW5Mercs/Content/Localization/Game/en/Game.locres'
KO_TABLE = 'MW5Mercs/Content/Localization/Game/ko-KR/Game.locres'
MOD_NAME = 'MW5KR'

# file in mod/fonts -> font files of the game it stands in for (Content/UI/Font/...)
FONT_LICENSE = 'TheJamsil-LICENSE.txt'
FONTS = {
    'TheJamsil-2Light.ttf': ['Futura/Futura_Book'],
    'TheJamsil-3Regular.ttf': ['Futura/Futura_Medium', 'Roboto/Roboto-Regular', 'Roboto_Condensed/RobotoCondensed-Regular'],
    'TheJamsil-4Medium.ttf': ['Futura/Futura_Heavy'],
    'TheJamsil-5Bold.ttf': ['Roboto/Roboto-Black', 'Roboto_Condensed/RobotoCondensed-Bold'],
}

HANGUL = re.compile('[\uac00-\ud7a3]')
PLACEHOLDER = re.compile(r'\{[^{}\r\n]*\}')
TAG = re.compile(r'</?[A-Za-z][A-Za-z0-9_.]*>|</>')


def read_jsonl(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError as e:
                raise SystemExit('%s line %d: %s' % (path, n, e))
    return rows


def game_version(game):
    path = os.path.join(game, 'game_info.xml')
    try:
        with open(path, 'rb') as f:
            raw = f.read()
        text = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8', 'replace')
        m = re.search(r'Game Version="([^"]+)"', text)
        return m.group(1) if m else ''
    except OSError:
        return ''


def read_english(game):
    path = os.path.join(game, GAME_PAK)
    if not os.path.exists(path):
        raise SystemExit('Game pak not found: ' + path)
    p = pak.Pak(path)
    data = p.read(EN_TABLE)
    p.close()
    tmp = os.path.join(ROOT, 'work', 'en.locres')
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    with open(tmp, 'wb') as f:
        f.write(data)
    _, rows = locres.read(tmp)
    os.remove(tmp)
    return rows


def marks(text):
    return sorted(PLACEHOLDER.findall(text)), sorted(TAG.findall(text))


def check_row(en, ko):
    """Problems that can break the display of a row we wrote ourselves."""
    problems = []
    ep, et = marks(en)
    kp, kt = marks(ko)
    if ep != kp:
        problems.append('placeholders differ: %s / %s' % (ep, kp))
    if et != kt:
        problems.append('tags differ: %s / %s' % (et, kt))
    if '\ufffd' in ko:
        problems.append('replacement character')
    if ko != ko.strip('\0'):
        problems.append('NUL character')
    return problems


def compose(en_rows):
    """Returns (rows for locres.write, report lines, error lines)."""
    with open(os.path.join(ROOT, 'VERSION'), encoding='utf-8') as f:
        mod_version = f.read().split()[0]
    en = {(ns, key): (h, text) for ns, key, h, text in en_rows}
    up = {(o['ns'], o['key']): (o['hash'], o['text'])
          for o in read_jsonl(os.path.join(ROOT, 'translation', 'upstream', 'ko-KR.jsonl'))}
    changed_ok = {(o['ns'], o['key']): o['en_hash']
                  for o in read_jsonl(os.path.join(ROOT, 'translation', 'changed_ok.jsonl'))}
    added = {(o['ns'], o['key']): o for o in read_jsonl(os.path.join(ROOT, 'translation', 'added.jsonl'))}
    keep = [(o['ns'], re.compile(o['key_re']))
            for o in read_jsonl(os.path.join(ROOT, 'translation', 'keep_english.jsonl'))]
    fixes = {}
    fix_files = sorted(glob.glob(os.path.join(ROOT, 'translation', 'fixes', '*.jsonl')))
    for path in fix_files:
        for o in read_jsonl(path):
            o['_file'] = os.path.basename(path)
            fixes[(o['ns'], o['key'])] = o   # a later file wins

    count = dict(upstream=0, rehashed=0, added=0, fixed=0, source_changed=0, missing=0,
                 stale_fix=0, stale_added=0, unknown_fix=0, kept_english=0, damaged=0, edges=0)
    errors, warnings, left_english = [], [], []
    out = []
    for ns, key, h, text in en_rows:
        k = (ns, key)
        ko, origin = None, None
        if any(ns == kns and rx.search(key) for kns, rx in keep):
            if k in up and up[k][1] != text:
                count['kept_english'] += 1
            continue
        damaged = k in up and up[k][1] != text and not HANGUL.search(up[k][1])
        if k in up and not damaged:
            if up[k][0] == h:
                ko, origin = up[k][1], 'upstream'
            elif changed_ok.get(k) == h:
                ko, origin = up[k][1], 'rehashed'
        if k in added:
            if added[k]['en_hash'] == h:
                ko, origin = added[k]['ko'], 'added'
            else:
                count['stale_added'] += 1
        if k in fixes:
            if fixes[k]['en_hash'] == h:
                ko, origin = fixes[k]['ko'].replace('@VERSION@', mod_version), 'fixed'
            else:
                count['stale_fix'] += 1
        if ko is None:
            if damaged:
                count['damaged'] += 1
            elif k in up:
                count['source_changed'] += 1
                left_english.append('source changed\t%s\t%s\t%s' % (ns, key, text[:80].replace('\r\n', ' ')))
            else:
                count['missing'] += 1
                left_english.append('not translated\t%s\t%s\t%s' % (ns, key, text[:80].replace('\r\n', ' ')))
            continue
        if origin in ('added', 'fixed'):
            for problem in check_row(text, ko):
                errors.append('%s/%s (%s): %s' % (ns, key, origin, problem))
        elif check_row(text, ko):
            warnings.append('%s/%s' % (ns, key))
        lead = text[:len(text) - len(text.lstrip(' '))]
        trail = text[len(text.rstrip(' ')):]
        fitted = lead + ko.strip(' ') + trail
        if fitted != ko:
            count['edges'] += 1
            ko = fitted
        count[origin] += 1
        out.append((ns, key, h, ko))
    for k in fixes:
        if k not in en:
            count['unknown_fix'] += 1

    report = [
        'English rows in the game:            %6d' % len(en_rows),
        'Korean rows written:                 %6d' % len(out),
        '  community translation as it is:    %6d' % count['upstream'],
        '  source changed, Korean still fits: %6d' % count['rehashed'],
        '  corrected (translation/fixes):     %6d' % count['fixed'],
        '  added (translation/added.jsonl):   %6d' % count['added'],
        'Left in English on purpose (translation/keep_english.jsonl): %d' % count['kept_english'],
        'Left in English, community row without Hangul that differs (spreadsheet damage): %d' % count['damaged'],
        'Left in English otherwise:           %6d' % (count['source_changed'] + count['missing']),
        '  English changed, Korean not checked: %4d' % count['source_changed'],
        '  no Korean at all:                    %4d' % count['missing'],
        'Rows whose spaces at the start or end were put back as in the English: %d' % count['edges'],
        'Corrections written for an older English text (not used): %d' % (count['stale_fix'] + count['stale_added']),
        'Corrections for keys the game no longer has: %d' % count['unknown_fix'],
        'Community rows whose placeholders or tags differ from the English (not changed here): %d' % len(warnings),
    ]
    return out, report, errors, left_english


def main(argv):
    game = DEFAULT_GAME
    out_dir = os.path.join(ROOT, 'build')
    check = '--check' in argv
    if '--game' in argv:
        game = argv[argv.index('--game') + 1]
    if '--out' in argv:
        out_dir = argv[argv.index('--out') + 1]

    version = game_version(game)
    rows, report, errors, left_english = compose(read_english(game))
    report.insert(0, 'Game: %s (version %s)' % (game, version or 'unknown'))
    print('\n'.join(report))
    if errors:
        print('\nERRORS (%d), nothing was written:' % len(errors))
        for e in errors[:50]:
            print('  ' + e)
        return 1
    if check:
        return 0

    mod_dir = os.path.join(out_dir, MOD_NAME)
    os.makedirs(os.path.join(mod_dir, 'Paks'), exist_ok=True)
    table = os.path.join(out_dir, 'Game.locres')
    locres.write(table, rows)
    _, back = locres.read(table)
    if back != rows:
        raise SystemExit('The written table does not read back the same; not building the pak.')

    files = [(KO_TABLE, open(table, 'rb').read())]
    for name, targets in sorted(FONTS.items()):
        path = os.path.join(ROOT, 'mod', 'fonts', name)
        with open(path, 'rb') as f:
            data = f.read()
        for target in targets:
            files.append(('MW5Mercs/Content/UI/Font/%s.ufont' % target, data))
    files.sort(key=lambda item: item[0])
    pak_path = os.path.join(mod_dir, 'Paks', MOD_NAME + '.pak')
    pak.write_pak(pak_path, files)
    check_pak = pak.Pak(pak_path)
    for name, data in files:
        if check_pak.read(name) != data:
            raise SystemExit('The written pak does not read back the same: ' + name)
    check_pak.close()

    with open(os.path.join(ROOT, 'mod', 'mod.json'), encoding='utf-8') as f:
        mod = json.load(f)
    with open(os.path.join(ROOT, 'VERSION'), encoding='utf-8') as f:
        mod['version'] = f.read().split()[0]
    if version:
        mod['gameVersion'] = version
    with open(os.path.join(mod_dir, 'mod.json'), 'w', encoding='utf-8', newline='\r\n') as f:
        json.dump(mod, f, ensure_ascii=True, indent=3)
        f.write('\n')
    # the font's terms of use travel with the font (a condition of redistributing it)
    with open(os.path.join(ROOT, 'mod', 'fonts', FONT_LICENSE), 'rb') as f:
        notice = f.read()
    with open(os.path.join(mod_dir, FONT_LICENSE), 'wb') as f:
        f.write(notice)
    with open(os.path.join(out_dir, 'report.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(report) + '\n')
    with open(os.path.join(out_dir, 'left_english.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(left_english) + ('\n' if left_english else ''))
    print('\n%s (%d bytes, %d files)' % (pak_path, os.path.getsize(pak_path), len(files)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
