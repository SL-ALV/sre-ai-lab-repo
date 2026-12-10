"""Participant agent exercise. See docs/agent-contract.md."""
from .base import BaseAgent,AgentContext
class ObservabilityAgent(BaseAgent):
    name='observability'
    category='observability'  # Agent label; the Finding category must be the dominant span component.
    SYSTEM_PROMPT=''
    def tools(self,store,ctx:AgentContext):
        raise NotImplementedError('ObservabilityAgent.tools - implement in Step 3')
