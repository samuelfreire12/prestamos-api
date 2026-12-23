"""Pruebas de la API contra una base de datos real con los datos ya cargados.

Solo leen: puedes correrlas contra Neon sin dañar nada.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


def test_salud(cliente):
    respuesta = cliente.get("/salud")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}


def test_filtra_por_estado(cliente):
    filas = cliente.get("/prestamos", params={"estado": "CA", "limite": 100}).json()
    assert filas
    assert {f["estado_cliente"] for f in filas} == {"CA"}


def test_las_paginas_no_repiten_prestamos(cliente):
    primera = cliente.get("/prestamos", params={"limite": 10}).json()
    segunda = cliente.get(
        "/prestamos", params={"limite": 10, "despues_de": primera[-1]["id"]}
    ).json()
    assert len(primera) == len(segunda) == 10
    assert segunda[0]["id"] > primera[-1]["id"]


def test_detalle_es_coherente(cliente):
    p = cliente.get("/prestamos/1").json()
    assert p["id"] == 1
    assert p["cuotas_pagadas"] + p["cuotas_vencidas"] <= p["plazo_meses"]


def test_prestamo_que_no_existe(cliente):
    assert cliente.get("/prestamos/999999").status_code == 404


@pytest.mark.parametrize(
    "direccion",
    ["/prestamos?limite=5000", "/prestamos?estado=california", "/prestamos/abc"],
)
def test_rechaza_datos_invalidos(cliente, direccion):
    assert cliente.get(direccion).status_code == 422


def test_resumen_cuenta_todos_los_prestamos(cliente):
    filas = cliente.get("/resumen").json()
    assert sum(f["prestamos"] for f in filas) == 500
    assert all(0 < f["porcentaje_en_mora"] < 50 for f in filas)
