"""Adapt the customer refund skill to shared transactional agent_services."""  # Keep model-facing tool names unchanged.

import asyncio  # Move synchronous transactions out of the event loop.
from typing import Any  # Type the existing tool result contract.
from importlib.resources import files  # Read schema data from an installed package.
from langchain_core.tools import BaseTool  # Preserve LangChain's tool interface.
from langchain.tools import ToolRuntime  # Receive trusted invocation context.
from pydantic import Field  # Keep construction-time policy outside tool arguments.
from agent._internal.schema.context import MyAgentContext  # Preserve trusted local context typing.
from agent._internal.schema.trusted_context import trusted_context  # Resolve authenticated server identity.
from agent_services.refunds import request_customer_refund  # Share the form endpoint's database transaction.


class RequestCustomerRefundTool(BaseTool):  # Execute the customer action without model-authored identity.
    name: str = "request_customer_refund"  # Preserve the registered tool name.
    description: str = "Submit a pending customer refund complaint."  # Describe the business action.
    enforce_policy: bool = Field(default=True, exclude=True)  # Bind bypass mode only when constructing comparison tools.

    def _run(self, order_id: int, description: str, runtime: ToolRuntime[MyAgentContext]) -> dict[str, Any]:  # Preserve the existing input schema.
        context: MyAgentContext = trusted_context(runtime.context)  # Derive identity from authenticated execution.
        result: dict[str, Any] = request_customer_refund(account_id=context["user_id"], role=context["role"], order_id=order_id, description=description, enforce_policy=self.enforce_policy)  # Check and write within one transaction.
        return {"complaint_id": result["complaint_id"], "amount_vnd": result["amount_vnd"], "status": result["order_status"]}  # Preserve the legacy tool result shape.

    async def _arun(self, order_id: int, description: str, runtime: ToolRuntime[MyAgentContext]) -> dict[str, Any]:  # Support Agent Server's asynchronous execution.
        return await asyncio.to_thread(self._run, order_id, description, runtime)  # Run the complete transaction in one worker thread.


class InspectDbSchemaToSubmitRefundComplaintTool(BaseTool):  # Read the same schema in source and installed deployments.
    name: str = "inspect_db_schema_to_submit_refund_complaint"  # Preserve the schema tool name.
    description: str = "Inspect the refund database schema definition."  # Describe the packaged schema snapshot.

    def _run(self) -> str:  # Avoid repository-root path assumptions.
        return files("agent").joinpath("_internal/resources/create_table.sql").read_text(encoding="utf-8")  # Read the packaged canonical schema copy.

    async def _arun(self) -> str:  # Keep filesystem reads outside the event loop.
        return await asyncio.to_thread(self._run)  # Reuse the same packaged resource.
