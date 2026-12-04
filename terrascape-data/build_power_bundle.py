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

def plants(group):
    e=get('https://zenodo.org/records/7427088/files/Indicator.values-tables-2022-11-07-Zenodo.v2.xlsx?download=1',RAW/'ellenberg.xlsx')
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
    ellenberg_meta={'rows':len(records),'sha256':prepare.sha(e),'sheet':'Tab-IVs-Tichy-et-al2023','licence':'CC BY 4.0'}
    if group=='ellenberg': return {'ellenberg':ellenberg_meta}
    w=get('https://sftp.kew.org/pub/data-repositories/WCVP/wcvp_dwca.zip',RAW/'wcvp.zip')
    with zipfile.ZipFile(w) as z:
        eml=[p for p in z.namelist() if p.rsplit('/',1)[-1].lower()=='eml.xml']
        if not eml: raise ValueError('WCVP source licence metadata missing')
        metadata=z.read(eml[0]).decode('utf-8')
        # The registered GBIF edition and the direct Kew edition have different licence versions.
        # Retain the archive metadata and use its explicit licence, not a guessed one.
        import re, html
        metadata=html.unescape(metadata)
        licences=set(re.findall(r'creativecommons\.org/licenses/by/(3\.0|4\.0)',metadata,re.I))
        licences.update(re.findall(r'CC BY (3\.0|4\.0)',metadata,re.I))
        licences.update(re.findall(r'Creative Commons Attribution (3\.0|4\.0)',metadata,re.I))
        if not licences or re.search(r'creativecommons\.org/licenses/by-(?:nc|nd|sa)',metadata,re.I):
            raise ValueError('Unconfirmed or incompatible WCVP licence: '+metadata[:5000])
        licence='CC BY '+('3.0' if '3.0' in licences else '4.0')
    return {'ellenberg':ellenberg_meta,'wcvp':{'sha256':prepare.sha(w),'licence':licence,**prepare.wcvp(w,names)}}

def weather():
    meta={}
    for name,loc in prepare.CONFIG['locations'].items():
        rows=[]; sources=[]
        for year in range(2020,2025):
            query=urllib.parse.urlencode(dict(parameters=','.join(PARAMS),community='SB',longitude=loc['longitude'],latitude=loc['latitude'],start=f'{year}0101',end=f'{year}1231',format='JSON',**{'time-standard':'UTC'}))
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

def package(name,paths,manifest,notice):
    out=ROOT/'bundles'/f'{name}.zip'
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for path in paths:
            z.write(path,path.name)
        z.writestr('manifest.json',json.dumps(manifest,indent=2))
        z.writestr('DATA-LICENSES.md',notice)
    print(out)

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--group',choices=['ellenberg','wcvp','plants','weather','all'],default='all')
    args=parser.parse_args()
    date=datetime.now(timezone.utc).isoformat()
    attribution=(ROOT/'POWER-DATA-LICENSES.md').read_text(encoding='utf-8')
    sections={section.splitlines()[0]:section for section in attribution.split('## ')[1:]}
    def notice(key): return '# Data attribution\n\n## '+sections[key]+'\n'
    if args.group in ('ellenberg','wcvp','plants','all'):
        plant_meta=plants(args.group)
        p=DATA/'plants'
        if args.group!='wcvp': package('ellenberg-europe',[p/'ellenberg.csv'],{'created_utc':date,**plant_meta['ellenberg']},notice('Ellenberg'))
        if args.group!='ellenberg': package('wcvp-europe-matched',sorted(p.glob('wcvp_*')),{'created_utc':date,'selection':'Matched to Ellenberg taxa; associated accepted names and distributions','ellenberg_source':'https://doi.org/10.5281/zenodo.7427088',**plant_meta['wcvp']},notice('WCVP').replace('CC BY 4.0',plant_meta['wcvp']['licence']).replace('/by/4.0/','/by/'+plant_meta['wcvp']['licence'].split()[-1]+'/'))
    if args.group in ('weather','all'):
        weather_meta=weather()
        package('nasa-power-europe-2020-2024',sorted((DATA/'weather').glob('*.csv'))+[ROOT/'regions.json'],{'created_utc':date,'coverage':prepare.CONFIG,'weather_source':'NASA POWER (not ERA5-Land)','weather':weather_meta},notice('NASA POWER'))

if __name__=='__main__': main()
