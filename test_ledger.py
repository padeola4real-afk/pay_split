from uuid import UUID

from test_database import TestSessionLocal
from models import (
    User,
    Wallet,
    LedgerAccount,
    FinancialTransaction,
    LedgerEntry
)
from ledger_service import (
    ensure_user_ledger_accounts,
    record_salary_payin,
    post_internal_transfer,
    get_account_balance
)


TEST_USER_ID = UUID("9d63e7e2-b199-4f78-8332-e36bf2a7bddb")

SALARY_REFERENCE = "test:salary:2026-12-09-001"
ALLOCATION_REFERENCE = "test:wallet-allocation:2026-12-09-001"

SALARY_AMOUNT = 1_000_000       # ₦10,000 in kobo
ALLOCATION_AMOUNT = 400_000     # ₦4,000 in kobo


def create_test_user(db):
    user = db.query(User).filter(User.id == TEST_USER_ID).first()

    if not user:
        user = User(
            id=TEST_USER_ID,
            first_name="Test",
            last_name="User",
            country="Nigeria",
            phone_number="08000000000"
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    return user


def create_system_clearing_account(db):
    account = (
        db.query(LedgerAccount)
        .filter(LedgerAccount.account_type == "system_clearing")
        .first()
    )

    if not account:
        account = LedgerAccount(
            user_id=None,
            wallet_id=None,
            account_type="system_clearing",
            currency="NGN"
        )
        db.add(account)
        db.commit()
        db.refresh(account)

    return account


def create_test_wallet(db):
    wallet = (
        db.query(Wallet)
        .filter(
            Wallet.user_id == TEST_USER_ID,
            Wallet.name == "Test Savings Wallet"
        )
        .first()
    )

    if not wallet:
        wallet = Wallet(
            user_id=TEST_USER_ID,
            name="Test Savings Wallet",
            category="savings",
            description="Wallet used for ledger testing"
        )
        db.add(wallet)
        db.commit()
        db.refresh(wallet)

    return wallet


def count_transactions(db, reference):
    return (
        db.query(FinancialTransaction)
        .filter(FinancialTransaction.reference == reference)
        .count()
    )


def count_ledger_entries(db, reference):
    transaction = (
        db.query(FinancialTransaction)
        .filter(FinancialTransaction.reference == reference)
        .first()
    )

    if not transaction:
        return 0

    return (
        db.query(LedgerEntry)
        .filter(LedgerEntry.transaction_id == transaction.id)
        .count()
    )


def main():
    db = TestSessionLocal()

    try:
        # 1. Prepare test records and ledger accounts.
        user = create_test_user(db)
        create_system_clearing_account(db)
        wallet = create_test_wallet(db)

        ensure_user_ledger_accounts(db, user.id)

        salary_account = (
            db.query(LedgerAccount)
            .filter(
                LedgerAccount.user_id == user.id,
                LedgerAccount.account_type == "salary_collection"
            )
            .one()
        )

        wallet_account = (
            db.query(LedgerAccount)
            .filter(LedgerAccount.wallet_id == wallet.id)
            .one()
        )

        # 2. Record a simulated confirmed salary payment.
        record_salary_payin(
            db=db,
            user_id=user.id,
            amount_minor=SALARY_AMOUNT,
            reference=SALARY_REFERENCE
        )

        # 3. Repeat the same pay-in to test idempotency.
        record_salary_payin(
            db=db,
            user_id=user.id,
            amount_minor=SALARY_AMOUNT,
            reference=SALARY_REFERENCE
        )

        assert count_transactions(db, SALARY_REFERENCE) == 1
        assert count_ledger_entries(db, SALARY_REFERENCE) == 2

        # 4. Allocate ₦4,000 from salary account to the wallet.
        post_internal_transfer(
            db=db,
            user_id=user.id,
            source_account_id=salary_account.id,
            destination_account_id=wallet_account.id,
            amount_minor=ALLOCATION_AMOUNT,
            reference=ALLOCATION_REFERENCE,
            description="Test salary wallet allocation"
        )

        # 5. Repeat the same allocation to test idempotency.
        post_internal_transfer(
            db=db,
            user_id=user.id,
            source_account_id=salary_account.id,
            destination_account_id=wallet_account.id,
            amount_minor=ALLOCATION_AMOUNT,
            reference=ALLOCATION_REFERENCE,
            description="Test salary wallet allocation"
        )

        assert count_transactions(db, ALLOCATION_REFERENCE) == 1
        assert count_ledger_entries(db, ALLOCATION_REFERENCE) == 2

        # 6. Verify final balances.
        salary_balance = get_account_balance(db, salary_account.id)
        wallet_balance = get_account_balance(db, wallet_account.id)

        assert salary_balance == 600_000
        assert wallet_balance == 400_000

        print("\nLEDGER TEST PASSED")
        print("------------------")
        print("Salary pay-in:       ₦10,000.00")
        print("Wallet allocation:   ₦4,000.00")
        print(f"Salary balance:      ₦{salary_balance / 100:,.2f}")
        print(f"Wallet balance:      ₦{wallet_balance / 100:,.2f}")
        print("Pay-in duplicates:   Prevented")
        print("Allocation duplicates: Prevented")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()