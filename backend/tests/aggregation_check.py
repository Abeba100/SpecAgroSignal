from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.main import get_zone_snapshot, process_telemetry
from app.models import Zone
from app.schemas import TelemetryIn
from app.seed import seed_database


def main():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
        process_telemetry(TelemetryIn(code="temp", value=20, unit="°C", device_name="Контроллер 01", signal=90), db)
        process_telemetry(TelemetryIn(code="temp", value=24, unit="°C", device_name="Контроллер 05", signal=90), db)
        zone = db.scalar(select(Zone).where(Zone.name.contains("Секция A")))
        snapshot = get_zone_snapshot(db, zone)
        assert snapshot["temp"] == 22.0, snapshot
        assert snapshot["counts"]["temp"] == 2, snapshot
        assert snapshot["minimums"]["temp"] == 20.0, snapshot
        assert snapshot["maximums"]["temp"] == 24.0, snapshot
        print("zone aggregation check: ok")


if __name__ == "__main__":
    main()
