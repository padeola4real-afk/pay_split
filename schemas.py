from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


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