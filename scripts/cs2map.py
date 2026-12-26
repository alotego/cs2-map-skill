#!/usr/bin/env python3
"""Drive the Cities: Skylines II map editor from the command line through the CS2MapTool mod.

  doctor                     show paths, tools, Python packages, running game, enabled mods, and what is missing
  build | install | uninstall   compile the mod / put it in the game / remove it and its data folder
  start [--no-mods] [--menu] [--wait S]   start the game without the launcher (editor unless --menu) and wait until ready, at most S seconds (420)
  stop                       stop the game by force, only if this tool started it. Tell the user first: it looks like a crash
  send CMD [ARG ...]         one mod command;  send -  reads tab separated rows from stdin
  load MAP | newgame MAP     load a map in the editor / start a throwaway test game, wait until loaded
  save MAP                   save the loaded map (existing maps: only *_work and *_test)
  put FILE [NAME]            copy a file to the mod's data folder
  trees FILE                 plant trees and wait until all are placed
  shots VIEWS OUT.jpg        screenshots of rows "name x z zoom pitch yaw", as one contact sheet (needs Pillow)
  trains [SECONDS]           log trains in the running game, report direction of each
  backup MAP DIR             copy a map out of the game and verify the copy

Its own work files in the mod's data folder begin with "tool_"; begin yours with the map's name, since the folder is shared by all maps.
Settings: cs2map.local.json beside the skill's SKILL.md, or environment CS2_GAME_DIR / CS2_DOTNET_ROOT / CS2_DATA_DIR.
"""
import glob, hashlib, importlib.util, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / 'cs2map.local.json'
cfg = json.loads(CFG.read_text(encoding='utf-8')) if CFG.exists() else {}
DATA = Path(os.environ.get('CS2_DATA_DIR') or cfg.get('data_dir') or Path.home() / 'AppData/LocalLow/Colossal Order/Cities Skylines II')
BOX = DATA / 'ModsData' / 'CS2MapTool'
MOD = DATA / 'Mods' / 'CS2MapTool'
BUILD = ROOT / 'build'
MINE = 'tool_'
PIDFILE = BUILD / 'game.pid'


def die(msg):
    sys.exit('ERROR ' + msg)


def game_dir():
    p = os.environ.get('CS2_GAME_DIR') or cfg.get('game_dir')
    if not p:
        try:
            import winreg
            steam = winreg.QueryValueEx(winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam'), 'SteamPath')[0]
            libs = re.findall(r'"path"\s+"([^"]+)"', (Path(steam) / 'steamapps/libraryfolders.vdf').read_text(encoding='utf-8'))
            p = next((d for d in (Path(l.replace('\\\\', '/')) / 'steamapps/common/Cities Skylines II' for l in libs) if d.exists()), None)
        except OSError:
            pass
    if not p or not (Path(p) / 'Cities2.exe').exists():
        die('game not found: set game_dir in ' + str(CFG))
    return Path(p)


def dotnet():
    root = os.environ.get('CS2_DOTNET_ROOT') or cfg.get('dotnet_root')
    exe = Path(root) / 'dotnet.exe' if root else shutil.which('dotnet')
    if not exe or not Path(exe).exists():
        die('.NET SDK not found: set dotnet_root in ' + str(CFG))
    csc = sorted(glob.glob(str(Path(exe).resolve().parent / 'sdk/*/Roslyn/bincore/csc.dll')))
    if not csc:
        die('that .NET has no SDK (csc.dll missing)')
    return str(exe), csc[-1]


def pids():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq Cities2.exe', '/FO', 'CSV', '/NH'], capture_output=True).stdout.decode('utf-8', 'replace')   # the memory column is in the console's code page
    return [int(m) for m in re.findall(r'"Cities2\.exe","(\d+)"', out, re.I)]


def log(name):
    f = DATA / 'Logs' / name
    return f.read_text(encoding='utf-8', errors='replace') if f.exists() else ''


def send(text, timeout=60):
    if not BOX.exists():
        die('mod not installed (no ' + str(BOX) + ')')
    reply, tmp = BOX / 'reply.txt', BOX / 'command.tmp'
    reply.unlink(missing_ok=True)
    tmp.write_text(text if text.endswith('\n') else text + '\n', encoding='utf-8')
    os.replace(tmp, BOX / 'command.txt')
    end = time.time() + timeout
    while time.time() < end:
        if reply.exists():
            try:
                return reply.read_text(encoding='utf-8-sig').rstrip()
            except OSError:
                pass
        time.sleep(.1)
    (BOX / 'command.txt').unlink(missing_ok=True)
    die(f'no reply in {timeout} s; is the game running with the mod, and not busy loading?')


def checked(text, timeout=60):
    r = send(text, timeout)
    if re.search(r'^ERROR', r, re.M):
        die(r)
    return r


def loaded(cmd, name):
    n = log('SceneFlow.log').count('Loading completed')
    print(checked(f'{cmd}\t{name}'))
    end = time.time() + 180
    while log('SceneFlow.log').count('Loading completed') <= n:
        if time.time() > end:
            die('map did not finish loading; see SceneFlow.log')
        time.sleep(1)
    print(checked('sim\t0\nstatus', 120))


def maps():
    return {Path(f).stem: Path(f) for f in glob.glob(str(DATA / 'Maps/**/*.cok'), recursive=True)}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def playset(since=0):
    """(name, [mods]) of the launcher's playset in the last run, None if modding was off or the log is older than `since`."""
    f = DATA / 'Logs/Modding.log'
    if not f.exists() or f.stat().st_mtime < since:
        return None
    m = re.search(r'=+ Active Playset =+\n(.*?)\n=+ Enabled Mods =+\n(.*?)(?:\n\[|\Z)', log('Modding.log'), re.S)
    return m and (m[1].strip(), [l.strip(' \t-') for l in m[2].splitlines() if l.strip() and l.strip() != '(none)'])


def doctor():
    def show(name, f):                  # one missing thing must not hide the rest
        try:
            print(f'{name:10s}', f())
        except (SystemExit, OSError) as e:
            print(f'{name:10s}', 'MISSING', str(e).removeprefix('ERROR '))
    show('skill', lambda: ROOT); show('game data', lambda: f'{DATA} ' + ('ok' if DATA.exists() else 'MISSING: start the game once, or set data_dir'))
    show('game', game_dir); show('csc', lambda: dotnet()[1])
    show('python', lambda: ', '.join(m + ('' if importlib.util.find_spec(m) else ' MISSING') for m in ('numpy', 'scipy', 'PIL', 'rasterio', 'pyproj')) + '  (the last two only for real places)')
    show('mod', lambda: f'built {(BUILD / "CS2MapTool.dll").exists()}, installed {(MOD / "CS2MapTool.dll").exists()}')
    show('running', lambda: pids() or 'no'); show('maps', lambda: ', '.join(maps()) or '-'); p = playset()
    print('playset in last run:', f'{p[0]}, {len(p[1])} mods' + (': ' + '; '.join(p[1]) if p[1] else '') if p else 'modding disabled or unknown')


def build():
    exe, csc = dotnet(); man = game_dir() / 'Cities2_Data/Managed'; BUILD.mkdir(exist_ok=True)
    skip = lambda n: 'Native' in n or n == 'cohtml.Net.dll' or n.endswith('.dll.dll')
    (BUILD / 'ref.rsp').write_text('\n'.join(f'-r:"{d}"' for d in sorted(man.glob('*.dll')) if not skip(d.name)), encoding='utf-8')
    r = subprocess.run([exe, csc, '-nologo', '-noconfig', '-nostdlib', '-target:library', '-optimize+', '-unsafe', '-langversion:latest', '-nowarn:CS1701,CS1702',
                        f'-out:{BUILD / "CS2MapTool.dll"}', f'@{BUILD / "ref.rsp"}', str(ROOT / 'mod/CS2MapTool.cs')], capture_output=True)
    err = [l for l in (r.stdout + r.stderr).decode('utf-8', 'replace').splitlines() if 'error' in l.lower()]
    print('\n'.join(err) or f'built {BUILD / "CS2MapTool.dll"}'); sys.exit(r.returncode)


def install():
    if pids():
        die('the game is running; it only loads mods at start')
    dll = BUILD / 'CS2MapTool.dll'
    if not dll.exists():
        die('build first')
    MOD.mkdir(parents=True, exist_ok=True); BOX.mkdir(parents=True, exist_ok=True); shutil.copy2(dll, MOD); print('installed', MOD)


def uninstall():
    if pids():
        die('stop the game first')
    for d in (MOD, BOX):
        if d.exists():
            shutil.rmtree(d); print('removed', d)


def start(args):
    if pids():
        die(f'the game is already running {pids()}')
    wait = float(args[args.index('--wait') + 1]) if '--wait' in args else 420; nomods = '--no-mods' in args; g = game_dir(); (BOX / 'start.txt').unlink(missing_ok=True); t0 = time.time()
    a = ['--developerMode'] + ([] if '--menu' in args else ['--startEditor']) + (['--disableModding'] if nomods else [])
    p = subprocess.Popen([str(g / 'Cities2.exe')] + a, cwd=g, env={**os.environ, 'SteamAppId': '949230', 'SteamGameId': '949230'},
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x208)
    BUILD.mkdir(exist_ok=True); PIDFILE.write_text(str(p.pid)); f = DATA / 'Logs/SceneFlow.log'
    while time.time() - t0 < wait:
        if p.poll() is not None:
            die('the game closed itself; is Steam running and signed in?')
        if f.exists() and f.stat().st_mtime > t0 and 'GameManager initialized' in log('SceneFlow.log') and (nomods or not MOD.exists() or (BOX / 'start.txt').exists()):
            print(f'ready after {time.time() - t0:.0f} s, pid {p.pid}'); q = None if nomods else playset(t0)
            if q and q[1]:
                print(f'WARNING playset "{q[0]}" loaded {len(q[1])} mods. They can change water, traffic and saved maps, and slow the start. Ask the user to choose an empty playset in the launcher, then stop and start again')
            return doctor()
        time.sleep(1)
    die(f'not ready after {wait:.0f} s. It may still be loading, slowly with many mods: read SceneFlow.log and Modding.log. `stop` closes it')


def stop():
    pid = int(PIDFILE.read_text()) if PIDFILE.exists() else None
    if pid not in pids():
        PIDFILE.unlink(missing_ok=True); die('no game started by this tool is running; leave other instances to the user')
    subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True); PIDFILE.unlink()
    while pid in pids():
        time.sleep(.5)
    print('stopped', pid)


def save(name):
    done = BOX / 'saved.txt'; done.unlink(missing_ok=True); print(checked(f'savemap\t{name}')); end = time.time() + 120
    while not done.exists():
        if time.time() > end:
            die('save not confirmed; see SceneFlow.log')
        time.sleep(.5)
    p = maps()[name]; print('saved', p, p.stat().st_size)


def trees(path):
    n = sum(1 for l in open(path, encoding='utf-8') if l.strip()); shutil.copy2(path, BOX / (MINE + 'trees.tsv')); print(checked(f'trees\t{MINE}trees.tsv')); end = time.time() + 300; last = -1
    while time.time() < end:            # the queue empties before the last trees exist: wait until the count stands still
        time.sleep(2); s = checked('status', 60); q, have = (int(x) for x in re.search(r'queued (\d+).*in map (\d+)', s).groups())
        if q == 0 and have == last:
            print(f'{have} trees in map, {n} rows in file'); return
        last = have if q == 0 else -1
    die('planting did not finish')


def shots(views, out):
    from PIL import Image, ImageDraw
    rows = [r.split() for r in open(views, encoding='utf-8') if len(r.split()) >= 6]
    pts = ''.join(f'{r[1]}\t{r[2]}\n' for r in rows); (BOX / (MINE + 'shot_pts.tsv')).write_text(pts); checked(f'measure\t{MINE}shot_pts.tsv\t{MINE}shot_y.tsv')
    y = [float(l.split('\t')[2]) for l in (BOX / (MINE + 'shot_y.tsv')).read_text().splitlines()]
    names = [f'{MINE}shot{i:03d}.png' for i in range(len(rows))]
    for n in names:
        (BOX / n).unlink(missing_ok=True)
    (BOX / (MINE + 'tour.tsv')).write_text(''.join('\t'.join([n, r[1], str(h), *r[2:6], '1.6']) + '\n' for n, r, h in zip(names, rows, y)))
    checked(f'tour\t{MINE}tour.tsv'); end = time.time() + 30 + 4 * len(rows)
    while not all((BOX / n).exists() for n in names):
        if time.time() > end:
            die('screenshots missing; is the game window minimised?')
        time.sleep(.5)
    time.sleep(1.5); W, H = 960, 400; im = Image.new('RGB', (W * min(2, len(rows)), H * ((len(rows) + 1) // 2)))
    for i, (n, r) in enumerate(zip(names, rows)):
        q = Image.open(BOX / n).convert('RGB'); w, h = q.size; q = q.crop((int(w * .15), int(h * .05), int(w * .81), int(h * .9))); s = max(W / q.width, H / q.height)
        q = q.resize((round(q.width * s), round(q.height * s))); q = q.crop(((q.width - W) // 2, (q.height - H) // 2, (q.width - W) // 2 + W, (q.height - H) // 2 + H))
        ImageDraw.Draw(q).text((8, 384), ' '.join(r[:4]), fill=(255, 255, 0)); im.paste(q, (i % 2 * W, i // 2 * H)); (BOX / n).unlink()
    im.save(out, quality=88); print(out)


def trains(seconds):
    f = BOX / (MINE + 'trains.tsv'); f.unlink(missing_ok=True); checked('sim\t4'); end = time.time() + seconds; frames = []
    while time.time() < end:
        s = checked(f'trains\t{MINE}trains.tsv').splitlines()[1]; frames += re.findall(r'frame (\d+)', s); print(s); time.sleep(2)
    checked('sim\t0'); T = {}
    if len(frames) > 1 and len(set(frames)) == 1:
        die('the game stood still the whole time, so this says nothing about traffic. A message window such as "Milestone unlocked" pauses it: close it and run trains again, or run newgame again')
    if not f.exists():
        return print('0 trains')
    for r in open(f, encoding='utf-8-sig'):
        c = r.split('\t')
        if c[1] == c[2]:
            T.setdefault(c[2], []).append([float(v) for v in c[3:7]])
    for t, v in T.items():
        d = v[-1][0] - v[0][0]; print(f'train {t}: x {v[0][0]:.0f} -> {v[-1][0]:.0f}', 'east' if d > 5 else 'west' if d < -5 else 'still', f'{len(v)} samples, stopped in {sum(p[3] < 1 for p in v)}')
    print(len(T), 'trains')


def backup(name, folder):
    src = maps().get(name) or die('no such map ' + name); Path(folder).mkdir(parents=True, exist_ok=True)
    for f in (src, Path(str(src) + '.cid')):
        dst = Path(folder) / f.name
        if dst.exists() and sha(dst) != sha(f):
            die(f'{dst} exists and differs; choose a new folder')
        shutil.copy2(f, dst)
    print('verified copy' if sha(src) == sha(Path(folder) / src.name) else die('copy differs'), Path(folder) / src.name)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); a = sys.argv[1:]; c = a.pop(0) if a else 'help'
    if c == 'send':
        print(send(sys.stdin.read() if a == ['-'] else '\t'.join(a), 120))
    elif c in ('load', 'newgame'):
        loaded({'load': 'loadmap'}.get(c, c), a[0])
    elif c == 'put':
        shutil.copy2(a[0], BOX / (a[1] if len(a) > 1 else Path(a[0]).name)); print('ok')
    elif c == 'start':
        start(a)
    elif c == 'trains':
        trains(float(a[0]) if a else 60)
    elif c in ('doctor', 'build', 'install', 'uninstall', 'stop', 'save', 'trees', 'shots', 'backup'):
        globals()[c](*a)
    else:
        print(__doc__)
