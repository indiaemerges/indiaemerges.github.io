"""India's National Air Quality Index (CPCB, 2014) computed from pollutant concentrations.

Sub-index for each pollutant by linear interpolation between CPCB breakpoints. PM2.5, PM10,
NO2, SO2 and NH3 use 24-hour averages; CO and O3 use the highest 8-hour average in the day.
A station's AQI is the highest sub-index, reported only if at least three pollutants are
available and one of them is PM2.5 or PM10. Each pollutant needs at least 16 hours of data
in the 24. CPCB's city AQI is the average of its stations' AQIs.
Concentrations in µg/m³, except CO in mg/m³.
"""
import numpy as np

IDX = [0, 50, 100, 200, 300, 400, 500]
BP = {  # concentration breakpoints matching IDX; the last one closes the Severe band
    'pm25': [0, 30, 60, 90, 120, 250, 380],
    'pm10': [0, 50, 100, 250, 350, 430, 510],
    'no2':  [0, 40, 80, 180, 280, 400, 520],
    'so2':  [0, 40, 80, 380, 800, 1600, 2400],
    'co':   [0, 1, 2, 10, 17, 34, 51],
    'o3':   [0, 50, 100, 168, 208, 748, 1000],
    'nh3':  [0, 200, 400, 800, 1200, 1800, 2400],
}
BANDS = [(50, 'Good'), (100, 'Satisfactory'), (200, 'Moderate'), (300, 'Poor'), (400, 'Very Poor'), (10**9, 'Severe')]

def band(v):
    return next(b for lim, b in BANDS if v <= lim)

def to_cpcb_units(param, value, units):
    """CPCB's stations report gases in µg/m³ and CO in mg/m³. Until 10 December 2026 OpenAQ labelled
    many CPCB sensors 'ppb' while passing CPCB's own numbers through (CO medians near 1, i.e. mg/m³),
    so values were used as reported. On 10 December OpenAQ relabelled these sensors µg/m³ and now
    serves CO in µg/m³ (1,000 times CPCB's mg/m³), for past hours too. So CO is converted using the
    units OpenAQ sends with each reading, with a guard: no CO reading in mg/m³ is ever above 100.
    Only a genuine ppm ozone sensor needs converting otherwise."""
    u = (units or '').lower().replace('µ', 'u')
    if param == 'co' and value is not None and (u in ('ug/m3', 'ug/m³') or value > 100):
        return value / 1000
    if param == 'o3' and u == 'ppm':
        return value * 1963
    return value

def sub_index(param, c):
    c = np.asarray(c, float)
    return np.clip(np.interp(c, BP[param], IDX), 0, 500)


def window_value(param, s):
    """One pollutant's value for a 24-hour window of hourly concentrations (pandas Series with an
    hourly DatetimeIndex, CPCB units). Hours more than three times the window's median (and above
    20) are treated as spikes and dropped, which brings the result closer to CPCB's own numbers.
    Returns None when fewer than 16 hours remain."""
    s = s.dropna()
    s = s[s >= 0]
    if len(s):
        med = s.median()
        s = s[~((s > 3 * med) & (s > 20))]
    if len(s) < 16:
        return None
    if param in ('co', 'o3'):
        r = s.resample('1h').mean().rolling(8, min_periods=6).mean().max()
        return None if r != r else float(r)
    return float(s.mean())


def station_aqi(values):
    """values: {param: concentration}. Returns (aqi, prominent params) or (None, None)."""
    v = {p: c for p, c in values.items() if c is not None}
    if len(v) < 3 or not ({'pm25', 'pm10'} & v.keys()):
        return None, None
    si = {p: float(sub_index(p, c)) for p, c in v.items()}
    top = max(si.values())
    return top, sorted(p for p, x in si.items() if x == top)
