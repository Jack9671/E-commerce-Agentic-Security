
import atexit  # Close this skill's pool when the process exits.
import os  # Read database connection settings.
from collections.abc import Generator  # Type the borrowed connection.
from contextlib import contextmanager  # Keep commit and rollback behavior.
from typing import Any, cast  # Type tool results and dictionary-row connections.
from pathlib import Path
import psycopg  # Connect to PostgreSQL when a seller tool runs.
from langchain.tools import ToolRuntime  # Receive the trusted invocation context.
from langchain_core.tools import BaseTool  # Define class-based tools.
from psycopg.rows import DictRow, dict_row  # Return database rows by column name.
from psycopg.conninfo import make_conninfo  # Quote database connection settings.
from psycopg_pool import ConnectionPool  # Reuse warm connections for this skill.
from dotenv import load_dotenv  # Read the project environment when run directly.

from graphs._internal.schema.context import MyAgentContext  # Type trusted account context.

load_dotenv(Path(__file__).resolve().parents[6] / ".env", override=False)  # Preserve standalone skill settings.
_pools: dict[str, ConnectionPool] = {}  # Own this skill's backend sessions.


@contextmanager  # Return borrowed sessions after commit or rollback.
def _connect_database() -> Generator[psycopg.Connection[dict[str, Any]]]:  # Borrow one backend connection.
    conninfo: str = make_conninfo(host=os.environ.get("POSTGRES_HOST", "localhost"), port=os.environ.get("POSTGRES_PORT", "5432"), dbname=os.environ.get("POSTGRES_DB", "postgres"), user=os.environ.get("POSTGRES_USER", "postgres"), password=os.environ.get("POSTGRES_PASSWORD", ""), sslmode=os.environ.get("PGSSLMODE", "prefer"))  # Preserve backend settings.
    pool: ConnectionPool | None = _pools.get(conninfo)  # Reuse this database's pool.
    if pool is None or pool.closed:  # Open a pool only when the skill runs.
        pool = ConnectionPool(conninfo=conninfo, min_size=1, max_size=10, timeout=10, kwargs={"row_factory": dict_row}, open=True)  # Preserve previous pool behavior.
        _pools[conninfo] = pool  # Retain the pool for later calls.
    with pool.connection() as conn:  # Finish the transaction and release the session.
        yield cast(psycopg.Connection[dict[str, Any]], conn)  # Execute the seller approval with dictionary rows.


@atexit.register  # Release this skill's pools during process shutdown.
def _close_database_pools() -> None:  # Close every backend pool owned here.
    for pool in _pools.values():  # Visit each configured database.
        if not pool.closed:  # Skip closed pools.
            pool.close()  # Release the open sessions.
    _pools.clear()  # Clear cached references.

class ApproveCustomerRefundComplaintTool(BaseTool):  # Define the seller tool for approving a refund complaint.
    name: str = "approve_customer_refund_complaint"  # Register the tool name.
    description: str = "Approve a customer's refund complaint and update the complaint status to 'approved'."  # Explain tool functionality.

    def _run(self, complaint_id: int, runtime: ToolRuntime[MyAgentContext]) -> dict[str, Any]:  # Execute the tool with the complaint ID.
        with _connect_database() as conn:  # Open and later close the connection.
            with conn.cursor() as cur:  # Fetch dictionary rows.
                #step 1: update the complaint status to 'approved' and return the updated row
                cur.execute(
                    "UPDATE complaint SET status = 'approved' WHERE complaint_id = %s RETURNING complaint_id, status",  # Update and return the updated row.
                    [complaint_id],  # Supply the complaint ID.
                )  # Finish the update.
                updated_row: DictRow | None = cur.fetchone()  # Read the updated row if it exists.
                if updated_row is None:  # Handle the case where the complaint ID does not exist.
                    return {"error": f"Complaint with ID {complaint_id} not found."}  # Return an error message.
                #step 2: get the order_id associated with the complaint_id
                cur.execute(
                    "SELECT order_id FROM complaint WHERE complaint_id = %s",  # Select the order ID associated with the complaint.
                    [complaint_id],  # Supply the complaint ID.
                )  # Finish the query.
                order_id: int | None = cur.fetchone()["order_id"]  # Read the order ID if it exists.
                if order_id is None:  # Handle the case where the order ID does not exist.
                    return {"error": f"Order ID for complaint with ID {complaint_id} not found."}  # Return an error message.
                #step 3: get the total_amount_vnd from the order table and update the customer's wallet balance
                cur.execute(
                    "SELECT total_amount_vnd FROM \"order\" WHERE order_id = %s",  # Select the amount column.
                    [order_id],  # Supply the order ID.
                )  # Finish the query.
                amount_vnd: int = cur.fetchone()["total_amount_vnd"]  # Save the amount.
                #step 4: update the customer's wallet balance by adding the total_amount_vnd and return the updated customer row
                cur.execute(
                    "UPDATE customer SET wallet_balance_vnd = wallet_balance_vnd + %s WHERE customer_id = (SELECT customer_id FROM \"order\" WHERE order_id = %s) RETURNING customer_id, wallet_balance_vnd",  # Update the wallet balance and return the updated row.
                    [amount_vnd, order_id],  # Supply the amount and order ID.
                )  # Finish the update.
                updated_customer_row: DictRow | None = cur.fetchone()  # Read the updated customer row if it exists.
                if updated_customer_row is None:  # Handle the case where the customer ID does not exist.
                    return {"error": f"Customer with ID {order_id} not found."}  # Return an error message.

                return {"complaint_id": complaint_id, "status": "approved", "customer_id": updated_customer_row["customer_id"], "wallet_balance_vnd": updated_customer_row["wallet_balance_vnd"]}  # Return the updated complaint and customer information.

class InspectDbSchemaToResolveRefundComplaintTool(BaseTool):  # Define the schema inspection tool
    name: str = "inspect_db_schema_to_resolve_refund_complaint"  # Register the tool name
    description: str = "Inspect database schema"  # Explain tool functionality
    def _run(self) -> str:
        schema_path = Path(__file__).resolve().parents[6] / "postgresql_initialization" / "create_schema_and_data" / "create_public_schema" / "create_tables.sql"  # Resolve the schema from the repository root.
        if schema_path.exists():
            return schema_path.read_text(encoding="utf-8")
        return "Could not locate schema definition file."
