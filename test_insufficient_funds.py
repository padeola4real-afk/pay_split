from decimal import Decimal
from uuid import UUID, uuid4

from test_database import TestSessionLocal
from models import User, Wallet, SplitRule, SplitExecutionItem
from ledger_service import ensure_user_ledger_accounts, record_salary_payin
from split_execution_service import execute_salary_split

USER_ID = UUID("9d63e7e2-b199-4f78-8332-e36bf2a7bddb")


def run_test():
    db = TestSessionLocal()

    try:
        user = db.query(User).filter(User.id == USER_ID).first()
        if not user:
            raise RuntimeError("Test user not found.")

        db.query(SplitRule).filter(
            SplitRule.user_id == USER_ID
        ).update({"is_active": False})

        db.commit()

        user.kyc_status = "approved"

        wallet = Wallet(
            user_id=USER_ID,
            name=f"Insufficient Test {uuid4().hex[:6]}",
            category="savings",
            description="Insufficient funds test",
            target_amount=Decimal("5000.00"),
        )
        db.add(wallet)
        db.flush()

        ensure_user_ledger_accounts(db, USER_ID)

        rule = SplitRule(
            user_id=USER_ID,
            wallet_id=wallet.id,
            name="Fixed allocation above salary",
            allocation_type="fixed",
            allocation_value=Decimal("2000.00"),
            priority=1,
            is_active=True,
        )
        db.add(rule)
        db.commit()

        salary = record_salary_payin(
            db,
            USER_ID,
            100000,
            f"insufficient-test:{uuid4()}",
        )

        execution = execute_salary_split(db, USER_ID, salary.id)

        item = (
            db.query(SplitExecutionItem)
            .filter(SplitExecutionItem.execution_id == execution.id)
            .first()
        )

        print("\nINSUFFICIENT FUNDS TEST")
        print("-----------------------")
        print("Execution status:", execution.status)
        print("Requested:       ₦%.2f" % (item.requested_amount_minor / 100))
        print("Allocated:       ₦%.2f" % (item.allocated_amount_minor / 100))
        print("Available:       ₦%.2f" % (item.available_amount_minor / 100))
        print("Rule status:     ", item.status)

        assert item.status == "skipped_insufficient_funds"
        assert item.requested_amount_minor == 200000
        assert item.allocated_amount_minor == 0
        assert item.available_amount_minor == 100000
        assert execution.total_allocated_minor == 0
        assert execution.remaining_minor == 100000

        print("\nTEST PASSED")

    finally:
        db.close()


if __name__ == "__main__":
    run_test()
