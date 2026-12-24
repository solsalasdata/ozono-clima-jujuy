"""Etapa 1: Validación en superficie con SMN (datohorario + SYNOP 24 h), IEM METAR y GHCN-Daily."""
import datetime as dt
import io
from concurrent.futures import ThreadPoolExecutor

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
from comun import CRUDOS, DATOS, GRAFICOS

SMN_BASE = "https://ssl.smn.gob.ar/dpd/descarga_opendata.php?file=observaciones/datohorario{fecha:%Y%m%d}.txt"
OGIMET_SYNOP = "https://www.ogimet.com/cgi-bin/getsynop?block={wmo}&begin={inicio}&end={fin}"
IEM_URL = (
    "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
    "?station=SASJ&data=tmpc,relh&year1=2026&month1=11&day1=15"
    "&year2=2026&month2=12&day2=22&tz=Etc%2FUTC&format=onlycomma"
    "&latlon=no&elev=no&missing=M&trace=T&direct=no"
)
GHCN_URL = "https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/ARM00087046.csv"

ESTACIONES_SMN = {
    "JUJUY AERO": ("jujuy_aero", "87046"),
    "JUJUY U N": ("jujuy_unju", "87043"),
    "LA QUIACA OBSERVATORIO": ("la_quiaca", "87007"),
}


def _float_o_none(texto):
    texto = texto.strip()
    if not texto:
        return None
    try:
        return float(texto)
    except ValueError:
        return None


def decodificar_rrr_synop(rrr):
    """Decodifica el campo RRR del grupo WMO FM-12 6RRRt a milímetros (990 = traza -> 0.0)."""
    v = int(rrr)
    if v == 0 or v == 990:
        return 0.0
    if v <= 988:
        return float(v)
    if v == 989:
        return 989.0
    return round((v - 990) / 10.0, 1)


def parsear_datohorario_smn(texto):
    """Parsea las líneas de ancho fijo de datohorarioYYYYMMDD.txt del SMN para Jujuy."""
    filas = []
    for linea in texto.splitlines()[2:]:
        if len(linea) < 48:
            continue
        nombre = linea[46:].strip().upper()
        info = ESTACIONES_SMN.get(nombre)
        if not info:
            continue
        clave, _ = info
        fecha_txt = linea[0:8].strip()
        hora_txt = linea[8:14].strip()
        if len(fecha_txt) != 8 or not hora_txt.isdigit():
            continue
        fecha = dt.datetime.strptime(fecha_txt, "%d%m%Y").date()
        filas.append(
            {
                "fecha": fecha,
                "hora_art": int(hora_txt),
                "estacion": clave,
                "temp_c": _float_o_none(linea[14:21]),
                "humedad_pct": _float_o_none(linea[21:27]),
                "fuente_temp": "SMN",
            }
        )
    return filas


def parsear_lluvia_24h_synop(texto, wmo, estacion):
    """Extrae lluvia acumulada de 24 h (12Z-12Z, día pluviométrico SMN) de mensajes SYNOP de las 12 UTC.

    El reporte de las 12 UTC del día D+1 corresponde al día pluviométrico D (D 12Z a D+1 12Z).
    """
    filas = []
    for linea in texto.splitlines():
        if not linea.startswith(f"{wmo},"):
            continue
        partes = linea.split(",")
        if len(partes) < 7 or partes[4] != "12":
            continue
        fecha_reporte = dt.date(int(partes[1]), int(partes[2]), int(partes[3]))
        fecha_pluvio = fecha_reporte - dt.timedelta(days=1)
        tokens = partes[6].rstrip("=").split()
        if len(tokens) < 5:
            continue
        s3_idx = tokens.index("333") if "333" in tokens else len(tokens)
        s1 = tokens[3:s3_idx]
        ir = s1[0][0]
        mm = None
        traza = False
        if ir == "3":
            mm = 0.0
        elif ir in ("0", "1"):
            for g in s1[5:]:
                if len(g) == 5 and g.startswith("6") and g[1:].isdigit() and g[4] == "4":
                    mm = decodificar_rrr_synop(g[1:4])
                    traza = g[1:4] == "990"
                    break
        if mm is not None:
            filas.append(
                {
                    "fecha": fecha_pluvio,
                    "estacion": estacion,
                    "lluvia_24h_12z_mm": mm,
                    "traza_lluvia": traza,
                }
            )
    return filas


def descargar_dia_smn(fecha):
    try:
        r = requests.get(SMN_BASE.format(fecha=fecha), timeout=20)
        if not r.ok or "El archivo no existe" in r.text:
            return []
        return parsear_datohorario_smn(r.text)
    except requests.RequestException:
        return []


def descargar_synop_estacion(estacion, wmo, inicio="202611160000", fin="202612221200"):
    r = requests.get(OGIMET_SYNOP.format(wmo=wmo, inicio=inicio, fin=fin), timeout=30)
    r.raise_for_status()
    return parsear_lluvia_24h_synop(r.text, wmo, estacion), r.text


def extraer_synop_crudos_8a15dic(texto, wmo):
    """Devuelve las líneas SYNOP crudas de las 12 UTC correspondientes a los días pluviométricos 8-15/12/2026."""
    lineas = []
    for linea in texto.splitlines():
        if not linea.startswith(f"{wmo},"):
            continue
        partes = linea.split(",")
        if len(partes) < 7 or partes[4] != "12":
            continue
        fecha_pluvio = dt.date(int(partes[1]), int(partes[2]), int(partes[3])) - dt.timedelta(days=1)
        if dt.date(2026, 12, 8) <= fecha_pluvio <= dt.date(2026, 12, 15):
            lineas.append(linea)
    return lineas


def descargar_iem_sasj():
    """Complemento METAR (IEM) para Jujuy Aero (SASJ) en días sin publicación aún en SMN."""
    r = requests.get(IEM_URL, timeout=30)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text), na_values=["M"])
    df["valid"] = pd.to_datetime(df["valid"]) - pd.Timedelta(hours=3)  # UTC -> ART
    df["temp_c"] = pd.to_numeric(df["tmpc"], errors="coerce")
    df["humedad_pct"] = pd.to_numeric(df["relh"], errors="coerce")
    df["fecha"] = df["valid"].dt.date
    df["hora_art"] = df["valid"].dt.hour
    df["estacion"] = "jujuy_aero"
    df["fuente_temp"] = "IEM_METAR"
    df = df[df["fecha"] >= dt.date(2026, 11, 15)]
    return df[["fecha", "hora_art", "estacion", "temp_c", "humedad_pct", "fuente_temp"]]


def resumir_diario(horario, lluvia_synop):
    resumen = (
        horario.groupby(["fecha", "estacion"], as_index=False)
        .agg(
            tmax_c=("temp_c", "max"),
            tmin_c=("temp_c", "min"),
            n_horas=("temp_c", "count"),
            fuente_temp=("fuente_temp", "first"),
        )
    )
    # Solo informar máxima/mínima diaria cuando el día tiene cobertura horaria suficiente (>= 18 h)
    incompletos = resumen["n_horas"] < 18
    resumen.loc[incompletos, ["tmax_c", "tmin_c"]] = np.nan
    h15 = (
        horario[horario["hora_art"] == 15]
        .groupby(["fecha", "estacion"], as_index=False)
        .agg(t15_c=("temp_c", "mean"), hum15_pct=("humedad_pct", "mean"))
    )
    out = resumen.merge(h15, on=["fecha", "estacion"], how="left")
    if len(lluvia_synop):
        out = out.merge(lluvia_synop, on=["fecha", "estacion"], how="left")
    for col in ("t15_c", "tmax_c", "tmin_c", "hum15_pct", "lluvia_24h_12z_mm"):
        if col in out.columns:
            out[col] = out[col].round(2)
    return out.sort_values(["fecha", "estacion"]).reset_index(drop=True)


def construir_validacion_lluvia_ghcn():
    """Compara lluvia acumulada 8-15 dic en Jujuy Aero (GHCN-Daily) vs ERA5 (1991-2025)."""
    archivo = CRUDOS / "ARM00087046.csv"
    if not archivo.exists():
        archivo.write_bytes(requests.get(GHCN_URL, timeout=60).content)
    df = pd.read_csv(archivo, dtype={"DATE": str}, low_memory=False)
    pr = df[(df["ELEMENT"] == "PRCP") & df["Q_FLAG"].isna()].copy()
    pr["dt"] = pd.to_datetime(pr["DATE"])
    pr["mm"] = pr["DATA_VALUE"] / 10.0
    m = pr[(pr["dt"].dt.month == 12) & (pr["dt"].dt.day.between(8, 15)) & (pr["dt"].dt.year >= 1991)]
    por_anio = m.groupby(m["dt"].dt.year).agg(ghcn_mm=("mm", "sum"), dias_ghcn=("mm", "count"))
    era = pd.read_csv(DATOS / "lluvia_8a15dic.csv", index_col=0)["mm"].rename("era5_mm")
    comp = por_anio.join(era, how="inner").reset_index().rename(columns={"dt": "anio"})
    dias_era5 = 188 / 24  # ventana de 188 h usada en 2_descargar_lluvia_historica.py
    comp["ghcn_mm"] = comp["ghcn_mm"].round(1)
    comp["era5_mm"] = comp["era5_mm"].round(1)
    comp["ghcn_mm_dia"] = (comp["ghcn_mm"] / comp["dias_ghcn"]).round(2)
    comp["era5_mm_dia"] = (comp["era5_mm"] / dias_era5).round(2)
    comp["ratio_era5_ghcn_dia"] = (
        comp["era5_mm_dia"] / comp["ghcn_mm_dia"].replace(0, float("nan"))
    ).round(2)
    return comp


def generar_grafico_validacion(diario, salida=GRAFICOS / "5_validacion_smn_lluvia.png"):
    A, N, V, INK = "#2a78d6", "#eb6834", "#1b8a5a", "#33332f"
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "text.color": INK,
            "axes.edgecolor": "#bbb",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": "#ecebe6",
            "axes.axisbelow": True,
        }
    )

    era = pd.read_csv(DATOS / "era5_puntos.csv", parse_dates=["time"])
    t_era = era[era["var"] == "2m_temperature"].set_index("time")["jujuy"]
    t_era = t_era.set_axis(t_era.index.normalize())
    p_era_h = era[era["var"] == "total_precipitation"].set_index("time")["jujuy"].sort_index()
    gfs = pd.read_csv(DATOS / "gfs.csv", parse_dates=["fecha"]).set_index("fecha")
    sesgo = float((gfs.t15 - t_era).dropna().mean())

    d = diario.copy()
    d["fecha"] = pd.to_datetime(d["fecha"])
    aero = d[d["estacion"] == "jujuy_aero"].set_index("fecha")
    unju = d[d["estacion"] == "jujuy_unju"].set_index("fecha")

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.4, 7.0))

    # Panel 1: Temperatura 15 h ART
    ax1.plot(aero.index, aero["t15_c"], color="#111111", lw=2, label="SMN Jujuy Aero (observada 15 h)")
    ax1.plot(unju.index, unju["t15_c"], color=V, lw=1.8, ls="-.", label="SMN Jujuy U.N. (observada 15 h)")
    t26 = t_era["2026-11-15":"2026-12-15"]
    ax1.plot(t26.index, t26, color=A, lw=1.8, alpha=0.85, label="ERA5 (celda 25 km)")
    g26 = gfs.t15["2026-12-16":] - sesgo
    ax1.plot(g26.index, g26, color=N, lw=2, ls="--", marker="o", ms=4, label="GFS ajustado")
    ax1.set_title("Temperatura a las 15 h: estaciones SMN vs modelos (°C)", loc="left", fontweight="bold", pad=34)
    ax1.set_ylabel("°C")
    ticks = pd.date_range("2026-11-15", "2026-12-21", freq="6D")
    ax1.set_xticks(ticks, [f"{x.day}/{x.month}" for x in ticks])
    ax1.set_ylim(13, 37)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, 1.15), ncol=2, frameon=False, fontsize=8.8)

    # Panel 2: Lluvia diaria 8-14/12 en la misma ventana 12Z-12Z (7 días pluviométricos completos)
    dias = pd.date_range("2026-12-08", "2026-12-14")
    era_12z = [
        float(p_era_h.loc[day + pd.Timedelta(hours=13) : day + pd.Timedelta(days=1, hours=12)].sum())
        for day in dias
    ]
    unju_12z = [
        float(unju.loc[day, "lluvia_24h_12z_mm"]) if day in unju.index and pd.notna(unju.loc[day, "lluvia_24h_12z_mm"]) else np.nan
        for day in dias
    ]
    aero_12z = [
        float(aero.loc[day, "lluvia_24h_12z_mm"]) if day in aero.index and pd.notna(aero.loc[day, "lluvia_24h_12z_mm"]) else np.nan
        for day in dias
    ]
    gfs_d = [float(gfs.loc[day, "lluvia"]) if day in gfs.index and pd.notna(gfs.loc[day, "lluvia"]) else np.nan for day in dias]

    x = np.arange(len(dias))
    w = 0.2
    ax2.bar(x - 1.5 * w, era_12z, width=w, color=A, label=f"ERA5 12Z–12Z ({np.nansum(era_12z):.0f} mm)")
    ax2.bar(x - 0.5 * w, gfs_d, width=w, color=N, label=f"GFS 03Z–03Z ({np.nansum(gfs_d):.0f} mm)")
    ax2.bar(x + 0.5 * w, unju_12z, width=w, color=V, label=f"SMN Jujuy U.N. 12Z–12Z ({np.nansum(unju_12z):.1f} mm)")
    ax2.bar(x + 1.5 * w, aero_12z, width=w, color="#111111", label=f"SMN Jujuy Aero 12Z–12Z ({np.nansum(aero_12z):.1f} mm)")
    for serie_vals, offset in ((gfs_d, -0.5 * w), (unju_12z, 0.5 * w), (aero_12z, 1.5 * w)):
        for i, val in enumerate(serie_vals):
            if np.isnan(val):
                ax2.text(x[i] + offset, 1.5, "s/d", ha="center", va="bottom", fontsize=7.5, color="#777")
    ax2.set_xticks(x, [f"{day.day}/{day.month}" for day in dias])
    ax2.set_title("Lluvia diaria del 8 al 14/12/2026 (días pluviométricos 12Z–12Z, mm)", loc="left", fontweight="bold")
    ax2.set_ylabel("mm / 24 h")
    ax2.set_ylim(0, 74)
    ax2.grid(axis="x", visible=False)
    ax2.legend(loc="upper left", ncol=2, frameon=False, fontsize=8.8)

    fig.tight_layout(h_pad=2.2)
    fig.savefig(salida, dpi=150)
    plt.close(fig)


def main():
    fechas = [dt.date(2026, 11, 15) + dt.timedelta(days=k) for k in range(37)]
    with ThreadPoolExecutor(8) as ex:
        listas = list(ex.map(descargar_dia_smn, fechas))
    df_smn = pd.DataFrame([f for sub in listas for f in sub])

    df_iem = descargar_iem_sasj()
    fechas_smn_aero = set(df_smn[df_smn["estacion"] == "jujuy_aero"]["fecha"]) if len(df_smn) else set()
    horario = pd.concat([df_smn, df_iem[~df_iem["fecha"].isin(fechas_smn_aero)]], ignore_index=True)

    filas_lluvia = []
    synop_crudos = [
        "# Mensajes SYNOP WMO FM-12 (12 UTC, vía Ogimet) para los días pluviométricos 8 al 15/12/2026",
        "# Estaciones SMN: 87046 (Jujuy Aero), 87043 (Jujuy U.N.), 87007 (La Quiaca)",
    ]
    for clave, wmo in ESTACIONES_SMN.values():
        filas_est, texto_crudo = descargar_synop_estacion(clave, wmo)
        filas_lluvia.extend(filas_est)
        synop_crudos.extend(extraer_synop_crudos_8a15dic(texto_crudo, wmo))
    (DATOS / "synop_smn_8a15dic_2026.txt").write_text("\n".join(synop_crudos) + "\n", encoding="utf-8")
    df_lluvia = pd.DataFrame(filas_lluvia)

    diario = resumir_diario(horario, df_lluvia)
    diario.to_csv(DATOS / "smn_jujuy_nov_dic_2026.csv", index=False)
    print(f"SMN guardado: {len(diario)} filas ({diario['fecha'].min()} a {diario['fecha'].max()})")

    for est in ("jujuy_unju", "jujuy_aero", "la_quiaca"):
        sub = diario[
            (diario["estacion"] == est)
            & (diario["fecha"] >= dt.date(2026, 12, 8))
            & (diario["fecha"] <= dt.date(2026, 12, 15))
        ]
        print(f"  {est} lluvia 8-15 dic (12Z-12Z, n={sub['lluvia_24h_12z_mm'].notna().sum()} días): {sub['lluvia_24h_12z_mm'].sum():.1f} mm")

    lluvia_ghcn = construir_validacion_lluvia_ghcn()
    lluvia_ghcn.to_csv(DATOS / "validacion_lluvia_ghcn.csv", index=False)
    completos = lluvia_ghcn[lluvia_ghcn["dias_ghcn"] >= 7]
    print(
        f"GHCN lluvia 8-15 dic (1991-2025): {len(lluvia_ghcn)} años ({len(completos)} con >=7 días; "
        f"media GHCN={completos['ghcn_mm_dia'].mean():.1f} mm/día vs ERA5={completos['era5_mm_dia'].mean():.1f} mm/día)"
    )

    generar_grafico_validacion(diario)
    print("Gráfico guardado: graficos/5_validacion_smn_lluvia.png")


if __name__ == "__main__":
    main()
