"""Crea las tablas y las llena con préstamos inventados.

Uso:  python -m scripts.cargar_datos

OJO: borra y vuelve a crear las tablas cada vez que se ejecuta.
"""

import random
from datetime import date, timedelta
from pathlib import Path

import psycopg

from app.config import DATABASE_URL, FECHA_CORTE

CANTIDAD = 500
ESTADOS = ["CA", "TX", "FL", "NY", "IL"]
ESQUEMA = Path(__file__).parent.parent / "sql" / "schema.sql"


def generar(cantidad: int = CANTIDAD):
    azar = random.Random(42)  # semilla fija: siempre salen los mismos datos
    prestamos, cuotas = [], []

    for id_ in range(1, cantidad + 1):
        monto = azar.randrange(500, 10_001, 100)
        tasa = round(azar.uniform(12, 36), 2)
        plazo = azar.choice([6, 12, 18, 24])
        desembolso = date(2025, 1, 1) + timedelta(days=azar.randrange(640))
        prestamos.append((id_, azar.choice(ESTADOS), monto, tasa, plazo, desembolso))

        # Cuota fija (sistema francés)
        i = tasa / 100 / 12
        valor = round(monto * i / (1 - (1 + i) ** -plazo), 2)

        # Cerca del 12% de los clientes deja de pagar en algún momento
        deja_de_pagar = azar.randint(2, plazo) if azar.random() < 0.12 else None

        for numero in range(1, plazo + 1):
            vence = desembolso + timedelta(days=30 * numero)
            pago = None
            if deja_de_pagar is None or numero < deja_de_pagar:
                posible = vence + timedelta(days=azar.choice([-2, -1, 0, 0, 0, 3, 10]))
                pago = posible if posible <= FECHA_CORTE else None
            cuotas.append((id_, numero, vence, valor, pago))

    return prestamos, cuotas


def main():
    prestamos, cuotas = generar()
    # Todo ocurre en una transacción: si algo falla, no queda nada a medias.
    with psycopg.connect(DATABASE_URL) as conn, conn.cursor() as cur:
        cur.execute(ESQUEMA.read_text(encoding="utf-8"))
        with cur.copy("COPY prestamos FROM STDIN") as copy:
            for fila in prestamos:
                copy.write_row(fila)
        with cur.copy("COPY cuotas FROM STDIN") as copy:
            for fila in cuotas:
                copy.write_row(fila)
    print(f"Listo: {len(prestamos)} préstamos y {len(cuotas)} cuotas.")


if __name__ == "__main__":
    main()
