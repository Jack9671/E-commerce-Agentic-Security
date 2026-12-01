DROP TABLE IF EXISTS -- Remove the current project tables together with their internal dependencies.
    refund_transaction, -- Remove refund transactions.
    complaint_refund, -- Remove refund complaint details.
    complaint_delivery, -- Remove delivery complaint details.
    complaint_others, -- Remove other complaint details.
    complaint, -- Remove complaints.
    order_item_pair, -- Remove order-item links.
    "order",-- Remove orders.
    customer_address, -- Remove customer addresses before customers.
    item, -- Remove items.
    seller, -- Remove sellers.
    customer, -- Remove customers.
    store, -- Remove stores.
    account; -- Remove accounts.

DROP TYPE IF EXISTS process_status_type;  -- Remove the process status enum after its tables.
DROP TYPE IF EXISTS complaint_type;  -- Remove the complaint enum after its table.
DROP TYPE IF EXISTS order_status_type;  -- Remove the order status enum after its table.
DROP TYPE IF EXISTS account_role_type;  -- Remove the account role enum after its table.
