"""Build the offline bundle from public sources; no CDS account required."""
import csv, hashlib, json, shutil, time, urllib.parse, urllib.request, zipfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from openpyxl import load_workbook
import prepare

ROOT=Path(__file__).resolve().parent
RAW=ROOT/'raw'
RAW.mkdir(exist_ok=True)
DATA=ROOT/'data'
PARAMS=['T2M','T2MDEW','RH2M','PRECTOTCORR','ALLSKY_SFC_SW_DWN','WS10M','WD10M','PS']

def get(url,path):
    if path.exists(): return path
    for attempt in range(3):
        try:
            tmp=path.with_suffix('.partial')
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'TerraScape research data bundle'}),timeout=180) as src,tmp.open('wb') as dst:
                shutil.copyfileobj(src,dst)
            tmp.replace(path)
            return path
        except Exception:
            if attempt==2: raise
            time.sleep(5*(attempt+1))

def plants():
    e=get('https://zenodo.org/records/7427088/files/Indicator.values-tables-2022-11-07-Zenodo.v2.xlsx?download=1',RAW/'ellenberg.xlsx')
    w=get('https://sftp.kew.org/pub/data-repositories/WCVP/wcvp_dwca.zip',RAW/'wcvp.zip')
    wb=load_workbook(e,read_only=True,data_only=True)
    rows=wb['Tab-IVs-Tichy-et-al2023'].values
    top=next(rows); sub=next(rows)
    fields=[str(b or a or f'column_{i+1}') if i<2 else str(a or b or f'column_{i+1}') for i,(a,b) in enumerate(zip(top,sub))]
    if fields[1]!='Taxon' or len(set(fields))!=len(fields): raise ValueError(f'Unexpected workbook headers {fields}')
    records=[r for r in rows if r[1] and str(r[1]).strip()]
    if len(records)<5000: raise ValueError('Insufficient plant records')
    prepare.write(DATA/'plants'/'ellenberg.csv',fields,records)
    names={prepare.normal(r[1]) for r in records}
    wb.close()
    with zipfile.ZipFile(w) as z:
        eml=[p for p in z.namelist() if p.rsplit('/',1)[-1].lower()=='eml.xml']
        if not eml: raise ValueError('WCVP source licence metadata missing')
        metadata=z.read(eml[0]).decode('utf-8')
        if not ('creativecommons.org/licenses/by/4.0' in metadata or 'CC BY 4.0' in metadata or 'Creative Commons Attribution 4.0' in metadata):
            raise ValueError('WCVP source licence not confirmed as CC BY 4.0; inspect EML before distributing')
    return {'ellenberg':{'rows':len(records),'sha256':prepare.sha(e),'sheet':'Tab-IVs-Tichy-et-al2023','licence':'CC BY 4.0'},'wcvp':{'sha256':prepare.sha(w),'licence':'CC BY 4.0',**prepare.wcvp(w,names)}}

def weather():
    meta={}
    for name,loc in prepare.CONFIG['locations'].items():
        rows=[]; sources=[]
        for year in range(2020,2025):
            query=urllib.parse.urlencode(dict(parameters=','.join(PARAMS),community='RE',longitude=loc['longitude'],latitude=loc['latitude'],start=f'{year}0101',end=f'{year}1231',format='JSON',**{'time-standard':'UTC'}))
            url='https://power.larc.nasa.gov/api/temporal/hourly/point?'+query
            path=get(url,RAW/f'power-{name}-{year}.json')
            obj=json.loads(path.read_text(encoding='utf-8'))
            series=obj['properties']['parameter']
            start=datetime(year,1,1); end=datetime(year+1,1,1)
            keys=[(start+timedelta(hours=i)).strftime('%Y%m%d%H') for i in range(int((end-start).total_seconds()/3600))]
            if any(set(series[p])!=set(keys) for p in PARAMS): raise ValueError(f'Incomplete hourly coverage {name} {year}')
            fill=obj.get('header',{}).get('fill_value',-999)
            for k in keys:
                vals=[series[p][k] for p in PARAMS]
                rows.append([datetime.strptime(k,'%Y%m%d%H').isoformat()+'Z']+['' if v==fill else v for v in vals])
            sources.append({'url':url,'sha256':prepare.sha(path),'header':obj.get('header'),'parameters':obj.get('parameters'),'geometry':obj.get('geometry')})
            time.sleep(1)
        if len(rows)!=43848: raise ValueError('Unexpected number of hours')
        prepare.write(DATA/'weather'/f'{name}.csv',['time_utc']+PARAMS,rows)
        meta[name]={'rows':len(rows),'sources':sources,'missing_values':{p:sum(r[i+1]=='' for r in rows) for i,p in enumerate(PARAMS)}}
    return meta

def main():
    if DATA.exists(): shutil.rmtree(DATA)
    manifest={'created_utc':datetime.now(timezone.utc).isoformat(),'coverage':prepare.CONFIG,**plants(),'weather_source':'NASA POWER (not ERA5-Land)','weather':weather()}
    (DATA/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    shutil.copyfile(ROOT/'regions.json',DATA/'regions.json')
    shutil.copyfile(ROOT/'POWER-DATA-LICENSES.md',DATA/'DATA-LICENSES.md')
    with zipfile.ZipFile(ROOT/'terrascape-bundled-data.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(DATA.rglob('*')):
            if p.is_file(): z.write(p,p.relative_to(DATA))
    print('Bundle created. Review manifest for missing values and units.')

if __name__=='__main__': main()
