from sqlalchemy import Index, func

from src.db.base import Base
from src.models.academic_base import CatalogEntry


class DeliveryMode(CatalogEntry, Base):
    __tablename__ = "delivery_modes"


Index("uq_delivery_modes_name", func.lower(DeliveryMode.name), unique=True)
