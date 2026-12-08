from sqlalchemy.orm import Session

from models import User
from schemas import UserProfileCreate


def create_user_profile(
    db: Session,
    user_id,
    profile_data: UserProfileCreate
):
    profile = User(
        id=user_id,
        **profile_data.model_dump()
    )

    db.add(profile)
    db.commit()
    db.refresh(profile)

    return profile