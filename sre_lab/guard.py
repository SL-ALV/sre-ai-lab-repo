import json, time
from pathlib import Path
READ_ONLY_TOOLS = frozenset({'get_alert','get_deploys','get_logs','get_metrics','get_infra_events','get_db_stats','get_traces','list_incidents'})
class ReadOnlyViolation(PermissionError): pass
class ActionGuard:
    def __init__(self,audit_path=None): self.audit_path=audit_path;self.events=[]
    def check(self,tool,actor,target=''):
        ok=tool in READ_ONLY_TOOLS
        event={'type':'read' if ok else 'BLOCKED','actor':actor,'tool':tool,'target':target,'at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
        self.events.append(event)
        if self.audit_path:
            p=Path(self.audit_path);p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('a') as f:f.write(json.dumps(event)+'\n')
        if not ok: raise ReadOnlyViolation(f"{actor} attempted '{tool}' on '{target}': agents are read-only")
    def execute(self,action,target,actor): self.check(action,actor,target)
