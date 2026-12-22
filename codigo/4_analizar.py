"""Estadísticas del informe: calor, cambios bruscos, lluvia, ozono y validación en superficie."""
import argparse

import pandas as pd
import requests
from comun import CRUDOS, DATOS
from scipy import stats


def serie(df, variable, columna="jujuy"):
    s = df[df["var"] == variable].set_index("time")[columna]
    return s.set_axis(s.index.normalize())


def desvio(s):
    """Diferencia con la media 1991-2026 de cada día del calendario."""
    return s - s.groupby(s.index.strftime("%m-%d")).transform("mean")


def calcular_resumen(datos_dir=DATOS):
    """Calcula las métricas del proyecto a partir de los CSV en datos_dir."""
    d = pd.read_csv(datos_dir / "era5_puntos.csv", parse_dates=["time"])
    t = serie(d, "2m_temperature")
    o = serie(d, "total_column_ozone")
    p_era_h = d[d["var"] == "total_precipitation"].set_index("time")["jujuy"].sort_index()
    gfs = pd.read_csv(datos_dir / "gfs.csv", parse_dates=["fecha"]).set_index("fecha")
    ll = pd.read_csv(datos_dir / "lluvia_8a15dic.csv", index_col=0).mm
    md = t.index.strftime("%m-%d")

    normal = t[(t.index.year <= 2020) & (md >= "12-01")]
    sesgo = (gfs.t15 - t).dropna()
    calor_dias = {}
    for dia in ("2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21"):
        x = float(gfs.t15[dia] - sesgo.mean())
        calor_dias[dia] = {
            "anomalia_c": round(x - float(normal.mean()), 2),
            "margen_c": round(float(sesgo.std()), 2),
            "percentil": round(float((normal < x).mean()), 4),
        }

    salto = t.groupby(t.index.year).diff().dropna().abs()
    anual = t[md >= "11-15"].groupby(t[md >= "11-15"].index.year).mean()
    reg = stats.linregress(anual.index, anual)

    z = pd.DataFrame({"t": t, "o": o}).dropna()
    z = z[z.index.strftime("%m-%d") >= "11-15"].apply(desvio)
    calor_ext = z.t > z.t.quantile(0.9)
    r_to = float(z.t.corr(z.o))

    u = serie(d, "total_column_ozone", "ushuaia")["2026-09-01":]
    a = serie(d, "total_column_ozone", "hole_mkm2")["2026-09-01":]

    resumen = {
        "calor_dias": calor_dias,
        "sesgo_gfs_era5_c": round(float(sesgo.mean()), 2),
        "cambio_entre_dias_1991_2020_c": round(float(salto[salto.index.year <= 2020].mean()), 2),
        "cambio_entre_dias_2026_c": round(float(salto[salto.index.year == 2026].mean()), 2),
        "tendencia_c_por_decada": round(float(reg.slope * 10), 2),
        "tendencia_p": round(float(reg.pvalue), 4),
        "lluvia_era5_2026_mm": round(float(ll[2026]), 1),
        "lluvia_era5_media_1991_2020_mm": round(float(ll[:2020].mean()), 1),
        "lluvia_era5_puesto_2026": int(ll.rank(ascending=False)[2026]),
        "lluvia_era5_total_anios": len(ll),
        "lluvia_era5_8a14dic_12z_mm": round(float(p_era_h.loc["2026-12-08 13:00":"2026-12-15 12:00"].sum()), 1),
        "lluvia_gfs_2026_mm": round(float(gfs.lluvia["2026-12-08":"2026-12-15"].sum()), 1),
        "ozono_temp_n": len(z),
        "ozono_temp_r": round(r_to, 3),
        "ozono_temp_r2": round(r_to**2, 4),
        "ozono_anomalia_dias_calurosos_du": round(float(z.o[calor_ext].mean()), 1),
        "ozono_min_jujuy_du": round(float(o["2026-09-01":].min()), 1),
        "ozono_min_ushuaia_du": round(float(u.min()), 1),
        "ozono_min_ushuaia_fecha": f"{u.idxmin():%Y-%m-%d}",
        "agujero_ultimo_dia": f"{a[a > 0].index.max():%Y-%m-%d}",
    }

    smn_csv = datos_dir / "smn_jujuy_nov_dic_2026.csv"
    if smn_csv.exists():
        smn = pd.read_csv(smn_csv, parse_dates=["fecha"])
        aero = smn[smn["estacion"] == "jujuy_aero"].set_index("fecha")
        unju = smn[smn["estacion"] == "jujuy_unju"].set_index("fecha")
        comp_aero = pd.concat([t.rename("era5"), aero["t15_c"].rename("smn")], axis=1).dropna()
        resumen["smn_jujuy_aero_era5_r"] = round(float(comp_aero.era5.corr(comp_aero.smn)), 2) if len(comp_aero) > 2 else None
        resumen["smn_jujuy_aero_era5_sesgo_c"] = round(float((comp_aero.era5 - comp_aero.smn).mean()), 1) if len(comp_aero) else None
        resumen["smn_jujuy_aero_t15_max_c"] = round(float(aero["t15_c"].max()), 1)
        resumen["smn_jujuy_unju_t15_max_c"] = round(float(unju["t15_c"].max()), 1)
        resumen["smn_jujuy_unju_lluvia_8a15dic_mm"] = round(float(unju.loc["2026-12-08":"2026-12-15", "lluvia_24h_12z_mm"].sum()), 1)
        resumen["smn_jujuy_aero_lluvia_8a15dic_mm"] = round(float(aero.loc["2026-12-08":"2026-12-15", "lluvia_24h_12z_mm"].sum()), 1)

    ghcn_ll_csv = datos_dir / "validacion_lluvia_ghcn.csv"
    if ghcn_ll_csv.exists():
        gl = pd.read_csv(ghcn_ll_csv)
        comp = gl[gl["dias_ghcn"] >= 7]
        if len(comp):
            resumen["ghcn_lluvia_n_anios"] = len(comp)
            resumen["ghcn_lluvia_media_mm_dia"] = round(float(comp["ghcn_mm_dia"].mean()), 1)
            resumen["ghcn_lluvia_era5_media_mm_dia"] = round(float(comp["era5_mm_dia"].mean()), 1)
            resumen["ghcn_lluvia_ratio_era5_ghcn"] = round(
                float(comp["era5_mm_dia"].mean() / comp["ghcn_mm_dia"].mean()), 2
            )

    return resumen, t


def validar_ghcn_temperatura(t, permitir_red=True):
    archivo = CRUDOS / "ARM00087046.csv"
    if not archivo.exists():
        if not permitir_red:
            return None
        archivo.write_bytes(
            requests.get("https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/ARM00087046.csv", timeout=60).content
        )
    e = pd.read_csv(archivo, dtype={"DATE": str}, low_memory=False)
    e = e[(e.ELEMENT == "TMAX") & e.Q_FLAG.isna()]
    # La estación fecha la máxima un día después que ERA5.
    e = pd.Series(e.DATA_VALUE.values / 10, index=pd.to_datetime(e.DATE) - pd.Timedelta(days=1))
    v = pd.concat([t.rename("era5"), e.rename("est")], axis=1, sort=True).dropna()
    return {
        "n": len(v),
        "r": round(float(v.era5.corr(v.est)), 2),
        "sesgo_c": round(float((v.era5 - v.est).mean()), 1),
    }


def main():
    parser = argparse.ArgumentParser(description="Estadísticas de ozono y clima en Jujuy.")
    parser.add_argument("--sin-red", action="store_true", help="No descargar GHCN-Daily si falta el archivo crudo.")
    args = parser.parse_args()

    res, t = calcular_resumen()

    print("== Calor (15 h)")
    for dia, info in res["calor_dias"].items():
        print(
            f"{dia}: {info['anomalia_c']:+.1f} °C respecto de lo normal "
            f"(margen {info['margen_c']:.1f}); supera al {info['percentil']:.1%} de los días"
        )

    print("== Cambio entre días")
    print(f"1991-2020: {res['cambio_entre_dias_1991_2020_c']:.2f} °C; 2026: {res['cambio_entre_dias_2026_c']:.2f} °C")

    print("== Tendencia, 15/11 al 15/12")
    print(f"{res['tendencia_c_por_decada']:+.2f} °C por década (p = {res['tendencia_p']:.3f})")

    print("== Lluvia del 8 al 15 de diciembre")
    print(
        f"ERA5 2026: {res['lluvia_era5_2026_mm']:.0f} mm (12Z-12Z del 8 al 14/12: {res['lluvia_era5_8a14dic_12z_mm']:.1f} mm); "
        f"media 1991-2020: {res['lluvia_era5_media_1991_2020_mm']:.0f} mm; "
        f"puesto {res['lluvia_era5_puesto_2026']} de {res['lluvia_era5_total_anios']}"
    )
    print(f"GFS 2026: {res['lluvia_gfs_2026_mm']:.0f} mm")
    if "smn_jujuy_unju_lluvia_8a15dic_mm" in res:
        print(
            f"SMN 2026 (SYNOP 24 h 12Z-12Z, 8-15/12): Jujuy U.N. = {res['smn_jujuy_unju_lluvia_8a15dic_mm']:.1f} mm; "
            f"Jujuy Aero = {res['smn_jujuy_aero_lluvia_8a15dic_mm']:.1f} mm"
        )

    print("== Ozono y temperatura")
    print(
        f"n = {res['ozono_temp_n']}; r = {res['ozono_temp_r']:.2f}; "
        f"explica el {res['ozono_temp_r2']:.1%}; ozono en días calurosos: {res['ozono_anomalia_dias_calurosos_du']:+.1f} DU"
    )
    print(f"Mínimo sobre Jujuy desde el 1/9/2026: {res['ozono_min_jujuy_du']:.0f} DU")
    print(f"Mínimo en Ushuaia: {res['ozono_min_ushuaia_du']:.0f} DU el {res['ozono_min_ushuaia_fecha']}")
    print(f"Último día con área bajo 220 DU: {res['agujero_ultimo_dia']}")

    if "smn_jujuy_aero_era5_r" in res:
        print("== Validación en superficie 2026 (SMN Jujuy Aero & U.N.)")
        print(
            f"Jujuy Aero 15 h vs ERA5: r = {res['smn_jujuy_aero_era5_r']:.2f}, "
            f"ERA5 - SMN = {res['smn_jujuy_aero_era5_sesgo_c']:+.1f} °C; "
            f"máx 15 h Aero = {res['smn_jujuy_aero_t15_max_c']:.1f} °C, U.N. = {res['smn_jujuy_unju_t15_max_c']:.1f} °C"
        )
    if "ghcn_lluvia_ratio_era5_ghcn" in res:
        print(
            f"GHCN-Daily lluvia histórica 8-15 dic (n = {res['ghcn_lluvia_n_anios']} años con >=7 días): "
            f"media GHCN = {res['ghcn_lluvia_media_mm_dia']:.1f} mm/día vs ERA5 = {res['ghcn_lluvia_era5_media_mm_dia']:.1f} mm/día "
            f"(ratio ERA5/GHCN = {res['ghcn_lluvia_ratio_era5_ghcn']:.2f}x)"
        )

    ghcn = validar_ghcn_temperatura(t, permitir_red=not args.sin_red)
    if ghcn:
        print("== Validación con la estación Jujuy (GHCN-Daily)")
        print(f"n = {ghcn['n']}; r = {ghcn['r']:.2f}; ERA5 menos estación: {ghcn['sesgo_c']:.1f} °C")


if __name__ == "__main__":
    main()
