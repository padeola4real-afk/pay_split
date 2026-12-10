import uuid

from kyc.providers.base import KYCProvider


class MockKYCProvider(KYCProvider):
    def verify_identity(self, verification_data: dict) -> dict:
        return {
            "reference": f"MOCK-KYC-{uuid.uuid4()}",
            "status": "pending",
        }

    def check_status(self, provider_reference: str) -> dict:
        return {
            "reference": provider_reference,
            "status": "pending",
        }