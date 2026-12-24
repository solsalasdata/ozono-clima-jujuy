const COLORES = {
  azul: "#2a78d6",
  naranja: "#eb6834",
  verde: "#1b8a5a",
  negro: "#222220",
  gris: "#8d8c85",
  banda: "rgba(180, 178, 168, 0.30)",
};

function fmtFecha(iso) {
  const [, m, d] = iso.split("-");
  return `${Number(d)}/${Number(m)}`;
}

function fmtNum(val, dec = 1) {
  if (val == null || Number.isNaN(Number(val))) return "s/d";
  return Number(val).toLocaleString("es-AR", {
    minimumFractionDigits: dec,
    maximumFractionDigits: dec,
  });
}

function renderKPIs(res) {
  const tieneSmn = res.lluvia_smn_unju_8a14dic_mm != null;
  const lluviaSub = tieneSmn
    ? `Misma ventana 12Z–12Z (8–14/12): ERA5 ${fmtNum(res.lluvia_era5_8a14dic_12z_mm, 1)} mm · GFS (06Z–06Z): ${fmtNum(res.lluvia_gfs_8a14dic_mm, 1)} mm`
    : `ERA5 (188 h): ${fmtNum(res.lluvia_era5_8a15dic_mm, 1)} mm vs GFS (06Z–06Z): ${fmtNum(res.lluvia_gfs_8a15dic_mm, 1)} mm`;

  const lluviaVal = tieneSmn
    ? `${fmtNum(res.lluvia_smn_unju_8a14dic_mm, 1)} mm`
    : `${fmtNum(res.lluvia_gfs_8a15dic_mm, 1)}–${fmtNum(res.lluvia_era5_8a15dic_mm, 1)} mm`;

  const cards = [
    {
      label: "Pico de calor (18/12, 15 h)",
      value: `+${fmtNum(res.calor_pico_anomalia_c, 1)} °C`,
      sub: `Sobre lo normal 1991–2020 (margen ±${fmtNum(res.calor_margen_c, 1)} °C)`,
    },
    {
      label: "Tendencia 1991–2026",
      value: `+${fmtNum(res.tendencia_c_por_decada, 2)} °C/déc.`,
      sub: `15/11 al 15/12 (p = ${fmtNum(res.tendencia_p, 3)})`,
    },
    {
      label: tieneSmn ? "Lluvia SMN 8 al 14/12" : "Lluvia 8 al 15/12",
      value: lluviaVal,
      sub: lluviaSub,
    },
    {
      label: "Ozono mínimo (Jujuy)",
      value: `${fmtNum(res.ozono_min_jujuy_du, 0)} DU`,
      sub: "ERA5 hasta 15/12 (GFS ajustado: ~251 DU el 21/12; agujero < 220 DU)",
    },
    {
      label: "Relación T vs Ozono",
      value: `${fmtNum(res.ozono_temp_r2_pct, 1)} %`,
      sub: `Varianza explicada (r = ${fmtNum(res.ozono_temp_r, 2)}, n = ${Number(res.ozono_temp_n).toLocaleString("es-AR")})`,
    },
  ];

  document.getElementById("kpis").innerHTML = cards
    .map(
      (c) => `
      <div class="kpi">
        <div class="kpi-label">${c.label}</div>
        <div class="kpi-value">${c.value}</div>
        <div class="kpi-sub">${c.sub}</div>
      </div>`
    )
    .join("");
}

function renderCharts(data) {
  const serie = data.serie_diaria;
  const labels = serie.map((d) => fmtFecha(d.fecha));

  // 1. Temperatura 15 h
  const tempDatasets = [
    {
      label: "p90 (1991–2020)",
      data: serie.map((d) => d.t_clim_p90),
      borderColor: "transparent",
      backgroundColor: COLORES.banda,
      pointRadius: 0,
      fill: "+1",
    },
    {
      label: "Rango habitual ERA5 (80 %)",
      data: serie.map((d) => d.t_clim_p10),
      borderColor: "transparent",
      backgroundColor: COLORES.banda,
      pointRadius: 0,
      fill: false,
    },
    {
      label: "Mediana ERA5 1991–2020",
      data: serie.map((d) => d.t_clim_p50),
      borderColor: COLORES.gris,
      borderWidth: 1.4,
      pointRadius: 0,
      tension: 0.25,
    },
    {
      label: "ERA5 2026",
      data: serie.map((d) => d.t_era5),
      borderColor: COLORES.azul,
      borderWidth: 2.2,
      pointRadius: 1.5,
      tension: 0.15,
    },
    {
      label: "GFS ajustado",
      data: serie.map((d) => d.t_gfs_adj),
      borderColor: COLORES.naranja,
      borderDash: [5, 4],
      borderWidth: 2.2,
      pointRadius: 3.5,
    },
  ];
  if (serie.some((d) => d.t_smn_aero != null)) {
    tempDatasets.push({
      label: "SMN Jujuy Aero (estación, +5,4 °C vs ERA5)",
      data: serie.map((d) => d.t_smn_aero),
      borderColor: COLORES.negro,
      borderWidth: 1.8,
      pointRadius: 1.5,
      hidden: true,
    });
  }
  new Chart(document.getElementById("chartTemp"), {
    type: "line",
    data: { labels, datasets: tempDatasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { filter: (item) => item.text !== "p90 (1991–2020)" } } },
      scales: { y: { title: { display: true, text: "°C" } } },
    },
  });

  // 2. Lluvia 8 al 14/12 (solo días completos de 24 h; alinea ERA5 a 12Z–12Z si hay SMN)
  const sub = serie.filter((d) => d.fecha >= "2026-12-08" && d.fecha <= "2026-12-14");
  const tieneSmn = sub.some((d) => d.lluvia_smn_unju != null);
  const rainDatasets = [
    {
      label: tieneSmn ? "ERA5 (12Z–12Z)" : "ERA5 (04Z–04Z)",
      data: sub.map((d) => (tieneSmn ? d.lluvia_era5_12z : d.lluvia_era5) ?? 0),
      backgroundColor: COLORES.azul,
    },
    { label: "GFS (03Z–03Z)", data: sub.map((d) => d.lluvia_gfs ?? 0), backgroundColor: COLORES.naranja },
  ];
  if (tieneSmn) {
    rainDatasets.push({
      label: "SMN Jujuy U.N. (12Z–12Z)",
      data: sub.map((d) => d.lluvia_smn_unju ?? 0),
      backgroundColor: COLORES.verde,
    });
  }
  new Chart(document.getElementById("chartRain"), {
    type: "bar",
    data: { labels: sub.map((d) => fmtFecha(d.fecha)), datasets: rainDatasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: { y: { title: { display: true, text: "mm / día" }, beginAtZero: true } },
    },
  });

  // 3. Ozono total
  new Chart(document.getElementById("chartOzone"), {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "ERA5 2026",
          data: serie.map((d) => d.o3_era5),
          borderColor: COLORES.azul,
          borderWidth: 2.2,
          pointRadius: 1.5,
        },
        {
          label: "GFS ajustado",
          data: serie.map((d) => d.o3_gfs_adj),
          borderColor: COLORES.naranja,
          borderDash: [5, 4],
          borderWidth: 2.2,
          pointRadius: 3.5,
        },
        {
          label: "Umbral agujero (220 DU)",
          data: serie.map(() => 220),
          borderColor: COLORES.negro,
          borderWidth: 1.2,
          pointRadius: 0,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: { y: { min: 210, max: 300, title: { display: true, text: "DU" } } },
    },
  });

  // 4. Dispersión Temperatura vs Ozono
  new Chart(document.getElementById("chartScatter"), {
    type: "scatter",
    data: {
      datasets: [
        {
          label: "Días 1991–2026",
          data: data.dispersion_ozono_temp.map((p) => ({ x: p.t, y: p.o })),
          backgroundColor: "rgba(42, 120, 214, 0.35)",
          pointRadius: 3,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { title: { display: true, text: "Temperatura: desvío respecto de lo normal (°C)" } },
        y: { title: { display: true, text: "Ozono: desvío respecto de lo normal (DU)" } },
      },
    },
  });
}

async function tryFetchJson(url) {
  try {
    const r = await fetch(url);
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}

async function renderMap(data) {
  const bounds = L.latLngBounds(data.estaciones.map((e) => [e.lat, e.lon]));
  const map = L.map("map").fitBounds(bounds, { padding: [26, 26] });
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap",
    maxZoom: 16,
  }).addTo(map);

  const badges = [];
  const deptos =
    (await tryFetchJson("data/departamentos.geojson")) ||
    (await tryFetchJson("../qgis/capas/departamentos.geojson"));
  if (deptos) {
    const deptosLayer = L.geoJSON(deptos, {
      style: (f) => ({
        color: "#163a66",
        weight: 1.2,
        fillColor: COLORES.azul,
        fillOpacity: Math.min(0.65, ((f.properties?.pct_cerca_cauce ?? 10) / 50) * 0.6),
      }),
      onEachFeature: (f, layer) => {
        const p = f.properties || {};
        const pob = p.pob_cerca_cauce != null ? Number(p.pob_cerca_cauce).toLocaleString("es-AR") : "s/d";
        const pct = p.pct_cerca_cauce != null ? fmtNum(p.pct_cerca_cauce, 1) : "s/d";
        layer.bindPopup(
          `<strong>${p.nombre || "Departamento"}</strong><br>Población cerca de cauce: ${pob} (${pct} %)`
        );
      },
    })
      .addTo(map)
      .bringToBack();
    bounds.extend(deptosLayer.getBounds());
    badges.push('<span class="badge ok">Capa de departamentos (QGIS)</span>');
  }

  for (const est of data.estaciones) {
    L.circleMarker([est.lat, est.lon], {
      radius: 7,
      color: "#163a66",
      fillColor: COLORES.naranja,
      fillOpacity: 0.9,
      weight: 2,
    })
      .addTo(map)
      .bindPopup(`<strong>${est.nombre}</strong><br>${est.tipo}<br><small>${est.detalle}</small>`);
  }

  const estacionPropia = await tryFetchJson("data/estacion_propia.json");
  if (estacionPropia?.lat && estacionPropia?.lon) {
    L.circleMarker([estacionPropia.lat, estacionPropia.lon], {
      radius: 8,
      color: "#0f5132",
      fillColor: COLORES.verde,
      fillOpacity: 0.95,
      weight: 2,
    })
      .addTo(map)
      .bindPopup(`<strong>${estacionPropia.nombre || "Estación propia"}</strong>`);
    bounds.extend([estacionPropia.lat, estacionPropia.lon]);
    badges.push('<span class="badge ok">Estación propia activa</span>');
  }

  map.fitBounds(bounds, { padding: [26, 26] });
  document.getElementById("integrationBadges").innerHTML = badges.join("");
  document.getElementById("mapStatus").textContent =
    `${data.estaciones.length} puntos de monitoreo activos en Jujuy.`;
}

async function init() {
  const res = await fetch("data/resumen.json");
  const data = await res.json();
  renderKPIs(data.resumen);
  renderCharts(data);
  await renderMap(data);
}

init();
