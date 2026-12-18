# AcadAgent-UTPL

Backend para la homologación de asignaturas y la validación de propuestas TIC.

## Requisitos

- Docker Desktop con el motor en ejecución.
- Un archivo `.env` en la raíz, configurado a partir de `.env.example`.

## Arranque

```powershell
docker compose up -d --build
```

## Frontend y CORS

La URL base del backend para el frontend local es `http://localhost:8000/api/v1`.
Configura en `.env` los origenes permitidos como una lista JSON:

```dotenv
CORS_ALLOWED_ORIGINS='["http://localhost:5173","http://localhost:3000","http://127.0.0.1:5173","http://127.0.0.1:3000"]'
```

Cada origen incluye protocolo, host y puerto, sin rutas ni barra final.
En produccion, reemplaza estos valores por el origen HTTPS de tu frontend.
Si la lista esta vacia, no se habilita acceso desde otros origenes.
Despues de cambiar `.env`, recrea el backend para aplicar las variables:

```powershell
docker compose up -d --no-deps --force-recreate backend
```

El login devuelve `access_token`. Envia ese token en las siguientes peticiones:

```javascript
const response = await fetch("http://localhost:8000/api/v1/auth/me", {
  headers: { Authorization: `Bearer ${accessToken}` },
});
```

La autenticacion usa Bearer; no requiere `credentials: "include"` ni cookies.
Para enviar JSON, agrega `Content-Type: application/json`. Para subir archivos
con `FormData`, deja que el navegador establezca `Content-Type`.

## Servicios locales

| Servicio | Dirección |
|---|---|
| API interactiva | http://localhost:8000/docs |
| Salud de la API | http://localhost:8000/api/v1/health |
| pgAdmin web (opcional) | http://localhost:5050 |
| PostgreSQL desde Windows | localhost:5433 |
| Consola de MinIO | http://localhost:9001 |
| Estado de ChromaDB | http://localhost:8001/api/v2/heartbeat |
| Modelos de Ollama | http://localhost:11434/api/tags |

## Preparación inicial

1. En la consola de MinIO, crear el bucket indicado en `MINIO_BUCKET`.
2. En pgAdmin Desktop, registrar PostgreSQL con host `127.0.0.1`, puerto `5433`
   y las credenciales `POSTGRES_*` del entorno.
3. Descargar y comprobar los modelos locales.

```powershell
docker compose exec backend python -m scripts.download_models
```

Para usar pgAdmin web en Docker, define `PGADMIN_DEFAULT_EMAIL` y
`PGADMIN_DEFAULT_PASSWORD` en `.env` y ejecuta:

```powershell
docker compose -f compose.yaml -f compose.pgadmin.yaml up -d pgadmin
```

En pgAdmin web, usa host `postgres` y puerto `5432` al registrar PostgreSQL.
El backend y pgAdmin Desktop no requieren las variables `PGADMIN_DEFAULT_*`.

## Verificación

```powershell
docker compose exec backend python -m pytest -q
docker compose exec backend python -m scripts.check_services
```

## Uso diario

```powershell
docker compose up -d
docker compose stop
```
# acadagent-utpl-backend
