"""Lectura parcial de Overture Maps: baja solo los bloques que tocan un rectángulo."""
import io
import re
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import pandas as pd
import pyarrow.parquet as pq
import requests

VERSION = "2026-12-16.0"
BASE = "https://overturemaps-us-west-2.s3.amazonaws.com"


class ArchivoRemoto(io.RawIOBase):
    """Archivo HTTP de solo lectura que pide rangos de bytes."""

    def __init__(self, url, tamano):
        self.url, self.tamano, self.pos, self.sesion = url, tamano, 0, requests.Session()

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, n, desde=0):
        self.pos = (0, self.pos, self.tamano)[desde] + n
        return self.pos

    def read(self, n=-1):
        fin = self.tamano if n is None or n < 0 else min(self.pos + n, self.tamano)
        if fin <= self.pos:
            return b""
        for intento in range(4):
            try:
                r = self.sesion.get(self.url, headers={"Range": f"bytes={self.pos}-{fin - 1}"}, timeout=60)
                r.raise_for_status()
                break
            except requests.RequestException:
                if intento == 3:
                    raise
        self.pos = fin
        return r.content


def listar(tema, tipo):
    prefijo = f"release/{VERSION}/theme={tema}/type={tipo}/"
    r = requests.get(f"{BASE}/", params={"list-type": 2, "prefix": prefijo}, timeout=60)
    r.raise_for_status()
    assert "<IsTruncated>false" in r.text, "Hay más de 1000 archivos: falta paginar"
    return [(f"{BASE}/{k}", int(n)) for k, n in re.findall(r"<Key>([^<]+\.parquet)</Key>.*?<Size>(\d+)</Size>", r.text)]


def leer(tema, tipo, caja, columnas):
    """GeoDataFrame con los objetos cuyo rectángulo toca `caja` (oeste, sur, este, norte)."""
    oeste, sur, este, norte = caja

    def de_archivo(archivo):
        pf = pq.ParquetFile(ArchivoRemoto(*archivo))
        nombres = [pf.schema.column(i).path for i in range(len(pf.schema.names))]
        ix = {k: nombres.index(f"bbox.{k}") for k in ("xmin", "xmax", "ymin", "ymax")}
        grupos = []
        for g in range(pf.num_row_groups):
            e = {k: pf.metadata.row_group(g).column(i).statistics for k, i in ix.items()}
            if (e["xmin"].min <= este and e["xmax"].max >= oeste
                    and e["ymin"].min <= norte and e["ymax"].max >= sur):
                grupos.append(g)
        if not grupos:
            return None
        t = pf.read_row_groups(grupos, columns=[*columnas, "bbox", "geometry"]).to_pandas()
        b = pd.DataFrame(t.pop("bbox").tolist(), index=t.index)
        return t[(b.xmin <= este) & (b.xmax >= oeste) & (b.ymin <= norte) & (b.ymax >= sur)]

    with ThreadPoolExecutor(8) as ex:
        partes = [p for p in ex.map(de_archivo, listar(tema, tipo)) if p is not None and len(p)]
    t = pd.concat(partes, ignore_index=True)
    return gpd.GeoDataFrame(t.drop(columns="geometry"), geometry=gpd.GeoSeries.from_wkb(t.geometry), crs=4326)
