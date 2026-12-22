"""Lluvia ERA5 acumulada del 8 al 15 de diciembre de cada año, en la celda de San Salvador de Jujuy."""
import datetime as dt
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from comun import DATOS, LLUVIA, PUNTOS, campo, indice

horas = [dt.datetime(y, 12, 8, 4) + dt.timedelta(hours=h) for y in range(1991, 2027) for h in range(188)]
with ThreadPoolExecutor(16) as ex:
    mm = list(ex.map(lambda t: campo(LLUVIA, t)[indice(*PUNTOS["jujuy"])] * 1000, horas))
s = pd.Series(mm, index=[t.year for t in horas]).groupby(level=0).sum()
s.rename("mm").rename_axis("anio").to_csv(DATOS / "lluvia_8a15dic.csv")
