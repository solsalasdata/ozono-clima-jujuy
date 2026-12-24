"""Los tres gráficos del informe."""
import datetime as dt
import json
from comun import CRUDOS, DATOS, GRAFICOS, KG_M2_POR_DU, OZONO, campo
import requests
import numpy as np,pandas as pd,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
A,N,G,INK='#2a78d6','#eb6834','#c9c8c2','#33332f'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10.5,'text.color':INK,'axes.labelcolor':INK,'xtick.color':INK,'ytick.color':INK,'axes.edgecolor':'#bbb','axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.color':'#ecebe6','axes.axisbelow':True})
O=str(GRAFICOS)+'/'
PAISES='https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson'


def ozono(fecha):
    """Ozono total (DU) a las 15 h de Argentina. Si falta el archivo, baja solo ese campo (unos 4 MB)."""
    archivo = CRUDOS / f"o3_{fecha}.npy"
    if not archivo.exists():
        np.save(archivo, campo(OZONO, dt.datetime.strptime(fecha, "%Y%m%d").replace(hour=18)) / KG_M2_POR_DU)
    return np.load(archivo)


def paises():
    """Límites de países de Natural Earth, guardados después de la primera descarga."""
    archivo = CRUDOS / "ne_110m_paises.geojson"
    if not archivo.exists():
        respuesta = requests.get(PAISES, timeout=60)
        respuesta.raise_for_status()
        archivo.write_bytes(respuesta.content)
    return json.loads(archivo.read_text(encoding="utf-8"))


d=pd.read_csv(DATOS/'era5_puntos.csv',parse_dates=['time']); S=lambda v,c='jujuy':(lambda x:x.set_axis(x.index.normalize()))(d[d['var']==v].set_index('time')[c])
t=S('2m_temperature'); o=S('total_column_ozone'); p=d[d['var']=='total_precipitation'].set_index('time').jujuy; p.index-=pd.Timedelta(hours=4); p=p.resample('D').sum()['2026-11-15':'2026-12-14']
g=pd.read_csv(DATOS/'gfs.csv',parse_dates=['fecha']).set_index('fecha'); bt=(g.t15-t).mean(); bo=(g.o3-o).mean()
R=pd.date_range('2026-11-15','2026-12-21')
def clim(s):
    s=s[(s.index.year>=1991)&(s.index.year<=2020)&(s.index.strftime('%m-%d')>='11-14')&(s.index.strftime('%m-%d')<='12-15')]; doy=(s.index-pd.to_datetime(s.index.year.astype(str)+'-11-15')).days
    r=pd.DataFrame([s[abs(doy-k)<=3].quantile([.1,.5,.9]).values for k in range(31)],index=pd.date_range('2026-11-15',periods=31)); return r
fig,ax=plt.subplots(3,1,figsize=(9,8.6),sharex=True)
for a,s,gs,b,tt in((ax[0],t,g.t15,bt,'Temperatura a las 15 h (°C, celda de San Salvador de Jujuy)'),(ax[2],o,g.o3,bo,'Ozono total (unidades Dobson)')):
    c=clim(s); a.fill_between(c.index,c[0],c[2],color='#e4e3dd',lw=0,label='Rango habitual 1991-2020 (80 % de los días)'); a.plot(c.index,c[1],color='#8d8c85',lw=1.3,label='Mediana 1991-2020')
    x=s['2026-11-15':'2026-12-15']; a.plot(x.index,x,color=A,lw=2,label='2026 (ERA5)'); z=gs['2026-12-16':]-b; a.plot(z.index,z,color=N,lw=2,ls='--',marker='o',ms=4,label='Últimos días (GFS ajustado)'); a.set_title(tt,loc='left',fontweight='bold',fontsize=11)
ax[2].axhline(220,color=INK,lw=1); ax[2].text(R[0],222,'Umbral de "agujero": 220 DU',fontsize=9.5,va='bottom'); ax[2].set_ylim(210,300)
ax[1].bar(p.index,p,color=A,width=.75); ax[1].set_title('Lluvia diaria estimada (mm, ERA5; hasta el 14/12)',loc='left',fontweight='bold',fontsize=11); ax[1].grid(axis='x',visible=False)
ax[0].legend(loc='upper center',bbox_to_anchor=(.5,1.42),ncol=2,frameon=False,fontsize=9.5)
ticks=pd.date_range('2026-11-15','2026-12-21',freq='6D'); ax[2].set_xticks(ticks,[f'{x.day}/{x.month}' for x in ticks]); fig.tight_layout(); fig.savefig(O+'1_calor_lluvia_ozono.png',dpi=150); plt.close()
# relación
z=pd.DataFrame({'t':t,'o':o}).dropna(); z=z[z.index.strftime('%m-%d')>='11-15']; z-=z.groupby(z.index.strftime('%m-%d')).transform('mean'); r=z.t.corr(z.o)
fig,a=plt.subplots(figsize=(7.5,5)); a.scatter(z.t,z.o,s=16,color=A,alpha=.35,lw=0); f=np.polyfit(z.t,z.o,1); xx=np.array([z.t.min(),z.t.max()]); a.plot(xx,np.polyval(f,xx),color=N,lw=2)
a.set_xlabel('Temperatura: diferencia con lo normal (°C)'); a.set_ylabel('Ozono: diferencia con lo normal (DU)'); a.set_title(f'{len(z)} días, 1991-2026: la temperatura explica el {r*r*100:.1f} % del ozono'.replace('.',','),loc='left',fontweight='bold',fontsize=11); fig.tight_layout(); fig.savefig(O+'2_ozono_vs_temperatura.png',dpi=150); plt.close()
# mapa
gj=paises(); fig,axs=plt.subplots(1,2,figsize=(9.5,5.4),sharey=True); cm=LinearSegmentedColormap.from_list('b',['#0d366b','#2a78d6','#86b6ef','#e8f1fc'])
for a,f,tt in zip(axs,('20260918','20261215'),('18 de septiembre de 2026','15 de diciembre de 2026')):
    F=ozono(f); la=slice(400,721); X=np.arange(1080,1361)*.25-360; Y=90-np.arange(400,721)*.25; F=F[la,1080:1361]
    m=a.pcolormesh(X,Y,F,cmap=cm,vmin=120,vmax=360,shading='nearest',rasterized=True); a.contour(X,Y,F,levels=[220],colors=N,linewidths=2)
    for ft in gj['features']:
        q=ft['geometry']; 
        for pol in (q['coordinates'] if q['type']=='MultiPolygon' else [q['coordinates']]):
            c=np.array(pol[0]); a.plot(c[:,0],c[:,1],color='#33332f',lw=.7)
    a.plot(-65.3,-24.2,'o',color='white',mec=INK,ms=8); a.text(-62.5,-24.2,'Jujuy',va='center',fontweight='bold',bbox=dict(fc='white',ec='none',alpha=.8,pad=1.5)); a.set_xlim(-90,-20); a.set_ylim(-89,-11); a.set_title(tt,loc='left',fontweight='bold',fontsize=11); a.grid(False); a.set_xticks([-80,-60,-40],['80° O','60° O','40° O']); a.set_yticks([-20,-40,-60,-80],['20° S','40° S','60° S','80° S'])
cb=fig.colorbar(m,ax=axs,shrink=.8,pad=.02); cb.set_label('Ozono total (DU). Línea naranja: 220 DU'); fig.savefig(O+'3_mapa_ozono.png',dpi=150,bbox_inches='tight')
