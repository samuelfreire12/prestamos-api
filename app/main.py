"""API de préstamos: cada función de abajo es una dirección que se puede visitar."""

from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.responses import RedirectResponse
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from app.config import DATABASE_URL, FECHA_CORTE

# El pool reutiliza conexiones. "check" descarta las que Neon cerró al dormirse.
pool = ConnectionPool(
    DATABASE_URL,
    min_size=0,
    max_size=5,
    open=False,
    check=ConnectionPool.check_connection,
    kwargs={"row_factory": dict_row},
)


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    pool.open()
    yield
    pool.close()


app = FastAPI(
    title="API de préstamos",
    description="Proyecto de portafolio. Todos los datos son inventados.",
    version="0.1.0",
    lifespan=ciclo_de_vida,
)


# --- Forma de las respuestas (FastAPI las valida y las documenta) ---


class Prestamo(BaseModel):
    id: int
    estado_cliente: str
    monto: float
    tasa_anual: float
    plazo_meses: int
    fecha_desembolso: date


class DetallePrestamo(Prestamo):
    cuotas_pagadas: int
    cuotas_vencidas: int
    total_pagado: float


class ResumenEstado(BaseModel):
    estado_cliente: str
    prestamos: int
    monto_total: float
    prestamos_en_mora: int
    porcentaje_en_mora: float


# --- Direcciones ---


@app.get("/", include_in_schema=False)
def inicio():
    return RedirectResponse("/docs")


@app.get("/salud")
def salud():
    """Confirma que la API responde y que llega a la base de datos."""
    with pool.connection() as conn:
        conn.execute("SELECT 1")
    return {"estado": "ok"}


@app.get("/prestamos")
def listar_prestamos(
    estado: Annotated[str | None, Query(pattern="^[A-Z]{2}$", examples=["CA"])] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
    despues_de: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
) -> list[Prestamo]:
    """Lista préstamos por páginas. Para la siguiente, envía el último id en `despues_de`."""
    sql = """
        SELECT *
        FROM prestamos
        WHERE id > %(despues_de)s
          AND (%(estado)s::text IS NULL OR estado_cliente = %(estado)s)
        ORDER BY id
        LIMIT %(limite)s
    """
    parametros = {"estado": estado, "limite": limite, "despues_de": despues_de}
    with pool.connection() as conn:
        return conn.execute(sql, parametros).fetchall()


@app.get("/prestamos/{prestamo_id}")
def ver_prestamo(
    prestamo_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
) -> DetallePrestamo:
    """Muestra un préstamo con el avance de sus pagos."""
    sql = """
        SELECT p.*,
               COUNT(c.fecha_pago) AS cuotas_pagadas,
               COUNT(*) FILTER (
                   WHERE c.fecha_pago IS NULL AND c.fecha_vencimiento < %(corte)s
               ) AS cuotas_vencidas,
               COALESCE(SUM(c.valor) FILTER (WHERE c.fecha_pago IS NOT NULL), 0)
                   AS total_pagado
        FROM prestamos p
        JOIN cuotas c ON c.prestamo_id = p.id
        WHERE p.id = %(id)s
        GROUP BY p.id
    """
    parametros = {"id": prestamo_id, "corte": FECHA_CORTE}
    with pool.connection() as conn:
        fila = conn.execute(sql, parametros).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Préstamo no encontrado")
    return fila


@app.get("/resumen")
def resumen() -> list[ResumenEstado]:
    """Cartera por estado. En mora = al menos una cuota con más de 30 días de atraso."""
    sql = """
        WITH mora AS (
            SELECT DISTINCT prestamo_id
            FROM cuotas
            WHERE fecha_pago IS NULL
              AND fecha_vencimiento < %(corte)s::date - 30
        )
        SELECT p.estado_cliente,
               COUNT(*)             AS prestamos,
               SUM(p.monto)         AS monto_total,
               COUNT(m.prestamo_id) AS prestamos_en_mora,
               ROUND(100.0 * COUNT(m.prestamo_id) / COUNT(*), 1) AS porcentaje_en_mora
        FROM prestamos p
        LEFT JOIN mora m ON m.prestamo_id = p.id
        GROUP BY p.estado_cliente
        ORDER BY monto_total DESC
    """
    with pool.connection() as conn:
        return conn.execute(sql, {"corte": FECHA_CORTE}).fetchall()
