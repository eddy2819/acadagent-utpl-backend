from src.db.base import Base
from src.models.academic_base import CatalogEntry


class AcademicProgram(CatalogEntry, Base):
    __tablename__ = "academic_programs"
