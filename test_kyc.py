from database import SessionLocal
from kyc.engine import KYCEngine
from kyc.providers.mock import MockKYCProvider
from models import User

db = SessionLocal()

try:
    user = db.query(User).first()

    if not user:
        raise RuntimeError("No test user found.")

    engine = KYCEngine(db, MockKYCProvider())

    verification = engine.start_verification(
        user_id=user.id,
        verification_type="bvn",
        data={"test": True}
    )

    db.refresh(user)

    print("Verification status:", verification.status)
    print("User KYC status:", user.kyc_status)

finally:
    db.close()