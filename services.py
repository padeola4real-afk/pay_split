from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from ledger_service import ensure_user_ledger_accounts
from decimal import Decimal
from split_engine import calculate_allocations

from models import (
    User, 
    Wallet, 
    Beneficiary, 
    SplitRule, 
    LedgerAccount
)

from schemas import(
    UserProfileCreate,
    WalletCreate, 
    BeneficiaryCreate,
    SplitRuleCreate,
)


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


def create_wallet(db, user_id, wallet_data: WalletCreate):
    wallet = Wallet(
        user_id=user_id,
        **wallet_data.model_dump()
    )

    db.add(wallet)
    db.flush()

    ensure_user_ledger_accounts(db, user_id)

    db.refresh(wallet)
    return wallet



def get_user_wallets(db, user_id):
    return db.query(Wallet).filter(
        Wallet.user_id == user_id
    ).all()


def create_beneficiary(db, user_id, beneficiary_data: BeneficiaryCreate):
    beneficiary = Beneficiary(
        user_id=user_id,
        **beneficiary_data.model_dump()
    )

    db.add(beneficiary)
    db.commit()
    db.refresh(beneficiary)

    return beneficiary


def get_user_beneficiaries(db, user_id):
    return db.query(Beneficiary).filter(
        Beneficiary.user_id == user_id
    ).all()

def create_split_rule(db, user_id, rule_data: SplitRuleCreate):
    # Confirm the destination belongs to the authenticated user.
    if rule_data.wallet_id:
        destination = db.query(Wallet).filter(
            Wallet.id == rule_data.wallet_id,
            Wallet.user_id == user_id
        ).first()

        if not destination:
            raise ValueError("Wallet not found.")

        existing_rule = db.query(SplitRule).filter(
            SplitRule.wallet_id == rule_data.wallet_id
        ).first()

    else:
        destination = db.query(Beneficiary).filter(
            Beneficiary.id == rule_data.beneficiary_id,
            Beneficiary.user_id == user_id
        ).first()

        if not destination:
            raise ValueError("Beneficiary not found.")

        existing_rule = db.query(SplitRule).filter(
            SplitRule.beneficiary_id == rule_data.beneficiary_id
        ).first()

    if existing_rule:
        raise ValueError("This destination already has a split rule.")

    rule = SplitRule(
        user_id=user_id,
        **rule_data.model_dump()
    )

    try:
        db.add(rule)
        db.commit()
        db.refresh(rule)

    except IntegrityError:
        db.rollback()
        raise ValueError("A split rule already exists for this destination.")

    return rule

def get_user_split_rules(db, user_id):
    return (
        db.query(SplitRule)
        .filter(SplitRule.user_id == user_id)
        .order_by(
            SplitRule.priority.asc(),
            SplitRule.created_at.asc()
        )
        .all()
    )

def preview_split_allocations(db, user_id, salary_amount: Decimal):
    rules = (
        db.query(SplitRule)
        .filter(
            SplitRule.user_id == user_id,
            SplitRule.is_active == True
        )
        .order_by(
            SplitRule.priority.asc(),
            SplitRule.created_at.asc()
        )
        .all()
    )

    return calculate_allocations(salary_amount, rules)