from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session


@contextmanager
def write_transaction(session: Session) -> Iterator[None]:
    """Un límite por caso de uso. La autenticación puede haber iniciado la sesión."""
    try:
        yield
        session.commit()
    except Exception:
        session.rollback()
        raise
