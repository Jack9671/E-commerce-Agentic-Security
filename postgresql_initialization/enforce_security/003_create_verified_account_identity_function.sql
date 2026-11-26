-- 1. Set the fixed HMAC signing secret shared with the application.
INSERT INTO app_private.identity_secret (id, secret)
VALUES (1, 'project_a_hmac_secret_2026'); -- Match APP_RLS_SIGNING_KEY.

-- 2. Create the identity verification function.
CREATE FUNCTION app_auth.current_account_id() -- Provide a verified account identifier.
RETURNS integer -- Return the account ID, or NULL if verification fails.
LANGUAGE plpgsql -- Use PostgreSQL procedural SQL.
STABLE -- Keep the result stable within the current statement.
SECURITY DEFINER -- Allow protected access to the signing key.
SET search_path = pg_catalog -- Restrict name resolution inside the function.
AS $$
DECLARE
    account_text text := current_setting('app.account_id', true); -- Read claimed account.
    expiry_text text := current_setting('app.expires_at', true); -- Read expiry.
    signature_text text := current_setting('app.signature', true); -- Read signature.
    secret_text text; -- Hold the protected signing key.
    expected_signature text; -- Hold the expected signature.
BEGIN
    IF account_text IS NULL OR expiry_text IS NULL OR signature_text IS NULL THEN -- Reject missing claims.
        RETURN NULL; -- Fail closed.
    END IF;

    IF account_text !~ '^[0-9]+$' OR expiry_text !~ '^[0-9]+$' THEN -- Validate numeric claims.
        RETURN NULL; -- Reject malformed claims.
    END IF;

    IF expiry_text::bigint <= EXTRACT(EPOCH FROM transaction_timestamp()) THEN -- Check expiry.
        RETURN NULL; -- Reject expired claims.
    END IF;

    SELECT identity_secret.secret INTO secret_text -- Load the signing secret.
    FROM app_private.identity_secret -- Read the protected table.
    WHERE identity_secret.id = 1; -- Select the active key.

    IF secret_text IS NULL THEN -- Verify that the key exists.
        RETURN NULL; -- Fail closed if not configured.
    END IF;

    expected_signature := encode( -- Compute expected HMAC.
        extensions.hmac(account_text || ':' || expiry_text || ':' || session_user, secret_text, 'sha256'), -- Include the actual database login.
        'hex' -- Match Python's hexadecimal encoding.
    ); -- Finish signature computation.

    IF signature_text <> expected_signature THEN -- Check signature authenticity.
        RETURN NULL; -- Reject forged identities.
    END IF;

    RETURN account_text::integer; -- Return the verified account ID.

EXCEPTION WHEN invalid_text_representation OR numeric_value_out_of_range THEN -- Handle invalid numeric values.
    RETURN NULL; -- Reject malformed claims.
END;
$$; -- Finish identity verifier.

REVOKE ALL ON FUNCTION app_auth.current_account_id() FROM PUBLIC; -- Remove default public execution.
GRANT USAGE ON SCHEMA app_auth TO agent_customer_reader, agent_seller_reader; -- Permit access to the auth schema.
GRANT EXECUTE ON FUNCTION app_auth.current_account_id() TO agent_customer_reader, agent_seller_reader; -- Permit identity checks.
