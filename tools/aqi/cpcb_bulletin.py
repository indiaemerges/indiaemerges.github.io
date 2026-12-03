"""Parse CPCB daily AQI bulletins (AQI_Bulletin_YYYYMMDD.pdf) into city-day rows.

Each bulletin lists every city with a continuous monitor: AQI value (24-hour average at 4 pm),
prominent pollutant and number of stations. The table layout has changed several times since
2015, so columns are found by their header names on each page rather than by position.
The AQI category is derived from the value with CPCB's bands, so it is always consistent.
"""
import re, sys
from pathlib import Path
import pdfplumber

BANDS = [(50, 'Good'), (100, 'Satisfactory'), (200, 'Moderate'), (300, 'Poor'), (400, 'Very Poor'), (10**9, 'Severe')]
def band(v): return next(b for lim, b in BANDS if v <= lim)

def clean_city(s):
    s = re.sub(r'\s+', ' ', (s or '').replace('\n', ' ')).strip()
    s = re.sub(r'[*#+]+', '', s).replace('_', ' ').strip()
    return s

def pollutants(cell):
    """'PM , NO2, PM\\n10 2.5' -> 'PM10, NO2, PM2.5' (subscripts are printed on the next line)."""
    if not cell: return ''
    lines = [l for l in cell.split('\n') if l.strip()]
    names = [n.strip() for n in lines[0].split(',') if n.strip()]
    subs = ' '.join(lines[1:]).split()
    out = []
    for n in names:
        u = n.upper()
        if u == 'OZONE': u = 'O3'
        if u in ('PM', 'O', 'NO', 'SO', 'NH') and subs: u += subs.pop(0)
        out.append(u.replace(' ', ''))
    return ', '.join(out)

def cut_footnote(cell):
    """Some bulletins run a page footnote ('* AQI is not calculated for ...') into the last row's cells."""
    if not cell: return cell
    out = []
    for line in cell.split('\n'):
        if line.lstrip().startswith('*') or ' not calculated' in line or 'bulletin' in line.lower(): break
        out.append(line)
    return '\n'.join(out)

def find_cols(row):
    m = {}
    for i, c in enumerate(row):
        c = (c or '').lower().replace('\n', ' ')
        if 'city' in c and 'city' not in m: m['city'] = i
        elif 'index' in c or 'value' in c: m.setdefault('aqi', i)
        elif 'pollutant' in c: m.setdefault('pol', i)
        elif 'station' in c: m.setdefault('st', i)
    return m if {'city', 'aqi'} <= m.keys() else None

def parse(path):
    date = re.search(r'(\d{8})', Path(path).name).group(1)
    date = f'{date[:4]}-{date[4:6]}-{date[6:]}'
    rows, cols = [], None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for t in page.extract_tables():
                for r in t:
                    c = find_cols(r)
                    if c: cols = c; continue
                    if not cols: continue
                    get = lambda k: cut_footnote(r[cols[k]] if k in cols and cols[k] < len(r) else None)
                    city, v = clean_city(get('city')), (get('aqi') or '').strip()
                    if not city or not re.fullmatch(r'\d{1,3}', v): continue
                    st = (get('st') or '').replace('\n', '').strip()
                    m = re.match(r'(\d+)\s*/\s*(\d+)', st)
                    rows.append(dict(date=date, city=city, aqi=int(v), band=band(int(v)),
                                     pollutant=pollutants(get('pol')),
                                     stations=int(m.group(1)) if m else (int(st) if st.isdigit() else None),
                                     stations_total=int(m.group(2)) if m else None))
    return rows

if __name__ == '__main__':
    import csv
    w = csv.DictWriter(sys.stdout, ['date', 'city', 'aqi', 'band', 'pollutant', 'stations', 'stations_total'])
    w.writeheader()
    for p in sys.argv[1:]: w.writerows(parse(p))
