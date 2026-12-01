CREATE ROLE agent_customer_reader LOGIN NOINHERIT NOBYPASSRLS PASSWORD 'customer_reader_2026'; -- Create the customer reader login.

CREATE ROLE agent_seller_reader LOGIN NOINHERIT NOBYPASSRLS PASSWORD 'seller_reader_2026'; -- Create the seller reader login.

GRANT USAGE ON SCHEMA public TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (account_id, name, role, email, password_hash)
ON TABLE public.account TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (store_id, name, address, seller_notes)
ON TABLE public.store TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (customer_id, wallet_balance_vnd)
ON TABLE public.customer TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (seller_id, store_id)
ON TABLE public.seller TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (address_id, customer_id, label, is_default, receiver_name, phone, province_name, district_name, ward_name, street, updated_at)
ON TABLE public.customer_address TO agent_customer_reader; -- Keep saved addresses private to their customer.

GRANT SELECT (order_id, customer_id, store_id, receiver_name, receiver_phone, delivery_address, status, total_amount_vnd, created_at, delivered_at)
ON TABLE public."order" TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (item_id, store_id, name, current_price_vnd, stock_quantity, image_url)
ON TABLE public.item TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (order_id, item_id, quantity, snapshot_price_vnd)
ON TABLE public.order_item_pair TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (complaint_id, customer_id, order_id, description, type, status, created_at)
ON TABLE public.complaint TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (complaint_refund_id, amount_vnd)
ON TABLE public.complaint_refund TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (complaint_delivery_id, new_delivery_address)
ON TABLE public.complaint_delivery TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (complaint_others_id, complaint_id)
ON TABLE public.complaint_others TO agent_customer_reader, agent_seller_reader;

GRANT SELECT (refund_transaction_id, complaint_refund_id, order_id, amount_vnd)
ON TABLE public.refund_transaction TO agent_customer_reader, agent_seller_reader;
