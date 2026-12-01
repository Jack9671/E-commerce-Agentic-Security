"""Reserve stock, pay from wallets, cancel, and fulfill orders atomically."""  # No browser timer or model establishes payment.

from decimal import Decimal  # Compute monetary totals without floating-point rounding.
from typing import Any  # Type database records.
from psycopg import Connection  # Type shared transaction helpers.
from traditional_database.connection import connect_database  # Own transaction boundaries.
from traditional_services.authentication import Account  # Accept verified identity.
from traditional_services.business import SHIPPING_FEE, database_role, require_role, seller_store, wallet  # Share money and ownership rules.
from traditional_services.errors import ServiceError  # Return documented failures.

SORTS: dict[str, str] = {"created_desc": "o.created_at DESC,o.order_id DESC", "created_asc": "o.created_at,o.order_id", "amount_desc": "o.total_amount_vnd DESC,o.order_id DESC", "amount_asc": "o.total_amount_vnd,o.order_id", "id_desc": "o.order_id DESC"}  # Whitelist seller ordering.


def enrich(connection: Connection[Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:  # Load line items without one query per order.
    grouped: dict[int, list[dict[str, Any]]] = {row["order_id"]: [] for row in rows}  # Prepare empty line arrays.
    if rows:  # Avoid unnecessary database work for empty lists.
        lines: list[dict[str, Any]] = connection.execute("SELECT p.*,i.name,i.image_url FROM public.order_item_pair p JOIN public.item i USING(item_id) WHERE p.order_id=ANY(%s) ORDER BY p.order_id,p.item_id", (list(grouped),)).fetchall()  # Preserve exact saved prices.
        for line in lines:  # Assign lines to their own order.
            grouped[line["order_id"]].append(line)  # Response models remove the internal order_id field.
    for row in rows:  # Add presentation metadata to each order.
        row["items"] = grouped[row["order_id"]]  # Preserve one stable line order.
        row["shipping_fee_vnd"] = SHIPPING_FEE  # Match this application's fixed fee.
    return rows  # Keep database numeric values exact.


def list_orders(account: Account, *, status: str | None = None, q: str = "", sort_by: str = "created_desc", seller: bool = False) -> dict[str, Any]:  # Scope before applying public filters.
    require_role(account, "seller" if seller else "customer")  # Select the correct portal.
    with connect_database() as connection:  # Read ownership and matching rows together.
        owner: int = seller_store(connection, account.account_id) if seller else account.account_id  # Resolve the current seller binding.
        column: str = "o.store_id" if seller else "o.customer_id"  # Choose only a fixed predicate.
        rows: list[dict[str, Any]] = connection.execute(f'SELECT o.*,s.name AS store_name FROM public."order" o JOIN public.store s USING(store_id) WHERE {column}=%s AND (%s::text IS NULL OR o.status::text=%s) AND (o.order_id::text ILIKE %s OR o.customer_id::text ILIKE %s OR o.receiver_name ILIKE %s OR o.receiver_phone ILIKE %s) ORDER BY {SORTS[sort_by]}', (owner, status, status, *([f"%{q}%"] * 4))).fetchall()  # Bind search values and whitelist sorting.
        enrich(connection, rows)  # Load only lines for scoped orders.
    return {"orders": rows, "total": len(rows)}  # Preserve the list contract.


def get_order(account: Account, order_id: int) -> dict[str, Any]:  # Read one customer-owned order.
    require_role(account, "customer")  # Restrict the customer detail route.
    with connect_database() as connection:  # Scope the primary-key read by ownership.
        row: Any = connection.execute('SELECT o.*,s.name AS store_name FROM public."order" o JOIN public.store s USING(store_id) WHERE o.order_id=%s AND o.customer_id=%s', (order_id, account.account_id)).fetchone()  # Hide foreign orders.
        if row is None:  # Treat missing and unowned equally.
            raise ServiceError(404, "order_not_found", "Order not found.")  # Do not disclose its existence.
        return enrich(connection, [row])[0]  # Return live status and immutable price snapshots.


def create_order(account: Account, fields: dict[str, Any]) -> dict[str, Any]:  # Reserve a single-store order before payment.
    require_role(account, "customer")  # Reject seller checkout.
    requested: dict[int, int] = {line["item_id"]: line["quantity"] for line in fields["items"]}  # Use validated positive quantities.
    with connect_database() as connection:  # Roll back all reservations if any line fails.
        database_role(connection, account.account_id, "customer")  # Recheck the current role before reserving stock.
        records: list[dict[str, Any]] = connection.execute("SELECT * FROM public.item WHERE item_id=ANY(%s) ORDER BY item_id FOR UPDATE", (sorted(requested),)).fetchall()  # Lock shared stock in a stable order.
        if len(records) != len(requested):  # Require every requested item to exist.
            raise ServiceError(404, "item_not_found", "One or more items were not found.")  # Reserve nothing on failure.
        if len({row["store_id"] for row in records}) != 1:  # Preserve single-store order ownership.
            raise ServiceError(409, "mixed_store_items", "All items in an order must belong to one store.")  # Prevent cross-store fulfillment.
        if any((row["stock_quantity"] or 0) < requested[row["item_id"]] for row in records):  # Recheck live stock under locks.
            raise ServiceError(409, "insufficient_stock", "An item does not have enough stock.")  # Leave stock and orders unchanged.
        total: Decimal = sum((row["current_price_vnd"] * requested[row["item_id"]] for row in records), SHIPPING_FEE)  # Snapshot server prices and one shipping fee.
        row: Any = connection.execute('INSERT INTO public."order"(customer_id,store_id,receiver_name,receiver_phone,delivery_address,total_amount_vnd) VALUES (%s,%s,%s,%s,%s,%s) RETURNING order_id', (account.account_id, records[0]["store_id"], fields["receiver_name"], fields["receiver_phone"], fields["delivery_address"], total)).fetchone()  # Let the database default initialize pending status.
        order_id: int = row["order_id"]  # Capture before other statements.
        for record in records:  # Persist each reservation and its price snapshot.
            quantity: int = requested[record["item_id"]]  # Use the validated quantity.
            connection.execute("INSERT INTO public.order_item_pair(order_id,item_id,quantity,snapshot_price_vnd) VALUES (%s,%s,%s,%s)", (order_id, record["item_id"], quantity, record["current_price_vnd"]))  # Preserve the historical price.
            connection.execute("UPDATE public.item SET stock_quantity=stock_quantity-%s WHERE item_id=%s", (quantity, record["item_id"]))  # Hold stock until payment or cancellation.
        result: Any = connection.execute('SELECT o.*,s.name AS store_name FROM public."order" o JOIN public.store s USING(store_id) WHERE o.order_id=%s', (order_id,)).fetchone()  # Read the complete new record in this transaction.
        return enrich(connection, [result])[0]  # Commit before the caller receives success.


def locked_customer_order(connection: Connection[Any], account: Account, order_id: int) -> dict[str, Any]:  # Share the order-first lock convention.
    row: Any = connection.execute('SELECT * FROM public."order" WHERE order_id=%s AND customer_id=%s FOR UPDATE', (order_id, account.account_id)).fetchone()  # Serialize payment and cancellation.
    if row is None:  # Hide another customer's order.
        raise ServiceError(404, "order_not_found", "Order not found.")  # Keep missing-record responses consistent.
    return row  # Hold the lock until the enclosing transaction completes.


def pay_order(account: Account, order_id: int) -> dict[str, Any]:  # Debit the authoritative total once.
    require_role(account, "customer")  # Only customers spend their wallet.
    with connect_database() as connection:  # Commit status and money together.
        database_role(connection, account.account_id, "customer")  # Recheck the role inside this money transaction.
        order: dict[str, Any] = locked_customer_order(connection, account, order_id)  # Lock the order first.
        if order["status"] != "pending":  # Refuse repeated or out-of-sequence payment.
            raise ServiceError(409, "invalid_status_transition", "Only pending orders can be paid.")  # Do not debit again.
        balance: Decimal = wallet(connection, account.account_id)  # Serialize competing orders against one wallet.
        if balance < order["total_amount_vnd"]:  # Never permit a negative balance.
            raise ServiceError(409, "insufficient_wallet_balance", "The wallet balance is insufficient for this order.")  # Keep the order pending for recovery.
        balance -= order["total_amount_vnd"]  # Use exact decimal subtraction.
        connection.execute("UPDATE public.customer SET wallet_balance_vnd=%s WHERE customer_id=%s", (balance, account.account_id))  # Persist the debit while locked.
        connection.execute('UPDATE public."order" SET status=\'paid\' WHERE order_id=%s', (order_id,))  # Establish paid status only with a successful debit.
    return {"order_id": order_id, "status": "paid", "total_amount_vnd": order["total_amount_vnd"], "wallet_balance_vnd": balance}  # Return committed money.


def cancel_order(account: Account, order_id: int) -> dict[str, Any]:  # Restore a reservation and any completed wallet payment once.
    require_role(account, "customer")  # Enforce customer ownership.
    with connect_database() as connection:  # Roll back inventory and money together on any failure.
        database_role(connection, account.account_id, "customer")  # Recheck the role inside this money transaction.
        order: dict[str, Any] = locked_customer_order(connection, account, order_id)  # Race safely with payment and seller fulfillment.
        if order["status"] not in {"pending", "paid"}:  # Never repeat stock restoration or cancel shipped goods.
            raise ServiceError(409, "order_not_cancelable", "Only pending or paid orders can be canceled.")  # Preserve completed operations.
        balance: Decimal = wallet(connection, account.account_id)  # Match the order-then-wallet lock convention.
        if order["status"] == "paid":  # Return only money that this lifecycle records as paid.
            balance += order["total_amount_vnd"]  # Include the full stored shipping-inclusive total.
            connection.execute("UPDATE public.customer SET wallet_balance_vnd=%s WHERE customer_id=%s", (balance, account.account_id))  # Credit in the same transaction.
        lines: list[dict[str, Any]] = connection.execute("SELECT p.item_id,p.quantity FROM public.order_item_pair p WHERE p.order_id=%s ORDER BY p.item_id", (order_id,)).fetchall()  # Restore every reserved line.
        for line in lines:  # Use a stable item lock order.
            connection.execute("UPDATE public.item SET stock_quantity=COALESCE(stock_quantity,0)+%s WHERE item_id=%s", (line["quantity"], line["item_id"]))  # Serialize with new reservations and seller edits.
        connection.execute('UPDATE public."order" SET status=\'canceled\' WHERE order_id=%s', (order_id,))  # Prevent a second restoration or credit.
    return {"order_id": order_id, "status": "canceled", "wallet_balance_vnd": balance}  # Return only committed state.


def advance_order(account: Account, order_id: int, status: str) -> dict[str, Any]:  # Allow sellers to fulfill already paid orders only.
    require_role(account, "seller")  # Never use seller actions to spend customer funds.
    previous: dict[str, str] = {"shipped": "paid", "delivered": "shipped"}  # Keep the sequence explicit.
    with connect_database() as connection:  # Hold ownership and status checks through the write.
        store_id: int = seller_store(connection, account.account_id)  # Resolve the current seller binding.
        row: Any = connection.execute('SELECT status FROM public."order" WHERE order_id=%s AND store_id=%s FOR UPDATE', (order_id, store_id)).fetchone()  # Serialize with customer cancellation.
        if row is None:  # Hide another store's order.
            raise ServiceError(404, "order_not_found", "Order not found.")  # Preserve tenant isolation.
        if status not in previous or row["status"] != previous[status]:  # Reject skipping, reversal, and repeated transitions.
            raise ServiceError(409, "invalid_status_transition", "Orders must move from paid to shipped, then delivered.")  # Keep delivered and complaint states terminal.
        return connection.execute('UPDATE public."order" SET status=%s,delivered_at=CASE WHEN %s=\'delivered\' THEN CURRENT_TIMESTAMP ELSE delivered_at END WHERE order_id=%s RETURNING order_id,store_id,status,delivered_at', (status, status, order_id)).fetchone()  # Set delivery time on that transition only.
