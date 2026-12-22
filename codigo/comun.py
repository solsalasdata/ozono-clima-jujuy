"""Acceso a ERA5 (copia abierta ARCO en Google Cloud) y rutas comunes del proyecto."""
import datetime as dt
import threading
from pathlib import Path

import numpy as np
import requests
from numcodecs import Blosc, blosc

blosc.use_threads = False
RAIZ = Path(__file__).resolve().parent.parent
DATOS, GRAFICOS = RAIZ / "datos", RAIZ / "graficos"
CRUDOS = DATOS / "crudos"  # archivos pesados: no se suben al repositorio
for carpeta in (DATOS, GRAFICOS, CRUDOS):
    carpeta.mkdir(parents=True, exist_ok=True)

BASE = "https://storage.googleapis.com/gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"
OZONO, TEMPERATURA, LLUVIA = "total_column_ozone", "2m_temperature", "total_precipitation"
KG_M2_POR_DU = 2.1415e-5
PUNTOS = {"jujuy": (-24.25, -65.25), "laquiaca": (-22.0, -65.5), "ushuaia": (-54.75, -68.25)}
_local = threading.local()


def indice(lat, lon):
    """Fila y columna de la celda de 0,25 grados más cercana."""
    return round((90 - lat) * 4), round((lon % 360) * 4)


def campo(variable, momento):
    """Campo global (721 x 1440) de una variable a una hora UTC."""
    sesion = getattr(_local, "s", None) or requests.Session()
    _local.s = sesion
    hora = int((momento - dt.datetime(1900, 1, 1)).total_seconds() // 3600)
    for intento in range(4):
        try:
            r = sesion.get(f"{BASE}/{variable}/{hora}.0.0", timeout=60)
            r.raise_for_status()
            return np.frombuffer(Blosc().decode(r.content), "<f4").reshape(721, 1440)
        except requests.RequestException:
            if intento == 3:
                raise
