"""Download air-quality data from the OpenAQ v3 API (key in env OPENAQ_API_KEY).

  locations OUT.csv                      every OpenAQ location in India with its sensors
  hours SENSORS.csv FROM TO OUT.csv.gz   hourly values for the listed sensor ids
  days  SENSORS.csv FROM TO OUT.csv.gz   daily (UTC) values for the listed sensor ids

FROM/TO are ISO dates (UTC). SENSORS.csv needs a column sensor_id. Requests are paced to stay
under the free tier's limits (60 a minute, 2,000 an hour) and retried on errors.
"""
import csv, gzip, json, os, sys, time, urllib.error, urllib.parse, urllib.request

KEY = os.environ.get('OPENAQ_API_KEY') or sys.exit('OPENAQ_API_KEY is not set')
BASE = 'https://api.openaq.org/v3/'
_calls = []
STATS = {'404': 0}

def get(path, **q):
    url = BASE + path + '?' + urllib.parse.urlencode(q)
    for attempt in range(4):
        now = time.time()
        _calls[:] = [t for t in _calls if now - t < 3600]
        if len(_calls) >= 1900:                       # hourly cap
            time.sleep(3600 - (now - _calls[0]) + 1)
        recent = [t for t in _calls if now - t < 60]
        if len(recent) >= 55: time.sleep(60 - (now - recent[0]) + 0.5)
        _calls.append(time.time())
        try:
            req = urllib.request.Request(url, headers={'X-API-Key': KEY, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                STATS['404'] += 1; return {'results': []}
            if e.code in (401, 403): sys.exit(f'HTTP {e.code}: the OPENAQ_API_KEY secret is missing or not accepted')
            wait = 65 if e.code == 429 else 5 * (attempt + 1)
            print(f'HTTP {e.code} on {path}; retry in {wait}s', flush=True); time.sleep(wait)
        except Exception as e:
            print(f'{e!r} on {path}; retry', flush=True); time.sleep(5 * (attempt + 1))
    raise RuntimeError('giving up on ' + url)

def locations(out):
    rows, page = [], 1
    while True:
        res = get('locations', iso='IN', limit=1000, page=page)['results']
        for r in res:
            for s in r.get('sensors', []):
                rows.append(dict(location_id=r['id'], name=r['name'], locality=r.get('locality'),
                    provider=(r.get('provider') or {}).get('name'), owner=(r.get('owner') or {}).get('name'),
                    is_monitor=r.get('isMonitor'), is_mobile=r.get('isMobile'),
                    lat=(r.get('coordinates') or {}).get('latitude'), lon=(r.get('coordinates') or {}).get('longitude'),
                    first=(r.get('datetimeFirst') or {}).get('utc'), last=(r.get('datetimeLast') or {}).get('utc'),
                    sensor_id=s['id'], parameter=s['parameter']['name'], units=s['parameter']['units']))
        print('locations page', page, len(res), flush=True)
        if len(res) < 1000: break
        page += 1
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)

def series(kind, sensors, d0, d1, out):
    ids = [r['sensor_id'] for r in csv.DictReader(open(sensors))]
    with gzip.open(out, 'wt', newline='') as f:
        w = csv.writer(f); w.writerow(['sensor_id', 'from_utc', 'to_utc', 'value', 'observed', 'expected'])
        for i, sid in enumerate(ids):
            page = 1
            while True:
                try:
                    res = get(f'sensors/{sid}/{kind}', datetime_from=d0, datetime_to=d1, limit=1000, page=page)['results']
                except RuntimeError as e:          # one bad sensor should not stop the run
                    print('skipped sensor', sid, e, flush=True); break
                for r in res:
                    p, c = r.get('period') or {}, r.get('coverage') or {}
                    w.writerow([sid, (p.get('datetimeFrom') or {}).get('utc'), (p.get('datetimeTo') or {}).get('utc'),
                                r.get('value'), c.get('observedCount'), c.get('expectedCount')])
                if len(res) < 1000: break
                page += 1
            if i % 25 == 0: print(f'{kind}: {i + 1}/{len(ids)} sensors', flush=True); f.flush()

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'locations': locations(sys.argv[2])
    else: series(mode, *sys.argv[2:6])
