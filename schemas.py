from datetime import date, datetime
from uuid import UUID
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from decimal import Decimal

class WalletCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=30)
    description: str | None = Field(default=None, max_length=500)
    target_amount: Decimal | None = Field(default=None, gt=0)


class WalletResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    category: str
    description: str | None
    target_amount: Decimal | None
    created_at: datetime


class BeneficiaryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=30)
    bank_name: str = Field(min_length=1, max_length=100)
    account_number: str = Field(min_length=1, max_length=20)
    account_name: str | None = Field(default=None, max_length=150)
    narration: str | None = Field(default=None, max_length=200)


class BeneficiaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    category: str
    bank_name: str
    account_number: str
    account_name: str | None
    narration: str | None
    created_at: datetime

class UserProfileCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    country: str = Field(min_length=1, max_length=100)
    phone_number: str = Field(min_length=1, max_length=20)
    expected_salary_date: date | None = None


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    first_name: str
    last_name: str
    country: str
    phone_number: str
    kyc_status: str
    expected_salary_date: date | None
    created_at: datetime

class SplitRuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    wallet_id: UUID | None = None
    beneficiary_id: UUID | None = None

    allocation_type: Literal["fixed", "percentage"]
    allocation_value: Decimal = Field(gt=0, max_digits=15, decimal_places=2)

    priority: int = Field(ge=1, le=10)

    @model_validator(mode="after")
    def validate_rule(self):
        # A rule must have exactly one destination.
        if (self.wallet_id is None) == (self.beneficiary_id is None):
            raise ValueError(
                "A split rule must have exactly one destination."
            )

        # Percentage allocations cannot exceed 100%.
        if (
            self.allocation_type == "percentage"
            and self.allocation_value > 100
        ):
            raise ValueError(
                "Percentage allocation cannot exceed 100."
            )

        return self


class SplitRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    wallet_id: UUID | None
    beneficiary_id: UUID | None
    name: str
    allocation_type: str
    allocation_value: Decimal
    priority: int
    is_active: bool
    created_at: datetime

class SplitPreviewRequest(BaseModel):
    salary_amount: Decimal = Field(gt=0, max_digits=15, decimal_places=2)

class SplitExecutionRequest(BaseModel):
    salary_transaction_id: UUID