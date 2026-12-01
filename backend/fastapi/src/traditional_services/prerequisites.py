"""Inspect application schema before starting the persistent backend."""  # Never initialize or repair existing business data automatically.

from traditional_database.connection import connect_database  # Reuse selected, explicit business settings.

REQUIRED: dict[str, set[str]] = {  # Describe only columns this application needs.
    "account": {"account_id", "name", "role", "email", "password_hash"},  # Verify account authentication.
    "customer": {"customer_id", "wallet_balance_vnd"},  # Verify wallet operations.
    "seller": {"seller_id", "store_id"},  # Verify store ownership.
    "store": {"store_id", "name", "address", "seller_notes"},  # Verify private/public store profiles.
    "item": {"item_id", "store_id", "name", "current_price_vnd", "stock_quantity", "image_url"},  # Verify canonical inventory.
    "customer_address": {"address_id", "customer_id", "label", "is_default", "receiver_name", "phone", "province_name", "district_name", "ward_name", "street", "updated_at"},  # Verify the complete address book.
    "order": {"order_id", "customer_id", "store_id", "receiver_name", "receiver_phone", "delivery_address", "status", "total_amount_vnd", "created_at", "delivered_at"},  # Verify price and shipping snapshots.
    "order_item_pair": {"order_id", "item_id", "quantity", "snapshot_price_vnd"},  # Verify stock restoration support.
    "complaint": {"complaint_id", "customer_id", "order_id", "description", "type", "status", "created_at"},  # Verify complaint state.
    "complaint_refund": {"complaint_refund_id", "amount_vnd"},  # Verify authoritative refund amounts.
    "complaint_delivery": {"complaint_delivery_id", "new_delivery_address"},  # Verify delivery subtype details.
    "complaint_others": {"complaint_id"},  # Verify the remaining subtype.
    "refund_transaction": {"refund_transaction_id", "complaint_refund_id", "order_id", "amount_vnd"},  # Verify exact-once refund records.
}  # Keep canonical DDL only under script.


def validate_business_schema() -> None:  # Report missing prerequisites before accepting requests.
    with connect_database() as connection:  # Perform read-only inspection of the selected traditional_database.
        rows = connection.execute("SELECT table_name,column_name FROM information_schema.columns WHERE table_schema='public'").fetchall()  # Inspect names without reading customer data.
        available: dict[str, set[str]] = {}  # Group actual columns by table.
        for row in rows:  # Build the observed schema map.
            available.setdefault(row["table_name"], set()).add(row["column_name"])  # Keep schema metadata only.
        missing: list[str] = [f"{table}.{column}" for table, columns in REQUIRED.items() for column in sorted(columns - available.get(table, set()))]  # Detect retained older schemas.
        guards: set[str] = {row["indexname"] for row in connection.execute("SELECT indexname FROM pg_indexes WHERE schemaname='public'").fetchall()}  # Check canonical uniqueness guards.
        missing.extend(name for name in ("idx_one_default_address_per_customer", "refund_transaction_order_id_key", "refund_transaction_complaint_refund_id_key") if name not in guards)  # Do not silently weaken concurrency protection.
    if missing:  # Refuse to run against an incomplete business schema.
        raise ValueError("Business schema prerequisites are missing: " + ", ".join(missing) + ". Review the canonical SQL and deployment guide; no data was modified.")  # Expose metadata rather than credentials.
