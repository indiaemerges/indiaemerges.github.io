"""Hourly AQI estimate for each city from OpenAQ station data (CPCB monitors).

For every hour in the last 24 it computes each station's AQI over the 24 hours ending then
(CPCB's method, see naqi.py), averages the stations in a city, and scales the result by a
per-city factor that lines it up with CPCB's official 4 pm bulletin (median ratio over the last
30 days). It also records the unadjusted estimate at 4 pm IST each day so the factor can be
kept up to date, and the city's hourly mean PM2.5.

  python3 tools/aqi/hourly.py            (needs OPENAQ_API_KEY)
"""
import csv, datetime as dt, json, sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from naqi import to_cpcb_units, window_value, station_aqi
import openaq_fetch as oq

ROOT = Path(__file__).resolve().parents[2]
STATIONS = Path(__file__).parent / 'stations.csv'
RAW4 = Path(__file__).parent / 'data' / 'openaq_4pm.csv'          # unadjusted estimate at 4 pm IST
CPCB = Path(__file__).parent / 'data' / 'cpcb'                       # official bulletin, one CSV a year
OUT = ROOT / 'air-quality' / 'data' / 'hourly.json'
HOURS = 24


def fetch(sensors, since):
    rows = []
    for i, sid in enumerate(sensors.sensor_id):
        try:
            res = oq.get(f'sensors/{sid}/hours', datetime_from=since, limit=1000)['results']
        except RuntimeError as e:
            print('skipped sensor', sid, e, flush=True); continue
        if i < 2:   # diagnostics: what one sensor's answer looks like
            print('sample', sid, len(res), json.dumps(res[-1])[:600] if res else '(no results)', flush=True)
        for r in res:
            t = ((r.get('period') or {}).get('datetimeFrom') or {}).get('utc')
            if t is not None and r.get('value') is not None:
                rows.append((sid, t, r['value'], (r.get('parameter') or {}).get('units')))
        if i % 100 == 0: print(f'{i + 1}/{len(sensors)} sensors', flush=True)
    h = pd.DataFrame(rows, columns=['sensor_id', 't', 'value', 'units_now'])
    h['t'] = pd.to_datetime(h.t, utc=True)
    print(f"{h.sensor_id.nunique()} of {len(sensors)} sensors returned values; {oq.STATS['404']} answered 404;",
          'latest hour', h.t.max() if len(h) else None, flush=True)
    return h


def diagnose(sensors):
    """When no sensor returns values, show what OpenAQ now says about a few of our locations."""
    for lid in list(dict.fromkeys(sensors.location_id))[:3]:
        try:
            r = oq.get(f'locations/{lid}')['results']
        except RuntimeError as e:
            print('location', lid, e, flush=True); continue
        if not r:
            print('location', lid, 'not found', flush=True); continue
        r = r[0]
        print('location', lid, r.get('name'), 'last', (r.get('datetimeLast') or {}).get('utc'),
              'sensors', [x.get('id') for x in r.get('sensors', [])][:8], flush=True)


def city_series(h, sensors, ends):
    """Unadjusted city AQI for windows ending at each time in `ends` (the window is the 24
    hourly bins starting 24 hours before)."""
    h = h.merge(sensors[['sensor_id', 'location_id', 'city', 'parameter', 'units']], on='sensor_id')
    # units as OpenAQ sends them with each reading; stations.csv records what they were when it was made
    u = h.units_now.where(h.units_now.notna(), h.units)
    h['c'] = [to_cpcb_units(p, v, x) for p, v, x in zip(h.parameter, h.value, u)]
    out = {}
    for end in ends:
        w = h[(h.t >= end - pd.Timedelta(hours=24)) & (h.t < end)]
        st = {}
        for (loc, city), g in w.groupby(['location_id', 'city']):
            vals = {p: window_value(p, gg.set_index('t').c.sort_index()) for p, gg in g.groupby('parameter')}
            a, prom = station_aqi(vals)
            if a is not None: st.setdefault(city, []).append((a, prom))
        for city, lst in st.items():
            out[(city, end)] = (sum(a for a, _ in lst) / len(lst), len(lst))
    return out


POLS = ['pm25', 'pm10', 'no2', 'so2', 'co', 'o3']
CAP = {'pm25': 1500, 'pm10': 2000, 'no2': 2000, 'so2': 3000, 'co': 100, 'o3': 2000}   # higher readings are faults


def city_conc(h, sensors):
    """Hourly mean concentration of each pollutant across a city's stations, in CPCB units
    (µg/m³; CO in mg/m³). Returns {(city, parameter, hour start): value}."""
    g = h.merge(sensors[['sensor_id', 'city', 'parameter', 'units']], on='sensor_id')
    g = g[g.parameter.isin(POLS)]
    u = g.units_now.where(g.units_now.notna(), g.units)
    g = g.assign(c=[to_cpcb_units(p, v, x) for p, v, x in zip(g.parameter, g.value, u)])
    g = g[(g.c >= 0) & (g.c < g.parameter.map(CAP))]
    return g.groupby(['city', 'parameter', 't']).c.mean().to_dict()


def factors(today):
    """Per-city ratio CPCB / estimate, median over the last 30 bulletin days (needs 10)."""
    files = sorted(CPCB.glob('*.csv'))[-2:]
    if not (RAW4.exists() and files): return {}
    r = pd.read_csv(RAW4); c = pd.concat([pd.read_csv(f) for f in files])
    m = r.merge(c[['date', 'city', 'aqi']], on=['date', 'city'])
    m = m[pd.to_datetime(m.date) > pd.Timestamp(today) - pd.Timedelta(days=30)]
    f = (m.aqi / m.raw).groupby(m.city).agg(['median', 'size'])
    return {k: min(1.3, max(0.7, v['median'])) for k, v in f.iterrows() if v['size'] >= 10}


def main():
    sensors = pd.read_csv(STATIONS)
    # CPCB's stations report hours that run from :30 to :30 UTC (on the hour in IST), so windows end at :30 UTC
    now = (pd.Timestamp.now(tz='UTC') - pd.Timedelta(minutes=30)).floor('h') + pd.Timedelta(minutes=30)
    h = fetch(sensors, (now - pd.Timedelta(hours=50)).strftime('%Y-%m-%dT%H:%M:%SZ'))
    if h.empty or h.t.max() < now - pd.Timedelta(hours=HOURS):
        diagnose(sensors)
        print('OpenAQ returned no values for any sensor; keeping the previous hourly.json', flush=True)
        return
    ends = [now - pd.Timedelta(hours=k) for k in range(HOURS - 1, -1, -1)]
    # the 4 pm IST bulletin window ends at 10:30 UTC
    four = [e for e in ends if e.hour == 10]
    est = city_series(h, sensors, sorted(set(ends + four)))

    # record yesterday's/today's unadjusted 4 pm value for calibration
    if four:
        RAW4.parent.mkdir(exist_ok=True)
        old = pd.read_csv(RAW4) if RAW4.exists() else pd.DataFrame(columns=['date', 'city', 'raw', 'stations'])
        new = pd.DataFrame([dict(date=e.strftime('%Y-%m-%d'), city=c, raw=round(v[0], 1), stations=v[1])
                            for (c, e), v in est.items() if e in four])
        pd.concat([old, new]).drop_duplicates(['date', 'city'], keep='last').sort_values(['date', 'city']).to_csv(RAW4, index=False)

    f = factors(now.date())
    conc = city_conc(h, sensors)
    cities = {}
    for city in sorted(sensors.city.unique()):
        raw = [est.get((city, e)) for e in ends]
        k = f.get(city)
        cities[city] = dict(
            aqi=[None if r is None else round(r[0] * (k or 1)) for r in raw],
            raw=[None if r is None else round(r[0]) for r in raw],
            stations=[None if r is None else r[1] for r in raw],
            pm25=[None if conc.get((city, 'pm25', e - pd.Timedelta(hours=1))) is None else round(float(conc[(city, 'pm25', e - pd.Timedelta(hours=1))]), 1) for e in ends],
            conc={p: [None if conc.get((city, p, e - pd.Timedelta(hours=1))) is None else round(float(conc[(city, p, e - pd.Timedelta(hours=1))]), 2 if p == 'co' else 1)
                      for e in ends] for p in POLS},
            factor=None if k is None else round(k, 3))
    if not any(v is not None for c in cities.values() for v in c['aqi']):
        # e.g. after an OpenAQ outage, until 16 of the past 24 hours are back for some city
        print('no city has enough hours for an AQI; keeping the previous hourly.json', flush=True)
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dict(updated=now.strftime('%Y-%m-%dT%H:%MZ'),
        hours=[e.strftime('%Y-%m-%dT%H:%MZ') for e in ends], cities=cities), separators=(',', ':')))
    print('wrote', OUT, len(cities), 'cities; factors for', len(f))


if __name__ == '__main__':
    main()
