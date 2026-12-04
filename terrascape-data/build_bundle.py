"""One-command online preparation. The output ZIP is usable offline."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parent
RAW=ROOT/'raw'
RAW.mkdir(exist_ok=True)
os.chdir(ROOT)

def download(url,path,md5=None):
    if not path.exists():
        print('Downloading',path.name,flush=True)
        tmp=path.with_suffix('.partial')
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'TerraScape dataset preparation/1.0'}),timeout=120) as src,tmp.open('wb') as dst:
            shutil.copyfileobj(src,dst)
        tmp.replace(path)
    if md5:
        with path.open('rb') as f: actual=hashlib.file_digest(f,'md5').hexdigest()
        if actual!=md5: raise ValueError(f'Checksum mismatch: {path}')
    if not zipfile.is_zipfile(path): raise ValueError(f'Not a valid archive: {path}')
    return path

def main():
    if sys.version_info<(3,11): raise SystemExit('Python 3.11 or newer required.')
    subprocess.check_call([sys.executable,'-m','pip','install','-r',str(ROOT/'requirements.txt')])
    import prepare
    from openpyxl import load_workbook
    from getpass import getpass
    e=download('https://zenodo.org/records/7427088/files/Indicator.values-tables-2022-11-07-Zenodo.v2.xlsx?download=1',RAW/'ellenberg.xlsx','3519d41639647dde8d80042fc98b2ef5')
    w=download('https://sftp.kew.org/pub/data-repositories/WCVP/wcvp_dwca.zip',RAW/'wcvp.zip')
    wb=load_workbook(e,read_only=True,data_only=True)
    candidates=[]
    for sheet in wb:
        if not re.search(r'europe|harmon',sheet.title,re.I): continue
        for i,row in enumerate(sheet.iter_rows(max_row=15,values_only=True),1):
            for value in row:
                if isinstance(value,str) and re.search(r'^(species|taxon|scientific[ _-]?name|species[ _-]?name|plant[ _-]?name|taxon[ _-]?name)(\s|$)',value.strip(),re.I):
                    candidates.append((sheet.title,i,value))
    if len(candidates)==1:
        sheet,header,col=candidates[0]
    else:
        print('Workbook sheets:',wb.sheetnames)
        print('Possible name columns:',candidates)
        sheet=input('Harmonised European sheet name: ')
        header=int(input('Header row number: '))
        print(list(next(wb[sheet].iter_rows(min_row=header,max_row=header,values_only=True))))
        col=input('Exact scientific-name column: ')
    wb.close()
    if not os.environ.get('CDSAPI_KEY') and not (Path.home()/'.cdsapirc').exists():
        print('Accept dataset licence first: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-timeseries?tab=download')
        print('Get your personal token: https://cds.climate.copernicus.eu/profile')
        os.environ['CDSAPI_URL']='https://cds.climate.copernicus.eu/api'
        os.environ['CDSAPI_KEY']=getpass('CDS API token (not saved): ')
    prepare.weather_download()
    names,n=prepare.ellenberg(e,sheet,header,col)
    import json
    manifest={'created_utc':datetime.now(timezone.utc).isoformat(),'ellenberg':{'source':'https://doi.org/10.5281/zenodo.7427088','licence':'CC BY 4.0','rows':n,'sha256':prepare.sha(e),'sheet':sheet,'header':header,'name_column':col},'wcvp':{'source':'https://doi.org/10.15468/6h8ucr','licence':'CC BY 4.0 (GBIF edition; confirm against embedded EML)','sha256':prepare.sha(w),**prepare.wcvp(w,names)},'weather':prepare.weather_bundle(RAW/'weather'),'coverage':prepare.CONFIG}
    (prepare.DATA/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    shutil.copyfile(ROOT/'DATA-LICENSES.md',prepare.DATA/'DATA-LICENSES.md')
    shutil.copyfile(ROOT/'regions.json',prepare.DATA/'regions.json')
    out=ROOT/'terrascape-bundled-data.zip'
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in sorted(prepare.DATA.rglob('*')):
            if path.is_file(): z.write(path,path.relative_to(prepare.DATA))
    print('Bundle:',out)
    print('Review source metadata and licences before committing; no API key or raw archive is included.')

if __name__=='__main__': main()
