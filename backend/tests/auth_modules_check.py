import os
import uuid

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.main import (
    change_subscription, create_invitation, create_module_action, get_auth_context,
    login, platform_context,
)
from app.models import (
    AppUser, Farm, ModuleAction, Organization, OrganizationFarm,
    OrganizationInvitation, OrganizationMembership, UserCredential,
)
from app.schemas import InvitationCreate, LoginRequest, ModuleActionCreate, PlanChange
from app.security import decode_access_token, verify_password
from app.seed import seed_database, seed_platform


def main():
    run_id = uuid.uuid4().hex[:10]
    demo_password = os.environ["DEFAULT_ADMIN_PASSWORD"]
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
        seed_platform(db)
        user = db.scalar(select(AppUser).where(AppUser.email == "owner@specagro.local"))
        credential = db.scalar(select(UserCredential).where(UserCredential.user_id == user.id))
        assert verify_password(demo_password, credential.password_hash)
        assert not verify_password("wrong-password", credential.password_hash)

        login_result = login(LoginRequest(email=user.email, password=demo_password), db)
        token = login_result["access_token"]
        assert decode_access_token(token)["sub"] == user.id
        assert decode_access_token(token + "tampered") is None

        auth = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        context = get_auth_context(auth, None, db)
        assert context["membership"].role == "owner"
        assert platform_context(db, context["farm"], context["user"], context["membership"])["current_user"]["email"] == user.email

        other_farm = Farm(name=f"Чужая ферма {run_id}", region="Другой регион")
        other_org = Organization(name=f"Другая организация {run_id}", slug=f"other-org-{run_id}")
        db.add_all([other_farm, other_org])
        db.flush()
        db.add(OrganizationFarm(organization_id=other_org.id, farm_id=other_farm.id))
        db.commit()
        try:
            get_auth_context(auth, other_farm.id, db)
            raise AssertionError("cross-organization farm access must be blocked")
        except HTTPException as error:
            assert error.status_code == 403

        updated = create_module_action("ventilation_control", ModuleActionCreate(action="set_mode", value="night"), context, db)
        assert updated["module_data"]["ventilation"]["mode"] == "night"
        assert db.scalar(select(ModuleAction.id)) is not None

        invite_result = create_invitation(InvitationCreate(email=f"new.employee.{run_id}@example.test", role="viewer"), context, db)
        assert len(invite_result["activation_token"]) > 20
        assert db.scalar(select(OrganizationInvitation.id)) is not None

        basic = change_subscription(PlanChange(plan_code="basic"), context, db)
        assert basic["subscription"]["plan_code"] == "basic"
        assert sum(item["included"] for item in basic["modules"]) == 2
        enterprise = change_subscription(PlanChange(plan_code="enterprise"), context, db)
        assert enterprise["subscription"]["plan_code"] == "enterprise"
        assert all(item["included"] for item in enterprise["modules"])
        print("authentication, tenant isolation and module checks: ok")


if __name__ == "__main__":
    main()
