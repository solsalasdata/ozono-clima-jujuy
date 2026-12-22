"""Estadísticas del informe: calor, cambios bruscos, lluvia, ozono y validación con la estación."""
import pandas as pd
from scipy import stats

from comun import CRUDOS, DATOS

d = pd.read_csv(DATOS / "era5_puntos.csv", parse_dates=["time"])


def serie(variable, columna="jujuy"):
    s = d[d["var"] == variable].set_index("time")[columna]
    return s.set_axis(s.index.normalize())


def desvio(s):
    """Diferencia con la media 1991-2026 de cada día del calendario."""
    return s - s.groupby(s.index.strftime("%m-%d")).transform("mean")


t, o = serie("2m_temperature"), serie("total_column_ozone")
gfs = pd.read_csv(DATOS / "gfs.csv", parse_dates=["fecha"]).set_index("fecha")
md = t.index.strftime("%m-%d")

print("== Calor (15 h)")
normal = t[(t.index.year <= 2020) & (md >= "12-01")]
sesgo = (gfs.t15 - t).dropna()
for dia in ("2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21"):
    x = gfs.t15[dia] - sesgo.mean()
    print(f"{dia}: {x - normal.mean():+.1f} °C respecto de lo normal (margen {sesgo.std():.1f}); supera al {(normal < x).mean():.1%} de los días")

print("== Cambio entre días")
salto = t.groupby(t.index.year).diff().dropna().abs()
print(f"1991-2020: {salto[salto.index.year <= 2020].mean():.2f} °C; 2026: {salto[salto.index.year == 2026].mean():.2f} °C")

print("== Tendencia, 15/11 al 15/12")
anual = t[md >= "11-15"].groupby(t[md >= "11-15"].index.year).mean()
r = stats.linregress(anual.index, anual)
print(f"{r.slope * 10:+.2f} °C por década (p = {r.pvalue:.3f})")

print("== Lluvia del 8 al 15 de diciembre")
ll = pd.read_csv(DATOS / "lluvia_8a15dic.csv", index_col=0).mm
print(f"ERA5 2026: {ll[2026]:.0f} mm; media 1991-2020: {ll[:2020].mean():.0f} mm; puesto {ll.rank(ascending=False)[2026]:.0f} de {len(ll)}")
print(f"GFS 2026: {gfs.lluvia['2026-12-08':'2026-12-15'].sum():.0f} mm")

print("== Ozono y temperatura")
z = pd.DataFrame({"t": t, "o": o}).dropna()
z = z[z.index.strftime("%m-%d") >= "11-15"].apply(desvio)
calor = z.t > z.t.quantile(0.9)
print(f"n = {len(z)}; r = {z.t.corr(z.o):.2f}; explica el {z.t.corr(z.o) ** 2:.1%}; ozono en días calurosos: {z.o[calor].mean():+.1f} DU")
print(f"Mínimo sobre Jujuy desde el 1/9/2026: {o['2026-09-01':].min():.0f} DU")
u = serie("total_column_ozone", "ushuaia")["2026-09-01":]
print(f"Mínimo en Ushuaia: {u.min():.0f} DU el {u.idxmin():%d/%m}")
a = serie("total_column_ozone", "hole_mkm2")["2026-09-01":]
print(f"Último día con área bajo 220 DU: {a[a > 0].index.max():%d/%m}")

print("== Validación con la estación Jujuy (GHCN-Daily)")
archivo = CRUDOS / "ARM00087046.csv"
if not archivo.exists():
    import requests
    archivo.write_bytes(requests.get("https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/ARM00087046.csv", timeout=60).content)
e = pd.read_csv(archivo, dtype={"DATE": str}, low_memory=False)
e = e[(e.ELEMENT == "TMAX") & e.Q_FLAG.isna()]
# La estación fecha la máxima un día después que ERA5.
e = pd.Series(e.DATA_VALUE.values / 10, index=pd.to_datetime(e.DATE) - pd.Timedelta(days=1))
v = pd.concat([t.rename("era5"), e.rename("est")], axis=1, sort=True).dropna()
print(f"n = {len(v)}; r = {v.era5.corr(v.est):.2f}; ERA5 menos estación: {(v.era5 - v.est).mean():.1f} °C")
