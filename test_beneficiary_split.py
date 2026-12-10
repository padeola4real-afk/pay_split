from decimal import Decimal
from uuid import UUID, uuid4

from test_database import TestSessionLocal
from models import User, Beneficiary, SplitRule, SplitExecutionItem
from ledger_service import record_salary_payin
from split_execution_service import execute_salary_split

USER_ID = UUID("9d63e7e2-b199-4f78-8332-e36bf2a7bddb")


def run_test():
    db = TestSessionLocal()

    try:
        user = db.query(User).filter(User.id == USER_ID).first()
        if not user:
            raise RuntimeError("Test user not found.")

        user.kyc_status = "approved"

        # Isolate this test from rules created by earlier tests.
        db.query(SplitRule).filter(
            SplitRule.user_id == USER_ID
        ).update({"is_active": False})

        beneficiary = Beneficiary(
            user_id=USER_ID,
            name=f"Test Beneficiary {uuid4().hex[:6]}",
            category="personal",
            bank_name="Test Bank",
            account_number="0123456789",
            account_name="Test Account",
            narration="Beneficiary split test",
        )
        db.add(beneficiary)
        db.flush()

        rule = SplitRule(
            user_id=USER_ID,
            beneficiary_id=beneficiary.id,
            name="Test beneficiary allocation",
            allocation_type="fixed",
            allocation_value=Decimal("1500.00"),
            priority=1,
            is_active=True,
        )
        db.add(rule)
        db.commit()

        salary = record_salary_payin(
            db=db,
            user_id=USER_ID,
            amount_minor=300000,
            reference=f"beneficiary-test:{uuid4()}",
        )

        execution = execute_salary_split(db, USER_ID, salary.id)

        item = (
            db.query(SplitExecutionItem)
            .filter(
                SplitExecutionItem.execution_id == execution.id,
                SplitExecutionItem.split_rule_id == rule.id,
            )
            .one()
        )

        print("\nBENEFICIARY SPLIT TEST")
        print("----------------------")
        print("Execution status:", execution.status)
        print("Requested:       ₦%.2f" % (item.requested_amount_minor / 100))
        print("Allocated:       ₦%.2f" % (item.allocated_amount_minor / 100))
        print("Rule status:     ", item.status)
        print("Transfer ID:     ", item.transfer_transaction_id)

        assert execution.status == "pending"
        assert item.status == "pending_provider"
        assert item.requested_amount_minor == 150000
        assert item.allocated_amount_minor == 0
        assert item.transfer_transaction_id is None
        assert execution.total_allocated_minor == 0

        print("\nTEST PASSED")
        print("No bank transfer was falsely reported as successful.")

    finally:
        db.close()


if __name__ == "__main__":
    run_test()
