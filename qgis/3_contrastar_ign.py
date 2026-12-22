"""Repite el cálculo de población cerca de los cauces con la red de ríos y arroyos del IGN."""
import importlib
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

m = importlib.import_module("1_preparar_capas")
WFS = "https://wms.ign.gob.ar/geoserver/ows"
FRANJAS = 6  # el servidor corta los pedidos muy grandes


def bajar(tarea):
    tipo, caja = tarea
    r = requests.get(WFS, timeout=90, params={
        "service": "WFS", "version": "1.0.0", "request": "GetFeature", "outputFormat": "application/json",
        "srsName": "EPSG:4326", "bbox": ",".join(f"{v:.4f}" for v in caja),
        "typeName": f"ign:lineas_de_aguas_continentales_{tipo}"})
    r.raise_for_status()
    return gpd.GeoDataFrame.from_features(r.json()["features"], crs=4326)[["geometry"]].assign(tipo=tipo)


def main():
    oeste, sur, este, norte = m.CAJA
    x, y = np.linspace(oeste, este, FRANJAS + 1), np.linspace(sur, norte, 3)
    cajas = [(x[i], y[j], x[i + 1], y[j + 1]) for i in range(FRANJAS) for j in range(2)]
    with ThreadPoolExecutor(4) as ex:
        ign = pd.concat(ex.map(bajar, [(t, c) for t in ("perenne", "intermitentes") for c in cajas]))
    ign = ign.drop_duplicates().to_crs(m.CRS)

    provincia, dep = m.limites()
    transf, forma = m.grilla(provincia)
    z = m.altura(transf, forma)
    pob = m.poblacion(transf, forma) * (m.rasterize(dep.geometry, forma, transform=transf) > 0)

    def zona(lineas):
        dist, desnivel = m.al_cauce(lineas, z, transf)
        return (dist <= m.DISTANCIA) & (desnivel <= m.DESNIVEL)

    a, b = zona(ign.geometry), zona(m.cauces().geometry)
    print(f"IGN, todos los cauces: {(pob * a).sum():.0f}")
    print(f"IGN, solo perennes: {(pob * zona(ign[ign.tipo == 'perenne'].geometry)).sum():.0f}")
    print(f"OpenStreetMap: {(pob * b).sum():.0f}")
    print(f"En las dos redes: {(pob * (a & b)).sum():.0f}")


if __name__ == "__main__":
    main()
