"""Participant exercise 3.3: create a LangChain agent using ToolStrategy(FindingOut).
See docs/agent-contract.md and the HTML Implementation Guide.
"""
from .base import AgentContext,BaseAgent
from ..models import Finding
RECURSION_LIMIT=12
def context_message(agent,store,ctx):
    raise NotImplementedError('context_message - implement in Step 3.3')
def run_agent(agent:BaseAgent,store,ctx:AgentContext,model=None)->Finding:
    raise NotImplementedError('run_agent - implement in Step 3.3')
