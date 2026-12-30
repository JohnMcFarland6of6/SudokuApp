from datetime import date

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)


class DailyStats(db.Model):
    """Your solve times for one day, in seconds."""
    day: Mapped[date] = mapped_column(primary_key=True)
    easy: Mapped[int]
    medium: Mapped[int]
    hard: Mapped[int]
