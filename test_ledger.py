import uuid
from uuid import UUID

from models import (
    Wallet,
    LedgerAccount,
    FinancialTransaction,
    LedgerEntry,
)

from test_database import TestSessionLocal

from ledger_service import (
    ensure_user_ledger_accounts,
    record_salary_payin,
    post_internal_transfer,
    get_account_balance,
)


# Use the existing test user profile.
USER_ID = UUID("9d63e7e2-b199-4f78-8332-e36bf2a7bddb")

SALARY_AMOUNT = 1_000_000       # ₦10,000.00
ALLOCATION_AMOUNT = 400_000     # ₦4,000.00

# Unique references make every test run independent.
SALARY_REFERENCE = f"test:salary:{uuid.uuid4()}"
ALLOCATION_REFERENCE = f"test:wallet-allocation:{uuid.uuid4()}"


def main():
    db = TestSessionLocal()

    try:
        # 1. Create a wallet for the existing test user.
        wallet = Wallet(
            user_id=USER_ID,
            name="Ledger Test Wallet",
            category="savings",
        )

        db.add(wallet)
        db.commit()
        db.refresh(wallet)

        # 2. Ensure the user's ledger accounts exist.
        ensure_user_ledger_accounts(db, USER_ID)

        salary_account = (
            db.query(LedgerAccount)
            .filter(
                LedgerAccount.user_id == USER_ID,
                LedgerAccount.account_type == "salary_collection",
            )
            .first()
        )

        wallet_account = (
            db.query(LedgerAccount)
            .filter(LedgerAccount.wallet_id == wallet.id)
            .first()
        )

        assert salary_account is not None, "Salary account not found"
        assert wallet_account is not None, "Wallet account not found"

        # 3. Capture balances BEFORE any transactions.
        salary_balance_before = get_account_balance(
            db, salary_account.id
        )
        wallet_balance_before = get_account_balance(
            db, wallet_account.id
        )

        # 4. Record a salary payment.
        salary_payment = record_salary_payin(
            db=db,
            user_id=USER_ID,
            amount_minor=SALARY_AMOUNT,
            reference=SALARY_REFERENCE,
            description="Ledger test salary payment",
        )

        # 5. Repeat the same payment to test idempotency.
        duplicate_salary_payment = record_salary_payin(
            db=db,
            user_id=USER_ID,
            amount_minor=SALARY_AMOUNT,
            reference=SALARY_REFERENCE,
            description="Duplicate ledger test salary payment",
        )

        assert salary_payment.id == duplicate_salary_payment.id, (
            "Duplicate salary payment was not prevented"
        )

        # 6. Move part of the salary into the wallet.
        allocation = post_internal_transfer(
            db=db,
            user_id=USER_ID,
            source_account_id=salary_account.id,
            destination_account_id=wallet_account.id,
            amount_minor=ALLOCATION_AMOUNT,
            reference=ALLOCATION_REFERENCE,
            description="Ledger test wallet allocation",
        )

        # 7. Repeat the allocation to test idempotency.
        duplicate_allocation = post_internal_transfer(
            db=db,
            user_id=USER_ID,
            source_account_id=salary_account.id,
            destination_account_id=wallet_account.id,
            amount_minor=ALLOCATION_AMOUNT,
            reference=ALLOCATION_REFERENCE,
            description="Duplicate ledger test allocation",
        )

        assert allocation.id == duplicate_allocation.id, (
            "Duplicate wallet allocation was not prevented"
        )

        # 8. Verify transaction counts.
        salary_count = (
            db.query(FinancialTransaction)
            .filter(
                FinancialTransaction.reference == SALARY_REFERENCE
            )
            .count()
        )

        allocation_count = (
            db.query(FinancialTransaction)
            .filter(
                FinancialTransaction.reference == ALLOCATION_REFERENCE
            )
            .count()
        )

        assert salary_count == 1, "Duplicate salary transaction detected"
        assert allocation_count == 1, "Duplicate allocation detected"

        # 9. Verify double-entry records.
        allocation_entries = (
            db.query(LedgerEntry)
            .filter(LedgerEntry.transaction_id == allocation.id)
            .count()
        )

        assert allocation_entries == 2, (
            f"Expected 2 ledger entries, found {allocation_entries}"
        )

        # 10. Verify final account balances.
        salary_balance_after = get_account_balance(
            db, salary_account.id
        )
        wallet_balance_after = get_account_balance(
            db, wallet_account.id
        )

        expected_salary_balance = (
            salary_balance_before
            + SALARY_AMOUNT
            - ALLOCATION_AMOUNT
        )

        expected_wallet_balance = (
            wallet_balance_before
            + ALLOCATION_AMOUNT
        )

        assert salary_balance_after == expected_salary_balance, (
            "Salary account balance is incorrect"
        )

        assert wallet_balance_after == expected_wallet_balance, (
            "Wallet account balance is incorrect"
        )

        # 11. Report results.
        print("\nLEDGER TEST")
        print("-" * 35)
        print(f"Salary credited:       ₦{SALARY_AMOUNT / 100:,.2f}")
        print(f"Wallet allocation:     ₦{ALLOCATION_AMOUNT / 100:,.2f}")
        print(
            f"Salary balance:        ₦{salary_balance_after / 100:,.2f}"
        )
        print(
            f"Wallet balance:        ₦{wallet_balance_after / 100:,.2f}"
        )
        print(f"Salary transactions:   {salary_count}")
        print(f"Allocation transactions: {allocation_count}")
        print(f"Allocation ledger entries: {allocation_entries}")
        print("Duplicate operations:  Prevented")
        print("\nTEST PASSED")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()