"""Participant agent exercise. See docs/agent-contract.md."""
from .base import BaseAgent,AgentContext
class ApplicationAgent(BaseAgent):
    name='application'
    category='application'  # Observability finding category must be the dominant span component.
    SYSTEM_PROMPT=''
    def tools(self,store,ctx:AgentContext):
        raise NotImplementedError('ApplicationAgent.tools - implement in Step 3')
