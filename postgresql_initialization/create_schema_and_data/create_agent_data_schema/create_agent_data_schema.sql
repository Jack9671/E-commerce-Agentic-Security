CREATE SCHEMA IF NOT EXISTS agent_data; -- Isolate LangGraph's store table from public.store.
REVOKE ALL ON SCHEMA agent_data FROM PUBLIC; -- Deny generic database sessions.
REVOKE ALL ON SCHEMA agent_data FROM agent_customer_reader, agent_seller_reader; -- Deny read-only agent roles.
