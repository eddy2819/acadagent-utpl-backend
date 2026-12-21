"""Desde la raíz: python -m scripts.initialize_ai_configuration"""

import json

from sqlalchemy.orm import Session

from src.db.session import get_engine
from src.services.ai.initialization_service import initialize_ai_configuration


def main() -> None:
    with Session(get_engine()) as db, db.begin():
        result = initialize_ai_configuration(db)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
