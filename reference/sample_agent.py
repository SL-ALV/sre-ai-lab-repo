"""Style reference only. This fictitious CDN agent is not runnable."""
from sre_lab.agents.base import BaseAgent
class CdnAgent(BaseAgent):
    name='cdn';category='dependency'
    SYSTEM_PROMPT='Use only read-only tools. Report a cause only with evidence.'
    def tools(self,store,ctx):
        tools={}  # a real agent calls build_tools(store,self.name)
        return [tools['get_cdn_stats']]  # fictitious, not provided
