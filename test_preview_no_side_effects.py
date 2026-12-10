from decimal import Decimal
from uuid import UUID

from test_database import TestSessionLocal
from models import LedgerAccount, FinancialTransaction, SplitExecution
from ledger_service import get_account_balance
from services import preview_split_allocations

USER_ID = UUID("9d63e7e2-b199-4f78-8332-e36bf2a7bddb")


def run_test():
    db = TestSessionLocal()

    try:
        salary_account = db.query(LedgerAccount).filter(
            LedgerAccount.user_id == USER_ID,
            LedgerAccount.account_type == "salary_collection",
        ).one()

        balance_before = get_account_balance(db, salary_account.id)
        transactions_before = db.query(FinancialTransaction).count()
        executions_before = db.query(SplitExecution).count()

        preview = preview_split_allocations(
            db,
            USER_ID,
            Decimal("3000.00"),
        )

        balance_after = get_account_balance(db, salary_account.id)
        transactions_after = db.query(FinancialTransaction).count()
        executions_after = db.query(SplitExecution).count()

        print("\nPREVIEW SAFETY TEST")
        print("-------------------")
        print("Salary balance before: ₦%.2f" % (balance_before / 100))
        print("Salary balance after:  ₦%.2f" % (balance_after / 100))
        print("Preview allocations:", len(preview["allocations"]))
        print("Transactions created:", transactions_after - transactions_before)
        print("Executions created:", executions_after - executions_before)

        assert balance_before == balance_after
        assert transactions_before == transactions_after
        assert executions_before == executions_after

        print("\nTEST PASSED")
        print("Preview did not move money or create execution records.")

    finally:
        db.close()


if __name__ == "__main__":
    run_test()
