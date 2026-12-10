from abc import ABC, abstractmethod


class KYCProvider(ABC):

    @abstractmethod
    def verify_identity(self, verification_data: dict) -> dict:
        pass

    @abstractmethod
    def check_status(self, provider_reference: str) -> dict:
        pass