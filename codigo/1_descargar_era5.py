"""Ozono total, temperatura de las 15 h y lluvia horaria de ERA5 (unos 10 GB de tráfico)."""
import datetime as dt
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from comun import CRUDOS, DATOS, KG_M2_POR_DU, LLUVIA, OZONO, PUNTOS, TEMPERATURA, campo, indice

ULTIMO = dt.datetime(2026, 12, 15, 23)
LAT = 90 - np.arange(721) * 0.25
AREA = 6371**2 * np.radians(0.25) ** 2 * np.cos(np.radians(LAT))[:, None]  # km2 por celda
MAPAS = (dt.datetime(2026, 9, 18, 18), dt.datetime(2026, 12, 15, 18))


def a_las_15(y, m, d):
    return dt.datetime(y, m, d, 18)  # 18 UTC = 15 h en Argentina


def extraer(tarea):
    variable, momento = tarea
    f = campo(variable, momento)
    fila = {"var": variable, "time": momento}
    if variable == OZONO:
        f = f / KG_M2_POR_DU
        sur = f[520:]  # al sur de 40 S
        fila["hole_mkm2"] = float((AREA[520:] * (sur < 220)).sum() / 1e6)
        fila["min_40S"] = float(sur.min())
        if momento in MAPAS:
            np.save(CRUDOS / f"o3_{momento:%Y%m%d}.npy", f)
    elif variable == TEMPERATURA:
        f = f - 273.15
    else:
        f = f * 1000
    fila.update({n: float(f[indice(*p)]) for n, p in PUNTOS.items()})
    return fila


tareas = {(OZONO, a_las_15(y, m, d)) for y in range(1980, 2027) for m in range(1, 13) for d in (1, 11, 21)}
for y in range(1991, 2027):
    for k in range(-1, 31):
        t = a_las_15(y, 11, 15) + dt.timedelta(days=k)
        tareas |= {(OZONO, t), (TEMPERATURA, t)}
tareas |= {(OZONO, a_las_15(2026, 9, 1) + dt.timedelta(days=k)) for k in range(120)}
tareas |= {(LLUVIA, dt.datetime(2026, 11, 15, 3) + dt.timedelta(hours=h)) for h in range(31 * 24)}
tareas = sorted(t for t in tareas if t[1] <= ULTIMO)
with ThreadPoolExecutor(16) as ex:
    pd.DataFrame(ex.map(extraer, tareas)).to_csv(DATOS / "era5_puntos.csv", index=False)
print(len(tareas), "campos procesados")
