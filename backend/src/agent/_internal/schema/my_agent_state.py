from typing import Annotated  # Mark the message reducer.
from typing_extensions import Required  # Require the message channel.
from langchain.agents.middleware import AgentState  # Extend the built-in agent state.
from langchain_core.messages import AnyMessage  # Type saved messages.
from langgraph.graph.message import add_messages  # Preserve normal message merging.



class MyAgentState(AgentState):  # Describe checkpointed agent state only.
    messages: Required[Annotated[list[AnyMessage], add_messages]]  # Apply the reducer when replaying checkpoints.
