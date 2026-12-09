import re,html,glob,pandas as pd
rows=[]
def num(x):
    x=html.unescape(re.sub('<[^>]+>','',x)).strip().replace(',','')
    return float(x) if x not in ('','-') else None
for f in sorted(glob.glob('raw/*.html')):
    flow,year,rep=f[4:-5].split('_')
    s=open(f).read();t=s[s.find('<table id="example1"'):];t=t[:t.find('</table>')]
    hd=[html.unescape(re.sub('<[^>]+>','',h)).strip() for h in re.findall(r'<th[^>]*>(.*?)</th>',t,re.S)]
    yrs=[re.sub(r'\s','',h) for h in hd if re.match(r'\d{4}\s*-\s*\d{4}',h)]
    body=t[t.find('<tbody'):t.find('</tbody>')]
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>',body,re.S):
        td=re.findall(r'<td[^>]*>(.*?)</td>',tr,re.S)
        if len(td)<8:continue
        hs=html.unescape(re.sub('<[^>]+>','',td[1])).strip();desc=html.unescape(re.sub('<[^>]+>','',td[2])).strip()
        for y,v in [(yrs[0],num(td[3])),(yrs[1],num(td[5]))]:
            rows.append(dict(flow=flow,unit='usd_mn' if rep=='2' else 'inr_cr',fy=y,hs2=hs,desc=desc,value=v,src_query=year))
    # totals
    tf=s[s.find('<tfoot'):s.find('</tfoot>')] if '<tfoot' in s else ''
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>',tf,re.S):
        c=[html.unescape(re.sub('<[^>]+>','',x)).strip() for x in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>',tr,re.S)]
        if c and c[0].lower().startswith("india"):
            rows.append(dict(flow=flow,unit='usd_mn' if rep=='2' else 'inr_cr',fy=yrs[0],hs2='TOTAL',desc="India's total",value=num(c[1]),src_query=year))
            rows.append(dict(flow=flow,unit='usd_mn' if rep=='2' else 'inr_cr',fy=yrs[1],hs2='TOTAL',desc="India's total",value=num(c[3] if len(c)>4 else c[2]),src_query=year))
d=pd.DataFrame(rows);d.to_csv('long_raw.csv',index=False);print(d.shape);print(d.groupby(['flow','unit','src_query']).size())
print(d[d.hs2=='TOTAL'])
