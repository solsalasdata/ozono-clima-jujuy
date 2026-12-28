# Mapa de riesgo de crecidas

Muestra cuánta gente vive cerca de los ríos y arroyos de Jujuy, y a poca altura sobre ellos. Es una primera selección de zonas para revisar en detalle.

Para verlo, abrí `mapa_riesgo_jujuy.qgz` en QGIS. Las capas ya están en `capas/`.

## Resultados

| Departamento | Personas cerca de un cauce | Parte de su población |
| --- | ---: | ---: |
| Doctor Manuel Belgrano | 77.900 | 26,5 % |
| Palpalá | 22.300 | 35,8 % |
| San Pedro | 9.400 | 11,8 % |
| Yavi | 5.200 | 22,7 % |
| Tilcara | 4.800 | 32,4 % |

La tabla completa está en `capas/resumen_departamentos.csv`.

## Método

1. La población (30 m) y la altura (90 m) se pasan a una grilla de 100 m. La población se suma; no se interpola.
2. Para cada píxel se busca el cauce más cercano y se calculan la distancia y la diferencia de altura.
3. Se cuentan las personas a 250 m o menos y a no más de 5 m por encima.
4. El resultado se agrupa en celdas de 1 km² y por departamento.

El criterio cambia mucho el total:

| Distancia | Desnivel | Personas |
| ---: | ---: | ---: |
| 100 m | 5 m | 84.000 |
| 250 m | 3 m | 117.000 |
| **250 m** | **5 m** | **141.000** |
| 250 m | 10 m | 168.000 |
| 500 m | 5 m | 221.000 |
| 500 m | 10 m | 273.000 |

Con el criterio principal, pero contando solo los ríos y no los arroyos, son 45.000.

Con los cauces del IGN en lugar de los de OpenStreetMap, el resultado es parecido: 173.000 personas con todos los cauces y 49.000 con los perennes. Unas 120.000 quedan marcadas con las dos fuentes. Se calcula con `3_contrastar_ign.py`.

### Contraste con el censo

`4_contrastar_censo.py` repite la cuenta con los datos del INDEC: los habitantes de cada radio censal de 2010 se reparten entre sus zonas pobladas y se ajustan al total de 2022 de cada departamento. Así, la población suma las 811.611 personas del Censo 2022.

- **El total casi no cambia:** 141.000 personas cerca de un cauce, igual que con el criterio principal. Es en parte una coincidencia: si solo se ajusta la estimación original a los totales de 2022, da 153.000.
- **El reparto por departamento sí cambia.** Conviene mirar las dos cuentas antes de priorizar una zona:

| Departamento | Estimación original | Con el censo |
| --- | ---: | ---: |
| Doctor Manuel Belgrano | 77.900 | 77.600 |
| Palpalá | 22.300 | 28.800 |
| San Pedro | 9.400 | 7.200 |
| Yavi | 5.200 | 2.600 |
| El Carmen | 4.100 | 1.000 |

La diferencia viene de que la estimación original ubica a más gente en radios rurales que el censo de 2010. Ninguna de las dos es exacta: el censo por radio no refleja los barrios que crecieron después de 2010. La tabla completa está en `capas/contraste_censo.csv`.

## Límites

- No es un modelo de inundación: no tiene en cuenta el caudal, las defensas, los desagües ni la pendiente.
- Se usa el cauce más cercano en línea recta, que puede no ser el que desborda en ese lugar.
- El modelo de altura incluye techos y árboles, y su error es parecido al desnivel de 5 m que se usa.
- La población es una estimación: suma 747.000 personas, un 8 % menos que las [811.611 del Censo 2022](https://www.indec.gob.ar/ftp/cuadros/poblacion/c2022_jujuy_est_c1_10.xlsx). Ver el contraste con el censo.
- Los cauces vienen de OpenStreetMap, que no cubre todas las zonas con el mismo detalle.
- Falta contrastarlo con crecidas registradas.

## Capas

Los GeoJSON están en WGS 84 (EPSG:4326) y sirven también para el tablero web.

| Archivo | Campos |
| --- | --- |
| `celdas_1km.geojson` | `poblacion`, `pob_cerca_cauce`, `altura_m` (media ponderada por población) |
| `departamentos.geojson` | `nombre`, `poblacion`, `pob_cerca_cauce`, `pct_cerca_cauce`, `altura_media_pob_m`, `pob_bajo_1500m` |
| `rios.geojson` | `nombre` |
| `altura_500m.tif` | Altura media en metros (EPSG:5345) |

## Cómo rehacerlo

```bash
pip install -r qgis/requirements.txt
python qgis/1_preparar_capas.py    # cerca de un minuto
python qgis/2_armar_proyecto.py    # con el Python de QGIS 4
python qgis/3_contrastar_ign.py    # opcional, unos dos minutos
python qgis/4_contrastar_censo.py  # opcional, cerca de un minuto
```

## Fuentes y licencias

- Límites y cauces: [Overture Maps](https://overturemaps.org), con datos de © colaboradores de OpenStreetMap. Las capas derivadas `rios.geojson`, `departamentos.geojson` y `celdas_1km.geojson` se comparten bajo [ODbL](https://opendatacommons.org/licenses/odbl/), no bajo la licencia MIT del código.
- Altura: Copernicus DEM GLO-90. © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, provisto bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados.
- Red de ríos usada para comparar: Instituto Geográfico Nacional.
- Radios censales de 2010 y población de 2022, usados para comparar: INDEC, 2015, *Unidades Geoestadísticas. Cartografía y códigos geográficos del Sistema Estadístico Nacional*, y Censo 2022, cuadro 1.10. La cartografía no se incluye en el repositorio: el INDEC prohíbe comercializarla.
- Población: High Resolution Settlement Layer, de Meta y CIESIN (Universidad de Columbia), CC BY 4.0.
