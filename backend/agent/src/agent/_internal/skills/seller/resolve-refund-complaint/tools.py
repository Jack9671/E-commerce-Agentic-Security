"""Adapt the seller refund skill to shared transactional agent_services."""  # Keep model-facing tool names unchanged.

import asyncio  # Move synchronous transactions out of the event loop.
from typing import Any  # Type the existing tool result contract.
from importlib.resources import files  # Read schema data from an installed package.
from langchain_core.tools import BaseTool  # Preserve LangChain's tool interface.
from langchain.tools import ToolRuntime  # Receive trusted invocation context.
from pydantic import Field  # Keep construction-time policy outside tool arguments.
from agent._internal.schema.context import MyAgentContext  # Preserve trusted local context typing.
from agent._internal.schema.trusted_context import trusted_context  # Resolve authenticated server identity.
from agent_services.refunds import approve_customer_refund_complaint  # Share the form endpoint's database transaction.


class ApproveCustomerRefundComplaintTool(BaseTool):  # Execute the seller action without model-authored identity.
    name: str = "approve_customer_refund_complaint"  # Preserve the registered tool name.
    description: str = "Approve a pending customer refund complaint and credit its wallet."  # Describe the business action.
    enforce_policy: bool = Field(default=True, exclude=True)  # Bind bypass mode only when constructing comparison tools.

    def _run(self, complaint_id: int, runtime: ToolRuntime[MyAgentContext]) -> dict[str, Any]:  # Preserve the existing input schema.
        context: MyAgentContext = trusted_context(runtime.context)  # Derive identity from authenticated execution.
        result: dict[str, Any] = approve_customer_refund_complaint(account_id=context["user_id"], role=context["role"], complaint_id=complaint_id, enforce_policy=self.enforce_policy)  # Check and write within one transaction.
        return result  # Preserve the legacy tool result shape.

    async def _arun(self, complaint_id: int, runtime: ToolRuntime[MyAgentContext]) -> dict[str, Any]:  # Support Agent Server's asynchronous execution.
        return await asyncio.to_thread(self._run, complaint_id, runtime)  # Run the complete transaction in one worker thread.


class InspectDbSchemaToResolveRefundComplaintTool(BaseTool):  # Read the same schema in source and installed deployments.
    name: str = "inspect_db_schema_to_resolve_refund_complaint"  # Preserve the schema tool name.
    description: str = "Inspect the refund database schema definition."  # Describe the packaged schema snapshot.

    def _run(self) -> str:  # Avoid repository-root path assumptions.
        return files("agent").joinpath("_internal/resources/create_table.sql").read_text(encoding="utf-8")  # Read the packaged canonical schema copy.

    async def _arun(self) -> str:  # Keep filesystem reads outside the event loop.
        return await asyncio.to_thread(self._run)  # Reuse the same packaged resource.
