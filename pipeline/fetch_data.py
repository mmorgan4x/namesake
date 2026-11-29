"""Download the raw inputs for build.py into pipeline/raw/.

1. US Social Security baby names. Tries the official SSA zip first (has the newest year);
   falls back to the copy in the hadley/babynames R package (data through 2017).
2. CMU Pronouncing Dictionary (syllables, stress, rhymes).

Usage: python pipeline/fetch_data.py
"""
import csv, io, os, sys, urllib.request, zipfile

RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'raw')
os.makedirs(RAW, exist_ok=True)
SSA = 'https://www.ssa.gov/oact/babynames/names.zip'
HADLEY = 'https://raw.githubusercontent.com/hadley/babynames/master/data/babynames.rda'
CMU = 'https://raw.githubusercontent.com/cmusphinx/cmudict/master/cmudict.dict'
UA = {'User-Agent': 'namesake-data-fetch'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()

def write_csv(rows):
    out = os.path.join(RAW, 'babynames.csv')
    with open(out, 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['year', 'sex', 'name', 'n']); w.writerows(rows)
    print(f'wrote {out} ({len(rows):,} rows)')

def from_ssa():
    z = zipfile.ZipFile(io.BytesIO(get(SSA)))
    rows = []
    for f in sorted(z.namelist()):
        if not (f.startswith('yob') and f.endswith('.txt')): continue
        year = int(f[3:7])
        for line in z.read(f).decode().splitlines():
            name, sex, n = line.strip().split(',')
            rows.append((year, sex, name, int(n)))
    return rows

def from_hadley():
    import pyreadr  # pip install pyreadr
    path = os.path.join(RAW, 'babynames.rda')
    open(path, 'wb').write(get(HADLEY))
    df = list(pyreadr.read_r(path).values())[0]
    return [(int(r.year), r.sex, r.name, int(r.n)) for r in df.itertuples()]

try:
    rows = from_ssa(); print('names: SSA official data')
except Exception as e:
    print(f'SSA download failed ({e}); using hadley/babynames copy', file=sys.stderr)
    rows = from_hadley()
write_csv(rows)
open(os.path.join(RAW, 'cmudict.dict'), 'wb').write(get(CMU)); print('wrote cmudict.dict')
