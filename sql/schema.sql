-- Modelo mínimo: un préstamo tiene muchas cuotas.
DROP TABLE IF EXISTS cuotas;
DROP TABLE IF EXISTS prestamos;

CREATE TABLE prestamos (
    id                 INTEGER PRIMARY KEY,
    estado_cliente     CHAR(2)        NOT NULL,
    monto              NUMERIC(10, 2) NOT NULL CHECK (monto > 0),
    tasa_anual         NUMERIC(5, 2)  NOT NULL CHECK (tasa_anual >= 0),
    plazo_meses        SMALLINT       NOT NULL CHECK (plazo_meses > 0),
    fecha_desembolso   DATE           NOT NULL
);

CREATE TABLE cuotas (
    prestamo_id        INTEGER        NOT NULL REFERENCES prestamos (id),
    numero             SMALLINT       NOT NULL CHECK (numero > 0),
    fecha_vencimiento  DATE           NOT NULL,
    valor              NUMERIC(10, 2) NOT NULL CHECK (valor > 0),
    fecha_pago         DATE,          -- NULL = todavía no se ha pagado
    PRIMARY KEY (prestamo_id, numero)
);

CREATE INDEX idx_prestamos_estado ON prestamos (estado_cliente, id);
