
from sqlalchemy import Column, Integer, String, CheckConstraint

from src.database.database import Base


class Hospital(Base):

    __tablename__ = "hospitals"

    # Primary key: uniquely identifies each hospital
    hospital_id = Column(Integer, primary_key=True, index=True)

    # Hospital details
    hospital_name = Column(String(150), nullable=False)

    total_beds = Column(Integer, nullable=False)

    available_beds = Column(Integer, nullable=False)

    status = Column(String(20), nullable=False, default="AVAILABLE")

    # Database-level validation
    __table_args__ = (
        CheckConstraint(
            "total_beds >= 0",
            name="check_total_beds_positive"
        ),
        CheckConstraint(
            "available_beds >= 0",
            name="check_available_beds_positive"
        ),
        CheckConstraint(
            "available_beds <= total_beds",
            name="check_available_beds_not_exceed_total"
        ),
    )
