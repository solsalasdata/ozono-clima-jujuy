# Verificación local (30/12/2026)

Esto documenta lo que se pudo correr de verdad en la VM de trabajo. No incluye secretos.

## APIs públicas

`python automatizacion/n8n/validar.py` respondió:

- Workflow OK: 15 nodos
- Pronóstico Open-Meteo Forecast: Tmax 28.1 °C, lluvia 12 h máx 10.8 mm
- Calidad del aire CAMS: UV máx 10.75, ozono superficial máx 93 µg/m³
- Evaluación: `hay_alerta=False` (ningún umbral superado)

## n8n + Postgres con Docker Compose

Se levantó `docker.n8n.io/n8nio/n8n:3.7.6`, `n8nio/runners:3.7.6` y `postgres:16.6-alpine`.
`ENVIAR_ALERTAS=false`. Telegram y email quedaron desactivados.

La ejecución manual (`Probar ahora`, execution 4) terminó en **success**. En el contenedor de n8n, Open-Meteo Forecast y GFS devolvieron 429 (cupo diario de esa IP). El flujo usó el respaldo MET Norway y la Air Quality API, que sí respondieron.

Fila guardada:

```
id=1 fecha=2026-12-30 tmax=27.80 tmin=17.00 lluvia_12h=13.40 lluvia_24h=13.80
uv=10.75 ozono_sup=93.00 hay_alerta=false enviar_alertas=false
fuente_meteo=met-norway fuente_aire=open-meteo-cams
```

Nodos de Telegram y email: no se ejecutaron. Último nodo: `Sin envio`.

## Qué no se verificó

- Envío real por Telegram o email (hace falta bot, chat id y SMTP de Sol).
- n8n Cloud.
- El Schedule de las 08:00 en un día siguiente: solo se disparó a mano.
