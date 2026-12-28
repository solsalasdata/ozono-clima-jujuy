"""Capas livianas para el mapa de riesgo de crecidas en Jujuy: población, altura y ríos.

Marca la población que vive cerca de un cauce y a poca altura sobre él. Es una primera
selección de zonas para mirar en detalle, no un modelo de inundación.
"""
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject, transform as transformar
from rasterio.windows import from_bounds
from scipy.ndimage import distance_transform_edt
from shapely import box

from overture import VERSION, leer

CAPAS = Path(__file__).resolve().parent / "capas"
CAPAS.mkdir(exist_ok=True)
CAJA = (-67.3, -24.7, -64.1, -21.7)  # oeste, sur, este, norte
CRS = 5345  # POSGAR 2007, faja 3 (metros)
PIXEL, CELDA = 100, 1000  # metros
DISTANCIA, DESNIVEL = 250, 5  # criterio principal: metros al cauce y metros por encima
ALTERNATIVAS = [(100, 5), (250, 3), (250, 10), (500, 5), (500, 10)]
ALTURA_BAJA = 1500  # m s. n. m.
DEM = "/vsicurl/https://copernicus-dem-90m.s3.amazonaws.com/{0}/{0}.tif"
HRSL = "/vsicurl/https://dataforgood-fb-data.s3.amazonaws.com/hrsl-cogs/hrsl_general/hrsl_general-v1.5.18.vrt"


def nombre(n):
    return n["primary"] if isinstance(n, dict) else None


def limites():
    d = leer("divisions", "division_area", CAJA, ["subtype", "region", "names"])
    d = d[d.region == "AR-Y"]
    dep = d[d.subtype == "county"].copy()
    dep["nombre"] = dep.names.map(nombre).str.replace("Departamento ", "")
    dep = dep[["nombre", "geometry"]].sort_values("nombre", ignore_index=True).to_crs(CRS)
    assert len(dep) == 16, "Jujuy tiene 16 departamentos"
    return d[d.subtype == "region"].to_crs(CRS).geometry.iloc[0], dep


def cauces():
    a = leer("base", "water", CAJA, ["class", "names"])
    a = a[a["class"].isin(["river", "stream"]) & ~a.geom_type.isin(["Point", "MultiPoint"])]
    a["nombre"] = a.names.map(nombre)
    a["tipo"] = a["class"].map({"river": "río", "stream": "arroyo"})
    return a[["nombre", "tipo", "geometry"]].to_crs(CRS)


def grilla(provincia):
    """Grilla de 100 m que cubre la provincia, alineada a celdas de 1 km."""
    o, s, e, n = provincia.buffer(3000).bounds
    o, n = np.floor(o / CELDA) * CELDA, np.ceil(n / CELDA) * CELDA
    k = CELDA // PIXEL
    return from_origin(o, n, PIXEL, PIXEL), (int(np.ceil((n - s) / CELDA)) * k, int(np.ceil((e - o) / CELDA)) * k)


def al_cauce(lineas, z, transf):
    """Distancia al cauce más cercano y altura por encima de él, en metros."""
    en_cauce = rasterize(lineas, z.shape, transform=transf, all_touched=True, dtype="uint8") > 0
    dist, (f, c) = distance_transform_edt(~en_cauce, sampling=PIXEL, return_indices=True)
    return dist, z - z[f, c]


def altura(transf, forma):
    z = np.full(forma, np.nan, "float32")
    for lat in range(22, 26):
        for lon in range(65, 69):
            hoja = DEM.format(f"Copernicus_DSM_COG_30_S{lat}_00_W{lon:03}_00_DEM")
            with rasterio.open(hoja) as s:
                parte = np.full(forma, np.nan, "float32")
                reproject(rasterio.band(s, 1), parte, dst_transform=transf, dst_crs=CRS,
                          dst_nodata=np.nan, resampling=Resampling.bilinear)
            z = np.where(np.isnan(z), parte, z)
    return z


def puntos_poblacion():
    """Coordenadas (en CRS) y personas de cada píxel poblado de 30 m."""
    with rasterio.open(HRSL) as s:
        v = from_bounds(*CAJA, s.transform).round_offsets().round_lengths()
        p, tp = np.nan_to_num(s.read(1, window=v)), s.window_transform(v)
    f, c = np.nonzero(p > 0)
    x, y = transformar(4326, CRS, *rasterio.transform.xy(tp, f, c))
    return np.array(x), np.array(y), p[f, c]


def a_grilla(x, y, p, transf, forma):
    """Suma las personas de cada punto en la grilla de trabajo, sin interpolar."""
    col = np.floor((x - transf.c) / PIXEL).astype(int)
    fil = np.floor((transf.f - y) / PIXEL).astype(int)
    ok = (fil >= 0) & (fil < forma[0]) & (col >= 0) & (col < forma[1])
    total = np.zeros(forma)
    np.add.at(total, (fil[ok], col[ok]), p[ok])
    return total


def poblacion(transf, forma):
    return a_grilla(*puntos_poblacion(), transf, forma)


def guardar(gdf, archivo, decimales=5):
    gdf.to_crs(4326).to_file(CAPAS / archivo, driver="GeoJSON", COORDINATE_PRECISION=decimales)
    print(f"{archivo}: {len(gdf)} objetos, {(CAPAS / archivo).stat().st_size / 1e6:.2f} MB")


def main():
    provincia, dep = limites()
    agua = cauces()
    transf, forma = grilla(provincia)
    o, n, k = transf.c, transf.f, CELDA // PIXEL
    z, pob = altura(transf, forma), poblacion(transf, forma)
    ids = rasterize(zip(dep.geometry, range(1, 17)), forma, transform=transf, dtype="uint8")
    dentro = ids > 0
    assert not np.isnan(z[dentro]).any(), "Faltan hojas de altura"
    pob = np.where(dentro, pob, 0)

    # Altura media en píxeles de 500 m, para el fondo del mapa
    b = 500 // PIXEL
    fondo = np.where(dentro, z, np.nan).reshape(forma[0] // b, b, forma[1] // b, b)
    fondo = np.where(np.isnan(fondo).all((1, 3)), -9999, np.nansum(fondo, (1, 3)) / np.maximum((~np.isnan(fondo)).sum((1, 3)), 1))
    with rasterio.open(CAPAS / "altura_500m.tif", "w", driver="GTiff", height=fondo.shape[0], width=fondo.shape[1],
                       count=1, dtype="int16", crs=CRS, transform=from_origin(o, n, 500, 500), nodata=-9999,
                       compress="deflate", predictor=2) as t:
        t.write(fondo.round().astype("int16"), 1)

    dist, desnivel = al_cauce(agua.geometry, z, transf)

    def cerca(d, h):
        return (dist <= d) & (desnivel <= h)

    zona = cerca(DISTANCIA, DESNIVEL)

    def sumar(a):
        return a.reshape(forma[0] // k, k, forma[1] // k, k).sum((1, 3))

    # Celdas de 1 km con población
    pc, pz = sumar(pob), sumar(pob * zona)
    alt = sumar(np.where(dentro, z, 0) * pob) / np.where(pc > 0, pc, 1)
    fil, col = np.nonzero(pc >= 1)
    x, y = o + col * CELDA, n - fil * CELDA
    celdas = gpd.GeoDataFrame({
        "poblacion": pc[fil, col].round().astype(int),
        "pob_cerca_cauce": pz[fil, col].round().astype(int),
        "altura_m": alt[fil, col].round().astype(int),
    }, geometry=box(x, y - CELDA, x + CELDA, y), crs=CRS)
    guardar(celdas, "celdas_1km.geojson", 4)

    # Resumen por departamento
    def por_dep(a):
        return np.bincount(ids.ravel(), a.ravel(), 17)[1:]

    dep["poblacion"] = por_dep(pob).round().astype(int)
    dep["pob_cerca_cauce"] = por_dep(pob * zona).round().astype(int)
    dep["pct_cerca_cauce"] = (100 * por_dep(pob * zona) / por_dep(pob)).round(1)
    dep["altura_media_pob_m"] = (por_dep(pob * np.nan_to_num(z)) / por_dep(pob)).round().astype(int)
    dep["pob_bajo_1500m"] = por_dep(pob * (z < ALTURA_BAJA)).round().astype(int)
    dep.drop(columns="geometry").to_csv(CAPAS / "resumen_departamentos.csv", index=False)
    simple = dep.copy()
    simple["geometry"] = simple.geometry.simplify_coverage(150)
    guardar(simple, "departamentos.geojson")

    # Ríos principales para dibujar; el cálculo usa también los arroyos
    rios = agua[(agua.tipo == "río") & (agua.geom_type.str.contains("Line"))].clip(provincia)
    rios = rios[rios.geom_type.str.contains("Line")].dissolve("nombre", dropna=False, as_index=False)
    rios["geometry"] = rios.simplify(60)
    guardar(rios[["nombre", "geometry"]], "rios.geojson")

    total = pob.sum()
    resumen = {
        "overture": VERSION, "hrsl": "v1.5.18", "dem": "Copernicus GLO-90",
        "criterio": {"distancia_m": DISTANCIA, "desnivel_m": DESNIVEL},
        "poblacion": round(total), "pob_cerca_cauce": round((pob * zona).sum()),
        "solo_rios_sin_arroyos": None,
        "sensibilidad": [{"distancia_m": d, "desnivel_m": h, "pob": round((pob * cerca(d, h)).sum())} for d, h in ALTERNATIVAS],
    }
    d2, h2 = al_cauce(agua.geometry[agua.tipo == "río"], z, transf)
    resumen["solo_rios_sin_arroyos"] = round((pob * ((d2 <= DISTANCIA) & (h2 <= DESNIVEL))).sum())
    (CAPAS / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=2))
    print(dep.drop(columns="geometry").to_string(index=False))


if __name__ == "__main__":
    main()
