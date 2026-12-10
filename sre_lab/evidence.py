import copy,json,os
from pathlib import Path
from datetime import datetime
from .models import EvidenceRef
from .guard import ActionGuard
INCIDENTS_DIR=Path(os.environ.get('SRE_LAB_INCIDENTS',str(Path(__file__).resolve().parent.parent/'incidents')))
def parse_ts(x):return datetime.fromisoformat(x.replace('Z','+00:00'))
class EvidenceStore:
    def __init__(self,incident_id,guard=None,root=INCIDENTS_DIR):
        self.incident_id=incident_id;self.path=Path(root)/incident_id;self.guard=guard or ActionGuard();self.cache={}
        if not self.path.is_dir():raise FileNotFoundError(self.path)
    def _load(self,key):
        if key not in self.cache:
            p=self.path/(key+('.jsonl' if key=='app_logs' else '.json'))
            self.cache[key]=[json.loads(x) for x in p.read_text().splitlines() if x.strip()] if key=='app_logs' else json.loads(p.read_text())
        return copy.deepcopy(self.cache[key])
    def _read(self,tool,key,actor):self.guard.check(tool,actor,f'{self.incident_id}/{key}');return self._load(key)
    def get_alert(self,actor='unknown'):return self._read('get_alert','alert',actor)
    def get_deploys(self,actor='unknown'):return self._read('get_deploys','deploys',actor)
    def get_metrics(self,actor='unknown'):return self._read('get_metrics','metrics',actor)
    def get_infra_events(self,actor='unknown'):return self._read('get_infra_events','infra_events',actor)
    def get_db_stats(self,actor='unknown'):return self._read('get_db_stats','db_stats',actor)
    def get_traces(self,actor='unknown'):return self._read('get_traces','traces',actor)
    def get_logs(self,actor='unknown',level=None,contains=None):
        rows=self._read('get_logs','app_logs',actor)
        return [x for x in rows if (not level or x['level']==level.upper()) and (not contains or contains.lower() in x['msg'].lower())]
    def resolve(self,ref):
        if ref.source not in ('alert','deploys','app_logs','metrics','infra_events','db_stats','traces'):return None
        data=self._load(ref.source)
        if ref.source=='alert':return data
        if ref.source=='metrics':
            if '@' not in ref.locator:return None
            k,ts=ref.locator.split('@',1)
            return next(({'series':k,**x} for x in data['series'].get(k,[]) if x['ts']==ts),None)
        if ref.source=='db_stats':
            if ref.locator=='pool':return data['pool']
            return next((x for k in ('slow_queries','schema_changes') for x in data[k] if x['id']==ref.locator),None)
        return next((x for x in data if x.get('id')==ref.locator),None)
    def verify(self,ref):
        record=self.resolve(ref)
        return record is not None and bool(ref.excerpt.strip()) and ref.excerpt in json.dumps(record)
