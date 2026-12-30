# Ozono y clima en Jujuy

Análisis de datos abiertos sobre el calor, las lluvias y la capa de ozono en Jujuy, Argentina.
La pregunta inicial: ¿el calor extremo y los cambios bruscos de diciembre de 2026 tienen que ver con la capa de ozono?

**Respuesta de esta primera etapa:** los datos no lo muestran. En 1.116 días de noviembre y diciembre (1991-2026), la temperatura explica el 1,3 % de la variación del ozono sobre Jujuy, y el agujero de 2026 no llegó a la provincia.

![Temperatura, lluvia y ozono en Jujuy](graficos/1_calor_lluvia_ozono.png)

## Resultados

| Tema | Resultado |
| --- | --- |
| Calor | Unos 7 °C por encima de lo normal a las 15 h el 18, 20 y 21/12/2026 (margen de unos 3 °C) |
| Tendencia | +0,5 °C por década entre 1991 y 2026, del 15/11 al 15/12 |
| Cambios entre días | 2,7 °C en promedio en 2026; lo habitual es 3,0 °C |
| Lluvia, 8 al 15/12 | Medida por el SMN (SYNOP 24 h, 12Z–12Z): 19,0 a 22,7 mm (Jujuy Aero y Jujuy U.N.); GFS 30 mm; ERA5 la sobreestima con 238 mm |
| Ozono sobre Jujuy | Mínimo de 253 DU desde septiembre de 2026 en ERA5; el umbral de agujero es 220 DU |

![Mapa del ozono total](graficos/3_mapa_ozono.png)

## Mapa de riesgo de crecidas

![Personas cerca de los cauces en Jujuy](graficos/4_mapa_riesgo_crecidas.png)

Unas 141.000 personas viven a menos de 250 m de un río o arroyo y a no más de 5 m por encima. La mayoría está en San Salvador de Jujuy y Palpalá. El número depende mucho del criterio: va de 84.000 a 273.000 según la distancia y el desnivel, y baja a 45.000 si se cuentan solo los ríos. Sirve para elegir zonas a revisar; no es un mapa de inundación. El proyecto de QGIS, el método y sus límites están en [qgis/](qgis/README.md).

## Cómo reproducirlo

```bash
pip install -r requirements.txt
cd codigo
python 1_descargar_era5.py               # unos 10 GB de tráfico
python 2_descargar_lluvia_historica.py   # otros 12 GB, aproximadamente
python 3_descargar_gfs.py
python 4_analizar.py
python 5_graficos.py
python 6_validar_smn.py                  # validación en superficie (SMN, SYNOP y GHCN)
```

Los CSV ya están en `datos/`, así que `4_analizar.py` se puede correr directamente. `5_graficos.py` también: la primera vez baja unos pocos MB para el mapa de ozono y los límites de países, y los guarda en `datos/crudos/`.

## Validación en superficie (SMN)

Las estaciones oficiales del SMN confirman el pico de calor de diciembre (máximas a las 15 h de 34,8 °C en Jujuy Aero y 32,8 °C en Jujuy U.N. el 18/12; r = 0,95 con ERA5 en nov–dic 2026) y resuelven la discrepancia de lluvia del 8 al 15/12/2026: los reportes SYNOP de 24 h (día pluviométrico 12Z–12Z) registraron **22,7 mm en Jujuy U.N. (87043)**, **19,0 mm en Jujuy Aero (87046)** y **0,0 mm en La Quiaca (87007)**, en línea con GFS (30 mm) y mostrando una fuerte sobreestimación de ERA5 (228 mm en la misma ventana 12Z–12Z del 8 al 14/12). En el histórico GHCN-Daily (1991–2025, 7 años con ≥ 7 días observados), ERA5 ya duplicaba en promedio la tasa diaria de lluvia medida (12,0 vs 6,0 mm/día).

![Validación SMN de temperatura y lluvia](graficos/5_validacion_smn_lluvia.png)

## Límites

- ERA5 promedia celdas de unos 25 km. Sigue bien los cambios diarios de la estación del aeropuerto (r = 0,90 en 432 días), pero marca unos 8 °C menos que la máxima medida. Por eso se comparan diferencias con lo normal.
- Los días 16 a 21/12/2026 salen del modelo GFS, ajustado con 15 días en común con ERA5.
- La lluvia del 8 al 15/12/2026 ya se validó con las estaciones sinópticas del SMN (`19,0` a `22,7 mm`, con los mensajes SYNOP crudos guardados en `datos/synop_smn_8a15dic_2026.txt`); sumar pluviómetros provinciales permitiría cubrir mejor valles y quebradas.

## Próximas etapas

1. ~~Validar con mediciones del SMN~~ (hecho con `datohorario` y SYNOP 24 h; pendiente ampliar con pluviómetros locales).
2. ~~Sumar teledetección: Landsat, GPM y Sentinel-5P~~ (primer avance implementado en [`codigo/7_teledeteccion.py`](codigo/7_teledeteccion.py): catálogo STAC de Landsat y Sentinel-5P, CAMS y NASA POWER).
3. Mejorar el [mapa de riesgo](qgis/README.md) con los radios del censo y registros de crecidas.
4. Armar la [estación propia](estacion/README.md) con sensores de temperatura, humedad, lluvia y UV. El diseño y el programa ya están; falta el equipo.
5. Publicar un tablero web.
6. Automatizar un aviso diario con n8n (pronóstico Open-Meteo, Postgres y alerta solo si hay umbral): [`automatizacion/n8n/`](automatizacion/n8n/README.md).

## Fuentes

- ERA5, Copernicus Climate Change Service (ECMWF), por la copia abierta ARCO-ERA5 de Google. Contiene información modificada de Copernicus; ni la Comisión Europea ni el ECMWF son responsables de su uso.
- GFS y GHCN-Daily, NOAA.
- Límites de países: Natural Earth.
- Mapa de riesgo: Overture Maps, OpenStreetMap, Copernicus DEM y HRSL. [Detalle y licencias](qgis/README.md#fuentes-y-licencias).
- Índice UV y ozono superficial (a nivel del suelo): modelo CAMS (Copernicus Atmosphere Monitoring Service / ECMWF) vía [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api) (CC BY 4.0, uso no comercial; son estimaciones de modelo, no observaciones satelitales).
- Pronóstico diario de temperatura y lluvia para la automatización: [Open-Meteo Forecast API](https://open-meteo.com/en/docs) (sin API key; modelo, no estación SMN). Detalle en [`automatizacion/n8n/`](automatizacion/n8n/README.md).
- Precipitación y temperatura diaria de asimilación: [NASA POWER](https://power.larc.nasa.gov/) (dominio público / NASA Langley Research Center; producto `PRECTOTCORR` de asimilación `MERRA2`/`GEOSIT`).
- Catálogo de escenas Landsat Collection 2 Level-2 (USGS/NASA, dominio público) y Sentinel-5P L2 (ESA/Copernicus, acceso abierto): [Microsoft Planetary Computer STAC](https://planetarycomputer.microsoft.com/docs/overview/about).

## Licencia

El código se publica bajo la [licencia MIT](LICENSE). Los datos de origen conservan las condiciones de cada fuente.
