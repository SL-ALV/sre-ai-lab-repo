"""Step 5.1. Lessons are only written after human confirmation (via the CLI gate).
Nothing in the loop may call add(); hints only unlock deeper tools, never raise
confidence.
"""
import json, os
from pathlib import Path
from .models import Lesson
from .evidence import parse_ts
MEMORY_PATH=os.environ.get('SRE_LAB_MEMORY',str(Path(__file__).resolve().parent.parent/'memory'/'lessons.json'))
CATEGORY_TAGS={'database':{'db_pool_saturated','recent_migration'},'infrastructure':{'node_pressure','pod_evictions'},'application':{'recent_deploy','error_spike'}}


def _within(ts, onset, before_min=30, after_min=30):
    if not ts or not onset:
        return False
    delta = (parse_ts(ts) - parse_ts(onset)).total_seconds()
    return -before_min * 60 <= delta <= after_min * 60


def derive_tags(store, onset):
    """Symptom tags for the incident, each with an exact condition and window."""
    tags = set()
    db = store.get_db_stats('memory')
    pool = db.get('pool', {})
    if pool.get('peak_in_use') == pool.get('max_connections_app'):
        tags.add('db_pool_saturated')
    if any(_within(s.get('ts'), onset) for s in db.get('schema_changes', [])):
        tags.add('recent_migration')

    for d in store.get_deploys('memory'):
        if d.get('type') in ('release', 'config') and _within(d.get('ts'), onset):
            tags.add('recent_deploy')

    metrics = store.get_metrics('memory')
    thr = metrics['thresholds']['error_rate_pct']
    if any(p['value'] > thr for p in metrics['series'].get('error_rate_pct', [])):
        tags.add('error_spike')

    for e in store.get_infra_events('memory'):
        if e.get('kind') == 'Warning' and 'Pressure' in e.get('reason', ''):
            tags.add('node_pressure')
        if e.get('reason') == 'Evicted':
            tags.add('pod_evictions')

    return sorted(tags)


def lesson_from(incident_id, category, tags, checks, confirmed_by):
    """Build a Lesson from a confirmed, converged diagnosis."""
    pattern = sorted(set(tags) & CATEGORY_TAGS.get(category, set()))
    return Lesson(lesson_id=f"LS-{incident_id}", pattern=pattern,
                  check=sorted(set(checks)), root_cause_category=category,
                  source_incident=incident_id, confirmed_by=confirmed_by)


class LessonMemory:
    def __init__(self, path=MEMORY_PATH, enabled=True):
        self.path = path
        self.enabled = enabled

    def load(self):
        if not self.enabled:
            return []
        p = Path(self.path)
        if not p.exists():
            return []
        raw = json.loads(p.read_text())
        return [Lesson(**x) for x in raw]

    def matching(self, tags):
        tagset = set(tags)
        return [l for l in self.load() if l.pattern and set(l.pattern) <= tagset]

    def hints_for(self, tags):
        if not self.enabled:
            return []
        hints = set()
        for l in self.matching(tags):
            hints.update(l.check)
        return sorted(hints)

    def add(self, lesson):
        if not self.enabled:
            return
        existing = self.load()
        existing = [l for l in existing if l.lesson_id != lesson.lesson_id]
        existing.append(lesson)
        p = Path(self.path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps([vars(l) for l in existing], indent=2))

    def reset(self):
        Path(self.path).unlink(missing_ok=True)
