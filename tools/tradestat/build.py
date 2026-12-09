import pandas as pd
SECTIONS=[(1,5,'I','Animals & animal products'),(6,14,'II','Vegetable products'),(15,15,'III','Fats & oils'),(16,24,'IV','Food, drinks & tobacco'),
 (25,27,'V','Minerals & fuels'),(28,38,'VI','Chemicals & pharma'),(39,40,'VII','Plastics & rubber'),(41,43,'VIII','Leather & furskins'),
 (44,46,'IX','Wood & wood products'),(47,49,'X','Paper & pulp'),(50,63,'XI','Textiles & apparel'),(64,67,'XII','Footwear & headgear'),
 (68,70,'XIII','Stone, ceramics & glass'),(71,71,'XIV','Gems, jewellery & precious metals'),(72,83,'XV','Base metals'),
 (84,85,'XVI','Machinery & electronics'),(86,89,'XVII','Vehicles, aircraft & ships'),(90,92,'XVIII','Instruments, clocks & music'),
 (93,93,'XIX','Arms & ammunition'),(94,96,'XX','Miscellaneous manufactures'),(97,97,'XXI','Art & antiques'),(98,99,'—','Special & unclassified')]
def sec(h):
    h=int(h)
    for a,b,n,t in SECTIONS:
        if a<=h<=b: return n,t
d=pd.read_csv('long_raw.csv',dtype={'hs2':str})
d=d[~((d.fy=='2024-2025')&(d.src_query==2025))].copy()
d['fy']=d.fy.str.replace('-20','-',regex=False)   # 2017-2018 -> 2017-18
w=d.pivot_table(index=['fy','flow','hs2'],columns='unit',values='value',aggfunc='first').reset_index()
desc=d[d.hs2!='TOTAL'].sort_values('src_query').groupby('hs2').desc.last()
tot=w[w.hs2=='TOTAL'].drop(columns='hs2');ch=w[w.hs2!='TOTAL'].copy()
ch['description']=ch.hs2.map(desc).str.rstrip('.').str.strip()
ch[['section','section_name']]=ch.hs2.apply(lambda h:pd.Series(sec(h)))
ch=ch[['fy','flow','hs2','description','section','section_name','usd_mn','inr_cr']].sort_values(['fy','flow','hs2'])
ch.to_csv('out/tradestat_hs2.csv',index=False)
tot=tot[['fy','flow','usd_mn','inr_cr']].sort_values(['fy','flow']);tot.to_csv('out/tradestat_totals.csv',index=False)
# wide convenience: exports, imports, balance in USD
t=ch.pivot_table(index=['hs2','description','section','section_name'],columns=['flow','fy'],values='usd_mn').round(2)
print(ch.shape,tot.shape);print(tot.to_string(index=False))
