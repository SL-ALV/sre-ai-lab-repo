"""Participant agent exercise. See docs/agent-contract.md."""
from .base import BaseAgent,AgentContext
class InfrastructureAgent(BaseAgent):
    name='infrastructure'
    category='infrastructure'  # Observability finding category must be the dominant span component.
    SYSTEM_PROMPT=''
    def tools(self,store,ctx:AgentContext):
        raise NotImplementedError('InfrastructureAgent.tools - implement in Step 3')
