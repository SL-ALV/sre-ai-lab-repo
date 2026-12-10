"""Participant exercise 5.1. Lessons are only written after human confirmation."""
import os
from pathlib import Path
from .models import Lesson
MEMORY_PATH=os.environ.get('SRE_LAB_MEMORY',str(Path(__file__).resolve().parent.parent/'memory'/'lessons.json'))
CATEGORY_TAGS={'database':{'db_pool_saturated','recent_migration'},'infrastructure':{'node_pressure','pod_evictions'},'application':{'recent_deploy','error_spike'}}
def derive_tags(store,onset):raise NotImplementedError('derive_tags - Step 5.1')
class LessonMemory:
    def __init__(self,path=MEMORY_PATH,enabled=True):self.path=path;self.enabled=enabled
    def load(self):raise NotImplementedError('load - Step 5.1')
    def matching(self,tags):raise NotImplementedError('matching - Step 5.1')
    def hints_for(self,tags):raise NotImplementedError('hints_for - Step 5.1')
    def add(self,lesson):raise NotImplementedError('add - Step 5.1')
    def reset(self):Path(self.path).unlink(missing_ok=True)
def lesson_from(incident_id,category,tags,checks,confirmed_by):raise NotImplementedError('lesson_from - Step 5.1')
