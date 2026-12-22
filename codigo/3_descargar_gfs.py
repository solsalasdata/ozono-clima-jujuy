"""Últimos días con GFS (NOAA): temperatura 15 h, ozono total y lluvia de 6 h para Jujuy."""
import requests,re,eccodes as ec,pandas as pd,datetime as dt
from concurrent.futures import ThreadPoolExecutor
from comun import DATOS
G="https://noaa-gfs-bdp-pds.s3.amazonaws.com"
def get(day,cyc,f,pat):
    u=f"{G}/gfs.{day:%Y%m%d}/{cyc:02d}/atmos/gfs.t{cyc:02d}z.pgrb2.0p25.f{f:03d}"
    r=requests.get(u+".idx",timeout=60)
    if not r.ok: return None
    L=r.text.splitlines()
    for i,l in enumerate(L):
        if pat in l:
            a=int(l.split(':')[1]); b=int(L[i+1].split(':')[1])-1
            m=ec.codes_new_from_message(requests.get(u,headers={'Range':f'bytes={a}-{b}'},timeout=60).content)
            v=ec.codes_grib_find_nearest(m,-24.25,294.75)[0].value; ec.codes_release(m); return v
def day(d):
    r={'fecha':d.date(),'t15':get(d,18,0,'TMP:2 m above')-273.15,'o3':get(d,18,0,'TOZNE')}
    # día local 03Z-03Z aproximado con ciclos 06,12,18,00
    p=[get(d,6,6,'APCP:surface:0-6'),get(d,12,6,'APCP:surface:0-6'),get(d,18,6,'APCP:surface:0-6'),get(d+dt.timedelta(1),0,6,'APCP:surface:0-6')]
    r['lluvia']=sum(x for x in p if x is not None); r['tramos_lluvia']=sum(x is not None for x in p); return r
with ThreadPoolExecutor(8) as ex: o=list(ex.map(day,[dt.datetime(2026,12,1)+dt.timedelta(k) for k in range(21)]))
pd.DataFrame(o).to_csv(DATOS/'gfs.csv',index=False)
