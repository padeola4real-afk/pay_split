# PaySplit

**A salary-splitting backend application built with Python and FastAPI.**

PaySplit allows users to organise how their salary is allocated across savings wallets and beneficiaries using configurable split rules.

Users can create wallets, register beneficiaries, define fixed-amount or percentage-based allocation rules, preview allocations, and execute salary splits.

## Features

### User Authentication
- Supabase Authentication for user identity and access.
- Protected API endpoints using bearer tokens.
- User-specific data access.

### Wallet Management
- Create and manage savings wallets.
- Maintain individual wallet balances through the ledger.
- Support wallet categories and optional target amounts.

### Beneficiary Management
- Register beneficiaries with bank account details.
- Store beneficiary information for future transfers.
- Beneficiary registration does not initiate a bank transfer.

### Salary Split Rules
- Create fixed-amount or percentage-based allocation rules.
- Assign rules to wallets or beneficiaries.
- Configure rule priorities.
- Support one active allocation rule per destination.
- Preview expected allocations before execution.

### Split Execution
- Execute salary allocations against confirmed salary payments.
- Process rules according to priority.
- Calculate percentage allocations using the original salary amount.
- Handle insufficient funds without allocating more than the available balance.
- Prevent duplicate processing of salary payments.
- Maintain execution records and allocation details.
- Reserve funds for pending beneficiary transfers.

### Double-Entry Ledger
- Record salary payments and internal wallet allocations.
- Maintain debit and credit entries.
- Calculate account balances from ledger entries.
- Use transaction references to prevent duplicate financial operations.

## KYC Verification

PaySplit includes a provider-independent KYC foundation designed to support different identity verification providers without changing the core verification engine.

### Architecture

- **KYC Engine:** Manages verification records and status updates.
- **Provider Interface:** Defines the methods required by verification providers.
- **Provider Adapter:** Allows providers such as Dojah to connect through a consistent interface.
- **Verification Records:** Stores verification status, provider reference, and attempt history.

### Current Implementation

- KYC verification and attempt database models.
- Abstract provider interface.
- Provider-independent verification engine.
- Mock provider for development and testing.
- Verification statuses: `pending`, `approved`, `rejected`, `requires_review`, and `failed`.

### Current Limitations

- Live Dojah integration is pending sandbox access.
- The mock provider does not perform real identity verification.
- BVN/NIN verification and liveness checks are not yet connected to a real provider.
- Provider approval and rejection workflows still require integration testing.

**Important:** Financial operations remain restricted until a user's KYC status is genuinely approved. Mock verification does not approve users.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| FastAPI | REST API framework |
| PostgreSQL | Relational database |
| Supabase | Authentication and database hosting |
| SQLAlchemy | Database ORM |
| Pydantic | Request validation and data schemas |
| pytest / Python testing | Automated testing |
| Git and GitHub | Version control |

## Project Structure

```text
pay_split/
|
├── kyc/
├── auth.py
├── database.py
├── models.py
├── schemas.py
├── services.py
├── ledger_service.py
├── split_engine.py
├── split_execution_service.py
├── main.py
│
├── create_tables.py
├── create_test_tables.py
├── test_database.py
│
├── test_ledger.py
├── test_split_execution.py
├── test_insufficient_funds.py
├── test_beneficiary_split.py
├── test_pending_reservation.py
├── test_preview_no_side_effects.py
│
├── .env
├── .gitignore
└── README.md
```

### KYC Module Structure

```text
kyc/
├── __init__.py
├── engine.py
└── providers/
    ├── __init__.py
    ├── base.py
    └── mock.py
```

## Getting Started

### Prerequisites

- Python 3.12 or later
- PostgreSQL database
- Supabase project
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/padeola4real-afk/pay_split.git
cd pay_split
```

### 2. Create a Virtual Environment

```bash
python3 -m venv pay_split_env
source pay_split_env/bin/activate
```

### 3. Install Dependencies

```bash
pip install fastapi uvicorn sqlalchemy psycopg[binary] python-dotenv requests pydantic
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
DATABASE_URL=your_database_connection_string
TEST_DATABASE_URL=your_test_database_connection_string
SUPABASE_URL=your_supabase_project_url
SUPABASE_ANON_KEY=your_supabase_anon_key
```

### 5. Create Database Tables

For the main database:

```bash
python create_tables.py
```

For the test database:

```bash
python create_test_tables.py
```

### 6. Start the API

```bash
uvicorn main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API health check |
| POST | `/profile` | Create user profile |
| GET | `/profile` | Retrieve user profile |
| POST | `/wallets` | Create wallet |
| GET | `/wallets` | Retrieve user wallets |
| POST | `/beneficiaries` | Register beneficiary |
| GET | `/beneficiaries` | Retrieve beneficiaries |
| POST | `/split-rules` | Create split rule |
| GET | `/split-rules` | Retrieve split rules |
| POST | `/split-rules/preview` | Preview salary allocations |
| POST | `/split-rules/run-now` | Execute salary split |

Protected endpoints require a valid Supabase access token in the Authorization header:

```text
Authorization: Bearer <access_token>
```

## Financial Processing

PaySplit uses a double-entry ledger to track financial movements.

Salary payments are credited to the user's salary collection account, while internal wallet allocations debit the salary account and credit the destination wallet account.

Beneficiary allocations are handled separately because they require an external bank transfer provider.

Pending beneficiary allocations are recorded as reservations so that the same funds cannot be allocated again while awaiting provider confirmation.

All financial amounts are stored in minor currency units (kobo) to avoid floating-point precision issues.

## Testing

The project includes tests for:

- Salary split execution.
- Insufficient funds handling.
- Beneficiary allocation pending state.
- Persistent reservation of pending beneficiary allocations.
- Preview operations without financial side effects.
- Double-entry ledger operations.
- Duplicate transaction prevention.

Run the tests individually:

```bash
python test_split_execution.py
python test_insufficient_funds.py
python test_beneficiary_split.py
python test_pending_reservation.py
python test_preview_no_side_effects.py
python test_ledger.py
```

## Current Limitations and Future Improvements

The following integrations and capabilities are not yet complete:

- **Identity verification:** Dojah KYC sandbox access is pending. Provider-backed BVN/NIN verification and liveness checks are not yet implemented.
- **Virtual accounts:** Paystack Dedicated Virtual Account access is pending.
- **External bank transfers:** Beneficiary allocations can be recorded as pending reservations, but actual provider-backed transfers and their confirmation lifecycle are not yet implemented.
- **Webhooks:** Provider webhook processing and transaction reconciliation remain future work.
- **Automation:** Scheduled salary processing requires further implementation.

KYC approval is required before salary split execution. The application does not bypass this requirement when provider verification is unavailable.

## Project Goal

PaySplit was developed as part of a software engineering assessment to demonstrate practical backend development skills, including:

- REST API development.
- Authentication and access control.
- Relational database modelling.
- Business logic and financial calculations.
- Double-entry accounting principles.
- Transaction integrity and idempotency.
- Automated testing.
- Error handling and application architecture.

## Author

**Shehu Hammed Olarewaju**

GitHub: padeola4real-afk
