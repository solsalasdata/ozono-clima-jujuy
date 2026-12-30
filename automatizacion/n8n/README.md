# Automatización diaria con n8n

Este flujo corre **una vez por día**, baja el pronóstico de hoy para Jujuy, guarda la corrida en Postgres y avisa por Telegram y/o email **solo si se supera un umbral**. Está pensado para aprender n8n con datos abiertos del mismo proyecto, y para mostrarlo con honestidad: no reemplaza un alerta del SMN ni el análisis histórico de ERA5.

## Qué hace

1. Un **Schedule Trigger** dispara el workflow a las 08:00 (zona `America/Argentina/Jujuy`). También hay un disparador manual, **Probar ahora**.
2. Pide temperatura y lluvia a la [Forecast API de Open-Meteo](https://open-meteo.com/en/docs) en el mismo punto del análisis (`-24.25`, `-65.25`). Si esa API responde 429 u otro error, prueba Open-Meteo GFS y, si también falla, [MET Norway Locationforecast](https://api.met.no/weatherapi/locationforecast/2.0/documentation).
3. Pide índice UV y ozono superficial a la [Air Quality API de Open-Meteo](https://open-meteo.com/en/docs/air-quality-api), la misma fuente CAMS que ya usa [`codigo/7_teledeteccion.py`](../../codigo/7_teledeteccion.py).
4. Un nodo Code calcula máximos del día y evalúa umbrales.
5. Inserta una fila en `corridas_clima_jujuy` (Postgres).
6. Si hay alerta **y** `ENVIAR_ALERTAS=true`, manda Telegram y email. Si el envío está apagado, la corrida igual queda guardada.

```mermaid
flowchart LR
  A[Schedule 08:00] --> C[Open-Meteo pronóstico]
  B[Probar ahora] --> C
  C --> D{¿Forecast OK?}
  D -->|sí| G[Open-Meteo calidad del aire]
  D -->|no| E[Open-Meteo GFS]
  E --> F{¿GFS OK?}
  F -->|sí| G
  F -->|no| H[MET Norway]
  H --> G
  G --> I[Evaluar umbrales]
  I --> J[(Postgres corridas_clima_jujuy)]
  J --> K{¿Umbral y envío habilitado?}
  K -->|sí| L[Telegram]
  K -->|sí| M[Email]
  K -->|no| N[Sin envío]
```

## Por qué estas fuentes

| Necesidad | Fuente elegida | Motivo |
| --- | --- | --- |
| Temperatura y lluvia de hoy | Open-Meteo Forecast API | Pública, sin API key, JSON liviano, incluye pronóstico horario. Encaja con un Schedule diario. |
| UV y ozono | Open-Meteo Air Quality (CAMS) | Ya está en el repo; no pide clave; da UV e ozono a nivel del suelo. |
| Respaldo 1 | Open-Meteo GFS API | El repo ya usa GFS de NOAA para los últimos días del análisis. Misma forma JSON. |
| Respaldo 2 | MET Norway Locationforecast | Pública, sin API key, pide un User-Agent. Cubre el caso en que el cupo diario de Open-Meteo está agotado. |

No se usa ERA5 acá: es reanálisis, llega tarde y el repo ya lo baja en `codigo/1_descargar_era5.py`. NASA POWER sirve para asimilación histórica, pero en la prueba del 30/12/2026 los días recientes vinieron vacíos (`-999`). El SMN no ofrece un JSON diario tan simple y estable para este ejercicio.

**Límite importante:** el análisis habla de ozono en **columna total (DU)** y de agujero bajo **220 DU**. Open-Meteo Air Quality entrega ozono **superficial** en µg/m³. Son magnitudes distintas. El umbral de 220 DU no se aplica a este flujo.

Los valores de Open-Meteo son de modelo, no de la estación SMN. El README principal ya documenta que ERA5 marca unos 8 °C menos que la máxima medida; un modelo de pronóstico también puede desviarse.

## Umbrales

| Variable | Umbral | Criterio |
| --- | --- | --- |
| Calor extremo | Tmax ≥ **34.5 °C** | Percentil 90 de Tmax del SMN SAT-TE Calor para Jujuy Aero (87046), Nota Técnica SMN 2021-111. El 18/12/2026 esa estación midió 34,8 °C a las 15 h. |
| Lluvia fuerte | ≥ **30 mm en 12 h** | Umbral amarillo del SMN para el Noroeste. Se calcula la ventana móvil de 12 h sobre la lluvia horaria. |
| UV alto | índice ≥ **11** | Banda **extrema** de la OMS. En Jujuy, a unos 1200 m, UV ≥ 8 (muy alto) se repite casi todos los días despejados de noviembre-diciembre. |
| Ozono alto | ≥ **100 µg/m³** | Guía OMS 2021 de media 8 h. Acá se usa el máximo horario del día como aproximación. |

El SAT-TE completo del SMN pide persistencia de Tmax **y** Tmin durante varios días. Este flujo solo mira la Tmax de hoy: es un aviso de aprendizaje, no el algoritmo oficial.

## Cómo levantarlo en local (gratis)

Hace falta Docker y Docker Compose.

```bash
cd automatizacion/n8n
cp .env.example .env
# Editá .env: claves de Postgres, N8N_ENCRYPTION_KEY y RUNNERS_AUTH_TOKEN.
# Podés generar secretos con: openssl rand -hex 32
docker compose up -d
```

Abrí [http://localhost:5678](http://localhost:5678) y creá el usuario dueño de la instancia.

La primera vez, Postgres crea el usuario `n8n_user` y la tabla con [`sql/schema.sql`](sql/schema.sql). Si el volumen ya existía, el init no se vuelve a correr: en ese caso aplicá el SQL a mano.

Para ver las corridas:

```bash
docker compose exec postgres psql -U n8n_admin -d n8n -c "SELECT id, fecha_objetivo, tmax_c, lluvia_12h_max_mm, uv_max, hay_alerta, motivos FROM corridas_clima_jujuy ORDER BY id DESC LIMIT 5;"
```

## Importar el workflow

1. En n8n: **Workflows → Import from File** y elegí [`workflow-alertas-clima-jujuy.json`](workflow-alertas-clima-jujuy.json).
2. Creá una credencial **Postgres** llamada `Postgres clima Jujuy`:
   - Host: `postgres` (nombre del servicio en Compose; en n8n Cloud, el host de tu base)
   - Database: `n8n`
   - User: `n8n_user`
   - Password: el de `POSTGRES_NON_ROOT_PASSWORD`
   - Puerto: `5432`
   - SSL: desactivado en local
3. Asigná esa credencial al nodo **Guardar corrida en Postgres**.
4. Dejá `ENVIAR_ALERTAS=false` hasta tener Telegram o email. Ejecutá **Probar ahora**.
5. Activá el workflow para que el Schedule quede vivo.

El JSON **no trae credenciales**. Los nodos **Avisar por Telegram** y **Avisar por email** vienen **desactivados**: n8n no deja correr el workflow si un nodo activo pide una credencial que todavía no existe. Cuando cargues la credencial, activalos (clic derecho → Activate) y poné `ENVIAR_ALERTAS=true`.

## Telegram (opcional)

1. En Telegram, hablale a [@BotFather](https://t.me/BotFather), creá un bot y copiá el token.
2. En n8n: **Credentials → Telegram API** y pegá el token. Asignalo al nodo **Avisar por Telegram** y activá ese nodo.
3. Escribile un mensaje al bot y obtené tu `chat id` (por ejemplo con `getUpdates` de la API de Telegram).
4. Poné `TELEGRAM_CHAT_ID` en `.env` y `ENVIAR_ALERTAS=true`. Reiniciá n8n: `docker compose up -d`.

## Email (opcional)

1. En n8n creá una credencial **SMTP** (Gmail con contraseña de aplicación, u otro proveedor).
2. Asignala al nodo **Avisar por email** y activá ese nodo.
3. Completá `ALERTA_EMAIL_FROM` y `ALERTA_EMAIL_TO` en `.env`.
4. `ENVIAR_ALERTAS=true` y reinicio.

Podés usar solo Telegram, solo email, o ambos. Si un canal no tiene credencial y el envío está habilitado, esa rama va a fallar: desactivá el nodo que no uses.

## n8n Cloud

1. Creá una base Postgres accesible desde internet (el Postgres de Compose vive en tu máquina y Cloud no lo ve).
2. Ejecutá [`sql/schema.sql`](sql/schema.sql) en esa base.
3. En n8n Cloud: **Import from File** con el mismo JSON.
4. Creá la credencial Postgres con el host, usuario y SSL que te dé el proveedor.
5. El Schedule usa la zona horaria del workflow (`America/Argentina/Jujuy`).
6. Las variables `ENVIAR_ALERTAS`, `TELEGRAM_CHAT_ID` y las de email no existen igual que en Compose. En Cloud, abrí el nodo **Evaluar umbrales** y, si hace falta, reemplazá `$env.ENVIAR_ALERTAS` por `true` cuando quieras avisos. Completá chat id y correos en los nodos de envío.

## Prueba hecha al armar esta carpeta

El 30/12/2026 se levantó Compose, se importó el workflow y se ejecutó **Probar ahora** con `ENVIAR_ALERTAS=false`. La corrida quedó en Postgres (`hay_alerta=false`) y no se llamó a Telegram ni a email. El detalle está en [`verificacion.md`](verificacion.md).

## Validar sin secretos

Desde la raíz del repo, con las dependencias de Python ya instaladas:

```bash
python automatizacion/n8n/validar.py
pytest -v tests/test_n8n_automatizacion.py
```

Eso comprueba el JSON, que no haya tokens embebidos, y que Open-Meteo responda para Jujuy.

## Qué es opcional

- Telegram y email: el flujo sirve igual solo guardando en Postgres.
- n8n Cloud: el camino principal es self-hosted con este Compose.
- El disparador manual: útil para probar; el Schedule es el que corre todos los días.

## Licencia y atribución

Open-Meteo / CAMS: CC BY 4.0 para uso no comercial. Citá Open-Meteo y CAMS si reutilizás los datos. MET Norway pide atribución y un User-Agent identificable. El código de esta carpeta sigue la licencia MIT del repo.
