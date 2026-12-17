import time
from decimal import Decimal
from uuid import UUID

import psycopg

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from db import get_connection, test_connection


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        test_connection()
        print("Connected to CockroachDB successfully!")
    except Exception as e:
        print(f"Database connection failed: {e}")
    yield


app = FastAPI(
    title="Distributed Banking API",
    description="Banking system powered by CockroachDB distributed cluster",
    version="1.0.0",
    lifespan=lifespan,
)


class AccountCreate(BaseModel):
    account_number: str
    owner_name: str
    initial_balance: Decimal = Field(
        default=Decimal("0"),
        ge=0,
        max_digits=19,
        decimal_places=2
    )
    currency: str = "USD"


@app.get("/")
def home():
    return {"message": "Distributed Banking API is running"}


@app.get("/health")
def health():
    try:
        result = test_connection()
        return {
            "status": "healthy",
            "database": "connected",
            "test_query": result,
        }
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Database unavailable: {str(e)}",
        )


@app.post("/accounts")
def create_account(account: AccountCreate):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO accounts
                    (account_number, owner_name, balance, currency)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, account_number, owner_name,
                              balance, currency, status, created_at
                    """,
                    (
                        account.account_number,
                        account.owner_name,
                        account.initial_balance,
                        account.currency.upper(),
                    ),
                )
                new_account = cur.fetchone()

        return new_account

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/accounts")
def get_accounts():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, account_number, owner_name,
                           balance, currency, status, created_at
                    FROM accounts
                    ORDER BY created_at
                    """
                )
                return cur.fetchall()

    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/accounts/{account_number}")
def get_account(account_number: str):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, account_number, owner_name,
                           balance, currency, status, created_at
                    FROM accounts
                    WHERE account_number = %s
                    """,
                    (account_number,),
                )
                account = cur.fetchone()

                if not account:
                    raise HTTPException(
                        status_code=404,
                        detail="Account not found",
                    )

                return account

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))




class TransferRequest(BaseModel):
    from_account: str
    to_account: str
    amount: Decimal = Field(
        gt=0,
        max_digits=19,
        decimal_places=2
    )
    idempotency_key: UUID
    description: str = "Bank transfer"


def get_existing_transfer(idempotency_key):
    """Retrieve an already committed transfer."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.id, t.status, t.amount,
                       a1.account_number AS from_account,
                       a2.account_number AS to_account
                FROM transfers t
                JOIN accounts a1 ON t.from_account_id = a1.id
                JOIN accounts a2 ON t.to_account_id = a2.id
                WHERE t.idempotency_key = %s
                """,
                (idempotency_key,),
            )
            return cur.fetchone()


def handle_existing_transfer(existing, transfer):
    """Return the previous result only if the request matches."""
    if (
        existing["from_account"] != transfer.from_account
        or existing["to_account"] != transfer.to_account
        or existing["amount"] != transfer.amount
    ):
        raise HTTPException(
            status_code=409,
            detail="Idempotency key already used for a different transfer",
        )

    return {
        "message": "Transfer already processed",
        "transfer": {
            "id": existing["id"],
            "status": existing["status"],
            "amount": existing["amount"],
        },
    }


@app.post("/transfers")
def create_transfer(transfer: TransferRequest):

    if transfer.from_account == transfer.to_account:
        raise HTTPException(
            status_code=400,
            detail="Cannot transfer to the same account",
        )

    for attempt in range(5):
        try:
            with get_connection() as conn:
                with conn.cursor() as cur:

                    # Check idempotency key
                    cur.execute(
                        """
                        SELECT t.id, t.status, t.amount,
                               a1.account_number AS from_account,
                               a2.account_number AS to_account
                        FROM transfers t
                        JOIN accounts a1 ON t.from_account_id = a1.id
                        JOIN accounts a2 ON t.to_account_id = a2.id
                        WHERE t.idempotency_key = %s
                        """,
                        (transfer.idempotency_key,),
                    )

                    existing = cur.fetchone()

                    if existing:
                        return handle_existing_transfer(
                            existing, transfer
                        )

                    # Retrieve accounts
                    cur.execute(
                        """
                        SELECT id, account_number, balance,
                               currency, status
                        FROM accounts
                        WHERE account_number IN (%s, %s)
                        FOR UPDATE
                        """,
                        (
                            transfer.from_account,
                            transfer.to_account,
                        ),
                    )

                    accounts = {
                        row["account_number"]: row
                        for row in cur.fetchall()
                    }

                    if transfer.from_account not in accounts:
                        raise HTTPException(
                            status_code=404,
                            detail="Source account not found",
                        )

                    if transfer.to_account not in accounts:
                        raise HTTPException(
                            status_code=404,
                            detail="Destination account not found",
                        )

                    source = accounts[transfer.from_account]
                    destination = accounts[transfer.to_account]

                    if source["status"] != "active":
                        raise HTTPException(
                            status_code=400,
                            detail="Source account is not active",
                        )

                    if destination["status"] != "active":
                        raise HTTPException(
                            status_code=400,
                            detail="Destination account is not active",
                        )

                    if source["currency"] != destination["currency"]:
                        raise HTTPException(
                            status_code=400,
                            detail="Account currencies do not match",
                        )

                    # Deduct from source account
                    cur.execute(
                        """
                        UPDATE accounts
                        SET balance = balance - %s,
                            updated_at = now()
                        WHERE id = %s AND balance >= %s
                        RETURNING balance
                        """,
                        (
                            transfer.amount,
                            source["id"],
                            transfer.amount,
                        ),
                    )

                    source_result = cur.fetchone()

                    if not source_result:
                        raise HTTPException(
                            status_code=400,
                            detail="Insufficient balance",
                        )

                    # Credit destination account
                    cur.execute(
                        """
                        UPDATE accounts
                        SET balance = balance + %s,
                            updated_at = now()
                        WHERE id = %s
                        RETURNING balance
                        """,
                        (
                            transfer.amount,
                            destination["id"],
                        ),
                    )

                    destination_result = cur.fetchone()

                    # Insert transfer record
                    cur.execute(
                        """
                        INSERT INTO transfers (
                            idempotency_key,
                            from_account_id,
                            to_account_id,
                            amount,
                            status,
                            description
                        )
                        VALUES (%s, %s, %s, %s, %s, %s)
                        RETURNING id, status, amount
                        """,
                        (
                            transfer.idempotency_key,
                            source["id"],
                            destination["id"],
                            transfer.amount,
                            "completed",
                            transfer.description,
                        ),
                    )

                    transfer_record = cur.fetchone()

                    # Insert debit ledger entry
                    cur.execute(
                        """
                        INSERT INTO ledger_entries (
                            transfer_id, account_id, entry_type,
                            amount, balance_after
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (
                            transfer_record["id"],
                            source["id"],
                            "debit",
                            transfer.amount,
                            source_result["balance"],
                        ),
                    )

                    # Insert credit ledger entry
                    cur.execute(
                        """
                        INSERT INTO ledger_entries (
                            transfer_id, account_id, entry_type,
                            amount, balance_after
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (
                            transfer_record["id"],
                            destination["id"],
                            "credit",
                            transfer.amount,
                            destination_result["balance"],
                        ),
                    )

            # Transaction committed successfully
            return {
                "message": "Transfer completed successfully",
                "transfer": transfer_record,
                "from_account": {
                    "account_number": transfer.from_account,
                    "new_balance": source_result["balance"],
                },
                "to_account": {
                    "account_number": transfer.to_account,
                    "new_balance": destination_result["balance"],
                },
            }

        except HTTPException:
            raise

        except psycopg.Error as e:

            # Handle concurrent duplicate requests
            if e.sqlstate == "23505":
                existing = get_existing_transfer(
                    transfer.idempotency_key
                )

                if existing:
                    return handle_existing_transfer(
                        existing, transfer
                    )

                raise HTTPException(
                    status_code=409,
                    detail="Unique constraint conflict",
                )

            # Retry CockroachDB serialization failures
            if e.sqlstate == "40001" and attempt < 4:
                time.sleep(0.1 * (attempt + 1))
                continue

            raise HTTPException(
                status_code=503,
                detail=f"Transfer failed: {str(e)}",
            )

    raise HTTPException(
        status_code=503,
        detail="Transaction retry limit exceeded",
    )