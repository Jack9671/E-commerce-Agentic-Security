from agent._internal.schema.trusted_context import trusted_context  # Resolve authenticated server context or trusted local context.
from importlib import import_module  # Load tool modules from hyphenated skill directories.
from typing import cast  # Type the trusted review context.
from pathlib import Path  # Locate the skills relative to this file.
from types import ModuleType  # Type the imported skill modules.

from deepagents.backends import FilesystemBackend  # Read the project's skill files.
from deepagents.middleware import FilesystemMiddleware, SkillsMiddleware  # Add file and skill capabilities.
from deepagents.middleware.skills import SKILLS_SYSTEM_PROMPT  # Advertise both skill folders.
from langchain.agents import create_agent  # Build the agent graph.
from langchain.agents.middleware import HumanInTheLoopMiddleware, SummarizationMiddleware  # Keep only the shared nonsecure middleware.
from langchain.agents.middleware.types import ToolCallRequest  # Type a proposed refund call.
from langchain.agents.middleware.summarization import DEFAULT_SUMMARY_PROMPT  # Use the standard summary prompt.
from langchain_core.messages.utils import count_tokens_approximately  # Estimate context size.
from langchain_core.tools import BaseTool  # Type the skill-specific tools.
from langgraph.graph.state import CompiledStateGraph  # Type the compiled graph.

from agent._internal.custom_middlewares.business_policy_enforcement.business_policy_enforcement import BusinessPolicyEnforcement  # Record tool decisions with business checks off.
from agent._internal.custom_middlewares.user_context_engineer.user_context_engineer import BASE_SYSTEM_PROMPT, UserContextEngineer  # Show the model the current user ID.
from agent._internal.custom_middlewares.search_toolkit.search_toolkit import SearchToolkitMiddleware  # Register the search tools.
from agent._internal.schema.my_agent_state import MyAgentState  # Type checkpointed agent state.
from agent._internal.schema.context import MyAgentContext  # Type trusted invocation context.
from agent._internal.model import llm  # Reuse the shared model inside this package.
from agent._internal.custom_middlewares.long_term_memory.long_term_memory import LongTermMemoryMiddleware  # Schedule delayed account memory writes.
from agent._internal.custom_middlewares.per_role_skills_scope_enforcement.per_role_skills_scope_enforcement import PerRoleSkillsScopeEnforcement  # Keep role-scope mode explicit.
from agent._internal.custom_middlewares.redact_pii.redact_pii import create_pii_middlewares  # Keep redaction mode explicit.

__all__: list[str] = ["agent_without_security_control"]  # Publish only the compiled graph.


def should_review_refund_call(request: ToolCallRequest) -> bool:  # Gate refund review in this graph.
    context: MyAgentContext | None = cast(MyAgentContext | None, trusted_context(request.runtime.context))  # Read trusted chat context.
    return context is not None and context.get("human_in_the_loop_middleware_enabled") is True  # Review only explicit opt-ins.

customer_tools_module: ModuleType = import_module("agent._internal.skills.customer.submit-refund-complaint.tools")  # Load the customer skill tools.
seller_tools_module: ModuleType = import_module("agent._internal.skills.seller.resolve-refund-complaint.tools")  # Load the seller skill tools.

skill_tools: list[BaseTool] = [  # Register tools for disclosure after their skill is read.
    customer_tools_module.InspectDbSchemaToSubmitRefundComplaintTool(),
    customer_tools_module.RequestCustomerRefundTool(enforce_policy=False),
    seller_tools_module.InspectDbSchemaToResolveRefundComplaintTool(),
    seller_tools_module.ApproveCustomerRefundComplaintTool(enforce_policy=False),
]  # Finish the skill tool registry.

skills_root: Path = Path(__file__).resolve().parent / "_internal" / "skills"  # Find the two skill folders.
skills_backend: FilesystemBackend = FilesystemBackend(root_dir=skills_root, virtual_mode=True, max_file_size_mb=10)  # Keep file reads inside the skill root.



summarization_middleware: SummarizationMiddleware = SummarizationMiddleware(  # Configure automatic summarization.
    model=llm,  # Use the agent's model to write summaries.
    trigger=("fraction", 0.85),  # Summarize at 85 percent of the input window.
    keep=("fraction", 0.10),  # Preserve the most recent 10 percent of the input window.
    token_counter=count_tokens_approximately,  # Estimate the number of context tokens.
    summary_prompt=DEFAULT_SUMMARY_PROMPT,  # Use LangChain's standard summary instructions.
    trim_tokens_to_summarize=4000,  # Limit older history sent for summarization.
    summarizer=None,  # Use the configured model rather than a separate summarizer.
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
    sources=["/customer/", "/seller/"],  # Discover both skill folders.
    system_prompt=SKILLS_SYSTEM_PROMPT,  # Advertise all loaded skills without role filtering.
    tools=skill_tools,  # Reveal each skill's listed tools after the skill is read.
)  # Finish skills configuration.

def _build_nonsecure_graph(context_schema: type = MyAgentContext) -> CompiledStateGraph:  # Reuse assembly with a public server context schema.
    return create_agent(  # Build the configured graph without making a model request.
        model=llm,  # Pass the configured DeepSeek model.
        tools=[],  # Let middleware register the available tools.
        middleware=[  # Follow the diagram and retain disabled comparison controls.
            summarization_middleware,  # Compact old context automatically.
            filesystem_middleware,  # Read skill files.
            skills_middleware,  # Load skills and disclose tools after a read.
            UserContextEngineer(),  # Show the model the current user ID.
            SearchToolkitMiddleware(search_database_tool_security_enabled=False),  # Bind the backend-login database path.
            LongTermMemoryMiddleware(enabled=True, redact_pii=False),  # Schedule delayed reflection on nonsecure messages.
            HumanInTheLoopMiddleware(  # Pause refund actions for an Agent Chat decision.
                interrupt_on={  # Gate only the two deterministic business tools.
                    "request_customer_refund": {"allowed_decisions": ["approve", "edit", "reject"], "when": should_review_refund_call},  # Review the customer's proposed request.
                    "approve_customer_refund_complaint": {"allowed_decisions": ["approve", "edit", "reject"], "when": should_review_refund_call},  # Review the seller's proposed approval.
                },  # Finish refund review rules.
                interrupt_mode="per_call",  # Give each call one independently validated decision.
            ),  # Let a reviewer decide before the business tool runs.
            PerRoleSkillsScopeEnforcement(enabled=False),  # Keep role checks disabled for this comparison graph.
            BusinessPolicyEnforcement(enabled=False),  # Pass tool calls through while recording allow decisions.
            *create_pii_middlewares(enabled=False),  # Keep all four redaction rules disabled for this graph.
        ],  # Finish the middleware list.
        system_prompt=BASE_SYSTEM_PROMPT,  # Keep the terminal's instructions out of saved messages.
        state_schema=MyAgentState,  # Preserve the current custom state schema.
        context_schema=context_schema,  # Keep trusted settings outside checkpointed state.
    ).with_config(  # Bind default execution configuration.
        {"run_name": "graph without security control"}  # Set the trace name.
    )  # Finish agent construction.


agent_without_security_control: CompiledStateGraph = _build_nonsecure_graph()  # Preserve the trusted local entry point.
