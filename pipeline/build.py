import pandas as pd, json, re, math, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'pipeline', 'raw')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tags import ORIGIN, STYLE, NICKNAMES

df = pd.read_csv(os.path.join(RAW, 'babynames.csv'))
df = df[df.year >= 1900]
LAST = int(df.year.max())          # latest year in the data
NOW = LAST // 10 * 10              # current (possibly partial) decade
PREV = NOW - 20                    # comparison decade for trends
df['d'] = (df.year // 10 * 10).astype(int)

# --- selection
recent = df[df.year >= LAST - 9].groupby('name').n.sum()
dec_tot = df.groupby(['name', 'd']).n.sum().unstack(fill_value=0)
sel = set(recent[recent >= 2000].index) | set(dec_tot.max(axis=1)[dec_tot.max(axis=1) >= 15000].index)

# --- births per year (both sexes) for per-million normalisation
year_tot = df.groupby('year').n.sum()
dec_births = df.groupby('d').n.sum()
decades = list(range(1900, NOW + 1, 10))

# per name: female share (weighted to recent use when available)
by_sex = df.groupby(['name', 'sex']).n.sum().unstack(fill_value=0)
by_sex_recent = df[df.year >= LAST - 27].groupby(['name', 'sex']).n.sum().unstack(fill_value=0)

# current rank: last three years combined, within dominant sex
cur = df[df.year >= LAST - 2].groupby(['name', 'sex']).n.sum().reset_index()
ranks = {}
for sx in 'FM':
    c = cur[cur.sex == sx].sort_values('n', ascending=False).reset_index(drop=True)
    for i, r in c.iterrows():
        ranks[(r['name'], sx)] = i + 1

# --- CMU pronunciations
cmu = {}
for line in open(os.path.join(RAW, 'cmudict.dict'), encoding='utf-8', errors='ignore'):
    parts = line.split('#')[0].split()
    if not parts: continue
    w = parts[0]
    if '(' in w: continue
    cmu[w] = parts[1:]

VOW = re.compile(r'[AEIOU][A-Z]\d')
HARD = {'K', 'G', 'T', 'D', 'P', 'B', 'CH', 'JH', 'Z', 'ZH'}
SOFT = {'L', 'M', 'N', 'R', 'Y', 'W', 'V', 'F', 'S', 'SH', 'TH', 'DH', 'HH', 'NG'}

def heuristic_syl(n):
    s = n.lower()
    groups = re.findall(r'[aeiouy]+', s)
    c = len(groups)
    if s.endswith('e') and not s.endswith(('le', 'ee', 'ie', 'ye')) and c > 1: c -= 1
    for pat in ['ia', 'io', 'ea', 'eo', 'ua', 'iu', 'yah', 'iah', 'ya']:
        if pat in s and pat not in ('ea',): pass
    c += len(re.findall(r'(?<=[^aeiou])i[ao]', s)) + len(re.findall(r'ia$|ea$|eo|ua', s)) * 0
    c += len(re.findall(r'[^aeiou]ia', s))  # Olivia, Sophia: i-a split
    return max(1, c)

def phon(name):
    p = cmu.get(name.lower())
    return p

def hard_soft_letters(n):
    s = n.lower()
    hard = len(re.findall(r'[kgtdpbxzq]|ch|j|c(?![eiy])', s))
    return hard

ORIG = {}
for o, names in ORIGIN.items():
    for n in names: ORIG.setdefault(n, set()).add(o)
STY = {}
for o, names in STYLE.items():
    for n in names: STY.setdefault(n, set()).add(o)
NICK_OF = {}
for formal, nicks in NICKNAMES.items():
    for n in nicks.split(): NICK_OF.setdefault(n, set()).add(formal)

def spelling_key(n):
    s = n.lower().replace('ch', '1').replace('sh', '2')
    for a, b in [('ph', 'f'), ('ck', 'k'), ('c', 'k'), ('y', 'i'), ('ie', 'i'), ('ee', 'i'), ('ey', 'i'),
                 ('kh', 'k'), ('th', 't'), ('ah$', 'a'), ('h$', ''), ('x', 'ks'), ('z', 's'), ('qu', 'kw'),
                 ('ei', 'i'), ('ae', 'a'), ('ai', 'a'), ('ou', 'u'), ('oo', 'u')]:
        s = re.sub(a, b, s)
    s = re.sub(r'(.)\1+', r'\1', s)
    s = re.sub(r'e$', '', s) if len(s) > 3 else s
    return s

def end_bucket(n):
    s = n.lower()
    if s.endswith(('son', 'sen')): return 'son'
    if s.endswith(('er', 'ar', 'or', 'ur')) and not s.endswith('ior'): return 'er'
    if re.search(r'(ie|y|ee|ey|i)$', s): return 'ee'
    if re.search(r'(elle|ella|el|ell)$', s): return 'el'
    if re.search(r'(ah|a)$', s): return 'a'
    if s.endswith(('lyn', 'lynn', 'line', 'leen', 'lin')): return 'lyn'
    if s.endswith(('den', 'don', 'ton', 'ten', 'tin', 'ston')): return 'den'
    if s.endswith(('n', 'ne')): return 'n'
    if s.endswith('o'): return 'o'
    if s.endswith(('s', 'x', 'z', 'se')): return 's'
    if s.endswith('e'): return 'e'
    return 'hard'

def stress(p):
    if not p: return None
    st = ''.join(ph[-1] for ph in p if VOW.match(ph))
    return st.replace('2', '0')

# --- how the name looks written down
ASC, DESC = set('bdfhklt'), set('gjpqy')          # lowercase letters that rise / hang below the line
ROUND = set('abcdegopqsu')                        # bowl-shaped letters
DIAG = set('kvwxyz')                              # letters built from diagonals
CAP_CURVED, CAP_POINTED = set('BCDGJOPQRSU'), set('AKMNVWXYZ')
VOWELS = set('aeiou')

def look_tags(n):
    rest = n[1:].lower()
    low = n.lower()
    # shape looks at the lowercase letters only; the capital has its own tag
    diag = sum(c in DIAG for c in rest)
    roundshare = sum(c in ROUND for c in rest) / max(1, len(rest))
    if diag >= 2 or (diag and len(rest) <= 3): shape = 'pointed'       # Ava, Wyatt, Zoey
    elif diag == 0 and roundshare >= 0.5: shape = 'curvy'              # Aurora, Penelope
    elif diag == 0 and roundshare < 0.35: shape = 'straight'           # Lillian, Hilith
    else: shape = 'mixed'
    asc, desc = sum(c in ASC for c in rest), sum(c in DESC for c in rest)
    height = 'flat' if asc + desc == 0 else 'both' if asc and desc else 'tall' if asc else 'hanging'
    cap = 'curved' if n[0] in CAP_CURVED else 'pointed' if n[0] in CAP_POINTED else 'straight'
    vs = sum(c in VOWELS or (c == 'y' and i > 0) for i, c in enumerate(low)) / len(low)
    vowels = 'airy' if vs >= 0.55 else 'dense' if vs <= 0.3 else 'balanced'
    repeat = 'yes' if re.search(r'(.)\1', low) or (len(low) > 2 and low == low[::-1]) else 'no'   # Emma, Anna, Ava
    return {'shape': shape, 'height': height, 'cap': cap, 'vowels': vowels, 'repeat': repeat}

def era_of(series):
    pk = max(decades, key=lambda d: series[d])
    if pk < 1930: return 'e1900'
    if pk < 1960: return 'e1930'
    if pk < 1990: return 'e1960'
    if pk < 2010: return 'e1990'
    return 'e2010'  # 2010s or later: 'peaking now'

out = []
for name in sorted(sel):
    if len(name) < 2: continue
    pm = {d: (dec_tot.loc[name, d] / dec_births[d] * 1e6 if d in dec_tot.columns else 0) for d in decades}
    f = by_sex.loc[name].get('F', 0); m = by_sex.loc[name].get('M', 0)
    if name in by_sex_recent.index and by_sex_recent.loc[name].sum() > 500:
        f = by_sex_recent.loc[name].get('F', 0); m = by_sex_recent.loc[name].get('M', 0)
    fp = f / (f + m)
    sx = 'F' if fp >= 0.5 else 'M'
    rank = ranks.get((name, sx))
    p = phon(name)
    syl = len([x for x in p if VOW.match(x)]) if p else heuristic_syl(name)
    st = stress(p)
    hard = sum(1 for x in p if x in HARD) if p else hard_soft_letters(name)
    # last-sound key for rhyme detection
    if p:
        vi = [i for i, x in enumerate(p) if VOW.match(x)]
        rhyme = ' '.join(re.sub(r'\d', '', x) for x in p[vi[-1]:]) if vi else None
        if len(vi) >= 2:
            rhyme2 = ' '.join(re.sub(r'\d', '', x) for x in p[vi[-2]:])
        else:
            rhyme2 = ' '.join(re.sub(r'\d', '', x) for x in p)
    else:
        rhyme = name.lower()[-3:]; rhyme2 = name.lower()[-4:]
    # trend
    now = pm[NOW]; prev = pm[PREV] if pm[PREV] else 0.01; peak = max(pm.values())
    past_peak_dec = max(decades, key=lambda d: pm[d])
    if now > prev * 3: trend = 'rising'
    elif now > prev * 1.3: trend = 'up'
    elif now > prev * 0.7: trend = 'steady'
    elif now > prev * 0.3: trend = 'down'
    else: trend = 'fading'
    trough = min(pm[d] for d in (1960, 1970, 1980))
    revival = past_peak_dec < 1950 and trough < peak * 0.35 and now > trough * 2 and now > 30
    if rank is None or rank > 1000: tier = 'rare'
    elif rank <= 25: tier = 'top25'
    elif rank <= 100: tier = 'top100'
    elif rank <= 300: tier = 'top300'
    else: tier = 'top1000'
    ln = len(name)
    tags = {
        'gender': 'girl' if fp >= .9 else 'boy' if fp <= .1 else 'unisex',
        'syl': str(min(syl, 4)),
        'len': '3-4' if ln <= 4 else '5' if ln == 5 else '6' if ln == 6 else '7' if ln == 7 else '8+',
        'end': end_bucket(name),
        'start': 'vowel' if name[0] in 'AEIOU' else name[0],
        'texture': 'soft' if hard == 0 else 'balanced' if hard == 1 else 'crisp',
        'stress': ('first' if st.index('1') == 0 else 'later') if st and '1' in st and syl > 1 else 'one' if syl == 1 else 'first',
        'pop': tier,
        'era': era_of(pm),
        'trend': 'revival' if revival else trend,
    }
    sp = []
    if re.search(r'[yY]', name[1:-1]) and re.search(r'[aeiou]', name.lower()): sp.append('y-for-i')
    if re.search(r'[xzkq]', name.lower()): sp.append('xzkq')
    if re.search(r'(.)\1', name.lower()): sp.append('double')
    o = sorted(ORIG.get(name, []))
    s = sorted(STY.get(name, []))
    if name.endswith(('son', 'ton', 'ley', 'er', 'den', 'don')) and name not in ('Jennifer',): s.append('surname')
    nick = sorted(set(NICKNAMES.get(name, '').split()))
    out.append({
        'n': name, 'fp': round(fp, 2), 'r': rank, 'syl': syl,
        'pm': [round(pm[d], 1) for d in decades],
        't': tags, 'o': o, 's': s, 'sp': sp,
        'nk': nick, 'of': sorted(NICK_OF.get(name, [])),
        'ph': ' '.join(re.sub(r'\d', '', x) for x in p) if p else None,
        'rh': rhyme, 'rh2': rhyme2, 'sk': spelling_key(name),
        'tot': int(f + m),
    })

# --- families: same pronunciation, or same spelling key; also nickname links
parent = {x['n']: x['n'] for x in out}
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b):
    if a in parent and b in parent: parent[find(a)] = find(b)
from collections import defaultdict
bykey = defaultdict(list)
for x in out:
    if x['ph']: bykey['p:' + x['ph']].append(x['n'])
    bykey['s:' + x['sk']].append(x['n'])
fpof = {x['n']: x['fp'] for x in out}
for k, v in bykey.items():
    for a in v[1:]:
        if abs(fpof[a] - fpof[v[0]]) <= .5: union(v[0], a)
def ed(a, b):
    dp = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        prev, dp[0] = dp[0], i
        for j in range(1, len(b) + 1):
            cur = dp[j]
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + (a[i - 1] != b[j - 1]))
            prev = cur
    return dp[-1]
withp = [x for x in out if x['ph']]
pairs = []
byfirst = defaultdict(list)
for x in withp: byfirst[x['ph'].split()[0]].append(x)
for grp in byfirst.values():
    for i, a in enumerate(grp):
        pa = a['ph'].split()
        if len(pa) < 5: continue
        for b2 in grp[i + 1:]:
            pb = b2['ph'].split()
            if len(pb) < 5 or abs(len(pa) - len(pb)) > 1 or abs(a['fp'] - b2['fp']) > .5: continue
            if pa[:2] == pb[:2] and ed(pa, pb) <= 1:
                va = [re.sub(r'\d','',x) for x in pa if VOW.match(x)]; vb = [re.sub(r'\d','',x) for x in pb if VOW.match(x)]
                ca = [x for x in pa if not VOW.match(x)]; cb = [x for x in pb if not VOW.match(x)]
                # only merge when the consonant skeleton is identical (Katherine/Kathryn, Ella/Ellie stay apart if vowels differ at the end)
                if ca == cb or (ca == [c for c in cb] ) or set(['ER','R']) & (set(pa) ^ set(pb)):
                    if va[-1:] == vb[-1:] or ca == cb and len(va) == len(vb): pairs.append((a['n'], b2['n']))
# merge edit-distance pairs without chaining: only if neither side already has a pair partner in another family
famsize = defaultdict(int)
for x in out: famsize[find(x['n'])] += 1
done = set()
for a, c in pairs:
    if a in done or c in done: continue
    union(a, c); done.add(a); done.add(c)
fams = defaultdict(list)
for x in out: fams[find(x['n'])].append(x)
for members in fams.values():
    members.sort(key=lambda z: -z['tot'])
    fid = members[0]['n']
    for i, z in enumerate(members):
        z['f'] = fid
        if i > 0 and len(members) > 1: z['sp'].append('alt-spelling')
for x in out:
    x['t']['spell'] = 'alt' if 'alt-spelling' in x['sp'] else 'unusual' if 'y-for-i' in x['sp'] else 'classic'
    x['t']['nick'] = 'has-nick' if x['nk'] else 'is-nick' if x['of'] else 'none'
    x['t'].update(look_tags(x['n']))
    del x['sk']; del x['tot']

print(len(out), 'names,', len(fams), 'families', file=sys.stderr)
import collections
print(collections.Counter(len(o['o']) > 0 for o in out), collections.Counter(len(o['s']) > 0 for o in out), file=sys.stderr)
with open(os.path.join(ROOT, 'web', 'meta.json'), 'w') as fh:
    json.dump({'firstYear': 1900, 'lastYear': LAST, 'count': len(out)}, fh)
with open(os.path.join(ROOT, 'web', 'names.json'), 'w') as fh:
    fh.write('[\n' + ',\n'.join(json.dumps(x, separators=(',', ':')) for x in out) + '\n]\n')
