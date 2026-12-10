from dataclasses import dataclass,field
from typing import Optional
from ..models import Finding,ReEvaluationRequest
@dataclass
class AgentContext:
    iteration:int=1
    onset:Optional[str]=None
    request:Optional[ReEvaluationRequest]=None
    peers:list[Finding]=field(default_factory=list)
    previous:Optional[Finding]=None
    hints:list[str]=field(default_factory=list)
    def wants(self,*names):return bool(set(names)&set(self.hints+(self.request.focus if self.request else [])))
    def focus(self):return sorted(set(self.hints+(self.request.focus if self.request else [])))
class BaseAgent:
    name='base';category='unknown';SYSTEM_PROMPT=''
    def tools(self,store,ctx):raise NotImplementedError
    def investigate(self,store,ctx,model=None):
        from .factory import run_agent
        return run_agent(self,store,ctx,model)
