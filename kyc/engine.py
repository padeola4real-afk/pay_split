from models import KYCVerification, KYCVerificationAttempt, User


class KYCEngine:

    def __init__(self, db, provider):
        self.db = db
        self.provider = provider

    def start_verification(self, user_id, verification_type, data):

        user = self.db.query(User).filter(
            User.id == user_id
        ).first()

        if not user:
            raise ValueError("User not found.")

        verification = KYCVerification(
            user_id=user_id,
            provider=self.provider.__class__.__name__,
            verification_type=verification_type,
            status="pending"
        )

        self.db.add(verification)
        self.db.flush()

        try:
            result = self.provider.verify_identity(data)

            verification.provider_reference = result.get("reference")
            verification.status = result["status"]

            self.db.add(KYCVerificationAttempt(
                verification_id=verification.id,
                status=verification.status
            ))

            self.db.commit()
            self.db.refresh(verification)

            return verification

        except Exception as exc:
            self.db.rollback()
            raise ValueError(f"KYC provider error: {exc}") from exc

    def update_status(self, verification_id):

        verification = self.db.query(KYCVerification).filter(
            KYCVerification.id == verification_id
        ).with_for_update().first()

        if not verification:
            raise ValueError("Verification not found.")

        if not verification.provider_reference:
            raise ValueError("Provider reference is missing.")

        result = self.provider.check_status(
            verification.provider_reference
        )

        status = result["status"]

        allowed_statuses = {
            "pending", "approved", "rejected",
            "requires_review", "failed"
        }

        if status not in allowed_statuses:
            raise ValueError("Invalid KYC status returned by provider.")

        verification.status = status

        user = self.db.query(User).filter(
            User.id == verification.user_id
        ).with_for_update().first()

        # Only a genuine provider approval updates the user's KYC status.
        if status in {"approved", "rejected"}:
            user.kyc_status = status

        self.db.add(KYCVerificationAttempt(
            verification_id=verification.id,
            status=status
        ))

        self.db.commit()
        self.db.refresh(verification)

        return verification