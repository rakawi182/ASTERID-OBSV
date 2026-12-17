#!/usr/bin/env python3
"""Pisah/gabung data yang sering berubah: ASTERID.html <-> data_live.js.
Dipakai oleh update_asterid_data.py dan build_asterid_full.py (letakkan satu folder).
Pakai langsung:  python3 split_asterid.py ASTERID_utuh.html folder_keluaran"""
import sys, os, re, json, zlib, base64

D_FULL = r'const D=JSON\.parse\(__zt\("([A-Za-z0-9+/=]+)",(\d+)\)\);'
D_SLIM = (r'const D=Object\.assign\(JSON\.parse\(__zt\("([A-Za-z0-9+/=]+)",(\d+)\)\),\{c04:ASTERID_LIVE\.c04,pr:ASTERID_LIVE\.pr,'
          r'eop:JSON\.parse\(__zt\(ASTERID_LIVE\.eop,ASTERID_LIVE\.n\)\)\}\);')
TAG = ('<script src="data_live.js"></script>\n'
       '<script>if(!window.ASTERID_LIVE)document.body.insertAdjacentHTML("afterbegin",'
       '\'<p style="position:relative;z-index:99999;background:#900;color:#fff;padding:12px">data_live.js tidak termuat.</p>\');'
       'else addEventListener("DOMContentLoaded",function(){var e=document.getElementById("eopEdge");if(e)e.textContent=ASTERID_LIVE.edge})</script>\n')

def is_slim(s):
    return 'ASTERID_LIVE.ntd' in s

def sub1(s, pattern, repl, what, flags=re.M):
    s, n = re.subn(pattern, repl if callable(repl) else (lambda m: repl), s, flags=flags)
    if n != 1:
        sys.exit(f'GAGAL: {what} ditemukan {n} kali (harus 1); format ASTERID.html berubah.')
    return s

def find1(s, pattern, what):
    m = list(re.finditer(pattern, s, re.M))
    if len(m) != 1:
        sys.exit(f'GAGAL: {what} ditemukan {len(m)} kali (harus 1); format ASTERID.html berubah.')
    return m[0]

def unpack(b):
    return json.loads(zlib.decompress(base64.b64decode(b), -15))

def pack(obj):
    raw = json.dumps(obj, separators=(',', ':')).encode()
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    return base64.b64encode(c.compress(raw) + c.flush()).decode(), len(raw)

def split(full):
    """HTML utuh -> (HTML ramping, isi data_live.js)."""
    D = unpack(find1(full, D_FULL, 'blok D')[1])
    live = {'c04': D.pop('c04'), 'pr': D.pop('pr')}
    eop = D.pop('eop')
    live['end'] = int(eop[-1][0])
    live['eop'], live['n'] = pack(eop)
    live['ntd'] = json.loads(find1(full, r'^const NTD=(\{.*\});$', 'blok NTD')[1])
    live['fcn'] = int(find1(full, r'const FCN_T0=(\d+)', 'FCN_T0')[1])
    live['edge'] = find1(full, r'beyond MJD (\d+ \(\d{4}-\d\d-\d\d\)) the table edge is held', 'teks batas tabel')[1]
    live['cap'] = find1(full, r'(analysis 2024-01-01 to \d{4}-\d\d-\d\d(?:, then forecast \d{4}-\d\d-\d\d to \d{4}-\d\d-\d\d)?), each row labelled', 'keterangan ESMGFZ')[1]
    z, n = pack(D)
    h = sub1(full, D_FULL, 'const D=Object.assign(JSON.parse(__zt("%s",%d)),{c04:ASTERID_LIVE.c04,pr:ASTERID_LIVE.pr,'
             'eop:JSON.parse(__zt(ASTERID_LIVE.eop,ASTERID_LIVE.n))});' % (z, n), 'blok D')
    h = sub1(h, r'^const NTD=\{.*\};$', 'const NTD=ASTERID_LIVE.ntd;', 'blok NTD')
    h = sub1(h, r'const FCN_T0=\d+', 'const FCN_T0=ASTERID_LIVE.fcn', 'FCN_T0')
    h = sub1(h, r'last tabulated dX,dY \(MJD \d+\)', 'last tabulated dX,dY (MJD FCN_T0)', 'komentar FCN')
    h = sub1(h, r'beyond MJD \d+ \(\d{4}-\d\d-\d\d\) the table edge is held', 'beyond MJD <span id="eopEdge"></span> the table edge is held', 'teks batas tabel')
    h = sub1(h, re.escape(live['cap']) + ', each row labelled', "'+ASTERID_LIVE.cap+', each row labelled", 'keterangan ESMGFZ')
    h = sub1(h, r'ok=mj<=\d+;', 'ok=mj<=ASTERID_LIVE.end;', 'batas LED EOP')
    h = sub1(h, r"'BEYOND TABLE EDGE \(MJD \d+\) · values held'", "'BEYOND TABLE EDGE (MJD '+ASTERID_LIVE.end+') · values held'", 'teks LED EOP')
    h = sub1(h, r'(^const __zrun=.*\n</script>\n)', lambda m: m[1] + TAG, 'pemuat __zrun')
    js = 'window.ASTERID_LIVE=' + json.dumps(live, separators=(',', ':')) + ';\n'
    return h, js

def join(slim, js):
    """(HTML ramping, data_live.js) -> HTML utuh."""
    live = json.loads(js[js.index('=') + 1:].strip().rstrip(';'))
    m = find1(slim, D_SLIM, 'blok D ramping')
    D = unpack(m[1])
    D.update(eop=unpack(live['eop']), c04=live['c04'], pr=live['pr'])
    z, n = pack(D)
    h = sub1(slim, D_SLIM, 'const D=JSON.parse(__zt("%s",%d));' % (z, n), 'blok D ramping')
    h = sub1(h, r'^const NTD=ASTERID_LIVE\.ntd;$', 'const NTD=' + json.dumps(live['ntd'], separators=(',', ':')) + ';', 'NTD')
    h = sub1(h, r'const FCN_T0=ASTERID_LIVE\.fcn', 'const FCN_T0=%d' % live['fcn'], 'FCN_T0')
    h = sub1(h, r'\(MJD FCN_T0\)', '(MJD %d)' % live['fcn'], 'komentar FCN')
    h = sub1(h, r'<span id="eopEdge"></span>', live['edge'], 'teks batas tabel')
    h = sub1(h, re.escape("'+ASTERID_LIVE.cap+'"), live['cap'], 'keterangan ESMGFZ')
    h = sub1(h, r'ok=mj<=ASTERID_LIVE\.end;', 'ok=mj<=%d;' % live['end'], 'batas LED EOP')
    h = sub1(h, re.escape("(MJD '+ASTERID_LIVE.end+')"), '(MJD %d)' % live['end'], 'teks LED EOP')
    return sub1(h, re.escape(TAG), '', 'tag data_live.js')

def read(path):
    """Baca ASTERID.html; bila ramping, gabungkan dengan data_live.js di folder yang sama."""
    s = open(path, encoding='utf-8').read()
    if not is_slim(s):
        return s
    return join(s, open(os.path.join(os.path.dirname(os.path.abspath(path)), 'data_live.js'), encoding='utf-8').read())

def write(full, path):
    h, js = split(full)
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    for p, text in ((path, h), (os.path.join(folder, 'data_live.js'), js)):
        open(p, 'w', encoding='utf-8', newline='').write(text)
        print(f'{p}: {len(text.encode())/2**20:.2f} MiB')

if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    write(read(sys.argv[1]), os.path.join(sys.argv[2], 'ASTERID.html'))
