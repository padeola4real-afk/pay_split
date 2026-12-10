import uuid
from datetime import date, datetime
from database import Base
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Numeric,
    UniqueConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    func,
    Uuid,
    BigInteger,
    Index, 
    text
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        primary_key=True
    )

    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)

    country: Mapped[str] = mapped_column(String(100), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(20), nullable=False)

    kyc_status: Mapped[str] = mapped_column(
        String(20),
        server_default="pending",
        nullable=False
    )

    expected_salary_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    target_amount: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Beneficiary(Base):
    __tablename__ = "beneficiaries"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    bank_name: Mapped[str] = mapped_column(String(100), nullable=False)
    account_number: Mapped[str] = mapped_column(String(20), nullable=False)
    account_name: Mapped[str | None] = mapped_column(String(150))
    narration: Mapped[str | None] = mapped_column(String(200))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class SplitRule(Base):
    __tablename__ = "split_rules"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    wallet_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("wallets.id", ondelete="RESTRICT"),
        nullable=True,
        unique=True
    )
    beneficiary_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("beneficiaries.id", ondelete="RESTRICT"),
        nullable=True,
        unique=True
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    allocation_type: Mapped[str] = mapped_column(String(10), nullable=False)
    allocation_value: Mapped[Decimal] = mapped_column(
        Numeric(15, 2), nullable=False
    )
    priority: Mapped[int] = mapped_column(nullable=False)

    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "(wallet_id IS NOT NULL AND beneficiary_id IS NULL) OR "
            "(wallet_id IS NULL AND beneficiary_id IS NOT NULL)",
            name="one_destination_only"
        ),
        CheckConstraint(
            "allocation_type IN ('fixed', 'percentage')",
            name="valid_allocation_type"
        ),
        CheckConstraint(
            "allocation_value > 0",
            name="positive_allocation_value"
        ),
        CheckConstraint(
            "priority BETWEEN 1 AND 10",
            name="valid_priority"
        ),
        CheckConstraint(
            "allocation_type != 'percentage' OR allocation_value <= 100",
            name="percentage_limit"
        )
    )

class LedgerAccount(Base):
    __tablename__ = "ledger_accounts"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )

    wallet_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("wallets.id", ondelete="RESTRICT"),
        nullable=True,
        unique=True
    )

    account_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    currency: Mapped[str] = mapped_column(
        String(3), default="NGN", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
    CheckConstraint(
        """
        (
            account_type = 'wallet'
            AND wallet_id IS NOT NULL
            AND user_id IS NOT NULL
        )
        OR
        (
            account_type = 'salary_collection'
            AND wallet_id IS NULL
            AND user_id IS NOT NULL
        )
        OR
        (
            account_type = 'system_clearing'
            AND wallet_id IS NULL
            AND user_id IS NULL
        )
        """,
        name="valid_ledger_account_type"
    ),
    Index(
        "uq_user_salary_collection_account",
        "user_id",
        unique=True,
        postgresql_where=text("account_type = 'salary_collection'")
    ),
    Index(
        "uq_system_clearing_account",
        "account_type",
        unique=True,
        postgresql_where=text("account_type = 'system_clearing'")
    )
)


class FinancialTransaction(Base):
    __tablename__ = "financial_transactions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    reference: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )

    transaction_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False
    )

    amount_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    currency: Mapped[str] = mapped_column(
        String(3), default="NGN", nullable=False
    )

    description: Mapped[str | None] = mapped_column(String(500))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("amount_minor > 0", name="positive_transaction_amount"),
    )


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )

    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("financial_transactions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ledger_accounts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    entry_type: Mapped[str] = mapped_column(
        String(10), nullable=False
    )

    amount_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "entry_type IN ('debit', 'credit')",
            name="valid_entry_type"
        ),
        CheckConstraint(
            "amount_minor > 0",
            name="positive_ledger_amount"
        )
    )

class SplitExecution(Base):
    __tablename__ = "split_executions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False, index=True
    )
    source_transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("financial_transactions.id", ondelete="RESTRICT"),
        nullable=False, unique=True
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    original_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_allocated_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    remaining_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class SplitExecutionItem(Base):
    __tablename__ = "split_execution_items"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    execution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("split_executions.id", ondelete="RESTRICT"),
        nullable=False, index=True
    )
    split_rule_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("split_rules.id", ondelete="RESTRICT"),
        nullable=False
    )
    destination_type: Mapped[str] = mapped_column(String(20), nullable=False)
    requested_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    allocated_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    available_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    transfer_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("financial_transactions.id", ondelete="RESTRICT"),
        nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

class FundReservation(Base):
    __tablename__ = "fund_reservations"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    execution_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("split_execution_items.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True
    )

    amount_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "amount_minor > 0",
            name="positive_reservation_amount"
        ),
        CheckConstraint(
            "status IN ('pending', 'settled', 'released')",
            name="valid_reservation_status"
        ),
    )

class KYCVerification(Base):
    __tablename__ = "kyc_verifications"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    verification_type: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending"
    )
    provider_reference: Mapped[str | None] = mapped_column(
        String(150), nullable=True, unique=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
        onupdate=func.now()
    )


class KYCVerificationAttempt(Base):
    __tablename__ = "kyc_verification_attempts"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    verification_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kyc_verifications.id", ondelete="RESTRICT"),
        nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    error_message: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )