CREATE TABLE IF NOT EXISTS accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_number STRING UNIQUE NOT NULL,
    owner_name STRING NOT NULL,
    balance DECIMAL(19,2) NOT NULL DEFAULT 0.00
        CHECK (balance >= 0),
    currency CHAR(3) NOT NULL DEFAULT 'USD',
    status STRING NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'frozen', 'closed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS transfers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    idempotency_key UUID NOT NULL,
    from_account_id UUID NOT NULL REFERENCES accounts(id),
    to_account_id UUID NOT NULL REFERENCES accounts(id),
    amount DECIMAL(19,2) NOT NULL CHECK (amount > 0),
    status STRING NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'completed', 'failed')),
    description STRING,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT different_accounts CHECK (from_account_id != to_account_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS transfers_idempotency_key_idx
    ON transfers (idempotency_key);

CREATE INDEX IF NOT EXISTS transfers_from_account_idx
    ON transfers (from_account_id);

CREATE INDEX IF NOT EXISTS transfers_to_account_idx
    ON transfers (to_account_id);

CREATE TABLE IF NOT EXISTS ledger_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transfer_id UUID NOT NULL REFERENCES transfers(id),
    account_id UUID NOT NULL REFERENCES accounts(id),
    entry_type STRING NOT NULL CHECK (entry_type IN ('debit', 'credit')),
    amount DECIMAL(19,2) NOT NULL CHECK (amount > 0),
    balance_after DECIMAL(19,2) NOT NULL CHECK (balance_after >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS ledger_transfer_entry_type_idx
    ON ledger_entries (transfer_id, entry_type);

CREATE INDEX IF NOT EXISTS ledger_account_idx
    ON ledger_entries (account_id);

CREATE INDEX IF NOT EXISTS ledger_transfer_idx
    ON ledger_entries (transfer_id);