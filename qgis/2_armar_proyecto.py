"""Arma el proyecto de QGIS y exporta el mapa. Hay que correrlo con el Python de QGIS."""
from pathlib import Path

from qgis.core import (
    Qgis, QgsApplication, QgsColorRampShader, QgsCoordinateReferenceSystem, QgsFillSymbol, QgsGraduatedSymbolRenderer,
    QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap, QgsLayoutItemScaleBar, QgsLayoutPoint,
    QgsLayoutSize, QgsLineSymbol, QgsMapLayerLegendUtils, QgsPalLayerSettings, QgsPrintLayout, QgsProject, QgsRasterLayer, QgsRasterShader,
    QgsRendererRange, QgsSingleBandPseudoColorRenderer, QgsTextBufferSettings, QgsTextFormat, QgsUnitTypes,
    QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QLocale
from qgis.PyQt.QtGui import QColor, QFont

AQUI = Path(__file__).resolve().parent
CAPAS = AQUI / "capas"
SALIDA = AQUI.parent / "graficos" / "4_mapa_riesgo_crecidas.png"
MM = QgsUnitTypes.LayoutMillimeters
CLASES = [(1, 50, "#fbd3bd"), (50, 250, "#f29a6b"), (250, 1000, "#d9541e"), (1000, 1e9, "#7a2408")]
ALTURAS = [(300, "#f4f3ef", "300 m"), (1500, "#e2e0d9", "1500 m"), (3000, "#c9c7be", "3000 m"), (5000, "#a3a198", "5000 m")]


def capa(archivo, titulo):
    c = QgsVectorLayer(str(CAPAS / archivo), titulo, "ogr")
    assert c.isValid(), archivo
    return c


def formato(tamano, negrita=False):
    f = QgsTextFormat()
    fuente = QFont("DejaVu Sans")
    fuente.setBold(negrita)
    f.setFont(fuente)
    f.setSize(tamano)
    f.setColor(QColor("#33332f"))
    return f


def etiqueta(layout, texto, x, y, ancho, alto, tamano, negrita=False):
    e = QgsLayoutItemLabel(layout)
    e.setText(texto)
    e.setTextFormat(formato(tamano, negrita))
    layout.addLayoutItem(e)
    e.attemptMove(QgsLayoutPoint(x, y, MM))
    e.attemptResize(QgsLayoutSize(ancho, alto, MM))


QLocale.setDefault(QLocale("es_AR"))
QgsApplication.setPrefixPath(QgsApplication.prefixPath(), True)
app = QgsApplication([], False)
app.initQgis()
p = QgsProject.instance()
p.setCrs(QgsCoordinateReferenceSystem("EPSG:5345"))
p.setTitle("Jujuy: población cerca de los cauces")
p.setFilePathStorage(Qgis.FilePathType.Relative)

altura = QgsRasterLayer(str(CAPAS / "altura_500m.tif"), "Altura")
assert altura.isValid()
rampa = QgsColorRampShader(300, 5000)
rampa.setColorRampType(QgsColorRampShader.Interpolated)
rampa.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(c), t) for v, c, t in ALTURAS])
sombreado = QgsRasterShader()
sombreado.setRasterShaderFunction(rampa)
altura.setRenderer(QgsSingleBandPseudoColorRenderer(altura.dataProvider(), 1, sombreado))

rios = capa("rios.geojson", "Ríos")
rios.renderer().setSymbol(QgsLineSymbol.createSimple({"color": "#2a78d6", "width": "0.25"}))

celdas = capa("celdas_1km.geojson", "Personas cerca de un cauce, por km²")
rangos = []
for i, (a, b, color) in enumerate(CLASES):
    s = QgsFillSymbol.createSimple({"color": color, "outline_style": "no"})
    rangos.append(QgsRendererRange(a, b, s, f"{a} a {b}" if i < 3 else "Más de 1000"))
celdas.setRenderer(QgsGraduatedSymbolRenderer("pob_cerca_cauce", rangos))

dep = capa("departamentos.geojson", "Departamentos")
dep.renderer().setSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_color": "#55554f", "outline_width": "0.25"}))
ajustes = QgsPalLayerSettings()
ajustes.fieldName = "nombre"
f = formato(7.5, True)
halo = QgsTextBufferSettings()
halo.setEnabled(True)
halo.setSize(0.8)
halo.setColor(QColor("white"))
f.setBuffer(halo)
ajustes.setFormat(f)
dep.setLabeling(QgsVectorLayerSimpleLabeling(ajustes))
dep.setLabelsEnabled(True)

p.addMapLayers([altura, rios, celdas, dep])
raiz = p.layerTreeRoot()
raiz.setHasCustomLayerOrder(True)
raiz.setCustomLayerOrder([dep, celdas, rios, altura])

layout = QgsPrintLayout(p)
layout.initializeDefaults()
layout.setName("Mapa de crecidas")
layout.pageCollection().page(0).setPageSize(QgsLayoutSize(210, 194, MM))
mapa = QgsLayoutItemMap(layout)
layout.addLayoutItem(mapa)
mapa.attemptMove(QgsLayoutPoint(8, 26, MM))
mapa.attemptResize(QgsLayoutSize(146, 150, MM))
mapa.setCrs(p.crs())
mapa.setLayers([dep, celdas, rios, altura])
extension = altura.extent()
extension.scale(1.02)
mapa.zoomToExtent(extension)
etiqueta(layout, "Dónde vive gente cerca de los cauces en Jujuy", 8, 7, 194, 9, 15, True)
etiqueta(layout, "Personas a menos de 250 m de un río o arroyo y a no más de 5 m por encima. "
                 "Sirve para elegir zonas a revisar; no es un mapa de inundación.", 8, 16, 194, 10, 8.5)
leyenda = QgsLayoutItemLegend(layout)
layout.addLayoutItem(leyenda)
leyenda.setLinkedMap(mapa)
leyenda.setSyncMode(Qgis.LegendSyncMode.Manual)
for estilo, tam in ((Qgis.LegendComponent.Subgroup, 8.5), (Qgis.LegendComponent.SymbolLabel, 8)):
    leyenda.rstyle(estilo).setTextFormat(formato(tam, estilo == Qgis.LegendComponent.Subgroup))
leyenda.setWrapString("|")
nodo = leyenda.model().rootGroup().findLayer(celdas.id())
nodo.setCustomProperty("legend/title-label", "Personas cerca|de un cauce,|por km²")
nodo = leyenda.model().rootGroup().findLayer(altura.id())
nodo.setCustomProperty("legend/title-label", "Altura (m)")
QgsMapLayerLegendUtils.setLegendNodeOrder(nodo, [1])  # sin el rótulo "Band 1"
leyenda.model().refreshLayerLegend(nodo)
leyenda.attemptMove(QgsLayoutPoint(156, 40, MM))
escala = QgsLayoutItemScaleBar(layout)
layout.addLayoutItem(escala)
escala.setLinkedMap(mapa)
escala.setStyle("Single Box")
escala.setUnits(QgsUnitTypes.DistanceKilometers)
escala.setUnitLabel(" km")
escala.setUnitsPerSegment(50)
escala.setNumberOfSegments(2)
escala.setNumberOfSegmentsLeft(0)
escala.setTextFormat(formato(8))
escala.update()
escala.attemptMove(QgsLayoutPoint(10, 163, MM))
etiqueta(layout, "Fuentes: Overture Maps y OpenStreetMap (límites y cauces), Copernicus GLO-90 (altura), "
                 "Meta y CIESIN HRSL (población). POSGAR 2007, faja 3.", 8, 181, 194, 12, 7.5)
p.layoutManager().addLayout(layout)

assert p.write(str(AQUI / "mapa_riesgo_jujuy.qgz")), p.error()
ajuste = QgsLayoutExporter.ImageExportSettings()
ajuste.dpi = 150
assert QgsLayoutExporter(layout).exportToImage(str(SALIDA), ajuste) == QgsLayoutExporter.Success
print("Proyecto y mapa guardados")
app.exitQgis()
