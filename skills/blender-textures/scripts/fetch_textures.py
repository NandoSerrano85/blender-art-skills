#!/usr/bin/env python3
"""Search and download free CC0 textures and HDRIs from Poly Haven and ambientCG through their public APIs, and keep a record of where
each one came from. Plain Python, no extra packages.

    python fetch_textures.py search "oak planks"
    python fetch_textures.py get polyhaven wood_table_001 --res 2k --out textures
    python fetch_textures.py get ambientcg Wood051 --res 2k --out textures
    python fetch_textures.py hdri "studio soft" ;  python fetch_textures.py get polyhaven studio_small_09 --res 2k

Needs internet access to api.polyhaven.com, dl.polyhaven.org, ambientcg.com and acg-download.struffelproductions.com (where ambientCG's
files really come from). If those are blocked, use procedural.py instead.
"""
import argparse, datetime, hashlib, io, json, os, re, sys, urllib.error, urllib.parse, urllib.request, zipfile

APP = os.environ.get('TEXTURE_APP', 'blender-textures-skill/1.0')         # both sites ask callers to say who they are
PH, ACG = os.environ.get('POLYHAVEN_API', 'https://api.polyhaven.com'), os.environ.get('AMBIENTCG_API', 'https://ambientcg.com/api/v3')
MAPS = ('Diffuse', 'nor_gl', 'Rough', 'Metal', 'AO', 'Displacement', 'arm')
LIMIT = 400 * 1024 * 1024


def call(url, raw=False, size=None):
    """size: what the site says the file weighs, when it says. Refused before the download starts if it is over the limit."""
    if size and size > LIMIT: sys.exit(f'That file is {size / 1e6:.0f} MB, over the 400 MB limit: choose a lower --res.')
    req = urllib.request.Request(url, headers={'User-Agent': APP})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read(LIMIT + 1)
    except urllib.error.HTTPError as e:
        if e.code in (429, 503):
            wait = e.headers.get('Retry-After'); sys.exit(f'{url}\n  answered {e.code}: the site is busy or this address has asked too often.' + (f' Try again in {wait} seconds.' if wait else ' Try again in a minute.') + ' Do not loop.')
        sys.exit(f'{url}\n  answered {e.code} {e.reason}' + (': no asset with that name' if e.code in (400, 404) else ''))
    except (urllib.error.URLError, OSError) as e:
        sys.exit(f'Cannot reach {urllib.parse.urlsplit(url).hostname} ({getattr(e, "reason", e)}).\n  This machine may block it. Ask the person to allow the site or to download the zip by hand, or use procedural.py.')
    if len(data) > LIMIT: sys.exit('That file is over 400 MB: choose a lower --res.')
    return data if raw else json.loads(data)


def search(words, kind='textures', limit=12):
    terms = [w for w in re.split(r'\W+', words.lower()) if w]
    found = []
    for id_, a in call(f'{PH}/assets?type={kind}').items():
        text = ' '.join([id_, a.get('name', ''), a.get('category') or '', *a.get('tags', []), *a.get('categories', [])]).lower()
        score = sum(t in text for t in terms)
        if score: found.append((score, a.get('download_count', 0), 'polyhaven', id_, a.get('name', id_), a.get('dimensions')))
    seen = set()
    for query in [' '.join(terms)] + (terms if len(terms) > 1 else []):       # ambientCG wants every word to match, so "oak planks" can find
        q = urllib.parse.urlencode({'q': query, 'type': 'material' if kind == 'textures' else 'hdri', 'limit': limit, 'include': 'title,dimensions'})
        for a in call(f'{ACG}/assets?{q}').get('assets', []):                 # nothing: then each word is tried by itself
            if a['id'] not in seen: seen.add(a['id']); found.append((len(query.split()), 0, 'ambientcg', a['id'], a.get('title') or a['id'], None))
        if seen: break
    ph = sorted((f for f in found if f[2] == 'polyhaven'), key=lambda f: (-f[0], -f[1]))[:limit]
    for _, _, site, id_, name, dim in ph + [f for f in found if f[2] == 'ambientcg'][:limit]:
        print(f'{site:10} {id_:32} {name}' + (f'   real size {_metres(dim)}' if dim else ''))
    if not found: print('Nothing matched. Try one plain word: oak, brick, linen, moss, rust.')


def _metres(d):
    """Poly Haven gives the real size of a texture in millimetres, as [width, height]."""
    v = [x for x in d if isinstance(x, (int, float)) and x] if isinstance(d, (list, tuple)) else []
    return ' x '.join(f'{x / 1000:g} m' for x in v[:2]) if v else str(d)


def save(path, data, md5=None):
    if md5 and hashlib.md5(data).hexdigest() != md5: sys.exit(f'{os.path.basename(path)} arrived damaged: run it again.')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f: f.write(data)
    print(f'  {path}  {len(data) / 1e6:.1f} MB')


def get(site, id_, res='2k', fmt='jpg', out='textures', maps=MAPS):
    folder = os.path.join(out, re.sub(r'[^\w.-]', '_', id_))
    if site == 'polyhaven':
        files, n = call(f'{PH}/files/{urllib.parse.quote(id_)}'), 0
        if 'hdri' in files:
            pick = files['hdri'].get(res) or sys.exit(f'No {res}. There is: {", ".join(files["hdri"])}')
            f = pick.get('hdr') or next(iter(pick.values()))
            save(os.path.join(folder, os.path.basename(urllib.parse.urlsplit(f['url']).path)), call(f['url'], True, f.get('size')), f.get('md5')); n = 1
        else:
            have = {k.lower(): k for k in files}
            want = [have[m.lower()] for m in maps if m.lower() in have]
            if 'diffuse' not in have: want += sorted(k for k in files if k.lower().startswith(('col', 'diff')))[:1]      # some fabrics carry col_1, col_2 instead
            if 'nor_gl' not in have and 'nor_dx' in have: want.append(have['nor_dx'])
            if any(m.lower() == 'rough' for m in want): want = [m for m in want if m.lower() != 'arm']      # arm repeats rough, metal and ao
            for m in want:
                level = files[m].get(res)
                if not level: print(f'  {m}: no {res}, there is {", ".join(files[m])}'); continue
                f = level.get(fmt) or level.get('png') or next(iter(level.values()))
                save(os.path.join(folder, os.path.basename(urllib.parse.urlsplit(f['url']).path)), call(f['url'], True, f.get('size')), f.get('md5')); n += 1
        if not n: sys.exit('Nothing was downloaded.')
        page, credit = f'https://polyhaven.com/a/{id_}', 'Poly Haven'
        try: authors = sorted((call(f'{PH}/info/{urllib.parse.quote(id_)}').get('authors') or {}))
        except SystemExit: authors = []
    else:
        got = call(f'{ACG}/assets?{urllib.parse.urlencode({"id": id_, "include": "downloads"})}').get('assets') or sys.exit(f'ambientCG has no asset called {id_}')
        got = [a for a in got if a.get('id', '').lower() == id_.lower()] or sys.exit(f'ambientCG has no asset called {id_}. Nearest: {", ".join(a.get("id", "?") for a in got[:5])}')
        id_ = got[0]['id']; folder = os.path.join(out, re.sub(r'[^\w.-]', '_', id_)); authors = []
        options = {d['attributes'].upper(): d for d in got[0]['downloads']}
        d = options.get(f'{res}-{fmt}'.upper()) or options.get(res.upper()) or sys.exit(f'No {res} {fmt}. There is: {", ".join(options)}')
        data = call(d['url'], True, d.get('size'))
        if d.get('extension', 'zip') == 'zip':
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for i in z.infolist():               # take only pictures, by bare name, so nothing in the zip can land elsewhere
                    base = os.path.basename(i.filename)
                    if base.lower().endswith(('.jpg', '.png', '.exr', '.hdr')) and i.file_size < LIMIT: save(os.path.join(folder, base), z.read(i))
        else:                                                # the address is .../get?file=<name>: the name is in the query, not the path
            named = (urllib.parse.parse_qs(urllib.parse.urlsplit(d['url']).query).get('file') or [''])[0]
            save(os.path.join(folder, os.path.basename(named) or f'{id_}.{d.get("extension", "bin")}'), data)
        page, credit = f'https://ambientcg.com/a/{id_}', 'ambientCG'
    log = os.path.join(out, 'SOURCES.json')
    book = json.load(open(log)) if os.path.exists(log) else {}
    book[id_] = {'from': credit, 'page': page, 'license': 'CC0 1.0', 'license_url': 'https://creativecommons.org/publicdomain/zero/1.0/', 'resolution': res,
                 'date': datetime.date.today().isoformat(), 'files': {f: hashlib.sha256(open(os.path.join(folder, f), 'rb').read()).hexdigest()[:16] for f in sorted(os.listdir(folder))}}
    if authors: book[id_]['authors'] = authors
    with open(log, 'w') as f: json.dump(book, f, indent=2)
    print(f'Saved to {folder}. License CC0 (credit optional): noted in {log}')
    return folder


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='do', required=True)
    for c in ('search', 'hdri'):
        s = sub.add_parser(c); s.add_argument('words'); s.add_argument('--limit', type=int, default=12)
    g = sub.add_parser('get'); g.add_argument('site', choices=('polyhaven', 'ambientcg')); g.add_argument('id')
    g.add_argument('--res', default='2k', type=str.lower); g.add_argument('--format', default='jpg'); g.add_argument('--out', default='textures')
    a = ap.parse_args()
    if a.do == 'get': get(a.site, a.id, a.res, a.format, a.out)
    else: search(a.words, 'textures' if a.do == 'search' else 'hdris', a.limit)
