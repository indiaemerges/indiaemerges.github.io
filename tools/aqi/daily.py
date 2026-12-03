"""Daily update from CPCB's AQI bulletin, and the dashboard's daily and history files.

Fetches every bulletin after the last date in data/cpcb/ (one CSV per year, every city in the
bulletin; CPCB publishes it around 4-5 pm IST), parses it, appends the rows, and writes:
  air-quality/data/daily.json       latest bulletin and the last 400 days per city
  air-quality/data/history.json     every day since May 2015 per city (AQI only)
"""
import datetime as dt, io, json, re, sys, tempfile, time
from pathlib import Path
import pandas as pd, requests

sys.path.insert(0, str(Path(__file__).parent))
from cpcb_bulletin import parse
from naqi import band

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
YEARS = HERE / 'data' / 'cpcb'
CITIES = HERE / 'cities.csv'
URLS = ['https://oldwebsite.cpcb.gov.in/upload/Downloads/AQI_Bulletin_{}.pdf',
        'https://cpcb.gov.in/upload/Downloads/AQI_Bulletin_{}.pdf']
ALIASES = {  # spellings used in some bulletins -> name used here
    'bangalore': 'Bengaluru', 'bangaluru': 'Bengaluru', 'ahmadabad': 'Ahmedabad', 'gurgaon': 'Gurugram',
    'coimbtore': 'Coimbatore', 'mysore': 'Mysuru', 'allahabad': 'Prayagraj', 'vishakhapatnam': 'Visakhapatnam',
    'thiruvanthapuram': 'Thiruvananthapuram', 'trivandrum': 'Thiruvananthapuram', 'asanol': 'Asansol',
    'manglore': 'Mangalore', 'kurushketra': 'Kurukshetra', 'medikeri': 'Madikeri', 'kalaburgi': 'Kalaburagi',
    'tiruppur': 'Tirupur', 'aurangabadmaharashtra': 'Aurangabad (Maharashtra)', 'aurangabadbihar': 'Aurangabad (Bihar)',
}
key = lambda s: re.sub(r'[^a-z]', '', s.lower())


def canon(names):
    """Map every spelling to one name: aliases first, then the most common spelling of the same
    letters (bulletins switch case and spacing, e.g. 'Navi mumbai' / 'Navi Mumbai')."""
    s = pd.Series(names)
    k = s.map(key)
    best = s.groupby(k).agg(lambda x: x.value_counts().index[0])
    return s.map(lambda n: ALIASES.get(key(n), best[key(n)]))


def fetch(day):
    name = day.strftime('%Y%m%d')
    for u in URLS:
        try:
            r = requests.get(u.format(name), timeout=60)
            if r.status_code == 200 and r.content[:4] == b'%PDF':
                with tempfile.NamedTemporaryFile(suffix=f'_{name}.pdf') as f:
                    f.write(r.content); f.flush()
                    return parse(f.name)
        except requests.RequestException as e:
            print('error', u.format(name), e)
    return None


def load():
    return pd.concat([pd.read_csv(f) for f in sorted(YEARS.glob('*.csv'))])


def update():
    d = load()
    last = pd.Timestamp(d.date.max())
    today = pd.Timestamp(dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).normalize()
    new = []
    for day in pd.date_range(last + pd.Timedelta(days=1), today):
        rows = fetch(day)
        print(day.date(), 'rows' if rows else 'no bulletin', len(rows or []))
        if rows: new += rows
    if new:
        d = pd.concat([d, pd.DataFrame(new)])
    d['city'] = canon(d.city)
    d = d.drop_duplicates(['date', 'city'], keep='last').sort_values(['date', 'city'])
    for c in ('stations', 'stations_total'): d[c] = d[c].astype('Int64')
    if new:   # rewrite only the years that changed
        for y in sorted({r['date'][:4] for r in new}):
            d[d.date.str[:4] == y].to_csv(YEARS / f'{y}.csv', index=False)
    return d


def outputs(d):
    cities = pd.read_csv(CITIES)
    c = d[d.city.isin(cities.city)].copy()
    out = ROOT / 'air-quality' / 'data'; out.mkdir(parents=True, exist_ok=True)
    days = pd.date_range(c.date.min(), c.date.max())
    idx = {x.strftime('%Y-%m-%d'): i for i, x in enumerate(days)}
    hist = {}
    for city, g in c.groupby('city'):
        a = [None] * len(days)
        for dd, v in zip(g.date, g.aqi): a[idx[dd]] = int(v)
        hist[city] = a
    (out / 'history.json').write_text(json.dumps(dict(start=days[0].strftime('%Y-%m-%d'), cities=hist), separators=(',', ':')))
    latest = c.date.max()
    recent = c[pd.to_datetime(c.date) > pd.Timestamp(latest) - pd.Timedelta(days=400)]
    rd = pd.date_range(recent.date.min(), latest); ri = {x.strftime('%Y-%m-%d'): i for i, x in enumerate(rd)}
    daily = {}
    for city, g in recent.groupby('city'):
        a, p = [None] * len(rd), [None] * len(rd)
        for dd, v, pol in zip(g.date, g.aqi, g.pollutant.fillna('')):
            a[ri[dd]] = int(v); p[ri[dd]] = pol
        row = g[g.date == latest]
        daily[city] = dict(aqi=a, pollutant=p,
                           stations=None if row.empty or pd.isna(row.stations.iloc[0]) else int(row.stations.iloc[0]),
                           stations_total=None if row.empty or pd.isna(row.stations_total.iloc[0]) else int(row.stations_total.iloc[0]))
    meta = {r.city: dict(state=r.state, lat=r.lat, lon=r.lon) for r in cities.itertuples()}
    (out / 'daily.json').write_text(json.dumps(dict(latest=latest, meta=meta, start=rd[0].strftime('%Y-%m-%d'), cities=daily), separators=(',', ':')))
    print('latest bulletin', latest, 'cities', len(daily))


if __name__ == '__main__':
    outputs(update())
