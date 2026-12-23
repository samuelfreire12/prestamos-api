# API de préstamos

API de solo lectura sobre una cartera de préstamos **con datos inventados**, hecha con FastAPI y PostgreSQL.

- **Demo:** ==> Available at your primary URL https://prestamos-api-0dfe.onrender.com (si está dormida, tarda cerca de un minuto en despertar)

```
Visitante ──> Render (FastAPI) ──> Neon (PostgreSQL)
                  ▲
GitHub ───────────┘  cada cambio se prueba y se publica
```

## Qué ofrece

| Dirección | Qué devuelve |
|---|---|
| `/docs` | Documentación interactiva |
| `/salud` | Si la API y la base de datos responden |
| `/prestamos` | Lista por páginas, con filtro por estado |
| `/prestamos/{id}` | Un préstamo y el avance de sus pagos |
| `/resumen` | Cartera y mora por estado |

## Correrlo en tu computador

Necesitas Python 3.10 o superior y una base de datos PostgreSQL (sirve la gratuita de Neon).

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

**Mac o Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Abre `.env`, pega tu `DATABASE_URL` y ejecuta:

```bash
python -m scripts.cargar_datos      # crea las tablas y las llena (borra lo anterior)
pytest                              # corre las pruebas
uvicorn app.main:app --reload       # abre http://127.0.0.1:8000/docs
```

## Publicarlo en Render

Crea un **Web Service** desde tu repositorio con estos valores:

| Campo | Valor |
|---|---|
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Variable de entorno | `DATABASE_URL` = tu dirección de Neon |

## Decisiones técnicas

- **Paginación por `id`, no por `OFFSET`:** la última página cuesta lo mismo que la primera.
- **Consultas con parámetros:** los valores del visitante nunca se pegan al SQL, lo que evita inyección.
- **Pool con verificación:** Neon se duerme sin uso y cierra conexiones; el pool las descarta y abre otras.
- **Fecha de corte fija:** la mora se calcula al 1 de diciembre de 2026 para que los resultados no cambien con el tiempo.
