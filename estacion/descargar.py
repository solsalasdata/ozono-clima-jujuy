"""Baja las lecturas de la estación desde ThingSpeak y arma el resumen diario.

Uso: python estacion/descargar.py --canal 123456 --lat -24.19 --lon -65.30
"""
import argparse
import json
from pathlib import Path

import pandas as pd
import requests

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "estacion_propia.csv"
JSON = RAIZ / "docs" / "data" / "estacion_propia.json"
CAMPOS = {"field1": "temp_c", "field2": "humedad_pct", "field3": "lluvia_mm", "field4": "uv_index"}
LIMITES = {"temp_c": (-30, 50), "humedad_pct": (0, 100), "lluvia_mm": (0, 60), "uv_index": (0, 25)}
POR_DIA = 144  # una lectura cada 10 minutos
MINIMO = 0.8  # parte del día que tiene que estar medida


def bajar(canal, dias):
    """ThingSpeak entrega hasta 8000 lecturas por pedido: se pide en tramos de 30 días."""
    fin, partes = pd.Timestamp.now(tz="UTC").tz_localize(None), []
    for k in range(0, dias, 30):
        r = requests.get(f"https://api.thingspeak.com/channels/{canal}/feeds.json", timeout=60, params={
            "start": f"{fin - pd.Timedelta(days=min(k + 30, dias)):%Y-%m-%d %H:%M:%S}",
            "end": f"{fin - pd.Timedelta(days=k):%Y-%m-%d %H:%M:%S}", "results": 8000})
        r.raise_for_status()
        partes += r.json()["feeds"]
    return partes


def limpiar(feeds):
    """Tabla con hora UTC, sin repetidos y sin valores imposibles."""
    d = pd.DataFrame(feeds, columns=["created_at", *CAMPOS]).rename(columns=CAMPOS)
    d["utc"] = pd.to_datetime(d.pop("created_at"), utc=True).dt.tz_localize(None)
    d = d.drop_duplicates("utc").sort_values("utc", ignore_index=True)
    for c, (a, b) in LIMITES.items():
        d[c] = pd.to_numeric(d[c], errors="coerce")
        d[c] = d[c].where(d[c].between(a, b))
    return d


def resumir(d):
    """Un renglón por día. La lluvia va de 9 a 9 h (12Z a 12Z), como la del SMN.

    Cada lectura trae la lluvia de los 10 minutos anteriores, así que la de las 12:00 UTC cierra el día previo.
    """
    d = d.assign(local=d.utc - pd.Timedelta(hours=3))
    dia = d.groupby(d.local.dt.normalize())
    completo = dia.temp_c.count() >= MINIMO * POR_DIA
    r = pd.DataFrame({
        "tmax_c": dia.temp_c.max().where(completo),
        "tmin_c": dia.temp_c.min().where(completo),
        "uv_index": dia.uv_index.max(),
        "lecturas": dia.size(),
    })
    tarde = d[(d.local.dt.hour == 15) & (d.local.dt.minute < 10)]
    r["temp_c"] = tarde.groupby(tarde.local.dt.normalize()).temp_c.first()
    r["humedad_pct"] = tarde.groupby(tarde.local.dt.normalize()).humedad_pct.first()
    pluvio = (d.utc - pd.Timedelta(hours=12, minutes=5)).dt.normalize()
    ll = d.groupby(pluvio).lluvia_mm
    r["lluvia_mm"] = ll.sum().where(ll.count() >= MINIMO * POR_DIA)
    return r[["temp_c", "tmax_c", "tmin_c", "humedad_pct", "lluvia_mm", "uv_index", "lecturas"]].round(2).rename_axis("fecha")


def exportar(r, nombre, lat, lon):
    """Formato acordado con el tablero. La ubicación se redondea a 1 km para no mostrar una casa."""
    lecturas = [{"fecha": f"{f:%Y-%m-%d}", **{k: None if pd.isna(v) else v for k, v in fila.items()}}
                for f, fila in r.to_dict("index").items()]
    return {"nombre": nombre, "lat": round(lat, 2), "lon": round(lon, 2), "lecturas": lecturas}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--canal", required=True, help="número del canal público de ThingSpeak")
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--lon", type=float, required=True)
    p.add_argument("--nombre", default="Estación propia")
    p.add_argument("--dias", type=int, default=60)
    a = p.parse_args()
    feeds = bajar(a.canal, a.dias)
    if not feeds:
        raise SystemExit("El canal no tiene lecturas en ese período.")
    nuevo = resumir(limpiar(feeds))
    if CSV.exists():  # conserva los días que ya no entran en el pedido y el primero, que baja cortado
        previo = pd.read_csv(CSV, index_col="fecha", parse_dates=True)
        nuevo = pd.concat([previo, nuevo]).reset_index().sort_values("lecturas", kind="stable")
        nuevo = nuevo.drop_duplicates("fecha", keep="last").set_index("fecha").sort_index()
    nuevo.to_csv(CSV, date_format="%Y-%m-%d")
    JSON.parent.mkdir(parents=True, exist_ok=True)
    JSON.write_text(json.dumps(exportar(nuevo, a.nombre, a.lat, a.lon), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(nuevo)} días guardados en {CSV.name} y {JSON.name}")


if __name__ == "__main__":
    main()
