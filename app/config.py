"""Lee la configuración del entorno. Las claves nunca van escritas en el código."""

import os
from datetime import date

from dotenv import load_dotenv

load_dotenv()  # en tu computador lee .env; en Render usa las variables del panel

DATABASE_URL = os.environ.get("DATABASE_URL", "")
if not DATABASE_URL:
    raise RuntimeError("Falta DATABASE_URL. Copia .env.example como .env y complétalo.")

# Los datos inventados llegan hasta este día. La mora se calcula contra esta fecha
# y no contra la de hoy; si no, con el tiempo todos los préstamos saldrían en mora.
FECHA_CORTE = date(2026, 12, 1)
