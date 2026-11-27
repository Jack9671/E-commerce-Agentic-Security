
CREATE SCHEMA IF NOT EXISTS extensions; -- Provide the extension schema on a fresh database.
CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA extensions; -- Install HMAC support in the schema used by the verifier.

CREATE SCHEMA app_private; -- Store protected authentication material.
CREATE SCHEMA app_auth; -- Expose only approved identity functions.

CREATE TABLE app_private.identity_secret ( -- Create a private signing-key table.
    id integer PRIMARY KEY, -- Identify the active key.
    secret text NOT NULL -- Store the shared secret.
); -- Finish table definition.

REVOKE ALL ON SCHEMA app_private FROM PUBLIC; -- Deny public access to private schema.
REVOKE ALL ON app_private.identity_secret FROM PUBLIC; -- Deny public key-table access.
