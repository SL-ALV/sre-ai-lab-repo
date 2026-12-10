"""Participant agent exercise. See docs/agent-contract.md."""
from .base import BaseAgent,AgentContext
class DatabaseAgent(BaseAgent):
    name='database'
    category='database'  # Observability finding category must be the dominant span component.
    SYSTEM_PROMPT=''
    def tools(self,store,ctx:AgentContext):
        raise NotImplementedError('DatabaseAgent.tools - implement in Step 3')
