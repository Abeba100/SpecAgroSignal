from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.main import get_farm_snapshot, platform_context
from app.models import AuditLog, Farm, FarmModuleConfig, Organization, OrganizationFarm, OrganizationMembership, Subscription, Zone
from app.seed import seed_database, seed_platform


def main():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
        seed_platform(db)
        farm = db.scalar(select(Farm).order_by(Farm.id).limit(1))
        context = platform_context(db, farm)
        assert context["configured"] is True
        assert context["subscription"]["plan_code"] == "enterprise"
        assert len(context["team"]) == 3
        assert len(context["modules"]) == 7
        assert all(item["included"] and item["enabled"] for item in context["modules"])
        assert set(context["module_data"]) == {"equipment", "ventilation", "staff", "sms"}
        assert context["module_data"]["equipment"]["provisioned"] >= 2
        assert context["module_data"]["equipment"]["registry"][0]["hardware_id"] == "farm01-node01"
        assert len(context["module_data"]["equipment"]["registry"][0]["channels"]) >= 4
        assert db.scalar(select(Organization.id)) is not None
        assert db.scalar(select(OrganizationFarm.farm_id)) == farm.id
        assert db.scalar(select(Subscription.id)) is not None
        assert len(db.scalars(select(OrganizationMembership)).all()) == 3
        assert len(db.scalars(select(FarmModuleConfig)).all()) == 7
        assert db.scalar(select(AuditLog.id)) is not None
        zones = db.scalars(select(Zone).where(Zone.farm_id == farm.id).order_by(Zone.id)).all()
        zone_snapshots, farm_snapshot = get_farm_snapshot(db, zones)
        expected = round(sum(item["temp"] for item in zone_snapshots.values()) / len(zone_snapshots), 1)
        assert farm_snapshot["temp"] == expected
        print("platform and single-source telemetry checks: ok")


if __name__ == "__main__":
    main()
