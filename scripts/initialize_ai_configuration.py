"""Seed missing AI drafts. Use --publish-local only for verified Ollama defaults."""

import argparse
import asyncio
import json

from sqlalchemy.orm import Session

from src.config import get_settings
from src.db.session import get_engine
from src.integrations.ollama_client import OllamaClient
from src.schemas.ai_ollama import OllamaVerificationReport
from src.services.ai.initialization_service import initialize_ai_configuration
from src.services.ai.local_publication import publish_local_defaults
from src.services.ai.ollama_service import OllamaService


async def inspect_ollama() -> OllamaVerificationReport:
    settings = get_settings()
    async with OllamaClient(settings) as client:
        return await OllamaService(client=client, settings=settings).verify_models()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish-local", action="store_true")
    options = parser.parse_args()
    with Session(get_engine()) as db, db.begin():
        result = initialize_ai_configuration(db)
    print(json.dumps(result, sort_keys=True))
    if options.publish_local:
        report = asyncio.run(inspect_ollama())
        with Session(get_engine()) as db, db.begin():
            publication = publish_local_defaults(db, report)
        print(json.dumps(publication, sort_keys=True))
        if "manual_review" in publication.values():
            raise SystemExit("Se requiere revisión administrativa del catálogo local.")


if __name__ == "__main__":
    main()
