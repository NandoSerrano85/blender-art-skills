"""The texture downloader against a stand-in for Poly Haven and ambientCG that runs on this machine. Needs no Blender and no internet.

The stand-in answers in the shapes the two sites document (see skills/blender-textures/references/sources.md). It cannot prove that the
real sites still answer that way: run `python fetch_textures.py search oak` by hand on a machine that can reach them to check that.
"""
SECONDS = 1
import contextlib, hashlib, http.server, io, json, os, shutil, threading, urllib.parse, zipfile

from harness import case, expect, out, use, main

PIC = b'\x89PNG\r\n\x1a\n' + b'picture' * 40
HITS = []


def _zip(names):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for n in names: z.writestr(n, PIC)
    return b.getvalue()


def _f(base, name, size=None, bad=False):
    return {'url': f'{base}/dl/{name}', 'md5': 'f' * 32 if bad else hashlib.md5(PIC).hexdigest(), 'size': size or len(PIC)}


def poly_files(base, id_):
    def maps(*names, fmt=('jpg', 'png')): return {n: {'1k': {x: _f(base, f'{id_}_{n.lower()}_1k.{x}') for x in fmt}, '2k': {x: _f(base, f'{id_}_{n.lower()}_2k.{x}') for x in fmt}} for n in names}
    if id_ == 'oak_planks': return maps('Diffuse', 'nor_gl', 'nor_dx', 'Rough', 'AO', 'Displacement', 'arm')
    if id_ == 'tartan_cloth': return maps('col_1', 'col_2', 'nor_dx', 'Rough')
    if id_ == 'torn_file': return {'Diffuse': {'2k': {'jpg': _f(base, 'torn_file_diff_2k.jpg', bad=True)}}}
    if id_ == 'huge_wall': return {'Diffuse': {'2k': {'jpg': _f(base, 'huge_wall_diff_2k.jpg', size=900 * 1024 * 1024)}}}
    if id_ == 'studio_small': return {'hdri': {'2k': {'hdr': _f(base, 'studio_small_2k.hdr'), 'exr': _f(base, 'studio_small_2k.exr')}}, 'tonemapped': _f(base, 'studio_small.jpg')}
    return None


ACG = {'Wood051': 'zip', 'Decal007': 'png', 'Bricks090': 'zip'}


class Stub(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, body, code=200, kind='application/json', headers=()):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(body)))
        for k, v in headers: self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        base = f'http://127.0.0.1:{self.server.server_port}'
        u = urllib.parse.urlsplit(self.path); q = urllib.parse.parse_qs(u.query); HITS.append(self.path)
        if not self.headers.get('User-Agent', '').startswith('blender-textures-skill'): return self.send(b'say who you are', 403, 'text/plain')
        if u.path == '/ph/assets':
            if q.get('type') == ['hdris']: return self.send({'studio_small': {'name': 'Studio Small', 'categories': ['studio', 'indoor'], 'tags': ['soft'], 'download_count': 9}})
            return self.send({'oak_planks': {'name': 'Oak Planks', 'categories': ['wood', 'floor'], 'tags': ['oak', 'planks'], 'download_count': 500, 'dimensions': [2000, 2000]},
                              'oak_bark': {'name': 'Oak Bark', 'categories': ['bark'], 'tags': ['oak', 'tree'], 'download_count': 900, 'dimensions': [1500, 3000]},
                              'red_brick': {'name': 'Red Brick', 'categories': ['brick'], 'tags': ['wall'], 'download_count': 100, 'dimensions': [1000, 1000]}})
        if u.path.startswith('/ph/files/'):
            got = poly_files(base, u.path.rsplit('/', 1)[1])
            return self.send(got) if got else self.send(b'<html>Not found</html>', 404, 'text/html')
        if u.path.startswith('/ph/info/'): return self.send({'name': 'x', 'authors': {'Rob Tuytel': 'All', 'Dimitrios Savva': 'Photography'}})
        if u.path == '/busy/assets': return self.send(b'slow down', 429, 'text/plain', [('Retry-After', '37')])
        if u.path == '/acg/assets':
            if 'id' in q:
                want = q['id'][0]
                near = [k for k in ACG if k.lower().startswith(want.lower()[:4])]        # the real site matches loosely, so the answer may be another asset
                return self.send({'totalResults': len(near), 'assets': [{'id': k, 'title': k, 'downloads': [
                    {'attributes': a, 'extension': ACG[k], 'url': f'{base}/acg/get?file={k}_{a}.{ACG[k]}', 'size': 10 ** 9 if k == 'Bricks090' else 4000} for a in ('1K-JPG', '2K-JPG', '2K-PNG')]} for k in near]})
            words = q.get('q', [''])[0].split()
            found = [k for k in ACG if all(w in k.lower() for w in words)]
            rows = [{'id': k, 'title': k + ' title'} for k in found]
            if 'downloads' in q.get('include', [''])[0]:
                for r in rows: r['downloads'] = [{'attributes': a, 'extension': ACG[r['id']], 'url': f'{base}/acg/get?file={r["id"]}_{a}.{ACG[r["id"]]}', 'size': 4000} for a in ('1K-JPG', '2K-JPG')]
            return self.send({'totalResults': len(found), 'assets': rows})
        if u.path == '/acg/get':
            name = q['file'][0]
            if name.endswith('.zip'):
                stem = name[:-4]
                asset = stem.split('_')[0]                        # as the live site packs it (Wood049, 25 December 2026): maps, both normals, and a preview named after the asset
                return self.send(_zip([f'{stem}_Color.jpg', f'{stem}_Displacement.jpg', f'{stem}_NormalGL.jpg', f'{stem}_NormalDX.jpg', f'{stem}_Roughness.jpg', f'{asset}.png', f'{stem}.usdc', f'{stem}.mtlx',
                                       '../../escaped_Color.jpg', '/abs/also_Color.jpg', 'run_me.py']), kind='application/zip')
            return self.send(PIC, kind='image/png')
        if u.path.startswith('/dl/'): return self.send(PIC, kind='application/octet-stream')
        self.send(b'<html>Not found</html>', 404, 'text/html')


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Stub)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{server.server_port}'
os.environ['POLYHAVEN_API'], os.environ['AMBIENTCG_API'] = BASE + '/ph', BASE + '/acg'
os.environ.pop('TEXTURE_APP', None)
use('blender-textures')
import fetch_textures as ft


def run(fn, *a, **k):
    """Call the downloader; give back (what it printed, what it stopped with or None)."""
    said = io.StringIO(); stop = None
    with contextlib.redirect_stdout(said):
        try: fn(*a, **k)
        except SystemExit as e: stop = str(e.code)
    return said.getvalue(), stop


def room(name):
    d = out(name); shutil.rmtree(d, ignore_errors=True)
    return d


@case('search ranks the asset that matches both words first, and gives its real size in metres')
def _():
    said, stop = run(ft.search, 'oak planks')
    expect(stop is None, f'stopped: {stop}')
    lines = [l for l in said.splitlines() if l.startswith('polyhaven')]
    expect(lines and 'oak_planks' in lines[0], f'first line is {lines[:1]}')
    expect('2 m x 2 m' in lines[0], f'2000 mm should read as 2 m: {lines[0]}')
    expect(not any('red_brick' in l for l in lines), 'an asset matching no word was listed')


@case('search: when ambientCG has nothing for both words it tries each word')
def _():
    said, _ = run(ft.search, 'wood varnished')
    expect('Wood051' in said, f'the one-word retry found nothing:\n{said}')


@case('search for hdris asks for hdris')
def _():
    said, _ = run(ft.search, 'studio', 'hdris')
    expect('studio_small' in said, said)


@case('search says so when nothing matches')
def _():
    said, _ = run(ft.search, 'zzzz')
    expect('Nothing matched' in said, said)


@case('Poly Haven set: the maps a material needs, one normal map, no packed copy, and a record of the source')
def _():
    d = room('ph'); said, stop = run(ft.get, 'polyhaven', 'oak_planks', '2k', 'jpg', d)
    expect(stop is None, f'stopped: {stop}')
    got = sorted(os.listdir(os.path.join(d, 'oak_planks')))
    expect(got == ['oak_planks_ao_2k.jpg', 'oak_planks_diffuse_2k.jpg', 'oak_planks_displacement_2k.jpg', 'oak_planks_nor_gl_2k.jpg', 'oak_planks_rough_2k.jpg'], f'got {got}')
    book = json.load(open(os.path.join(d, 'SOURCES.json')))['oak_planks']
    expect(book['license'] == 'CC0 1.0' and book['page'].endswith('/a/oak_planks') and book['resolution'] == '2k', f'record is {book}')
    expect(book.get('authors') == ['Dimitrios Savva', 'Rob Tuytel'], f'authors not recorded: {book.get("authors")}')
    expect(set(book.get('files', {})) == set(got) and all(len(h) == 16 for h in book['files'].values()), 'the record does not list each file with its fingerprint')


@case('Poly Haven set with numbered colour maps and only a DirectX normal still gets a colour and a normal map')
def _():
    d = room('ph_cloth'); _, stop = run(ft.get, 'polyhaven', 'tartan_cloth', '1k', 'jpg', d)
    expect(stop is None, f'stopped: {stop}')
    got = sorted(os.listdir(os.path.join(d, 'tartan_cloth')))
    expect(any('col_1' in g for g in got), f'no colour map: {got}')
    expect(any('nor_dx' in g for g in got), f'no normal map: {got}')
    expect(not any('col_2' in g for g in got), f'both colour variants were taken: {got}')


@case('Poly Haven HDRI comes as one .hdr file')
def _():
    d = room('ph_hdri'); _, stop = run(ft.get, 'polyhaven', 'studio_small', '2k', 'jpg', d)
    expect(stop is None, f'stopped: {stop}')
    expect(os.listdir(os.path.join(d, 'studio_small')) == ['studio_small_2k.hdr'], str(os.listdir(os.path.join(d, 'studio_small'))))


@case('FAULT a file that arrives damaged is refused and not saved')
def _():
    d = room('ph_torn'); _, stop = run(ft.get, 'polyhaven', 'torn_file', '2k', 'jpg', d)
    expect(stop and 'damaged' in stop, f'stopped with: {stop}')
    expect(not os.path.exists(os.path.join(d, 'torn_file', 'torn_file_diff_2k.jpg')), 'the damaged file was kept')


@case('FAULT a file over the size limit is refused before the download starts')
def _():
    d = room('ph_huge'); HITS.clear(); _, stop = run(ft.get, 'polyhaven', 'huge_wall', '2k', 'jpg', d)
    expect(stop and 'MB' in stop and '--res' in stop, f'stopped with: {stop}')
    expect(not any(h.startswith('/dl/') for h in HITS), 'the download was started anyway')
    _, stop = run(ft.get, 'ambientcg', 'Bricks090', '2k', 'jpg', room('acg_huge'))
    expect(stop and 'MB' in stop, f'ambientCG: stopped with: {stop}')


@case('FAULT a missing resolution names the ones that exist')
def _():
    said, stop = run(ft.get, 'polyhaven', 'oak_planks', '16k', 'jpg', room('ph_16k'))
    expect('1k' in said and '2k' in said, f'said:\n{said}')
    expect(stop and 'Nothing was downloaded' in stop, f'stopped with: {stop}')
    _, stop = run(ft.get, 'ambientcg', 'Wood051', '16k', 'jpg', room('acg_16k'))
    expect(stop and '2K-JPG' in stop, f'stopped with: {stop}')


@case('FAULT an unknown name says so plainly')
def _():
    _, stop = run(ft.get, 'polyhaven', 'no_such_thing', '2k', 'jpg', room('ph_none'))
    expect(stop and '404' in stop and 'no asset' in stop, f'stopped with: {stop}')


@case('ambientCG zip: pictures only, by bare name, nothing lands outside the folder')
def _():
    d = room('acg'); _, stop = run(ft.get, 'ambientcg', 'wood051', '2k', 'jpg', d)
    expect(stop is None, f'stopped: {stop}')
    folder = os.path.join(d, 'Wood051')
    expect(os.path.isdir(folder), f'the folder should carry the site\'s own spelling of the name: {os.listdir(d)}')
    got = sorted(os.listdir(folder))
    expect('Wood051_2K-JPG_Color.jpg' in got and 'Wood051_2K-JPG_NormalGL.jpg' in got and 'Wood051_2K-JPG_Roughness.jpg' in got, f'got {got}')
    expect(not any(g.endswith(('.py', '.usdc', '.mtlx')) for g in got), f'something that is not a picture was unpacked: {got}')
    expect('Wood051.png' not in got, f'the site\'s preview picture was kept as if it were a map: {got}')
    expect('Wood051_2K-JPG_NormalDX.jpg' not in got and 'Wood051_2K-JPG_Displacement.jpg' in got, f'with an OpenGL normal map in the zip the DirectX copy is not needed: {got}')
    strays = [os.path.join(r, f) for r, _, fs in os.walk(os.path.dirname(os.path.dirname(d))) for f in fs if f in ('escaped_Color.jpg', 'also_Color.jpg') and os.path.basename(r) != 'Wood051']      # inside an asset's own folder, here or left by another case, is where they belong
    expect(not strays and not os.path.exists('/abs/also_Color.jpg'), f'a zip member escaped the folder: {strays}')
    book = json.load(open(os.path.join(d, 'SOURCES.json')))
    expect('Wood051' in book and book['Wood051']['from'] == 'ambientCG', f'record is {book}')


@case('ambientCG single file keeps its real name')
def _():
    d = room('acg_single'); _, stop = run(ft.get, 'ambientcg', 'Decal007', '2k', 'png', d)
    expect(stop is None, f'stopped: {stop}')
    got = os.listdir(os.path.join(d, 'Decal007'))
    expect(got == ['Decal007_2K-PNG.png'], f'saved as {got}; the name is in the address after ?file=')


@case('FAULT ambientCG answers with a different asset: refused, with the near names')
def _():
    d = room('acg_other'); _, stop = run(ft.get, 'ambientcg', 'Wood0', '2k', 'jpg', d)
    expect(stop and 'no asset called Wood0' in stop and 'Wood051' in stop, f'stopped with: {stop}')
    expect(not os.path.exists(os.path.join(d, 'SOURCES.json')), 'a record was written for something that was not downloaded')


@case('FAULT a busy site says how long to wait and stops')
def _():
    old = ft.ACG; ft.ACG = BASE + '/busy'
    try: _, stop = run(ft.get, 'ambientcg', 'Wood051', '2k', 'jpg', room('busy'))
    finally: ft.ACG = old
    expect(stop and '429' in stop and '37 seconds' in stop, f'stopped with: {stop}')


@case('FAULT a blocked site says which site and what to do instead')
def _():
    old = ft.PH; ft.PH = 'http://127.0.0.1:9'              # nothing listens there
    try: _, stop = run(ft.search, 'oak')
    finally: ft.PH = old
    expect(stop and '127.0.0.1' in stop and 'procedural.py' in stop, f'stopped with: {stop}')


@case('check: both sites answer in the shapes the script relies on, and a changed answer is named')
def _():
    said, stop = run(ft.check); expect(stop is None and 'Both sites answer as this script expects' in said, f'{stop} / {said}')
    real = ft.call
    def moved(url, raw=False, size=None):                    # the site renames a field: url becomes href
        got = real(url, raw, size)
        return json.loads(json.dumps(got).replace('"url"', '"href"')) if not raw else got
    ft.call = moved
    try: said, stop = run(ft.check)
    finally: ft.call = real
    expect(stop and 'answers differently' in stop and 'Poly Haven' in said and 'ambientCG' in said and 'DIFFERENT' in said, f'a renamed field went unnoticed: {stop} / {said}')


@case('FAULT a site that changes the shape of its answer stops the download with advice, not a traceback')
def _():
    real = ft.call
    def moved(url, raw=False, size=None):
        got = real(url, raw, size)
        return json.loads(json.dumps(got).replace('"url"', '"href"').replace('"attributes"', '"variant"')) if not raw else got
    ft.call = moved
    try:
        for site, id_ in (('polyhaven', 'oak_planks'), ('ambientcg', 'Wood051')):
            _, stop = run(ft.get, site, id_, '2k', 'jpg', room('drift'))
            expect(stop and 'may have changed' in stop and 'check' in stop, f'{site}: {stop}')
    finally: ft.call = real


@case('a second download adds to the record and keeps the first')
def _():
    d = room('two'); run(ft.get, 'polyhaven', 'oak_planks', '1k', 'jpg', d); run(ft.get, 'ambientcg', 'Wood051', '1k', 'jpg', d)
    expect(sorted(json.load(open(os.path.join(d, 'SOURCES.json')))) == ['Wood051', 'oak_planks'], 'the record lost an entry')


main()
