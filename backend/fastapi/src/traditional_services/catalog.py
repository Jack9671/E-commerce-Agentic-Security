"""Read the real catalog and maintain seller-owned inventory."""  # Use only canonical item/store columns.

from decimal import Decimal  # Compare exact price bounds.
from typing import Any  # Type database dictionaries.
from psycopg import sql  # Quote whitelisted update identifiers.
from psycopg.errors import ForeignKeyViolation  # Translate historical item references.
from traditional_database.connection import connect_database  # Use one transaction per service operation.
from traditional_services.authentication import Account  # Receive verified identity.
from traditional_services.business import require_role, seller_store  # Share portal and store checks.
from traditional_services.errors import ServiceError  # Return safe conflicts and missing records.

PREFIXES: tuple[tuple[str, str, str], ...] = (("Cotton Tee", "women", "tee"), ("Linen Shirt", "men", "shirt"), ("Polo Shirt", "men", "polo"), ("Pleated Skirt", "women", "skirt"), ("Denim Shorts", "men", "short"), ("Canvas Tote", "women", "tote"))  # Keep catalog classification in one authoritative mapping.


def decorate_item(row: dict[str, Any]) -> dict[str, Any]:  # Add read-only classification to database records.
    row["gender"], row["cat"] = None, None  # Keep unknown names visible without inventing a category.
    for prefix, gender, category in PREFIXES:  # Resolve the first canonical prefix.
        if row["name"].casefold().startswith(prefix.casefold()):  # Match catalog filtering semantics.
            row["gender"], row["cat"] = gender, category  # Expose derived presentation fields.
            break  # A name has one canonical category.
    row["stock_quantity"] = row["stock_quantity"] or 0  # Treat nullable legacy stock as unavailable.
    return row  # Do not overwrite stored image URLs.


def stores(q: str = "") -> dict[str, Any]:  # Search real stores without exposing private notes.
    with connect_database() as connection:  # Read directory entries and item counts together.
        rows: list[dict[str, Any]] = connection.execute("SELECT s.store_id,s.name,s.address,count(i.item_id)::integer AS item_count FROM public.store s LEFT JOIN public.item i ON i.store_id=s.store_id WHERE s.name ILIKE %s OR s.store_id::text ILIKE %s GROUP BY s.store_id ORDER BY s.store_id", (f"%{q}%", f"%{q}%")).fetchall()  # Parameterize the search.
    return {"stores": rows, "total": len(rows)}  # Preserve the documented envelope.


def items(*, q: str = "", store_id: int | None = None, genders: list[str] | None = None, categories: list[str] | None = None, minimum: Decimal | None = None, maximum: Decimal | None = None, page: int = 1, page_size: int = 8) -> dict[str, Any]:  # Filter and paginate on the server.
    clauses: list[str] = ["i.name ILIKE %s"]  # Start with the keyword filter.
    values: list[Any] = [f"%{q}%"]  # Bind every public value separately.
    for expression, value in (("i.store_id=%s", store_id), ("i.current_price_vnd>=%s", minimum), ("i.current_price_vnd<=%s", maximum)):
        if value is not None:  # Ignore absent filters.
            clauses.append(expression)  # Add only fixed SQL fragments.
            values.append(value)  # Preserve exact numeric bounds.
    if genders or categories:  # Match the same prefix map used in responses.
        prefixes: list[str] = [prefix + "%" for prefix, gender, category in PREFIXES if (not genders or gender in genders) and (not categories or category in categories)]  # Intersect the selected dimensions.
        clauses.append("i.name ILIKE ANY(%s)")  # PostgreSQL handles an empty matching-prefix array safely.
        values.append(prefixes)  # Never insert user-authored SQL.
    where: str = " AND ".join(clauses)  # Combine validated fixed predicates.
    with connect_database() as connection:  # Read count and selected page in one transaction.
        total: int = connection.execute(f"SELECT count(*)::integer AS total FROM public.item i WHERE {where}", values).fetchone()["total"]  # Count all matching records.
        rows: list[dict[str, Any]] = connection.execute(f"SELECT i.*,s.name AS store_name FROM public.item i JOIN public.store s USING(store_id) WHERE {where} ORDER BY i.item_id LIMIT %s OFFSET %s", [*values, page_size, (page - 1) * page_size]).fetchall()  # Return one page only.
    return {"items": [decorate_item(row) for row in rows], "page": page, "page_size": page_size, "total": total, "total_pages": (total + page_size - 1) // page_size}  # Preserve stable paging metadata.


def item(item_id: int) -> dict[str, Any]:  # Refresh the live product detail before adding to cart.
    with connect_database() as connection:  # Resolve the item and store name.
        row: Any = connection.execute("SELECT i.*,s.name AS store_name FROM public.item i JOIN public.store s USING(store_id) WHERE item_id=%s", (item_id,)).fetchone()  # Use the primary key.
    if row is None:  # Distinguish an unavailable item from an empty catalog.
        raise ServiceError(404, "item_not_found", "Item not found.")  # Preserve the documented status.
    return decorate_item(row)  # Return live stock and exact price.


def store_profile(account: Account) -> dict[str, Any]:  # Return private metadata for the owning seller only.
    require_role(account, "seller")  # Reject customers and guests.
    with connect_database() as connection:  # Resolve ownership from the current seller record.
        store_id: int = seller_store(connection, account.account_id)  # Do not infer it from email.
        return connection.execute("SELECT t.*,s.seller_id FROM public.store t JOIN public.seller s USING(store_id) WHERE t.store_id=%s", (store_id,)).fetchone()  # Include notes only on this protected path.


def seller_items(account: Account, q: str = "") -> dict[str, Any]:  # List inventory independently of public pagination.
    require_role(account, "seller")  # Enforce the seller portal.
    with connect_database() as connection:  # Resolve the store within this read transaction.
        store_id: int = seller_store(connection, account.account_id)  # Bind the verified seller.
        rows: list[dict[str, Any]] = connection.execute("SELECT * FROM public.item WHERE store_id=%s AND (name ILIKE %s OR item_id::text ILIKE %s) ORDER BY item_id DESC", (store_id, f"%{q}%", f"%{q}%")).fetchall()  # Scope both search branches to this store.
    return {"items": [decorate_item(row) for row in rows], "total": len(rows)}  # Preserve image URLs and derived labels.


def create_item(account: Account, fields: dict[str, Any]) -> dict[str, Any]:  # Insert only the declared writable columns.
    require_role(account, "seller")  # Reject other roles.
    with connect_database() as connection:  # Bind ownership and write atomically.
        store_id: int = seller_store(connection, account.account_id)  # Never accept a caller store_id.
        row: Any = connection.execute("INSERT INTO public.item(store_id,name,current_price_vnd,stock_quantity,image_url) VALUES (%s,%s,%s,%s,%s) RETURNING *", (store_id, fields["name"], fields["current_price_vnd"], fields["stock_quantity"], fields.get("image_url"))).fetchone()  # Let PostgreSQL allocate item_id.
    return decorate_item(row)  # Return the committed record.


def update_item(account: Account, item_id: int, fields: dict[str, Any]) -> dict[str, Any]:  # Change only an owned item.
    require_role(account, "seller")  # Reject other roles.
    allowed: set[str] = {"name", "current_price_vnd", "stock_quantity", "image_url"}  # Keep identifiers immutable even for direct service callers.
    if not fields or not set(fields) <= allowed:  # Reject unknown update keys.
        raise ServiceError(422, "invalid_input", "Provide writable item fields.")  # Avoid constructing unsafe identifiers.
    with connect_database() as connection:  # Lock and update using the same transaction.
        store_id: int = seller_store(connection, account.account_id)  # Resolve current ownership.
        setters: Any = sql.SQL(", ").join(sql.SQL("{}=%s").format(sql.Identifier(key)) for key in fields)  # Quote only whitelisted columns.
        row: Any = connection.execute(sql.SQL("UPDATE public.item SET {} WHERE item_id=%s AND store_id=%s RETURNING *").format(setters), [*fields.values(), item_id, store_id]).fetchone()  # Serialize with stock reservations.
        if row is None:  # Hide another seller's item.
            raise ServiceError(404, "item_not_found", "Item not found in your store.")  # Roll back without a write.
    return decorate_item(row)  # Historical price snapshots remain untouched.


def delete_item(account: Account, item_id: int) -> None:  # Keep historical orders intact.
    require_role(account, "seller")  # Restrict inventory writes.
    try:  # Translate the foreign-key conflict after transaction rollback.
        with connect_database() as connection:  # Resolve store ownership and deletion together.
            store_id: int = seller_store(connection, account.account_id)  # Use the database seller binding.
            row: Any = connection.execute("DELETE FROM public.item WHERE item_id=%s AND store_id=%s RETURNING item_id", (item_id, store_id)).fetchone()  # PostgreSQL protects concurrent order references.
            if row is None:  # Hide missing and unowned items equally.
                raise ServiceError(404, "item_not_found", "Item not found in your store.")  # Preserve the documented error.
    except ForeignKeyViolation:  # Never cascade historical order lines.
        raise ServiceError(409, "item_in_orders", "This item is referenced by orders; set its stock to zero instead.") from None  # Offer the supported action.
