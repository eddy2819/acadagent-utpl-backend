from functools import lru_cache
from io import BytesIO

from minio import Minio
from minio.error import MinioException, S3Error
from urllib3.exceptions import HTTPError

from src.config import get_settings
from src.core.constants import PDF_MIME_TYPE
from src.core.exceptions import (
    StorageUnavailableError,
    StoredObjectNotFoundError,
)


@lru_cache
def get_minio_client() -> Minio:
    settings = get_settings()

    return Minio(
        endpoint=settings.minio_endpoint,
        access_key=settings.minio_root_user,
        secret_key=settings.minio_root_password.get_secret_value(),
        secure=settings.minio_secure,
    )


def ensure_bucket(bucket: str) -> None:
    client = get_minio_client()

    try:
        if not client.bucket_exists(bucket):
            try:
                client.make_bucket(bucket)
            except S3Error as error:
                # Otra solicitud pudo crear el bucket simultáneamente.
                if error.code != "BucketAlreadyOwnedByYou":
                    raise

    except (MinioException, HTTPError, OSError) as error:
        raise StorageUnavailableError(
            "No se pudo preparar el almacenamiento."
        ) from error


def put_pdf(
    bucket: str,
    object_key: str,
    content: bytes,
) -> None:
    ensure_bucket(bucket)

    try:
        get_minio_client().put_object(
            bucket_name=bucket,
            object_name=object_key,
            data=BytesIO(content),
            length=len(content),
            content_type=PDF_MIME_TYPE,
        )
    except (MinioException, HTTPError, OSError) as error:
        raise StorageUnavailableError("No se pudo guardar el archivo.") from error


def get_pdf(
    bucket: str,
    object_key: str,
    expected_size: int,
) -> bytes:
    response = None

    try:
        response = get_minio_client().get_object(
            bucket_name=bucket,
            object_name=object_key,
        )

        content = response.read(expected_size + 1)

        if len(content) != expected_size:
            raise StorageUnavailableError(
                "El tamaño del archivo no coincide con sus metadatos."
            )

        return content

    except S3Error as error:
        if error.code in {"NoSuchKey", "NoSuchObject", "NoSuchBucket"}:
            raise StoredObjectNotFoundError() from error

        raise StorageUnavailableError("No se pudo recuperar el archivo.") from error

    except (MinioException, HTTPError, OSError) as error:
        raise StorageUnavailableError("No se pudo recuperar el archivo.") from error

    finally:
        if response is not None:
            response.close()
            response.release_conn()
