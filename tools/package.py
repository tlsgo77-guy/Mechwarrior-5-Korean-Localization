"""Makes the release package dist/MW5-KR-<version>.zip from what build.ps1 built.

  python tools/package.py

The package installs without python: it carries the built mod (build/MW5KR) and launcher
(bin/MW5KRLauncher.exe) and the install scripts; install.ps1 sees that tools/ is missing and
installs them as they are. The pak in it is the one built for the game version in build/report.txt;
on another game version the rows whose English changed are shown in English (the game does that).

Run build.ps1 first. Nothing is built here, and nothing outside dist/ is written.
"""
import hashlib
import os
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (path in the project, path in the package)
FILES = [
    ('install.ps1', 'install.ps1'),
    ('uninstall.ps1', 'uninstall.ps1'),
    ('install-common.ps1', 'install-common.ps1'),
    ('VERSION', 'VERSION'),
    ('LICENSE', 'LICENSE'),
    ('CHANGELOG.md', 'CHANGELOG.md'),
    ('docs/배포판-읽어보세요.txt', '읽어보세요.txt'),
    ('mod/fonts/TheJamsil-LICENSE.txt', 'TheJamsil-LICENSE.txt'),
    ('bin/MW5KRLauncher.exe', 'bin/MW5KRLauncher.exe'),
    ('build/MW5KR/Paks/MW5KR.pak', 'build/MW5KR/Paks/MW5KR.pak'),
    ('build/MW5KR/mod.json', 'build/MW5KR/mod.json'),
    ('build/MW5KR/TheJamsil-LICENSE.txt', 'build/MW5KR/TheJamsil-LICENSE.txt'),
    ('build/report.txt', 'build/report.txt'),
]
CMD = '@echo off\r\npowershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0{script}" %*\r\necho.\r\npause\r\n'


def main():
    with open(os.path.join(ROOT, 'VERSION'), encoding='utf-8') as f:
        version = f.read().split()[0]
    missing = [src for src, _ in FILES if not os.path.exists(os.path.join(ROOT, src))]
    if missing:
        print('Missing (run build.ps1 first):\n  ' + '\n  '.join(missing))
        return 1
    with open(os.path.join(ROOT, 'build', 'MW5KR', 'mod.json'), encoding='utf-8') as f:
        if ('"version": "%s"' % version) not in f.read():
            print('build/MW5KR/mod.json was built for another VERSION; run build.ps1 again.')
            return 1
    commit = ''
    try:
        commit = subprocess.run(['git', '-C', ROOT, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
        if subprocess.run(['git', '-C', ROOT, 'status', '--porcelain'], capture_output=True, text=True).stdout.strip():
            commit += ' + uncommitted changes'
    except OSError:
        pass
    name = 'MW5-KR-%s' % version
    os.makedirs(os.path.join(ROOT, 'dist'), exist_ok=True)
    path = os.path.join(ROOT, 'dist', name + '.zip')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for src, dst in FILES:
            z.write(os.path.join(ROOT, src), '%s/%s' % (name, dst))
        z.writestr('%s/install.cmd' % name, CMD.format(script='install.ps1'))
        z.writestr('%s/uninstall.cmd' % name, CMD.format(script='uninstall.ps1'))
        z.writestr('%s/BUILD.txt' % name, 'MW5-KR %s\r\ncommit: %s\r\n' % (version, commit))
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        if bad:
            print('The written zip does not read back: ' + bad)
            return 1
        count = len(z.namelist())
    with open(path, 'rb') as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    print('%s (%d bytes, %d files)\nsha256 %s\ncommit %s' % (path, os.path.getsize(path), count, digest, commit))
    return 0


if __name__ == '__main__':
    sys.exit(main())
