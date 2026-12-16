"""Informe de solo lectura. Ejecutar con python -m scripts.reconcile_documents.

Comprueba el bucket configurado sin borrar archivos. Repetir los hallazgos
sin cargas en curso antes de tomar decisiones sobre objetos huérfanos.
"""

import json
import re
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config import get_settings
from src.db.session import get_engine
from src.integrations.minio_client import get_minio_client
from src.models.document_version import DocumentVersion

KEY = re.compile(
    r"case-files/([0-9a-f-]{36})/documents/([0-9a-f-]{36})/versions/([0-9a-f-]{36})\.pdf"
)


def reconcile(session, client, bucket, *, grace=timedelta(hours=1)):
    cutoff = datetime.now(UTC) - grace
    # Comparar metadatos. Nunca descargar archivos ni emitir rutas o credenciales.
    expected = {
        key: (version, size)
        for key, version, size in session.execute(
            select(
                DocumentVersion.object_key,
                DocumentVersion.id,
                DocumentVersion.size_bytes,
            ).where(
                DocumentVersion.bucket == bucket,
                DocumentVersion.object_key.startswith("case-files/"),
            )
        )
    }
    for obj in client.list_objects(bucket, prefix="case-files/", recursive=True):
        entry = expected.pop(obj.object_name, None)
        if entry is not None:
            version, size = entry
            if obj.size != size:
                yield "size_mismatch", version
        elif obj.last_modified and obj.last_modified < cutoff:
            match = KEY.fullmatch(obj.object_name)
            if match:
                try:
                    version = UUID(match[3])
                except ValueError:
                    continue
                yield "orphan_candidate", version
    for version, _ in expected.values():
        yield "missing_object", version


def main() -> int:
    count = 0
    with Session(get_engine()) as session:
        for issue, version in reconcile(
            session, get_minio_client(), get_settings().minio_bucket
        ):
            print(json.dumps({"issue": issue, "version_id": str(version)}))
            count += 1
    print(json.dumps({"findings": count}))
    return int(count > 0)


if __name__ == "__main__":
    raise SystemExit(main())
