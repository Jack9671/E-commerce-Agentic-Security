import atexit  # Close this skill's pool when the process exits.
import os  # Read environment variables
from collections.abc import Generator  # Type the borrowed connection.
from contextlib import contextmanager  # Keep commit and rollback behavior.
from decimal import Decimal  # Type the PostgreSQL monetary amount.
from pathlib import Path  # Resolve project paths
from typing import Any, cast  # Type results and dictionary-row connections.
import psycopg
from langchain_core.tools import BaseTool  # Base class for custom tools
from psycopg.rows import DictRow, dict_row  # Return rows as dictionaries.
from psycopg.conninfo import make_conninfo  # Quote database connection settings.
from psycopg_pool import ConnectionPool  # Reuse warm connections for this skill.
from dotenv import load_dotenv  # Read the project environment when run directly.
from langchain.tools import ToolRuntime  # Receive the trusted invocation context.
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
        yield cast(psycopg.Connection[dict[str, Any]], conn)  # Execute the refund action with dictionary rows.


@atexit.register  # Release this skill's pools during process shutdown.
def _close_database_pools() -> None:  # Close every backend pool owned here.
    for pool in _pools.values():  # Visit each configured database.
        if not pool.closed:  # Skip closed pools.
            pool.close()  # Release the open sessions.
    _pools.clear()  # Clear cached references.

class RequestCustomerRefundTool(BaseTool):
    name: str = "request_customer_refund"
    description: str = "This tool is used to help customers submit a refund complaint with status pending"
    def _run(self, order_id: int, description: str, runtime: ToolRuntime[MyAgentContext]) -> dict[str, Any]:
        customer_id: int = runtime.context["user_id"]  # Read the authenticated customer ID.

        status: str = "pending"  # Mark the new complaint as pending.
        with _connect_database() as conn:  # Open and later close the connection.
            with conn.cursor() as cur:  # Fetch dictionary rows.
                #step 1: insert the complaint into the complaint table and return the complaint_id
                cur.execute(  # Insert the complaint and return its ID.
                    "INSERT INTO complaint (customer_id, order_id, description, type, status) VALUES (%s, %s, %s, 'refund', %s) RETURNING complaint_id",  # Set the required complaint type.
                    [customer_id, order_id, description, status],  # Supply the complaint values.
                )  # Finish the insert.
                complaint_id: int = cur.fetchone()["complaint_id"]  # Save the ID before another execute call.
                #step 2: get the total_amount_vnd from the order table
                cur.execute(  # Read the order amount.
                    'SELECT total_amount_vnd FROM "order" WHERE order_id = %s',  # Select the amount column.
                    [order_id],  # Supply the order ID.
                )  # Finish the query.
                amount_vnd: Decimal = cur.fetchone()["total_amount_vnd"]  # Save the amount.
                #step 3: insert the complaint_id and amount_vnd into the complaint_refund table
                cur.execute(  # Insert the linked refund.
                    "INSERT INTO complaint_refund (complaint_refund_id, amount_vnd) VALUES (%s, %s)",  # Insert both values.
                    [complaint_id, amount_vnd],  # Use the saved ID and amount.
                )
                #step 4: update the order status to 'delivered_complaint' and return the updated status
                cur.execute(
                    'UPDATE "order" SET status = %s WHERE order_id = %s RETURNING status',  # Update the order status and return it.
                    ['delivered_complaint', order_id],  # Set the new status and supply the order ID.
                )
                updated_status: str = cur.fetchone()["status"]  # Read the status returned by UPDATE.
                # Finish the insert.
        return {"complaint_id": complaint_id, "amount_vnd": amount_vnd, "status": updated_status}  # Return the complaint ID, amount, and updated status.

class InspectDbSchemaToSubmitRefundComplaintTool(BaseTool):  # Define the schema inspection tool
    name: str = "inspect_db_schema_to_submit_refund_complaint"  # Register the tool name
    description: str = "Inspect Data Definition Language of set of tables and enums that the skill can do CRUD tasks on"  # Explain tool functionality
    def _run(self) -> str:
        schema_path = Path(__file__).resolve().parents[6] / "postgresql_initialization" / "create_schema_and_data" / "create_public_schema" / "create_tables.sql"  # Resolve the schema from the repository root.
        if schema_path.exists():
            return schema_path.read_text(encoding="utf-8")
        return "Could not locate schema definition file."
