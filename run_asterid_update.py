#!/usr/bin/env python3
# Memperbarui EOP IERS (C04 + Bulletin A) dan ESMGFZ. Jalan langsung di Pydroid3 (tombol Run).
#
#   run_asterid_update.py            -> menulis folder hasil/
#   run_asterid_update.py --dry-run  -> hanya laporan, tidak menulis apa pun
#
# Folder DIR berisi: ASTERID.html, data_live.js (bila sudah dipisah), sw.js, update_asterid_data.py,
# split_asterid.py, dan berkas data baru. Berkas yang dipilih otomatis:
#   - C04 dan Bulletin A: berkas terbaru menurut waktu ubah
#   - ESMGFZ analisis   : *_<tahun>_pointsubset.csv
#   - ESMGFZ prakiraan  : *_<tahun>_<hari>F_pointsubset.csv (nomor hari tertinggi)
# hasil/ hanya berisi berkas yang berubah (versi di sw.js dinaikkan otomatis). Unggah isinya,
# lalu salin ke DIR supaya update berikutnya berangkat dari data itu.
import os, re, sys, glob, shutil, subprocess, time

DIR = os.environ.get("ASTERID_DIR", "/storage/emulated/0/Download/ASTERID_PRIME/update")
IN, OUT, UPD = "ASTERID.html", "hasil", "update_asterid_data.py"
DRY = "--dry-run" in sys.argv[1:]

def die(msg):
    print("ERROR:", msg); sys.exit(1)

if not os.path.isdir(DIR):
    here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
    if os.path.isfile(os.path.join(here, UPD)):
        DIR = here
    else:
        die("folder %s tidak ada" % DIR)
os.chdir(DIR)
print("Folder:", DIR)

if not os.path.isfile(UPD): die("%s tidak ada di %s" % (UPD, DIR))
for f in ("split_asterid.py", "sw.js"):
    if not os.path.isfile(f): die("%s tidak ada di %s" % (f, DIR))
if not os.path.isfile(IN):   die("%s tidak ada di %s" % (IN, DIR))
with open(UPD, encoding="utf-8", errors="replace") as f:
    if "--ntal-fc" not in f.read():
        die("%s versi lama (tanpa --ntal-fc); ganti dengan yang baru" % UPD)

def natkey(s):  # urut versi, setara sort -V
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]

def last_by_name(pattern, rx=None):
    L = [f for f in glob.glob(pattern) if os.path.isfile(f) and (rx is None or re.fullmatch(rx, f))]
    return max(L, key=natkey) if L else ""

def last_by_time(pattern):
    L = [f for f in glob.glob(pattern) if os.path.isfile(f)]
    return max(L, key=os.path.getmtime) if L else ""

args, used = [], []
c04 = last_by_time("EOP_*_C04_*.txt")
bul = last_by_time("bulletina-*.txt")
if c04: args += ["--c04", c04]; used.append("C04        : " + c04)
else:   print("PERINGATAN: berkas C04 tidak ditemukan, EOP C04 dilewati")
if bul: args += ["--bulletin", bul]; used.append("Bulletin A : " + bul)
else:   print("PERINGATAN: Bulletin A tidak ditemukan, dilewati")

for K in ("NTAL", "NTOL", "HYDL", "SLEL"):
    k = K.lower()
    an = last_by_name("ESMGFZ_%s_cm_v*_pointsubset.csv" % K,
                      r"ESMGFZ_%s_cm_v.*_[0-9]{4}_pointsubset\.csv" % K)
    fc = last_by_name("ESMGFZ_%s_cm_v*F_pointsubset.csv" % K,
                      r"ESMGFZ_%s_cm_v.*_[0-9]{4}_[0-9]{3}F_pointsubset\.csv" % K)
    if an: args += ["--" + k, an]; used.append("%s analisis : %s" % (K, an))
    else:  print("PERINGATAN: %s analisis tidak ditemukan, dilewati" % K)
    if fc: args += ["--%s-fc" % k, fc]; used.append("%s prakiraan: %s" % (K, fc))
    else:  print("PERINGATAN: %s prakiraan tidak ditemukan, tanpa prakiraan" % K)

if not args: die("tidak ada berkas data yang ditemukan di %s" % DIR)

print("Berkas yang dipakai:")
for u in used: print("  " + u)

if not DRY:
    shutil.rmtree(OUT, ignore_errors=True)
cmd = [sys.executable, UPD, IN, "--out", os.path.join(OUT, IN), "--split", "--start", "1962-01-01"] + args
if DRY: cmd.append("--dry-run")
print("\nMenjalankan:", " ".join(cmd), "\n")
r = subprocess.run(cmd)
if r.returncode != 0: die("updater gagal (kode %d)" % r.returncode)
if DRY:
    print("\nSelesai (dry-run, tidak ada yang ditulis)."); sys.exit(0)

def read(p):
    return open(p, "rb").read() if os.path.isfile(p) else None

sw = open("sw.js", encoding="utf-8").read()
stamp = time.strftime("%Y%m%d%H%M")
changed = []
for name, var in ((IN, "APP_VERSION"), ("data_live.js", "LIVE_VERSION")):
    new = os.path.join(OUT, name)
    if read(new) == read(name):
        os.remove(new)
        continue
    sw, n = re.subn(r"const %s = '[^']*'" % var, "const %s = '%s'" % (var, stamp), sw)
    if n != 1: die("%s tidak ditemukan di sw.js; pakai sw.js yang baru" % var)
    changed.append(name)

if changed:
    open(os.path.join(OUT, "sw.js"), "w", encoding="utf-8", newline="").write(sw)
    print("\nUnggah dari %s: %s" % (os.path.join(DIR, OUT), ", ".join(changed + ["sw.js"])))
else:
    print("\nTidak ada perubahan; tidak perlu mengunggah apa pun.")
