# Django Wallet-Based Per-Minute Session Billing

## 1. Project Overview

A Django REST Framework application that implements wallet-based consultation session billing.

Users can recharge their wallets, create consultation sessions, select providers, and start consultations. The application automatically deducts wallet balance based on the elapsed billable minutes.

The system supports:

- Wallet creation and balance management.

- Mock wallet recharge with callback handling.

- Idempotent recharge processing.

- Consultation session lifecycle management.

- Provider assignment and acceptance.

- Per-minute session billing.

- Automatic session termination when wallet balance is insufficient.

- Transaction history and billing records.

- Role-based access control.

- Automated unit and API integration tests.

## 2. Technology Stack

| Component | Technology |
| --- | --- |
| Backend | Python, Django |
| API | Django REST Framework |
| Database | PostgreSQL |
| Authentication | DRF Token Authentication |
| API Documentation | drf-spectacular |
| Testing | Pytest, pytest-django |
| Database Transactions | Django ORM atomic transactions |
| Monetary Calculations | Python Decimal |

## 3. Architecture

The application follows a layered architecture:

- **API Layer:** Handles HTTP requests, authentication, validation, and responses.

- **Service Layer:** Implements wallet, recharge, consultation, and billing business logic.

- **Model Layer:** Defines database entities and constraints.

- **Database Layer:** Stores wallet balances, transactions, recharges, sessions, and billing records.

### Main components

1. Accounts: User and provider roles.

2. Wallet: Wallet balance and transaction history.

3. Recharge: Recharge initiation and callback processing.

4. Consultations: Session creation and lifecycle management.

5. Billing: Per-minute billing and automatic session termination.

## 4. Project Structure

```
django-wallet-billing/
│
├── accounts/
├── wallet/
│   ├── models.py
│   ├── services.py
│   ├── serializers.py
│   ├── views.py
│   └── tests/
│
├── recharge/
│   ├── models.py
│   ├── services.py
│   ├── serializers.py
│   ├── views.py
│   └── tests/
│
├── consultations/
│   ├── models.py
│   ├── services.py
│   ├── serializers.py
│   ├── views.py
│   └── tests/
│
├── billing/
│   ├── models.py
│   ├── services.py
│   ├── serializers.py
│   ├── views.py
│   └── tests/
│
├── config/
├── manage.py
├── pytest.ini
├── requirements.txt
└── README.md
```

## 5. Setup Instructions

### Prerequisites

- Python 3.11+

- PostgreSQL

- Git

- pip

### Clone the repository

```
git clone https://github.com/rohitdude10/django-wallet-billing.git
cd django-wallet-billing
```

### Create a virtual environment

Windows:

```
python -m venv venv
venv\Scripts\activate
```

Linux/macOS:

```
python3 -m venv venv
source venv/bin/activate
```

### Install dependencies

```
pip install -r requirements.txt
```

### Configure environment variables

The project reads environment variables directly; it does not load a `.env`file. For local development in PowerShell:

```
$env:SECRET_KEY = "replace-with-a-random-local-development-secret"
$env:DEBUG = "True"
$env:ALLOWED_HOSTS = "localhost,127.0.0.1"
```

`SECRET_KEY` falls back to a randomly generated value when unset. Set a stable, private value in deployment environments. `DEBUG` defaults to `False`.

SQLite is used by default. To use PostgreSQL, set the following variables instead:

```
$env:DB_ENGINE = "postgres"
$env:DB_NAME = "wallet_billing"
$env:DB_USER = "postgres"
$env:DB_PASSWORD = "your-database-password"
$env:DB_HOST = "localhost"
$env:DB_PORT = "5432"
```

### Run migrations

```
python manage.py migrate
```

Run `python manage.py makemigrations` only after changing models.

### Create a superuser

```
python manage.py createsuperuser
```

### Start the development server

```
python manage.py runserver
```

The application will be available at:

```
http://127.0.0.1:8000/
```

## 6. Authentication and Roles

The application uses Django REST Framework Token Authentication.

Add the following header to authenticated requests:

```
Authorization: Token YOUR_AUTH_TOKEN
```

Supported roles:

- USER: Can manage their wallet, recharge, create sessions, assign providers, and start or end their sessions.

- PROVIDER: Can accept assigned sessions and participate in authorized session operations.

Use the project's configured authentication/token creation mechanism to obtain tokens.

## 7. API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/api/wallet/` | Retrieve wallet balance |
| GET | `/api/wallet/transactions/` | Retrieve transaction history |
| POST | `/api/recharge/initiate/` | Initiate wallet recharge |
| POST | `/api/recharge/callback/` | Process mock recharge callback |
| POST | `/api/sessions/` | Create consultation session |
| POST | `/api/sessions/{id}/assign/` | Assign provider |
| POST | `/api/sessions/{id}/accept/` | Provider accepts session |
| POST | `/api/sessions/{id}/start/` | Start consultation |
| POST | `/api/sessions/{id}/end/` | End consultation |
| POST | `/api/billing/sessions/{id}/bill/` | Process elapsed billing |

## 8. Example Workflow

### Step 1: Initiate recharge

```
POST /api/recharge/initiate/
```

```
{
  "amount": "500.00"
}
```

The application creates a pending recharge and returns its reference.

### Step 2: Process mock callback

```
POST /api/recharge/callback/
```

```
{
  "reference": "RECHARGE_REFERENCE",
  "status": "success"
}
```

The successful callback credits the wallet. Repeated successful callbacks must not credit the wallet again.

### Step 3: Create consultation session

```
POST /api/sessions/
```

### Step 4: Assign provider

```
POST /api/sessions/SESSION_ID/assign/
```

```
{
  "provider_id": 2
}
```

### Step 5: Provider accepts

```
POST /api/sessions/SESSION_ID/accept/
```

### Step 6: Start consultation

```
POST /api/sessions/SESSION_ID/start/
```

The user must have a minimum wallet balance equal to five times the session's per-minute cost.

### Step 7: Process billing

```
POST /api/billing/sessions/SESSION_ID/bill/
```

The application calculates completed billable minutes and deducts the corresponding amount.

### Step 8: End consultation

```
POST /api/sessions/SESSION_ID/end/
```

The application processes any outstanding complete billable minutes before completing the session.

## 9. Billing Rules

- Billing is based on fully elapsed minutes.

- Partial minutes are not charged until a full minute has elapsed.

- The per-minute cost remains fixed for the session.

- Each billed minute has a unique billing record.

- Duplicate billing requests must not deduct the same minute twice.

- Wallet balance cannot become negative.

- If the wallet cannot cover the next minute, the session is automatically completed.

- System termination records `ended_by=system` and the reason `insufficient_balance`.

### Example

Assume the session rate is ₹50 per minute.

| Elapsed time | Billable minutes | Amount |
| --- | --- | --- |
| 1 minute | 1 | ₹50 |
| 2 minutes | 2 | ₹100 |
| 2 minutes 30 seconds | 2 | ₹100 |
| 3 minutes | 3 | ₹150 |

## 10. Important Design Decisions

### Decimal for monetary values

Python Decimal and database DecimalField are used to avoid floating-point precision issues in financial calculations.

### Database transactions

Critical wallet and billing operations use database transactions to maintain consistency.

### Row-level locking

`select_for_update()` is used when updating wallet balances and session state to reduce race conditions when running against PostgreSQL.

### Idempotency

Unique idempotency keys prevent duplicate wallet transactions and repeated billing deductions.

### Per-minute billing and insufficient balance

The session stores its per-minute rate, and billing charges only fully elapsed minutes. Each charged minute has a unique billing record, so a repeated billing request cannot charge it again. Billing runs synchronously when its endpoint is called (and when a session is ended); if the wallet cannot cover the next minute, the session is completed with the system as the ending actor and the actual elapsed time recorded.

### Database constraints

Database constraints enforce important invariants, including:

- Wallet balance cannot be negative.

- Transaction amount must be positive.

- A session cannot have more than one active session per user.

- A session minute cannot have duplicate billing records.

### Service layer

Business logic is kept separate from API views to make the application easier to maintain and test.

## 11. Running Tests

Run the complete test suite:

```
pytest -v
```

Run tests for individual applications:

```
pytest wallet/tests/ -v
pytest recharge/tests/ -v
pytest consultations/tests/ -v
pytest billing/tests/ -v
```

Optional coverage report:

```
pip install pytest-cov

pytest --cov=accounts \
       --cov=wallet \
       --cov=recharge \
       --cov=consultations \
       --cov=billing \
       --cov-report=term-missing
```

The test suite covers wallet operations, recharge idempotency, session transitions, billing calculations, insufficient balance handling, and the end-to-end API workflow.

## 12. Scope and Limitations

This is an assignment implementation.

The following are intentionally outside the scope:

- Real payment gateway integration.

- Real payment provider webhook signature verification.

- WebRTC or real-time communication.

- Chat functionality.

- Multi-currency support.

- Production background billing workers.

- Frontend application.

- Production deployment and infrastructure automation.

The mock recharge callback is intended only for demonstration and testing. It must not be exposed as an unauthenticated production payment endpoint.

## 13. Future Improvements

- Integrate a real payment gateway with signed webhook verification.

- Introduce scheduled background billing workers.

- Add structured logging and monitoring.

- Add API throttling and stronger authorization policies.

- Add reconciliation jobs for wallet transactions and billing records.

- Add concurrency tests against PostgreSQL.

- Add CI/CD pipeline and containerized deployment.

## 14. AI Assistance Disclosure

AI tools were used as development assistance for selected implementation, debugging, test planning, and documentation tasks. The resulting code and design decisions should be reviewed and validated by the developer.

---

**Project:** Django Wallet-Based Per-Minute Session Billing\
**Backend:** Python, Django REST Framework, PostgreSQL\
**Testing:** Pytest