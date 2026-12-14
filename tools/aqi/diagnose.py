"""One-off check of what OpenAQ now returns for Delhi's R K Puram station (location 17)."""
import sys, csv
sys.path.insert(0, 'tools/aqi')
import openaq_fetch as oq
loc = oq.get('locations/17')['results'][0]
print('SENSORS NOW:', [(s['id'], s['parameter']['name'], s['parameter']['units']) for s in loc['sensors']])
mine = [r for r in csv.DictReader(open('tools/aqi/stations.csv')) if r['location_id'] == '17']
print('SENSORS IN stations.csv:', [(r['sensor_id'], r['parameter'], r['units']) for r in mine])
for r in mine:
    res = oq.get(f"sensors/{r['sensor_id']}/hours", datetime_from='2026-12-08T00:00:00Z', limit=1000)['results']
    vals = [(x['period']['datetimeFrom']['utc'][:13], x['value'], (x.get('parameter') or {}).get('units')) for x in res]
    print('SENSOR', r['sensor_id'], r['parameter'], 'n', len(vals), 'first', vals[:2], 'around 10 Dec', [v for v in vals if v[0][:10] in ('2026-12-10',)][::4], 'last', vals[-3:])
