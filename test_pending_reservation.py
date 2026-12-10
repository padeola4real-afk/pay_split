from decimal import Decimal
from uuid import UUID
import uuid

from sqlalchemy import select

from test_database import TestSessionLocal
from models import (
    Wallet,
    Beneficiary,
    SplitRule,
    SplitExecutionItem,
)
from ledger_service import record_salary_payin
from split_execution_service import execute_salary_split


TEST_USER_ID = UUID("9d63e7e2-b199-4f78-8332-e36bf2a7bddb")


def test_pending_beneficiary_reserves_salary_amount():
    db = TestSessionLocal()

    try:
        # Disable previous rules so this test runs in isolation.
        db.query(SplitRule).filter(
            SplitRule.user_id == TEST_USER_ID
        ).update({"is_active": False})
        db.commit()

        # Create a beneficiary.
        beneficiary = Beneficiary(
            user_id=TEST_USER_ID,
            name="Test Beneficiary",
            category="personal",
            bank_name="Test Bank",
            account_number="0123456789",
        )
        db.add(beneficiary)

        # Create a wallet.
        wallet = Wallet(
            user_id=TEST_USER_ID,
            name="Test Wallet",
            category="savings",
        )
        db.add(wallet)
        db.flush()

        # Create beneficiary rule: ₦4,000, priority 1.
        beneficiary_rule = SplitRule(
            user_id=TEST_USER_ID,
            beneficiary_id=beneficiary.id,
            name="Beneficiary Allocation",
            allocation_type="fixed",
            allocation_value=Decimal("4000"),
            priority=1,
            is_active=True,
        )

        # Create wallet rule: ₦4,000, priority 2.
        wallet_rule = SplitRule(
            user_id=TEST_USER_ID,
            wallet_id=wallet.id,
            name="Wallet Allocation",
            allocation_type="fixed",
            allocation_value=Decimal("4000"),
            priority=2,
            is_active=True,
        )

        db.add_all([beneficiary_rule, wallet_rule])
        db.commit()

        # Create a fresh salary pay-in of ₦5,000.
        salary_payment = record_salary_payin(
            db=db,
            user_id=TEST_USER_ID,
            amount_minor=500000,
            reference=f"test-pending-reservation-{uuid.uuid4()}",
            description="Pending reservation test",
        )

        # Execute the salary split.
        execution = execute_salary_split(
        db=db,
        user_id=TEST_USER_ID,
        salary_transaction_id=salary_payment.id,
)

        db.refresh(execution)

        items = db.scalars(
            select(SplitExecutionItem)
            .where(SplitExecutionItem.execution_id == execution.id)
        ).all()

        beneficiary_item = next(
            item for item in items
            if item.split_rule_id == beneficiary_rule.id
        )
        wallet_item = next(
            item for item in items
            if item.split_rule_id == wallet_rule.id
        )

        print("\n--- PENDING RESERVATION TEST ---")
        print("Execution status:", execution.status)
        print("Beneficiary status:", beneficiary_item.status)
        print("Beneficiary allocated:", beneficiary_item.allocated_amount_minor)
        print("Wallet status:", wallet_item.status)
        print("Wallet allocated:", wallet_item.allocated_amount_minor)
        print("Remaining:", execution.remaining_minor)
        print("--------------------------------")

        assert execution.status == "pending"
        assert beneficiary_item.status == "pending_provider"
        assert beneficiary_item.allocated_amount_minor == 0
        assert beneficiary_item.transfer_transaction_id is None

        assert wallet_item.status == "skipped_insufficient_funds"
        assert wallet_item.allocated_amount_minor == 0
        assert wallet_item.transfer_transaction_id is None

        assert execution.remaining_minor == 100000
        assert execution.total_allocated_minor == 0

        print("TEST PASSED")

    finally:
        db.close()


if __name__ == "__main__":
    test_pending_beneficiary_reserves_salary_amount()