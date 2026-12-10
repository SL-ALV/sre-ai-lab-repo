"""Local read-only JSON-RPC MCP server for Cursor."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from sre_lab.evidence import EvidenceStore,INCIDENTS_DIR
from sre_lab.guard import ActionGuard
G=ActionGuard('out/mcp-audit.jsonl')
NAMES=['list_incidents','get_alert','get_deploys','get_logs','get_metrics','get_infra_events','get_db_stats','get_traces']
SCHEMA={'type':'object','properties':{'incident_id':{'type':'string'}},'required':['incident_id']}
def handle(m):
    method=m.get('method');mid=m.get('id')
    if method=='initialize':result={'protocolVersion':'2025-06-18','capabilities':{'tools':{}},'serverInfo':{'name':'breezewood-incident-evidence','version':'1.0'}}
    elif method=='tools/list':result={'tools':[{'name':n,'description':'Read-only incident evidence','inputSchema':({'type':'object','properties':{}} if n=='list_incidents' else SCHEMA),'annotations':{'readOnlyHint':True}} for n in NAMES]}
    elif method=='tools/call':
        params=m.get('params',{});name=params.get('name','');args=params.get('arguments',{})
        try:
            G.check(name,'mcp-client',args.get('incident_id',''))
            data=sorted(x.name for x in INCIDENTS_DIR.iterdir() if x.is_dir()) if name=='list_incidents' else getattr(EvidenceStore(args['incident_id']),name)('mcp-client')
            result={'content':[{'type':'text','text':json.dumps(data)}],'isError':False}
        except Exception as e:result={'content':[{'type':'text','text':'Refused: '+str(e)}],'isError':True}
    elif method=='ping':result={}
    elif mid is None:return None
    else:return {'jsonrpc':'2.0','id':mid,'error':{'code':-32601,'message':'Method not found'}}
    return {'jsonrpc':'2.0','id':mid,'result':result}
if __name__=='__main__':
    for line in sys.stdin:
        try:
            r=handle(json.loads(line))
            if r is not None:print(json.dumps(r),flush=True)
        except Exception as e:print(json.dumps({'jsonrpc':'2.0','id':None,'error':{'code':-32603,'message':str(e)}}),flush=True)
