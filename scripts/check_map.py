"""Read a saved map without the game, and compare it with an earlier version: check_map.py NEW.cok [OLD.cok]

Exits with 1 if the file is broken, needs mods or other content, or has area, buildable land or all resources as zero (what the mod's own `savemap` writes)."""
import json
import sys
import zipfile

IDS = {'localeAssets', 'mapData', 'preview', 'thumbnail', 'sessionGuid'}  # new in every save


def read(path):
    with zipfile.ZipFile(path) as z:
        if z.testzip():
            sys.exit(f'ERROR broken file: {path}')
        names = [n for n in z.namelist() if n.endswith('.MapMetadata')]
        if not names:
            sys.exit(f'ERROR no MapMetadata in {path}: not a map')
        return json.loads(z.read(names[0]).decode('utf-8-sig'))


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    new = read(sys.argv[1]); old = read(sys.argv[2]) if len(sys.argv) == 3 else None
    for k in sorted(set(new) | set(old or {})):
        if k in IDS:
            continue
        a, b = new.get(k), (old or {}).get(k)
        print(('* ' if old and a != b else '  ') + f'{k}: {a}' + (f'   BEFORE {b}' if old and a != b else ''))
    bad = [k for k in ('area', 'buildableLand') if not new.get(k)]
    if not any((new.get('resources') or {}).values()):
        bad.append('resources')
    if bad:
        print('ERROR zero or missing: ' + ', '.join(bad) + '. Save the finished map from the editor started with --no-mods')
    if new.get('contentPrerequisites'):
        print('ERROR needs other content:', new['contentPrerequisites'])
    sys.exit(1 if bad or new.get('contentPrerequisites') else 0)


main()
