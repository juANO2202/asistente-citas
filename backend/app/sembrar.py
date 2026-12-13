"""Carga los negocios de `backend/data/` en la base de datos.

python -m app.sembrar               # agrega los negocios que faltan
python -m app.sembrar --actualizar  # además sobrescribe los existentes con el JSON
"""

import argparse

from app.db import SessionLocal
from app.negocio import leer_jsons
from app.repositorio import Repositorio


def sembrar(actualizar: bool = False) -> list[str]:
    return Repositorio(SessionLocal).sembrar(leer_jsons(), actualizar=actualizar)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--actualizar", action="store_true", help="sobrescribir los existentes")
    tocados = sembrar(parser.parse_args().actualizar)
    print(f"Negocios cargados: {', '.join(tocados) or 'ninguno (ya estaban todos)'}")
