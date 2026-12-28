"""Repite el cálculo de población cerca de los cauces con los datos del censo del INDEC.

Los habitantes de cada radio censal de 2010 se reparten entre sus píxeles poblados de HRSL y
después se ajustan al total de 2022 de cada departamento. El INDEC publica con cartografía los de 2010.
"""
import importlib
import io

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

m = importlib.import_module("1_preparar_capas")
INDEC = "https://www.indec.gob.ar/ftp/cuadros"
RADIOS = f"{INDEC}/territorio/codgeo/Codgeo_Jujuy_con_datos.zip"
CENSO_2022 = f"{INDEC}/poblacion/c2022_jujuy_est_c1_10.xlsx"
PASO = 100  # metros entre puntos en los radios donde HRSL no ve a nadie


def bajar(url):
    r = requests.get(url, timeout=90)
    r.raise_for_status()
    return io.BytesIO(r.content)


def censo():
    """Radios de 2010 con su población y totales de 2010 y 2022 por departamento."""
    radios = gpd.read_file(bajar(RADIOS)).to_crs(m.CRS)
    radios["dep"] = radios.link.str[:5]
    t = pd.read_excel(bajar(CENSO_2022), sheet_name="Cuadro 1.10", header=None).iloc[:, :4]
    t.columns = ["dep", "nombre", "pob_2010", "pob_2022"]
    t["dep"] = t.dep.astype(str).str.strip()
    t["nombre"] = t.nombre.astype(str).str.strip().str.replace("Dr. ", "Doctor ")  # como en departamentos.geojson
    t = t[t.dep.str.fullmatch(r"38\d{3}")].set_index("dep").sort_index()
    t[["pob_2010", "pob_2022"]] = t[["pob_2010", "pob_2022"]].astype(int)
    assert len(t) == 16, "Jujuy tiene 16 departamentos"
    assert (radios.groupby("dep").totalpobl.sum() == t.pob_2010).all(), "Los radios no suman el total de 2010"
    return radios[["link", "dep", "totalpobl", "geometry"]], t


def repartir(radios):
    """Puntos con el peso de HRSL y el radio que los contiene."""
    x, y, p = m.puntos_poblacion()
    pts = gpd.GeoDataFrame({"p": p}, geometry=gpd.points_from_xy(x, y), crs=m.CRS)
    pts = pts.sjoin(radios, predicate="within").drop_duplicates("geometry")
    vacios = radios[~radios.link.isin(pts.link) & (radios.totalpobl > 0)]
    if len(vacios):  # sin píxeles poblados: reparto parejo en el radio
        extra = []
        for r in vacios.itertuples():
            o, s, e, n = r.geometry.bounds
            gx, gy = np.meshgrid(np.arange(o, e + PASO, PASO), np.arange(s, n + PASO, PASO))
            q = gpd.GeoSeries(gpd.points_from_xy(gx.ravel(), gy.ravel()), crs=m.CRS)
            q = q[q.within(r.geometry)]
            if q.empty:
                q = gpd.GeoSeries([r.geometry.representative_point()], crs=m.CRS)
            extra.append(gpd.GeoDataFrame({"p": 1.0, "link": r.link, "dep": r.dep, "totalpobl": r.totalpobl}, index=q.index, geometry=q))
        pts = pd.concat([pts, *extra], ignore_index=True)
    print(f"Radios sin píxeles poblados: {len(vacios)}, con {vacios.totalpobl.sum():.0f} personas en 2010")
    return pts


def main():
    radios, t = censo()
    provincia, _ = m.limites()
    transf, forma = m.grilla(provincia)
    z = m.altura(transf, forma)
    dist, desnivel = m.al_cauce(m.cauces().geometry, z, transf)

    pts = repartir(radios)
    pts["censo_2010"] = pts.totalpobl * pts.p / pts.groupby("link").p.transform("sum")
    pts["censo_2022"] = pts.censo_2010 * pts.dep.map(t.pob_2022 / t.pob_2010)

    col = np.floor((pts.geometry.x - transf.c) / m.PIXEL).astype(int)
    fil = np.floor((transf.f - pts.geometry.y) / m.PIXEL).astype(int)
    d, h = dist[fil, col], desnivel[fil, col]
    pts["cerca"] = (d <= m.DISTANCIA) & (h <= m.DESNIVEL)

    total = pts.censo_2022.sum()
    assert abs(total - t.pob_2022.sum()) < 1, "El reparto perdió población"
    r = t[["nombre", "pob_2022"]].copy()
    r["pob_cerca_cauce"] = (pts.censo_2022 * pts.cerca).groupby(pts.dep).sum()
    r["pct_cerca_cauce"] = (100 * r.pob_cerca_cauce / r.pob_2022).round(1)
    r["pob_cerca_cauce"] = r.pob_cerca_cauce.round().astype(int)
    r.sort_values("nombre").to_csv(m.CAPAS / "contraste_censo.csv", index=False)
    print(r.to_string(index=False))
    print(f"Censo 2022: {(pts.censo_2022 * pts.cerca).sum():.0f} de {total:.0f}")
    print(f"Censo 2010: {(pts.censo_2010 * pts.cerca).sum():.0f} de {pts.censo_2010.sum():.0f}")
    for a, b in m.ALTERNATIVAS:
        print(f"  {a} m y {b} m: {(pts.censo_2022 * ((d <= a) & (h <= b))).sum():.0f}")


if __name__ == "__main__":
    main()
