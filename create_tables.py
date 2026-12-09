from database import Base, engine

from models import (
    User,
    Wallet,
    Beneficiary,
    SplitRule,
    LedgerAccount,
    FinancialTransaction,
    LedgerEntry
)

Base.metadata.create_all(bind=engine)

print("Database tables created successfully.")