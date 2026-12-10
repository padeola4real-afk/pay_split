from decimal import Decimal
from uuid import UUID, uuid4

from test_database import TestSessionLocal
from models import User, Wallet, SplitRule, SplitExecution
from ledger_service import (
    ensure_user_ledger_accounts,
    record_salary_payin,
    get_account_balance,
)
from split_execution_service import execute_salary_split


TEST_USER_ID = UUID("9d63e7e2-b199-4f78-8332-e36bf2a7bddb")


def run_test():
    db = TestSessionLocal()

    try:
        user = db.query(User).filter(User.id == TEST_USER_ID).first()

        if not user:
            raise RuntimeError("Test user profile not found.")

        db.query(SplitRule).filter(
            SplitRule.user_id == TEST_USER_ID
        ).update({"is_active": False})

        db.commit()

        # Enable KYC only in the test database.
        user.kyc_status = "approved"
        db.commit()

        # Ensure the user's ledger accounts exist.
        ensure_user_ledger_accounts(db, TEST_USER_ID)

        # Create a fresh wallet for this test.
        wallet = Wallet(
            user_id=TEST_USER_ID,
            name=f"Split Test Wallet {uuid4().hex[:6]}",
            category="savings",
            description="Wallet for split execution testing",
            target_amount=Decimal("10000.00"),
        )
        db.add(wallet)
        db.flush()

        # Create the wallet's ledger account.
        ensure_user_ledger_accounts(db, TEST_USER_ID)

        rule = SplitRule(
            user_id=TEST_USER_ID,
            wallet_id=wallet.id,
            beneficiary_id=None,
            name="Test fixed allocation",
            allocation_type="fixed",
            allocation_value=Decimal("2000.00"),
            priority=1,
            is_active=True,
        )
        db.add(rule)
        db.commit()

        # Record a fresh salary payment of ₦5,000.
        salary_payment = record_salary_payin(
            db=db,
            user_id=TEST_USER_ID,
            amount_minor=500000,
            reference=f"split-test-salary:{uuid4()}",
        )

        # Execute the split.
        execution = execute_salary_split(
            db,
            TEST_USER_ID,
            salary_payment.id,
        )

        wallet_balance = get_account_balance(
            db,
            db.query(__import__("models").LedgerAccount)
            .filter(__import__("models").LedgerAccount.wallet_id == wallet.id)
            .first().id,
        )

        print("\nSPLIT EXECUTION TEST")
        print("--------------------")
        print("Execution status:", execution.status)
        print("Original salary: ₦50,000.00" if False else "Original salary: ₦5,000.00")
        print("Allocated:       ₦%.2f" % (execution.total_allocated_minor / 100))
        print("Remaining:       ₦%.2f" % (execution.remaining_minor / 100))
        print("Wallet balance:  ₦%.2f" % (wallet_balance / 100))

        assert execution.status == "successful"
        assert execution.total_allocated_minor == 200000
        assert execution.remaining_minor == 300000
        assert wallet_balance == 200000

        # Confirm duplicate execution is rejected.
        try:
            execute_salary_split(db, TEST_USER_ID, salary_payment.id)
            raise AssertionError("Duplicate execution was not prevented.")
        except ValueError as error:
            assert "already been processed" in str(error)

        print("Duplicate execution: Prevented")
        print("\nTEST PASSED")

    finally:
        db.close()


if __name__ == "__main__":
    run_test()
