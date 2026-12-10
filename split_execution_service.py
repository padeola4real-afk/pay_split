from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from models import (
    User,
    SplitRule,
    SplitExecution,
    SplitExecutionItem,
    FinancialTransaction,
    LedgerAccount,
    FundReservation,
)

from ledger_service import (
    get_account_balance,
    get_available_balance,
    post_internal_transfer,
)

from split_engine import calculate_allocations


def execute_salary_split(db, user_id, salary_transaction_id):
    try:
        user = (
            db.query(User)
            .filter(User.id == user_id)
            .with_for_update()
            .first()
        )

        if not user:
            raise ValueError("User profile not found.")

        if user.kyc_status != "approved":
            raise ValueError(
                "KYC verification must be approved before splitting salary."
            )

        salary_payment = (
            db.query(FinancialTransaction)
            .filter(
                FinancialTransaction.id == salary_transaction_id,
                FinancialTransaction.user_id == user_id,
                FinancialTransaction.transaction_type == "salary_payin",
                FinancialTransaction.status == "successful",
            )
            .with_for_update()
            .first()
        )

        if not salary_payment:
            raise ValueError("Successful salary payment not found.")

        existing_execution = (
            db.query(SplitExecution)
            .filter(
                SplitExecution.source_transaction_id == salary_payment.id
            )
            .first()
        )

        if existing_execution:
            raise ValueError(
                "This salary payment has already been processed."
            )

        salary_account = (
            db.query(LedgerAccount)
            .filter(
                LedgerAccount.user_id == user_id,
                LedgerAccount.account_type == "salary_collection",
            )
            .with_for_update()
            .first()
        )

        if not salary_account:
            raise ValueError("Salary collection account not found.")

        rules = (
            db.query(SplitRule)
            .filter(
                SplitRule.user_id == user_id,
                SplitRule.is_active.is_(True),
            )
            .order_by(
                SplitRule.priority.asc(),
                SplitRule.created_at.asc(),
            )
            .all()
        )

        salary_amount = (
            Decimal(salary_payment.amount_minor) / Decimal("100")
        )

        calculation = calculate_allocations(salary_amount, rules)

        execution = SplitExecution(
            user_id=user_id,
            source_transaction_id=salary_payment.id,
            status="processing",
            original_amount_minor=salary_payment.amount_minor,
            total_allocated_minor=0,
            remaining_minor=salary_payment.amount_minor,
        )

        db.add(execution)
        db.flush()

        total_allocated_minor = 0
        pending_reserved_minor = 0
        has_pending_beneficiary = False
        has_skipped_rule = False

        for allocation, rule in zip(calculation["allocations"], rules):

            requested_minor = int(
                allocation["requested_amount"] * Decimal("100")
            )

            available_minor = int(
                allocation["available_amount"] * Decimal("100")
            )

            destination_type = (
                "wallet" if rule.wallet_id else "beneficiary"
            )

            item_status = allocation["status"]
            allocated_minor = 0
            transfer_id = None

            if item_status == "skipped_insufficient_funds":
                has_skipped_rule = True

            else:
                spendable_balance = (
                    get_available_balance(db, salary_account.id)
                    - pending_reserved_minor
                )

                if spendable_balance < requested_minor:
                    item_status = "skipped_insufficient_funds"
                    has_skipped_rule = True

                elif rule.wallet_id:

                    wallet_account = (
                        db.query(LedgerAccount)
                        .filter(
                            LedgerAccount.wallet_id == rule.wallet_id,
                            LedgerAccount.user_id == user_id,
                            LedgerAccount.account_type == "wallet",
                        )
                        .first()
                    )

                    if not wallet_account:
                        raise ValueError(
                            f"Ledger account missing for wallet rule: {rule.name}"
                        )

                    transfer = post_internal_transfer(
                        db=db,
                        user_id=user_id,
                        source_account_id=salary_account.id,
                        destination_account_id=wallet_account.id,
                        amount_minor=requested_minor,
                        reference=f"split:{salary_payment.id}:{rule.id}",
                        description=f"Salary split: {rule.name}",
                        commit=False,
                    )

                    transfer_id = transfer.id
                    allocated_minor = requested_minor
                    total_allocated_minor += allocated_minor
                    item_status = "successful"

                else:
                    item_status = "pending_provider"
                    pending_reserved_minor += requested_minor
                    has_pending_beneficiary = True

            item = SplitExecutionItem(
                execution_id=execution.id,
                split_rule_id=rule.id,
                destination_type=destination_type,
                requested_amount_minor=requested_minor,
                allocated_amount_minor=allocated_minor,
                available_amount_minor=available_minor,
                status=item_status,
                transfer_transaction_id=transfer_id,
            )

            db.add(item)
            db.flush()

            if item_status == "pending_provider":
                db.add(
                    FundReservation(
                        user_id=user_id,
                        execution_item_id=item.id,
                        amount_minor=requested_minor,
                        status="pending",
                    )
                )

        remaining_minor = (
            salary_payment.amount_minor
            - total_allocated_minor
            - pending_reserved_minor
        )

        if has_pending_beneficiary:
            execution_status = "pending"
        elif total_allocated_minor == 0:
            execution_status = "failed"
        elif has_skipped_rule:
            execution_status = "partially_completed"
        else:
            execution_status = "successful"

        execution.status = execution_status
        execution.total_allocated_minor = total_allocated_minor
        execution.remaining_minor = remaining_minor

        db.commit()
        db.refresh(execution)

        return execution

    except IntegrityError:
        db.rollback()
        raise ValueError(
            "This salary payment has already been processed."
        )

    except Exception:
        db.rollback()
        raise