import re,subprocess,sys,html,json,time,pathlib
def get(flow,year,rep):
    url=f'https://tradestat.commerce.gov.in/eidb/commodity_wise_{flow}'
    subprocess.run(['curl','-s','-c','cj','-b','cj',url,'-o','f.html'],check=True)
    tok=re.search(r'name="_token" value="([^"]+)"',open('f.html').read()).group(1)
    out=f'raw/{flow}_{year}_{rep}.html'
    subprocess.run(['curl','-s','-c','cj','-b','cj','-X','POST',url,'--data-urlencode',f'_token={tok}',*(['--data-urlencode','comType=all','--data-urlencode',f'EidbYearCwe={year}','--data-urlencode',f'Eidb_ReportCwe={rep}','--data-urlencode','EidbComLevelCwe=2'] if flow=='export' else
        ['--data-urlencode','commodityType=all','--data-urlencode',f'Eidb_YearCwi={year}','--data-urlencode',f'Eidb_ReportCwi={rep}','--data-urlencode','Eidb_ComLevelCwi=2']),'-o',out],check=True)
    return out
pathlib.Path('raw').mkdir(exist_ok=True)
if __name__=='__main__':
    print(get(sys.argv[1],sys.argv[2],sys.argv[3]))
