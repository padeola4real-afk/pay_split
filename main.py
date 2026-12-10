from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from split_execution_service import execute_salary_split

from schemas import (
    UserProfileCreate,
    UserProfileResponse,
    WalletCreate,
    WalletResponse,
    BeneficiaryCreate,
    BeneficiaryResponse,
    SplitRuleCreate, 
    SplitRuleResponse,
    SplitPreviewRequest,
    SplitExecutionRequest
)

from services import (
    create_user_profile,
    create_wallet,
    get_user_wallets,
    create_beneficiary,
    get_user_beneficiaries,
    create_split_rule,
    get_user_split_rules,
    preview_split_allocations
)

from models import User, Wallet, Beneficiary


app = FastAPI(
    title="PaySplit API",
    description="Backend API for automated salary splitting",
    version="1.0.0"
)


@app.get("/")
def home():
    return {"message": "Welcome to PaySplit API"}


@app.post(
    "/profile",
    response_model=UserProfileResponse,
    status_code=status.HTTP_201_CREATED
)
def create_profile(
    profile_data: UserProfileCreate,
    user_id=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    existing_profile = db.query(User).filter(
        User.id == user_id
    ).first()

    if existing_profile:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Profile already exists."
        )

    return create_user_profile(db, user_id, profile_data)


@app.get("/profile", response_model=UserProfileResponse)
def get_profile(
    user_id=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = db.query(User).filter(
        User.id == user_id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found."
        )

    return profile

@app.post(
    "/wallets",
    response_model=WalletResponse,
    status_code=status.HTTP_201_CREATED
)
def add_wallet(
    wallet_data: WalletCreate,
    user_id=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return create_wallet(db, user_id, wallet_data)


@app.get("/wallets", response_model=list[WalletResponse])
def list_wallets(
    user_id=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_user_wallets(db, user_id)


@app.post(
    "/beneficiaries",
    response_model=BeneficiaryResponse,
    status_code=status.HTTP_201_CREATED
)
def add_beneficiary(
    beneficiary_data: BeneficiaryCreate,
    user_id=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return create_beneficiary(db, user_id, beneficiary_data)


@app.get(
    "/beneficiaries",
    response_model=list[BeneficiaryResponse]
)
def list_beneficiaries(
    user_id=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_user_beneficiaries(db, user_id)

@app.post(
    "/split-rules",
    response_model=SplitRuleResponse,
    status_code=status.HTTP_201_CREATED
)
def add_split_rule(
    rule_data: SplitRuleCreate,
    user_id=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        return create_split_rule(db, user_id, rule_data)

    except ValueError as error:
        message = str(error)

        if "not found" in message:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message
            )

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=message
        )

@app.get(
    "/split-rules",
    response_model=list[SplitRuleResponse]
)
def list_split_rules(
    user_id=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_user_split_rules(db, user_id)

@app.post("/split-rules/preview")
def preview_split(
    data: SplitPreviewRequest,
    user_id=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        return preview_split_allocations(
            db,
            user_id,
            data.salary_amount
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

@app.post("/split-rules/run-now")
def run_salary_split(
    data: SplitExecutionRequest,
    user_id=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        execution = execute_salary_split(
            db,
            user_id,
            data.salary_transaction_id,
        )

        return {
            "execution_id": str(execution.id),
            "salary_transaction_id": str(execution.source_transaction_id),
            "status": execution.status,
            "original_amount_minor": execution.original_amount_minor,
            "total_allocated_minor": execution.total_allocated_minor,
            "remaining_minor": execution.remaining_minor,
        }

    except ValueError as error:
        message = str(error)

        if "not found" in message:
            code = status.HTTP_404_NOT_FOUND
        elif "already been processed" in message or "KYC" in message:
            code = status.HTTP_409_CONFLICT
        else:
            code = status.HTTP_400_BAD_REQUEST

        raise HTTPException(status_code=code, detail=message)

        
