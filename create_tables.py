from database import Base, engine
from models import (
    User,
    Wallet,
    Beneficiary,
    SplitRule,
    LedgerAccount,
    FinancialTransaction,
    LedgerEntry,
    SplitExecution,
    SplitExecutionItem,
    FundReservation,
    KYCVerification,
    KYCVerificationAttempt,
)

Base.metadata.create_all(bind=engine)

print("Database tables created successfully.")