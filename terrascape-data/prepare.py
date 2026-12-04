"""Run on an internet-enabled machine before transferring data to the offline desktop."""
import argparse, csv, hashlib, io, json, shutil, zipfile, re
from pathlib import Path
from datetime import datetime, timedelta
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
CONFIG=json.loads((ROOT/'regions.json').read_text())

def sha(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def normal(name): return ' '.join(str(name or '').split()).casefold()

def write(path, fields, rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f); w.writerow(fields); w.writerows(rows)

def ellenberg(path,sheet,header,name_col):
    from openpyxl import load_workbook
    wb=load_workbook(path,read_only=True,data_only=True)
    if sheet is None:
        print('Workbook sheets:'); print('\n'.join(wb.sheetnames)); return None
    rows=wb[sheet].iter_rows(min_row=header,values_only=True)
    fields=list(next(rows)); last=max(i for i,v in enumerate(fields) if v is not None)+1
    fields=[str(v or f'column_{i+1}') for i,v in enumerate(fields[:last])]
    if name_col not in fields: raise ValueError(f'Name column not found. Available columns: {fields}')
    ix=fields.index(name_col)
    records=[r[:last] for r in rows if r[ix] is not None and str(r[ix]).strip()]
    if len(records)<5000: raise ValueError('Expected at least 5000 rows; check harmonised European sheet and header.')
    write(DATA/'plants'/'ellenberg.csv',fields,records)
    return {normal(r[ix]) for r in records},len(records)

def local(tag): return tag.rsplit('}',1)[-1]
def table(z, elem, prefix):
    files=next(e for e in elem if local(e.tag)=='files')
    loc=next(e.text for e in files if local(e.tag)=='location')
    path=prefix+loc
    fields={int(e.attrib['index']):re.split(r'[/#]',e.attrib['term'])[-1] for e in elem if local(e.tag)=='field' and 'index' in e.attrib}
    for e in elem:
        if local(e.tag) in ('id','coreid'): fields.setdefault(int(e.attrib['index']),local(e.tag))
    if not fields: raise ValueError('No indexed fields in archive')
    indexes=sorted(fields)
    delim=elem.attrib.get('fieldsTerminatedBy','\t').replace('\\t','\t')
    quote=elem.attrib.get('fieldsEnclosedBy','"')
    with z.open(path) as raw:
        reader=csv.reader(io.TextIOWrapper(raw,encoding=elem.attrib.get('encoding','UTF-8'),errors='strict',newline=''),delimiter=delim,quotechar=quote or None,quoting=csv.QUOTE_MINIMAL if quote else csv.QUOTE_NONE)
        for _ in range(int(elem.attrib.get('ignoreHeaderLines','0'))): next(reader,None)
        for row in reader:
            if row: yield {fields[i]:row[i] if i<len(row) else '' for i in indexes}

def wcvp(path,names):
    with zipfile.ZipFile(path) as z:
        meta=next(n for n in z.namelist() if n.rsplit('/',1)[-1]=='meta.xml')
        root=ET.fromstring(z.read(meta)); prefix=meta[:-len('meta.xml')]
        core=next(e for e in root if local(e.tag)=='core')
        def key(r): return r.get('taxonID') or r.get('id')
        def matches(r):
            canonical=normal(r.get('canonicalName'))
            simple=normal(' '.join(r.get(k,'') for k in ('genus','specificEpithet','infraspecificEpithet')))
            scientific=normal(r.get('scientificName'))
            auth=normal(r.get('scientificNameAuthorship'))
            stripped=scientific[:-len(auth)].strip() if auth and scientific.endswith(auth) else scientific
            return bool({canonical,simple,scientific,stripped} & names)
        selected=set(); accepted=set()
        for r in table(z,core,prefix):
            if matches(r):
                selected.add(key(r)); accepted.add(r.get('acceptedNameUsageID',''))
        selected.discard(''); selected.discard(None); accepted.discard('')
        keep=selected|accepted
        if not keep: raise ValueError('No WCVP matches; check Ellenberg name column and archive.')
        plants=[r for r in table(z,core,prefix) if key(r) in keep]
        fields=list(plants[0]); write(DATA/'plants'/'wcvp_taxa.csv',fields,([r.get(k,'') for k in fields] for r in plants))
        counts={'matched_ids':len(selected),'taxa_rows':len(plants),'distribution_rows':0}
        for ext in root:
            if local(ext.tag)!='extension' or not ext.attrib.get('rowType','').lower().endswith('distribution'): continue
            rows=table(z,ext,prefix)
            first=next(rows,None)
            if first is None: continue
            from itertools import chain
            fields=list(first)
            out=DATA/'plants'/'wcvp_distribution.csv'
            with out.open('w',encoding='utf-8',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader()
                for r in chain([first],rows):
                    if (r.get('coreid') or r.get('taxonID')) in keep:
                        writer.writerow(r); counts['distribution_rows']+=1
        if not counts['distribution_rows']: raise ValueError('No distribution records extracted. Check archive includes distribution extension.')
        for name in z.namelist():
            if name.rsplit('/',1)[-1].lower() in ('eml.xml','meta.xml'):
                (DATA/'plants'/('wcvp_'+name.rsplit('/',1)[-1])).write_bytes(z.read(name))
        return counts

def weather_download():
    import cdsapi
    target=ROOT/'raw'/'weather'; target.mkdir(parents=True,exist_ok=True)
    client=cdsapi.Client()
    variables=['2m_temperature','2m_dewpoint_temperature','total_precipitation','surface_solar_radiation_downwards','10m_u_component_of_wind','10m_v_component_of_wind','surface_pressure','volumetric_soil_water_layer_1','snow_depth']
    for name,location in CONFIG['locations'].items():
        out=target/f'{name}.csv'
        if out.exists(): continue
        all_rows={}
        for year in range(int(CONFIG['start'][:4]),int(CONFIG['end'][:4])+1):
            temp=target/f'{name}-{year}.download'
            if not temp.exists():
                partial=temp.with_suffix('.partial')
                client.retrieve('reanalysis-era5-land-timeseries',{'variable':variables,'location':location,'date':f'{year}-01-01/{year}-12-31','data_format':'csv'}).download(str(partial))
                partial.replace(temp)
            with zipfile.ZipFile(temp) if zipfile.is_zipfile(temp) else io.BytesIO(temp.read_bytes()) as archive:
                if isinstance(archive,zipfile.ZipFile):
                    payloads=[archive.read(p) for p in archive.namelist() if p.lower().endswith('.csv')]
                else: payloads=[archive.read()]
                if not payloads: raise ValueError(f'No CSV in {temp}')
                for payload in payloads:
                    reader=csv.DictReader(io.StringIO(payload.decode('utf-8-sig')))
                    col=next((x for x in reader.fieldnames or [] if x.lower() in ('time','valid_time','date','datetime','timestamp')),None)
                    if col is None: raise ValueError(f'No time column in {temp}: {reader.fieldnames}')
                    seen=set()
                    for row in reader:
                        t=datetime.fromisoformat(row.pop(col).replace('Z','+00:00'))
                        if t.tzinfo is not None and t.utcoffset()!=timedelta(0): raise ValueError('Expected UTC')
                        k=t.replace(tzinfo=None).isoformat()
                        if k in seen: raise ValueError(f'Duplicate timestamps in {temp}')
                        seen.add(k)
                        record=all_rows.setdefault(k,{})
                        for field,value in row.items():
                            if field in record and record[field]!=value: raise ValueError(f'Conflicting {field} at {k}')
                            record[field]=value
        expected={datetime(y,1,1)+timedelta(hours=h) for y in range(int(CONFIG['start'][:4]),int(CONFIG['end'][:4])+1) for h in range(int((datetime(y+1,1,1)-datetime(y,1,1)).total_seconds()/3600))}
        if set(all_rows)!={t.isoformat() for t in expected}: raise ValueError(f'Incomplete weather coverage for {name}')
        fields=sorted({f for r in all_rows.values() for f in r})
        if any(set(row)!=set(fields) for row in all_rows.values()): raise ValueError(f'Inconsistent weather columns for {name}')
        write(out,['time']+fields,([k]+[all_rows[k][f] for f in fields] for k in sorted(all_rows)))

def weather_bundle(folder):
    out=DATA/'weather'; out.mkdir(parents=True,exist_ok=True)
    begin=datetime.fromisoformat(CONFIG['start']); end=datetime.fromisoformat(CONFIG['end'])+timedelta(days=1)
    expected={begin+timedelta(hours=i) for i in range(int((end-begin).total_seconds()/3600))}
    info={}
    for name in CONFIG['locations']:
        path=folder/f'{name}.csv'
        with path.open(encoding='utf-8-sig',newline='') as f:
            r=csv.DictReader(f); col=next((x for x in (r.fieldnames or []) if x.lower() in ('time','valid_time','date','datetime','timestamp')),None)
            if col is None: raise ValueError(f'No time column in {path}: {r.fieldnames}')
            times=[]
            for row in r:
                t=datetime.fromisoformat(row[col].replace('Z','+00:00'))
                if t.tzinfo is not None and t.utcoffset()!=timedelta(0): raise ValueError('Expected UTC times')
                times.append(t.replace(tzinfo=None))
            if len(times)!=len(expected) or set(times)!=expected: raise ValueError(f'{path}: incomplete or duplicate hourly coverage ({len(times)} rows)')
        shutil.copyfile(path,out/path.name); info[name]={'rows':len(times),'sha256':sha(path)}
    return info

def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('download-weather')
    e=sub.add_parser('bundle'); e.add_argument('--ellenberg',type=Path,required=True); e.add_argument('--sheet'); e.add_argument('--header',type=int,default=1); e.add_argument('--name-column',default='Species'); e.add_argument('--wcvp',type=Path); e.add_argument('--weather-dir',type=Path,default=ROOT/'raw'/'weather'); e.add_argument('--wcvp-source',choices=['gbif','kew-v16'],default='gbif')
    a=p.parse_args()
    if a.cmd=='download-weather': return weather_download()
    result=ellenberg(a.ellenberg,a.sheet,a.header,a.name_column)
    if result is None: return
    if not a.wcvp: p.error('--wcvp required to build complete bundle')
    names,n=result
    stats={'ellenberg':{'rows':n,'sha256':sha(a.ellenberg),'sheet':a.sheet,'header':a.header,'name_column':a.name_column},'wcvp':{'source':a.wcvp_source,'licence':'CC BY 4.0' if a.wcvp_source=='gbif' else 'CC BY 3.0','sha256':sha(a.wcvp),**wcvp(a.wcvp,names)},'weather':weather_bundle(a.weather_dir),'coverage':CONFIG}
    (DATA/'manifest.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(json.dumps(stats,indent=2))
if __name__=='__main__': main()
