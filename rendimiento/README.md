# Rendimiento (k6)

Prueba de carga de `POST /avisos/comprobar` (T-231 de la 008) con el escenario y los umbrales de la constitución: 20 usuarios
virtuales durante 2 minutos, 50 explotaciones con 30 parcelas y 1 000 tratamientos cada una, menos del 1 % de fallos y p95 < 300 ms.
La prueba del resto de la API (T-67 de la 001) no está hecha.

## En el CI

`.github/workflows/rendimiento.yml` la ejecuta aparte del CI principal y falla si no se cumple un umbral. El escenario, la pausa de 1 s y los
umbrales son los mismos (`avisos.js`). Cambia el listado, que es ficticio y del mismo tamaño que el real (`listado_ficticio.py`), porque el del
MAPA no se versiona. Si falla, repite la carga con la API instrumentada (`desglose.py`) para saber dónde está el tiempo; esa carga no cuenta.

## A mano

Usa una base aparte, `cuaderno_k6`, y otro contenedor de la API: no escribe en la base de la demo. Desde la raíz, en Git Bash, con
Compose en marcha y las variables de `.env` cargadas (`set -a; . ./.env; set +a`):

```bash
export MSYS_NO_PATHCONV=1
URL_LOCAL="${URL_BASE_DATOS%/*}/cuaderno_k6"
URL_RED="postgresql+psycopg://$POSTGRES_USER:$POSTGRES_PASSWORD@db:5432/cuaderno_k6"

# 1. La base, con el listado y el corpus de la demo (solo se leen)
docker compose exec -T db createdb -U "$POSTGRES_USER" cuaderno_k6
(cd backend && URL_BASE_DATOS="$URL_LOCAL" uv run alembic upgrade head)
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --data-only -t cultivo_listado -t plaga_listado \
  -t producto_autorizado -t uso_autorizado -t norma -t fragmento | psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d cuaderno_k6'
(cd backend && URL_BASE_DATOS="$URL_LOCAL" uv run python ../rendimiento/sembrar.py)

# 2. La API del código actual, sin el modelo de búsqueda (los avisos no lo usan)
docker compose build api
docker run -d --name api-k6 --network cuaderno_default -e URL_BASE_DATOS="$URL_RED" -e URL_PUBLICA=https://localhost \
  -e SMTP_HOST=mailpit -e SMTP_PORT=1025 -e CORREO_REMITENTE=k6@localhost -e CUADERNO_MODELO= cuaderno-api

# 3. La carga (-e PAUSA=0 la mide sin pausa)
docker run --rm --network cuaderno_default -v "$(pwd -W)/rendimiento:/k6:ro" grafana/k6:2.4.0 run /k6/avisos.js

# 4. Recoger
docker rm -f api-k6
docker compose exec -T db dropdb -U "$POSTGRES_USER" cuaderno_k6
rm rendimiento/sesiones.json
```
