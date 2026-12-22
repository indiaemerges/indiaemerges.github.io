"""India's exports and imports by HS chapter since 1988, for the trade dashboard's "Since 1988" view.

Primary source: DGCI&S TradeStat, 2017-18 onwards (data/trade/tradestat_hs2.csv). TradeStat starts there, so 1988 to 2016
come from UN Comtrade, as India reports them (years are a mix of calendar and financial years; see Comtrade's metadata).
Values are US$ million as published; shares are calculated from them.

  python tools/tradestat/since_1988.py fetch   # UN Comtrade public API -> data/trade/comtrade/{export,import}_YEAR.json (skips files it has)
  python tools/tradestat/since_1988.py         # -> data/trade/hs2_since_1988.csv and trade/data/hs2_since_1988.json
"""
import csv, json, pathlib, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
CT = ROOT / 'data/trade/comtrade'
YEARS = range(1988, 2026)      # 2017 onwards only to compare with TradeStat
FLOW = {'export': 'X', 'import': 'M'}
GROUPS = [['tex', 'Textiles, clothing & leather'], ['food', 'Farm & food'], ['gem', 'Gems, jewellery & gold'], ['met', 'Metals & minerals'],
          ['oth', 'Other'], ['chem', 'Chemicals, pharma & plastics'], ['fuel', 'Fuels'], ['eng', 'Machinery, electronics & vehicles']]


def group(hs):
    h = int(hs)
    if 41 <= h <= 43 or 50 <= h <= 67: return 'tex'
    if h <= 24: return 'food'
    if h == 71: return 'gem'
    if h == 27: return 'fuel'
    if 28 <= h <= 40: return 'chem'
    if h in (25, 26) or 68 <= h <= 70 or 72 <= h <= 83: return 'met'
    if 84 <= h <= 92: return 'eng'
    return 'oth'


def fetch():
    CT.mkdir(parents=True, exist_ok=True)
    for flow, code in FLOW.items():
        for y in YEARS:
            p = CT / f'{flow}_{y}.json'
            if p.exists(): continue
            got = {}
            for cmd in ('AG2', 'TOTAL'):
                u = ('https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=699&partnerCode=0&partner2Code=0&customsCode=C00&motCode=0'
                     f'&period={y}&cmdCode={cmd}&flowCode={code}')
                for k in range(8):
                    try:
                        got[cmd] = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'indiaemerges-data/1.0'}), timeout=60))['data']
                        break
                    except Exception: time.sleep(4 * (k + 1))
                else: raise SystemExit(f'{flow} {y}: no answer from UN Comtrade')
            save(p, got['AG2'], got['TOTAL'])


def save(p, ag2, total):
    p.write_text(json.dumps({'total_usd': total[0]['primaryValue'], 'hs_edition': ag2[0]['classificationCode'],
                             'chapters': {r['cmdCode']: r['primaryValue'] for r in ag2}}, separators=(',', ':')))


def build():
    ts, tot = {}, {}
    for r in csv.DictReader(open(ROOT / 'data/trade/tradestat_hs2.csv')):
        ts.setdefault((r['flow'], r['fy']), {})[r['hs2']] = float(r['usd_mn']) if r['usd_mn'] else None
    for r in csv.DictReader(open(ROOT / 'data/trade/tradestat_totals.csv')): tot[r['flow'], r['fy']] = float(r['usd_mn'])
    fys = sorted({k[1] for k in ts})
    dash = {c['hs']: c['name'] for c in json.loads((ROOT / 'trade/data/hs2.json').read_text())['chapters']}
    years = [str(y) for y in YEARS if y < int(fys[0][:4])] + fys
    out, rows, worst = {}, [], []
    for flow in FLOW:
        share = {}
        for y in years:
            if len(y) == 4:
                d = json.loads((CT / f'{flow}_{y}.json').read_text()); v = {h: x / 1e6 for h, x in d['chapters'].items()}; total = d['total_usd'] / 1e6; src = 'UN Comtrade'
            else: v, total, src = ts[flow, y], tot[flow, y], 'DGCI&S TradeStat'
            assert not set(v) - set(dash), set(v) - set(dash)
            s = sum(x or 0 for x in v.values())
            assert abs(s - total) < max(.1, total * 1e-6), (flow, y, s, total)      # chapters must add up to the published total
            for h in dash:
                x = v.get(h); share[h, y] = None if x is None else 100 * x / s
                rows.append([y, flow, h, dash[h], dict(GROUPS)[group(h)], '' if x is None else round(x, 6), '' if x is None else round(share[h, y], 6), src])
        for y in fys:       # how far the two sources differ where both cover a year
            d = json.loads((CT / f'{flow}_{y[:4]}.json').read_text())['chapters']; a, b = sum(d.values()), sum(x or 0 for x in ts[flow, y].values())
            worst += [(round(100 * ((ts[flow, y].get(h) or 0) / b - d.get(h, 0) / a), 2), flow, y, dash[h]) for h in dash]
        out[flow] = {h: [None if share[h, y] is None else round(share[h, y], 5) for y in years] for h in dash}
    with open(ROOT / 'data/trade/hs2_since_1988.csv', 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['year', 'flow', 'hs2', 'category', 'sector', 'usd_mn', 'share_pct', 'source']); w.writerows(rows)
    (ROOT / 'trade/data/hs2_since_1988.json').write_text(json.dumps(
        {'years': years, 'split': fys[0], 'groups': GROUPS, 'group_of': {h: group(h) for h in dash}, **out}, separators=(',', ':'), ensure_ascii=False))
    print('largest differences between sources, percentage points:')
    for w_ in sorted(worst, key=lambda t: -abs(t[0]))[:14]: print('  ', *w_)
    for flow in FLOW:
        print(flow, 'missing:', [(y, h) for h in dash for y in years if out[flow][h][years.index(y)] is None and h != '98'])
        for g, n in GROUPS: print(f'  {n:36}', [(y, round(sum(out[flow][h][years.index(y)] or 0 for h in dash if group(h) == g), 1)) for y in ('1988', '1995', '2000', '2005', '2010', '2016', '2020-21', '2025-26')])


if __name__ == '__main__': fetch() if sys.argv[1:] == ['fetch'] else build()
