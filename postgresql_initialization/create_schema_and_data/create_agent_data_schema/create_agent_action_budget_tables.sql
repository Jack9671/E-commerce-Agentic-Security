CREATE SCHEMA IF NOT EXISTS agent_data; -- Keep application counters away from business tables.

CREATE TABLE IF NOT EXISTS agent_data.agent_token_windows ( -- Store one current five-minute window per account.
    account_id bigint PRIMARY KEY, -- Derive the account from trusted graph context.
    window_started_at timestamptz NOT NULL, -- Anchor the account's fixed window.
    window_ends_at timestamptz NOT NULL, -- Tell the user when the allowance resets.
    used_tokens bigint NOT NULL DEFAULT 0 CHECK (used_tokens >= 0), -- Record provider-reported usage.
    reserved_tokens bigint NOT NULL DEFAULT 0 CHECK (reserved_tokens >= 0) -- Hold capacity for active calls.
); -- Finish the token-window table.

CREATE TABLE IF NOT EXISTS agent_data.agent_run_leases ( -- Share active-run slots across app processes.
    run_id uuid PRIMARY KEY, -- Identify one graph invocation or resume.
    account_id bigint NOT NULL, -- Enforce the per-account limit.
    thread_id text, -- Reject simultaneous runs of one checkpoint thread.
    expires_at timestamptz NOT NULL -- Recover a slot after a process crash.
); -- Finish the run-lease table.

CREATE INDEX IF NOT EXISTS agent_run_leases_account_id_idx ON agent_data.agent_run_leases (account_id); -- Count one account's active runs.
CREATE INDEX IF NOT EXISTS agent_run_leases_expires_at_idx ON agent_data.agent_run_leases (expires_at); -- Prune expired leases.

REVOKE ALL ON agent_data.agent_token_windows FROM PUBLIC; -- Keep counters private to the backend login.
REVOKE ALL ON agent_data.agent_run_leases FROM PUBLIC; -- Keep leases private to the backend login.
