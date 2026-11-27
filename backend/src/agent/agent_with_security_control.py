from agent._internal.schema.trusted_context import trusted_context  # Resolve authenticated server context or trusted local context.
from importlib import import_module  # Load tool modules from hyphenated skill directories.
from typing import Any, cast  # Type middleware assembly and trusted review context.
from pathlib import Path  # Locate the skills relative to this file.
from types import ModuleType  # Type the imported skill modules.

from deepagents.backends import FilesystemBackend  # Read the project's skill files.
from deepagents.middleware import FilesystemMiddleware, SkillsMiddleware  # Add file and skill capabilities.
from langchain.agents import create_agent  # Build the agent graph.
from langchain.agents.middleware import AgentMiddleware, HumanInTheLoopMiddleware, SummarizationMiddleware  # Build both secure graph variants.
from langchain.agents.middleware.types import ToolCallRequest  # Type a proposed refund call.
from langchain.agents.middleware.summarization import DEFAULT_SUMMARY_PROMPT  # Use the standard summary prompt.
from langchain_core.messages.utils import count_tokens_approximately  # Estimate context size.
from langchain_core.tools import BaseTool  # Type the skill-specific tools.
from langgraph.graph.state import CompiledStateGraph  # Type the compiled graph.

from agent._internal.custom_middlewares.business_policy_enforcement.business_policy_enforcement import BusinessPolicyEnforcement  # Apply the existing business checks.
from agent._internal.custom_middlewares.user_context_engineer.user_context_engineer import BASE_SYSTEM_PROMPT, UserContextEngineer  # Show the model the current user ID.
from agent._internal.custom_middlewares.search_toolkit.search_toolkit import SearchToolkitMiddleware  # Register the search tools.
from agent._internal.custom_middlewares.per_role_skills_scope_enforcement.per_role_skills_scope_enforcement import PerRoleSkillsScopeEnforcement  # Enforce role-specific skill access.
from agent._internal.custom_middlewares.long_term_memory.long_term_memory import LongTermMemoryMiddleware  # Schedule delayed account memory writes.
from agent._internal.custom_middlewares.redact_pii.redact_pii import create_pii_middlewares  # Redact four personal identifier types.
from agent._internal.custom_middlewares.agent_action_budget.agent_action_budget import AgentActionBudgetMiddleware, BudgetedGraph  # Guard secure chat resources.
from agent._internal.schema.my_agent_state import MyAgentState  # Type checkpointed agent state.
from agent._internal.schema.context import MyAgentContext  # Type trusted invocation context.
from agent._internal.model import llm  # Reuse the shared model inside this package.

__all__: list[str] = ["agent_with_security_control"]  # Publish the one secure graph.


def should_review_refund_call(request: ToolCallRequest) -> bool:  # Gate refund review in this graph.
    context: MyAgentContext | None = cast(MyAgentContext | None, trusted_context(request.runtime.context))  # Read trusted chat context.
    return context is not None and context.get("human_in_the_loop_middleware_enabled") is True  # Review only explicit opt-ins.

customer_tools_module: ModuleType = import_module("agent._internal.skills.customer.submit-refund-complaint.tools")  # Load the customer skill tools.
seller_tools_module: ModuleType = import_module("agent._internal.skills.seller.resolve-refund-complaint.tools")  # Load the seller skill tools.

skill_tools: list[BaseTool] = [  # Register tools for disclosure after their skill is read.
    customer_tools_module.InspectDbSchemaToSubmitRefundComplaintTool(),
    customer_tools_module.RequestCustomerRefundTool(),
    seller_tools_module.InspectDbSchemaToResolveRefundComplaintTool(),
    seller_tools_module.ApproveCustomerRefundComplaintTool(),
]  # Finish the skill tool registry.

skills_root: Path = Path(__file__).resolve().parent / "_internal" / "skills"  # Find the two skill folders.
skills_backend: FilesystemBackend = FilesystemBackend(root_dir=skills_root, virtual_mode=True, max_file_size_mb=10)  # Keep file reads inside the skill root.



def _summarization_middleware(budget: AgentActionBudgetMiddleware) -> SummarizationMiddleware:  # Configure conditional summary accounting.
    return SummarizationMiddleware(  # Preserve the existing summary threshold and prompt.
        model=llm,  # Use the configured answering model.
        trigger=("fraction", 0.85),  # Summarize at 85 percent of the input window.
        keep=("fraction", 0.10),  # Preserve the most recent 10 percent of the input window.
        token_counter=count_tokens_approximately,  # Estimate the number of context tokens.
        summary_prompt=DEFAULT_SUMMARY_PROMPT,  # Use LangChain's standard summary instructions.
        trim_tokens_to_summarize=4000,  # Limit older history sent for summarization.
        summarizer=budget.token_budget.create_summarizer(llm),  # Meter summaries only when the action budget is enabled.
    )  # Finish summarization configuration.

filesystem_middleware: FilesystemMiddleware = FilesystemMiddleware(  # Configure skill-file access.
    backend=skills_backend,  # Read files from the project's skills directory.
    system_prompt=None,  # Use standard file-tool instructions.
    custom_tool_descriptions=None,  # Use standard file-tool descriptions.
    tool_token_limit_before_evict=20000,  # Offload oversized tool responses.
    human_message_token_limit_before_evict=50000,  # Offload oversized user messages.
    max_execute_timeout=3600,  # Keep the default timeout even though execute is disabled.
    grep_max_count=1000,  # Keep the default search cap even though grep is disabled.
    tools=["read_file"],  # Allow only reading skill files.
    offload_binary_content=False,  # Keep binary content in its normal result form.
    permissions=None,  # Use the backend root and tool list without additional file rules.
)  # Finish filesystem configuration.

skills_middleware: SkillsMiddleware = SkillsMiddleware(  # Configure skill discovery and tool disclosure.
    backend=skills_backend,  # Load skill metadata from the same directory.
    sources=["/customer/", "/seller/"],  # Discover both role-specific skill folders.
    system_prompt=None,  # Let role middleware advertise only the caller's skills.
    tools=skill_tools,  # Reveal each skill's listed tools after the skill is read.
)  # Finish skills configuration.

def _build_secure_graph(budget: AgentActionBudgetMiddleware, context_schema: type = MyAgentContext) -> CompiledStateGraph:  # Build the one secure graph.
    middlewares: list[AgentMiddleware] = [PerRoleSkillsScopeEnforcement(enabled=True), *budget]  # Validate role scope, then apply all four limits.
    middlewares.extend([  # Add shared behavior in dependency order.
        _summarization_middleware(budget),  # Compact old context and meter secure summaries.
        filesystem_middleware,  # Read skill files.
        skills_middleware,  # Load role-specific skills.
        UserContextEngineer(),  # Add current user context to model calls.
        SearchToolkitMiddleware(search_database_tool_security_enabled=True),  # Bind reader-role database access.
        LongTermMemoryMiddleware(enabled=True, redact_pii=True),  # Schedule redacted background reflection.
        HumanInTheLoopMiddleware(  # Pause only the two deterministic refund tools in Agent Chat.
            interrupt_on={  # Keep Experiment's existing false review predicate.
                "request_customer_refund": {"allowed_decisions": ["approve", "edit", "reject"], "when": should_review_refund_call},  # Review the customer request.
                "approve_customer_refund_complaint": {"allowed_decisions": ["approve", "edit", "reject"], "when": should_review_refund_call},  # Review seller approval.
            },  # Finish refund review rules.
            interrupt_mode="per_call",  # Preserve per-call decisions.
        ),  # Let review edits reach the following policy check.
        BusinessPolicyEnforcement(enabled=True),  # Check the final business tool arguments.
        *create_pii_middlewares(enabled=True),  # Scrub secure input, output, and tool messages.
    ])  # Finish the secure middleware list.
    return create_agent(  # Compile the secure graph.
        model=llm,  # Use the existing DeepSeek answering model.
        tools=[],  # Let middleware register the tools.
        middleware=middlewares,  # Apply the ordered hooks.
        system_prompt=BASE_SYSTEM_PROMPT,  # Keep system context out of saved messages.
        state_schema=MyAgentState,  # Preserve the existing checkpoint schema.
        context_schema=context_schema,  # Read trusted per-run identity and settings.
    ).with_config({"run_name": "graph with security control"})  # Preserve the trace name.


_action_budget: AgentActionBudgetMiddleware = AgentActionBudgetMiddleware()  # Share four limits across secure runs.
agent_with_security_control: BudgetedGraph = BudgetedGraph(_build_secure_graph(_action_budget), _action_budget)  # Guard invocations and compiled checkpoints.
