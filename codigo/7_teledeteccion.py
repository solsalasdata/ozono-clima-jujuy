"""Etapa 2 (avance): modelo CAMS (UV y ozono superficial), catálogo STAC (Landsat/Sentinel-5P) y NASA POWER (GEOS-IT)."""
import pandas as pd
import requests
from comun import DATOS, PUNTOS

NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
OPEN_METEO_AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
PC_STAC_SEARCH = "https://planetarycomputer.microsoft.com/api/stac/v1/search"

INICIO = "2026-11-15"
FIN = "2026-12-21"
BBOX_JUJUY = [-65.5, -24.4, -65.0, -24.0]


def descargar_nasa_power():
    """Descarga PRECTOTCORR y temperaturas diarias de NASA POWER, registrando la fuente real reportada por la API."""
    filas = []
    for punto in ("jujuy", "laquiaca"):
        lat, lon = PUNTOS[punto]
        params = {
            "parameters": "PRECTOTCORR,T2M_MAX,T2M_MIN",
            "community": "RE",
            "longitude": lon,
            "latitude": lat,
            "start": INICIO.replace("-", ""),
            "end": FIN.replace("-", ""),
            "format": "JSON",
        }
        r = requests.get(NASA_POWER_URL, params=params, timeout=30)
        r.raise_for_status()
        payload = r.json()
        fuente_producto = ",".join(payload.get("header", {}).get("sources", [])) or "DESCONOCIDA"
        p = payload["properties"]["parameter"]
        for fecha_str in sorted(p["PRECTOTCORR"]):
            lluvia = p["PRECTOTCORR"][fecha_str]
            tmax = p["T2M_MAX"][fecha_str]
            tmin = p["T2M_MIN"][fecha_str]
            if lluvia == -999 and tmax == -999:
                continue
            filas.append(
                {
                    "fecha": f"{fecha_str[:4]}-{fecha_str[4:6]}-{fecha_str[6:8]}",
                    "punto": punto,
                    "lluvia_mm": None if lluvia == -999 else round(float(lluvia), 2),
                    "tmax_c": None if tmax == -999 else round(float(tmax), 2),
                    "tmin_c": None if tmin == -999 else round(float(tmin), 2),
                    "fuente_producto": fuente_producto,
                }
            )
    return pd.DataFrame(filas)


def descargar_uv_ozono():
    """Descarga índice UV y ozono a nivel del suelo (modelo CAMS vía Open-Meteo, no observación satelital).

    Nota: `ozono_sup_*` es ozono troposférico/superficial (µg/m³), distinto de la columna total estratosférica (DU).
    """
    lat, lon = PUNTOS["jujuy"]
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "uv_index,ozone",
        "timezone": "America/Argentina/Jujuy",
        "start_date": INICIO,
        "end_date": FIN,
    }
    r = requests.get(OPEN_METEO_AQ_URL, params=params, timeout=30)
    r.raise_for_status()
    h = r.json()["hourly"]
    df = pd.DataFrame({"time": pd.to_datetime(h["time"]), "uv_index": h["uv_index"], "ozono_ugm3": h["ozone"]})
    df["fecha"] = df["time"].dt.strftime("%Y-%m-%d")
    diario = (
        df.groupby("fecha", as_index=False)
        .agg(
            uv_max=("uv_index", "max"),
            ozono_sup_media_ugm3=("ozono_ugm3", "mean"),
            ozono_sup_max_ugm3=("ozono_ugm3", "max"),
        )
    )
    h15 = df[df["time"].dt.hour == 15][["fecha", "uv_index"]].rename(columns={"uv_index": "uv_15h"})
    out = diario.merge(h15, on="fecha", how="left")
    for col in ("uv_max", "uv_15h", "ozono_sup_media_ugm3", "ozono_sup_max_ugm3"):
        out[col] = out[col].round(2)
    return out


def consultar_catalogo_stac():
    """Consulta escenas Landsat C2 L2 (térmica/LST) y Sentinel-5P L2 ozono (o3) sobre San Salvador de Jujuy."""
    filas = []
    consultas = [
        ("landsat-c2-l2", None),
        ("sentinel-5p-l2-netcdf", {"s5p:product_name": {"eq": "o3"}}),
    ]
    for coleccion, filtro in consultas:
        payload = {
            "collections": [coleccion],
            "bbox": BBOX_JUJUY,
            "datetime": f"{INICIO}T00:00:00Z/{FIN}T23:59:59Z",
            "limit": 100,
        }
        if filtro:
            payload["query"] = filtro
        url = PC_STAC_SEARCH
        metodo = "POST"
        cuerpo = payload
        while url:
            if metodo == "POST":
                r = requests.post(url, json=cuerpo, timeout=30)
            else:
                r = requests.get(url, timeout=30)
            r.raise_for_status()
            data = r.json()
            for feat in data.get("features", []):
                props = feat.get("properties", {})
                dt_str = props.get("datetime") or props.get("start_datetime") or ""
                filas.append(
                    {
                        "coleccion": coleccion,
                        "escena_id": feat.get("id", ""),
                        "fecha_utc": dt_str[:10],
                        "plataforma": props.get("platform", ""),
                        "nubosidad_pct": props.get("eo:cloud_cover"),
                        "producto": props.get("s5p:product_name") or props.get("landsat:scene_id") or "",
                    }
                )
            siguiente = next((lnk for lnk in data.get("links", []) if lnk.get("rel") == "next"), None)
            if siguiente:
                url = siguiente.get("href")
                metodo = siguiente.get("method", "GET").upper()
                cuerpo = siguiente.get("body")
            else:
                url = None
    return pd.DataFrame(filas).sort_values(["coleccion", "fecha_utc"]).reset_index(drop=True)


def main():
    npw = descargar_nasa_power()
    npw.to_csv(DATOS / "nasa_power_geosit.csv", index=False)
    juj = npw[(npw["punto"] == "jujuy") & (npw["fecha"].between("2026-12-08", "2026-12-15"))]
    fuentes = sorted(npw["fuente_producto"].unique())
    print(f"NASA POWER ({','.join(fuentes)}) guardado: {len(npw)} filas; lluvia Jujuy 8-15 dic = {juj['lluvia_mm'].sum():.1f} mm")

    uv = descargar_uv_ozono()
    uv.to_csv(DATOS / "uv_ozono_diario.csv", index=False)
    print(f"UV/ozono superficial (modelo CAMS) guardado: {len(uv)} días; UV máximo estimado = {uv['uv_max'].max():.1f}")

    stac = consultar_catalogo_stac()
    stac.to_csv(DATOS / "catalogo_satelital_stac.csv", index=False)
    print(f"Catálogo STAC guardado: {len(stac)} escenas ({stac['coleccion'].value_counts().to_dict()})")


if __name__ == "__main__":
    main()
