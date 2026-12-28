"""Etapa 5: Exporta docs/data/resumen.json para el tablero web estático (GitHub Pages)."""
import json
import shutil

import numpy as np
import pandas as pd
from comun import DATOS, RAIZ
from scipy import stats

DOCS_DATA = RAIZ / "docs" / "data"


def _serie(df, variable, columna="jujuy"):
    s = df[df["var"] == variable].set_index("time")[columna]
    return s.set_axis(s.index.normalize())


def _desvio(s):
    return s - s.groupby(s.index.strftime("%m-%d")).transform("mean")


def _climatologia(s):
    s = s[
        (s.index.year >= 1991)
        & (s.index.year <= 2020)
        & (s.index.strftime("%m-%d") >= "11-14")
        & (s.index.strftime("%m-%d") <= "12-15")
    ]
    doy = (s.index - pd.to_datetime(s.index.year.astype(str) + "-11-15")).days
    filas = [s[np.abs(doy - k) <= 3].quantile([0.1, 0.5, 0.9]).values for k in range(31)]
    return pd.DataFrame(filas, index=pd.date_range("2026-11-15", periods=31), columns=["p10", "p50", "p90"])


def _num(val):
    if val is None or pd.isna(val):
        return None
    return round(float(val), 2)


def construir_payload(datos_dir=DATOS):
    d = pd.read_csv(datos_dir / "era5_puntos.csv", parse_dates=["time"])
    t = _serie(d, "2m_temperature")
    o = _serie(d, "total_column_ozone")
    p_era5_h = d[d["var"] == "total_precipitation"].set_index("time").jujuy.sort_index()
    p_era5 = p_era5_h.copy()
    p_era5.index -= pd.Timedelta(hours=4)
    # Solo días completos de 24 h (el 15/12 termina a las 23 UTC = 20 h locales)
    p_era5 = p_era5.resample("D").sum()["2026-11-15":"2026-12-14"]

    gfs = pd.read_csv(datos_dir / "gfs.csv", parse_dates=["fecha"]).set_index("fecha")
    ll = pd.read_csv(datos_dir / "lluvia_8a15dic.csv", index_col=0).mm
    md = t.index.strftime("%m-%d")

    normal = t[(t.index.year <= 2020) & (md >= "12-01")]
    sesgo_t = (gfs.t15 - t).dropna()
    bt = float(sesgo_t.mean())
    bo = float((gfs.o3 - o).dropna().mean())

    anual = t[md >= "11-15"].groupby(t[md >= "11-15"].index.year).mean()
    reg = stats.linregress(anual.index, anual)

    z = pd.DataFrame({"t": t, "o": o}).dropna()
    z = z[z.index.strftime("%m-%d") >= "11-15"].apply(_desvio)
    r_to = float(z.t.corr(z.o))

    resumen = {
        "calor_pico_anomalia_c": round(float(gfs.t15["2026-12-18"] - bt - normal.mean()), 1),
        "calor_margen_c": round(float(sesgo_t.std()), 1),
        "tendencia_c_por_decada": round(float(reg.slope * 10), 2),
        "tendencia_p": round(float(reg.pvalue), 3),
        "lluvia_era5_8a15dic_mm": round(float(ll[2026]), 1),
        "lluvia_era5_8a14dic_12z_mm": round(float(p_era5_h.loc["2026-12-08 13:00":"2026-12-15 12:00"].sum()), 1),
        "lluvia_gfs_8a15dic_mm": round(float(gfs.lluvia["2026-12-08":"2026-12-15"].sum()), 1),
        "lluvia_gfs_8a14dic_mm": round(float(gfs.lluvia["2026-12-08":"2026-12-14"].sum()), 1),
        "ozono_min_jujuy_du": round(float(o["2026-09-01":].min()), 0),
        "ozono_temp_n": len(z),
        "ozono_temp_r": round(r_to, 2),
        "ozono_temp_r2_pct": round(r_to**2 * 100, 1),
    }

    # Fuentes opcionales (se incorporan automáticamente cuando existen en datos/)
    smn_path = datos_dir / "smn_jujuy_nov_dic_2026.csv"
    uv_path = datos_dir / "uv_ozono_diario.csv"
    stac_path = datos_dir / "catalogo_satelital_stac.csv"

    smn_aero = pd.DataFrame()
    smn_unju = pd.DataFrame()
    if smn_path.exists():
        smn = pd.read_csv(smn_path)
        smn_aero = smn[smn["estacion"] == "jujuy_aero"].set_index("fecha")
        smn_unju = smn[smn["estacion"] == "jujuy_unju"].set_index("fecha")
        if "lluvia_24h_12z_mm" in smn.columns:
            resumen["lluvia_smn_unju_8a15dic_mm"] = round(
                float(smn_unju.loc["2026-12-08":"2026-12-15", "lluvia_24h_12z_mm"].sum()), 1
            )
            resumen["lluvia_smn_unju_8a14dic_mm"] = round(
                float(smn_unju.loc["2026-12-08":"2026-12-14", "lluvia_24h_12z_mm"].sum()), 1
            )
            resumen["lluvia_smn_aero_8a15dic_mm"] = round(
                float(smn_aero.loc["2026-12-08":"2026-12-15", "lluvia_24h_12z_mm"].sum()), 1
            )

    uv_df = pd.read_csv(uv_path).set_index("fecha") if uv_path.exists() else pd.DataFrame()
    if len(uv_df):
        resumen["uv_max_2026"] = round(float(uv_df["uv_max"].max()), 1)

    ct, co = _climatologia(t), _climatologia(o)
    serie_diaria = []
    for f in pd.date_range("2026-11-15", "2026-12-21"):
        fs = f.strftime("%Y-%m-%d")
        era5_12z_sub = p_era5_h.loc[f + pd.Timedelta(hours=13) : f + pd.Timedelta(days=1, hours=12)]
        era5_12z = float(era5_12z_sub.sum()) if len(era5_12z_sub) == 24 else None
        serie_diaria.append(
            {
                "fecha": fs,
                "t_era5": _num(t.get(f)),
                "t_gfs_adj": _num(gfs.t15.get(f) - bt) if f >= pd.Timestamp("2026-12-16") and f in gfs.index else None,
                "t_clim_p10": _num(ct.p10.get(f)),
                "t_clim_p50": _num(ct.p50.get(f)),
                "t_clim_p90": _num(ct.p90.get(f)),
                "t_smn_aero": _num(smn_aero.loc[fs, "t15_c"]) if fs in smn_aero.index else None,
                "t_smn_unju": _num(smn_unju.loc[fs, "t15_c"]) if fs in smn_unju.index else None,
                "lluvia_era5": _num(p_era5.get(f)),
                "lluvia_era5_12z": _num(era5_12z),
                "lluvia_gfs": _num(gfs.lluvia.get(f)) if f in gfs.index else None,
                "lluvia_smn_unju": _num(smn_unju.loc[fs, "lluvia_24h_12z_mm"])
                if fs in smn_unju.index and "lluvia_24h_12z_mm" in smn_unju.columns
                else None,
                "lluvia_smn_aero": _num(smn_aero.loc[fs, "lluvia_24h_12z_mm"])
                if fs in smn_aero.index and "lluvia_24h_12z_mm" in smn_aero.columns
                else None,
                "o3_era5": _num(o.get(f)),
                "o3_gfs_adj": _num(gfs.o3.get(f) - bo) if f >= pd.Timestamp("2026-12-16") and f in gfs.index else None,
                "o3_clim_p10": _num(co.p10.get(f)),
                "o3_clim_p50": _num(co.p50.get(f)),
                "o3_clim_p90": _num(co.p90.get(f)),
                "uv_max": _num(uv_df.loc[fs, "uv_max"]) if fs in uv_df.index else None,
            }
        )

    dispersion = [
        {"t": round(float(row.t), 2), "o": round(float(row.o), 1), "anio": int(idx.year)}
        for idx, row in z.iterrows()
    ]

    estaciones = [
        {
            "nombre": "San Salvador de Jujuy (celda ERA5)",
            "lat": -24.25,
            "lon": -65.25,
            "tipo": "Reanálisis ERA5 / GFS",
            "detalle": f"Mínimo de ozono: {resumen['ozono_min_jujuy_du']:.0f} DU; tendencia: +{resumen['tendencia_c_por_decada']:.2f} °C/década",
        },
        {
            "nombre": "Jujuy U.N. (SMN 87043)",
            "lat": -24.167,
            "lon": -65.317,
            "tipo": "Estación SMN (1.302 m)",
            "detalle": "Estación urbana en San Salvador de Jujuy",
        },
        {
            "nombre": "Jujuy Aero (SMN 87046 / SASJ)",
            "lat": -24.383,
            "lon": -65.083,
            "tipo": "Estación SMN (909 m)",
            "detalle": "Estación de validación histórica GHCN-Daily (r = 0,90 con ERA5)",
        },
        {
            "nombre": "La Quiaca Observatorio (SMN 87007)",
            "lat": -22.10,
            "lon": -65.60,
            "tipo": "Estación SMN (3.459 m)",
            "detalle": "Referencia de altura en la Puna jujeña",
        },
    ]

    stac = []
    if stac_path.exists():
        stac_df = pd.read_csv(stac_path).head(12)
        for _, row in stac_df.iterrows():
            stac.append(
                {
                    "coleccion": row["coleccion"],
                    "fecha_utc": row["fecha_utc"],
                    "plataforma": row["plataforma"],
                    "producto": "" if pd.isna(row["producto"]) else str(row["producto"]),
                    "nubosidad_pct": _num(row["nubosidad_pct"]),
                }
            )

    return {
        "resumen": resumen,
        "serie_diaria": serie_diaria,
        "dispersion_ozono_temp": dispersion,
        "estaciones": estaciones,
        "catalogo_stac": stac,
    }


def main():
    payload = construir_payload()
    DOCS_DATA.mkdir(parents=True, exist_ok=True)
    destino = DOCS_DATA / "resumen.json"
    destino.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    # Copiar capa QGIS dentro de docs/data/ cuando exista, para que sea servida por GitHub Pages
    qgis_deptos = RAIZ / "qgis" / "capas" / "departamentos.geojson"
    if qgis_deptos.exists():
        shutil.copy2(qgis_deptos, DOCS_DATA / "departamentos.geojson")
    print(f"Exportado {destino} ({len(payload['serie_diaria'])} días, {len(payload['dispersion_ozono_temp'])} puntos)")


if __name__ == "__main__":
    main()
