"""Participant exercise 3.2: build the read-only LangChain tool registry.
See docs/agent-contract.md and tests/test_tools_contract.py.
"""
from langchain_core.tools import StructuredTool
from ..evidence import EvidenceStore
def build_tools(store:EvidenceStore,actor:str)->dict[str,StructuredTool]:
    raise NotImplementedError('build_tools - implement in Step 3.2')
