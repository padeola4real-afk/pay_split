from database import Base
from models import (
    User,
    Wallet,
    Beneficiary,
    SplitRule,
    LedgerAccount,
    FinancialTransaction,
    LedgerEntry
)
from test_database import test_engine

Base.metadata.create_all(bind=test_engine)

print("Test database tables created successfully.")