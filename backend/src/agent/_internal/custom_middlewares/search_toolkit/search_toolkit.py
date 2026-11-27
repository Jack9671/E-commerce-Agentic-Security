from collections.abc import Sequence  # Type handlers and the middleware's tools.

from langchain.agents.middleware import AgentMiddleware, AgentState  # Use the agent middleware API.
from langchain_core.tools import BaseTool  # Type tools registered by this middleware.
from .tools import SearchDatabaseTool, SearchInternetTool, SearchLongtermMemoryTool, SearchUploadedDocumentTool  # Register the search tools.


class SearchToolkitMiddleware(AgentMiddleware[AgentState]):  # Register search tools for the agent.
    tools: Sequence[BaseTool]  # Keep each graph's database tool bound to its own security mode.

    def __init__(self, *, search_database_tool_security_enabled: bool) -> None:  # Bind database-native security at graph construction.
        self.tools = (SearchLongtermMemoryTool(), SearchDatabaseTool(search_database_tool_security_enabled=search_database_tool_security_enabled), SearchUploadedDocumentTool(), SearchInternetTool())  # Keep all four tools in either mode.
