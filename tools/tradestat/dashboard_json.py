"""Build trade/data/hs2.json for the trade dashboard from data/trade/tradestat_hs2.csv and tradestat_totals.csv."""
import json, pathlib, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
SHORT = {
 '01': 'Live animals', '02': 'Meat', '03': 'Fish & seafood', '04': 'Dairy, eggs & honey', '05': 'Other animal products',
 '06': 'Plants & flowers', '07': 'Vegetables & pulses', '08': 'Fruit & nuts', '09': 'Coffee, tea & spices', '10': 'Cereals',
 '11': 'Milling products', '12': 'Oilseeds', '13': 'Lac, gums & resins', '14': 'Plaiting materials', '15': 'Fats & oils',
 '16': 'Meat & fish preparations', '17': 'Sugar', '18': 'Cocoa', '19': 'Cereal preparations', '20': 'Fruit & veg preparations',
 '21': 'Misc food preparations', '22': 'Beverages & spirits', '23': 'Food residues & fodder', '24': 'Tobacco',
 '25': 'Salt, stone & cement', '26': 'Ores, slag & ash', '27': 'Mineral fuels & oils', '28': 'Inorganic chemicals',
 '29': 'Organic chemicals', '30': 'Pharmaceuticals', '31': 'Fertilisers', '32': 'Dyes, paints & inks', '33': 'Perfumes & cosmetics',
 '34': 'Soaps & waxes', '35': 'Starches, glues & enzymes', '36': 'Explosives', '37': 'Photographic goods', '38': 'Misc chemicals',
 '39': 'Plastics', '40': 'Rubber', '41': 'Hides & leather', '42': 'Leather goods & bags', '43': 'Furskins', '44': 'Wood',
 '45': 'Cork', '46': 'Basketware', '47': 'Wood pulp', '48': 'Paper & paperboard', '49': 'Printed matter', '50': 'Silk',
 '51': 'Wool', '52': 'Cotton', '53': 'Other plant fibres', '54': 'Man-made filaments', '55': 'Man-made staple fibres',
 '56': 'Wadding, felt & rope', '57': 'Carpets', '58': 'Special fabrics', '59': 'Coated & industrial textiles',
 '60': 'Knitted fabrics', '61': 'Knitted apparel', '62': 'Woven apparel', '63': 'Home textiles & rags', '64': 'Footwear',
 '65': 'Headgear', '66': 'Umbrellas', '67': 'Feathers, wigs & artificial flowers', '68': 'Stone & cement articles',
 '69': 'Ceramics', '70': 'Glass', '71': 'Gems, jewellery & gold', '72': 'Iron & steel', '73': 'Iron & steel articles',
 '74': 'Copper', '75': 'Nickel', '76': 'Aluminium', '78': 'Lead', '79': 'Zinc', '80': 'Tin', '81': 'Other base metals',
 '82': 'Tools & cutlery', '83': 'Misc base-metal articles', '84': 'Machinery', '85': 'Electrical & electronics',
 '86': 'Railway equipment', '87': 'Vehicles & parts', '88': 'Aircraft & spacecraft', '89': 'Ships & boats',
 '90': 'Optical & medical gear', '91': 'Clocks & watches', '92': 'Musical instruments', '93': 'Arms & ammunition',
 '94': 'Furniture & lighting', '95': 'Toys & sports goods', '96': 'Misc manufactures', '97': 'Art & antiques',
 '98': 'Project goods & special uses', '99': 'Miscellaneous goods'}

d = pd.read_csv(ROOT / 'data/trade/tradestat_hs2.csv', dtype={'hs2': str})
t = pd.read_csv(ROOT / 'data/trade/tradestat_totals.csv')
years = sorted(d.fy.unique())
secs = d.drop_duplicates('section')[['section', 'section_name']].values.tolist()
chap = d.drop_duplicates('hs2').sort_values('hs2')
assert set(chap.hs2) == set(SHORT), set(chap.hs2) ^ set(SHORT)


def series(hs, flow, unit):
    s = d[(d.hs2 == hs) & (d.flow == flow)].set_index('fy')[unit]
    return [None if pd.isna(s.get(y)) else round(float(s[y]), 2) for y in years]


out = {'source': 'Department of Commerce, TradeStat EIDB (annual), commodity-wise, 2-digit HS. '
                 'Fetched 9 Dec 2026; TradeStat data last updated 7 Aug 2026.',
       'years': years, 'sections': secs,
       'total': {f'{f}_{u}': [round(float(t[(t.fy == y) & (t.flow == f)][u].iloc[0]), 2) for y in years]
                 for f in ('export', 'import') for u in ('usd_mn', 'inr_cr')},
       'chapters': [{'hs': r.hs2, 'name': SHORT[r.hs2], 'full': r.description, 'sec': r.section,
                     'x': series(r.hs2, 'export', 'usd_mn'), 'm': series(r.hs2, 'import', 'usd_mn'),
                     'xr': series(r.hs2, 'export', 'inr_cr'), 'mr': series(r.hs2, 'import', 'inr_cr')}
                    for r in chap.itertuples()]}
p = ROOT / 'trade/data/hs2.json'
p.write_text(json.dumps(out, separators=(',', ':'), ensure_ascii=False))
print(p, p.stat().st_size, 'bytes', len(out['chapters']), 'chapters', years[0], '-', years[-1])
