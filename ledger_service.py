from sqlalchemy.exc import IntegrityError
from sqlalchemy import case, func

from models import (
    LedgerAccount,
    FinancialTransaction,
    LedgerEntry,
    Wallet,
    FundReservation,
    SplitExecutionItem,
    SplitExecution,
)

def get_account_balance(db, account_id):
    balance = (
        db.query(
            func.coalesce(
                func.sum(
                    case(
                        (
                            LedgerEntry.entry_type == "credit",
                            LedgerEntry.amount_minor
                        ),
                        else_=-LedgerEntry.amount_minor
                    )
                ),
                0
            )
        )
        .filter(LedgerEntry.account_id == account_id)
        .scalar()
    )

    return balance

def get_available_balance(db, account_id):
    account = db.query(LedgerAccount).filter(
        LedgerAccount.id == account_id
    ).first()

    if not account:
        raise ValueError("Ledger account not found.")

    reserved = (
        db.query(func.coalesce(func.sum(FundReservation.amount_minor), 0))
        .join(
            SplitExecutionItem,
            FundReservation.execution_item_id == SplitExecutionItem.id
        )
        .join(
            SplitExecution,
            SplitExecutionItem.execution_id == SplitExecution.id
        )
        .filter(
            FundReservation.user_id == account.user_id,
            FundReservation.status == "pending",
        )
        .scalar()
    )

    return get_account_balance(db, account_id) - reserved


def get_available_balance(db, account_id):
    """Return ledger balance minus funds reserved for pending transfers."""
    from models import FundReservation, SplitExecutionItem, SplitExecution

    ledger_balance = get_account_balance(db, account_id)

    pending_reservations = (
        db.query(func.coalesce(func.sum(FundReservation.amount_minor), 0))
        .join(
            SplitExecutionItem,
            FundReservation.execution_item_id == SplitExecutionItem.id
        )
        .join(
            SplitExecution,
            SplitExecutionItem.execution_id == SplitExecution.id
        )
        .filter(
            FundReservation.status == "pending",
            SplitExecution.user_id == (
                db.query(LedgerAccount.user_id)
                .filter(LedgerAccount.id == account_id)
                .scalar_subquery()
            )
        )
        .scalar()
    )

    return ledger_balance - pending_reservations



def ensure_user_ledger_accounts(db, user_id):
    # Create the user's salary collection account if missing.
    salary_account = (
        db.query(LedgerAccount)
        .filter(
            LedgerAccount.user_id == user_id,
            LedgerAccount.account_type == "salary_collection"
        )
        .first()
    )

    if not salary_account:
        salary_account = LedgerAccount(
            user_id=user_id,
            account_type="salary_collection",
            currency="NGN"
        )
        db.add(salary_account)

    # Get all the user's wallets.
    wallets = (
        db.query(Wallet)
        .filter(Wallet.user_id == user_id)
        .all()
    )

    # Create a ledger account for each wallet if missing.
    for wallet in wallets:
        wallet_account = (
            db.query(LedgerAccount)
            .filter(LedgerAccount.wallet_id == wallet.id)
            .first()
        )

        if not wallet_account:
            wallet_account = LedgerAccount(
                user_id=user_id,
                wallet_id=wallet.id,
                account_type="wallet",
                currency="NGN"
            )
            db.add(wallet_account)

    db.commit()


def record_salary_payin(
    db,
    user_id,
    amount_minor,
    reference,
    description="Confirmed salary payment"
):
    if amount_minor <= 0:
        raise ValueError("Salary amount must be greater than zero.")

    if not reference:
        raise ValueError("Payment reference is required.")

    try:
        # Find the user's salary account.
        salary_account = (
            db.query(LedgerAccount)
            .filter(
                LedgerAccount.user_id == user_id,
                LedgerAccount.account_type == "salary_collection"
            )
            .first()
        )

        # Find the platform's clearing account.
        clearing_account = (
            db.query(LedgerAccount)
            .filter(
                LedgerAccount.account_type == "system_clearing"
            )
            .first()
        )

        if not salary_account or not clearing_account:
            raise ValueError("Required ledger accounts do not exist.")

        if salary_account.currency != "NGN":
            raise ValueError("Unsupported account currency.")

        # Lock both accounts in a consistent order.
        accounts = (
            db.query(LedgerAccount)
            .filter(
                LedgerAccount.id.in_([
                    salary_account.id,
                    clearing_account.id
                ])
            )
            .order_by(LedgerAccount.id)
            .with_for_update()
            .all()
        )

        if len(accounts) != 2:
            raise ValueError("Could not lock the required ledger accounts.")

        # Check whether this payment was already recorded.
        existing = (
            db.query(FinancialTransaction)
            .filter(FinancialTransaction.reference == reference)
            .first()
        )

        expected_entries = {
            (clearing_account.id, "debit", amount_minor),
            (salary_account.id, "credit", amount_minor)
        }

        if existing:
            existing_entries = (
                db.query(LedgerEntry)
                .filter(LedgerEntry.transaction_id == existing.id)
                .all()
            )

            actual_entries = {
                (entry.account_id, entry.entry_type, entry.amount_minor)
                for entry in existing_entries
            }

            if (
                existing.user_id != user_id
                or existing.amount_minor != amount_minor
                or existing.transaction_type != "salary_payin"
                or existing.currency != "NGN"
                or actual_entries != expected_entries
            ):
                raise ValueError(
                    "Payment reference has already been used."
                )

            return existing

        transaction = FinancialTransaction(
            user_id=user_id,
            reference=reference,
            transaction_type="salary_payin",
            status="successful",
            amount_minor=amount_minor,
            currency="NGN",
            description=description
        )

        db.add(transaction)
        db.flush()

        db.add_all([
            LedgerEntry(
                transaction_id=transaction.id,
                account_id=clearing_account.id,
                entry_type="debit",
                amount_minor=amount_minor
            ),
            LedgerEntry(
                transaction_id=transaction.id,
                account_id=salary_account.id,
                entry_type="credit",
                amount_minor=amount_minor
            )
        ])

        db.commit()
        db.refresh(transaction)

        return transaction

    except Exception:
        db.rollback()
        raise



def post_internal_transfer(
    db,
    user_id,
    source_account_id,
    destination_account_id,
    amount_minor,
    reference,
    description=None,
    commit=True
):
    if amount_minor <= 0:
        raise ValueError("Transfer amount must be greater than zero.")

    if source_account_id == destination_account_id:
        raise ValueError("Source and destination accounts must differ.")

    try:
        # Check whether this reference has already been processed.
        existing = (
            db.query(FinancialTransaction)
            .filter(FinancialTransaction.reference == reference)
            .first()
        )

        if existing:
            if (
                existing.user_id != user_id
                or existing.amount_minor != amount_minor
                or existing.transaction_type != "wallet_allocation"
            ):
                raise ValueError(
                    "This reference has already been used for another transaction."
                )

            return existing

        # Lock both accounts while processing the transfer.
        accounts = (
            db.query(LedgerAccount)
            .filter(
                LedgerAccount.id.in_([
                    source_account_id,
                    destination_account_id
                ]),
                LedgerAccount.user_id == user_id
            )
            .order_by(LedgerAccount.id)
            .with_for_update()
            .all()
        )

        if len(accounts) != 2:
            raise ValueError(
                "One or both accounts do not belong to this user."
            )

        account_map = {account.id: account for account in accounts}

        source = account_map[source_account_id]
        destination = account_map[destination_account_id]

        if source.currency != destination.currency:
            raise ValueError("Account currencies must match.")

        if source.currency != "NGN":
            raise ValueError("Unsupported account currency.")

        source_balance = get_account_balance(db, source.id)

        if source_balance < amount_minor:
            raise ValueError("Insufficient funds in source account.")

        # Create the financial transaction.
        transaction = FinancialTransaction(
            user_id=user_id,
            reference=reference,
            transaction_type="wallet_allocation",
            status="successful",
            amount_minor=amount_minor,
            currency=source.currency,
            description=description
        )

        db.add(transaction)
        db.flush()

        # Debit the source account.
        debit = LedgerEntry(
            transaction_id=transaction.id,
            account_id=source.id,
            entry_type="debit",
            amount_minor=amount_minor
        )

        # Credit the destination account.
        credit = LedgerEntry(
            transaction_id=transaction.id,
            account_id=destination.id,
            entry_type="credit",
            amount_minor=amount_minor
        )

        db.add_all([debit, credit])
        db.flush()

        # Allow the caller to manage the transaction when needed.
        if commit:
            db.commit()
            db.refresh(transaction)

        return transaction

    except IntegrityError:
        if commit:
            db.rollback()

        existing = (
            db.query(FinancialTransaction)
            .filter(FinancialTransaction.reference == reference)
            .first()
        )

        if existing:
            if (
                existing.user_id == user_id
                and existing.amount_minor == amount_minor
                and existing.transaction_type == "wallet_allocation"
            ):
                return existing

            raise ValueError(
                "This reference has already been used for another transaction."
            )

        raise

    except Exception:
        if commit:
            db.rollback()
        raise