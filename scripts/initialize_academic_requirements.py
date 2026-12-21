"""Inicialización idempotente explícita; no crea carreras, mallas ni asignaturas.

Ejecutar desde la raíz: python -m scripts.initialize_academic_requirements archivo.json
El manifiesto debe contener UUID reales y requisitos académicos documentados.
"""

import argparse
from pathlib import Path

from sqlalchemy.orm import Session

from src.db.session import get_engine
from src.schemas.academic_requirements import AcademicRequirementsSeed
from src.services.academic_catalog.prerequisites import initialize_requirements


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    data = AcademicRequirementsSeed.model_validate_json(
        args.manifest.read_text(encoding="utf-8")
    )
    with Session(get_engine()) as db, db.begin():
        initialize_requirements(db, None, data.study_plan_id, data)
    print("Requisitos verificados e inicializados sin duplicar asignaturas.")


if __name__ == "__main__":
    main()
