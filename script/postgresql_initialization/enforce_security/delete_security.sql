-- Remove all row policies on the 13 project tables, including policies for other roles.
DO $security_reset$ -- Start the policy cleanup block.
DECLARE -- Declare the policy iterator.
    policy_row record; -- Hold one policy and its table.
BEGIN -- Begin policy cleanup.
    FOR policy_row IN -- Visit each policy on a project table.
        SELECT schemaname, tablename, policyname -- Read the policy address.
        FROM pg_catalog.pg_policies -- Read current database policies.
        WHERE schemaname = 'public' -- Limit cleanup to the project schema.
          AND tablename = ANY (ARRAY[ -- Limit cleanup to the 13 project tables.
              'customer_address', -- Include private saved addresses.
              'account', 'store', 'customer', 'seller', 'order', 'item', -- List account and order tables.
              'order_item_pair', 'complaint', 'complaint_refund', -- List order items and complaints.
              'complaint_delivery', 'complaint_others', 'refund_transaction' -- List remaining project tables.
          ]) -- Finish the project table list.
    LOOP -- Drop each matching policy.
        EXECUTE format('DROP POLICY %I ON %I.%I', policy_row.policyname, policy_row.schemaname, policy_row.tablename); -- Quote policy and table names.
    END LOOP; -- Finish policy cleanup.
END; -- Finish the block.
$security_reset$; -- Execute the policy cleanup block.

ALTER TABLE public.account DISABLE ROW LEVEL SECURITY; -- Disable account row security.
ALTER TABLE public.store DISABLE ROW LEVEL SECURITY; -- Disable store row security.
ALTER TABLE public.customer DISABLE ROW LEVEL SECURITY; -- Disable customer row security.
ALTER TABLE public.customer_address DISABLE ROW LEVEL SECURITY; -- Disable saved-address row security.
ALTER TABLE public.seller DISABLE ROW LEVEL SECURITY; -- Disable seller row security.
ALTER TABLE public."order" DISABLE ROW LEVEL SECURITY; -- Disable order row security.
ALTER TABLE public.item DISABLE ROW LEVEL SECURITY; -- Disable item row security.
ALTER TABLE public.order_item_pair DISABLE ROW LEVEL SECURITY; -- Disable order item row security.
ALTER TABLE public.complaint DISABLE ROW LEVEL SECURITY; -- Disable complaint row security.
ALTER TABLE public.complaint_refund DISABLE ROW LEVEL SECURITY; -- Disable refund complaint row security.
ALTER TABLE public.complaint_delivery DISABLE ROW LEVEL SECURITY; -- Disable delivery complaint row security.
ALTER TABLE public.complaint_others DISABLE ROW LEVEL SECURITY; -- Disable other complaint row security.
ALTER TABLE public.refund_transaction DISABLE ROW LEVEL SECURITY; -- Disable refund transaction row security.

DROP SCHEMA IF EXISTS app_auth CASCADE; -- Remove the identity verification function and schema.
DROP SCHEMA IF EXISTS app_private CASCADE; -- Remove the signing key table and schema.

DO $role_reset$ -- Start the reader role cleanup block.
DECLARE -- Declare the grant cleanup iterators.
    reader_role text; -- Hold an existing reader role name.
    table_row record; -- Hold a project table name and identifier.
    column_names text; -- Hold quoted column names for a table.
BEGIN -- Begin role cleanup.
    FOR reader_role IN -- Visit only roles that exist.
        SELECT rolname FROM pg_catalog.pg_roles -- Read cluster roles.
        WHERE rolname IN ('agent_customer_reader', 'agent_seller_reader') -- Limit cleanup to the two readers.
    LOOP -- Revoke grants from one reader.
        FOR table_row IN -- Visit each project table.
            SELECT c.oid, n.nspname, c.relname -- Keep the table identifier and quoted-name inputs.
            FROM pg_catalog.pg_class AS c -- Read database relations.
            JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace -- Read each relation's schema.
            WHERE n.nspname = 'public' -- Limit cleanup to the project schema.
              AND c.relname = ANY (ARRAY[ -- Limit cleanup to the 13 project tables.
                  'customer_address', -- Include saved-address column grants.
                  'account', 'store', 'customer', 'seller', 'order', 'item', -- List account and order tables.
                  'order_item_pair', 'complaint', 'complaint_refund', -- List order items and complaints.
                  'complaint_delivery', 'complaint_others', 'refund_transaction' -- List remaining project tables.
              ]) -- Finish the project table list.
        LOOP -- Revoke grants from one table.
            SELECT string_agg(format('%I', a.attname), ', ' ORDER BY a.attnum) INTO column_names -- Quote all current column names.
            FROM pg_catalog.pg_attribute AS a -- Read table columns.
            WHERE a.attrelid = table_row.oid AND a.attnum > 0 AND NOT a.attisdropped; -- Ignore system and removed columns.
            EXECUTE format('REVOKE SELECT (%s) ON TABLE %I.%I FROM %I', column_names, table_row.nspname, table_row.relname, reader_role); -- Remove column grants.
            EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE %I.%I FROM %I', table_row.nspname, table_row.relname, reader_role); -- Remove table grants.
        END LOOP; -- Finish project table cleanup.
        EXECUTE format('REVOKE ALL PRIVILEGES ON SCHEMA public FROM %I', reader_role); -- Remove public schema access.
    END LOOP; -- Finish reader grant cleanup.
END; -- Finish role cleanup.
$role_reset$; -- Execute the reader role cleanup block.

DROP ROLE IF EXISTS agent_customer_reader, agent_seller_reader; -- Remove both cluster reader logins.
