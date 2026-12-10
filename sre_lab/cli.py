"""CLI with commands needed to inspect the starter and verify Grok connectivity."""
import argparse,os,json
from pathlib import Path
from .evidence import EvidenceStore,INCIDENTS_DIR
from .llm import model_name,get_model
from .guard import ActionGuard,ReadOnlyViolation
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('list');sub.add_parser('model-check');sub.add_parser('lessons');sub.add_parser('reset-memory')
    ag=sub.add_parser('agent');ag.add_argument('name',choices=['observability','application','infrastructure','database']);ag.add_argument('incident');ag.add_argument('--focus',nargs='*',default=[])
    for name in ('judge-once','trace','diagnose'):
        q=sub.add_parser(name);q.add_argument('incident')
        if name in ('trace','diagnose'):
            q.add_argument('--max-iter',type=int,default=3);q.add_argument('--no-memory',action='store_true')
        if name=='diagnose':q.add_argument('--decision',choices=['confirm','reject','more-info']);q.add_argument('--reviewer',default='on-call')
    a=p.parse_args()
    if a.cmd=='list':
        for x in sorted(INCIDENTS_DIR.iterdir()):
            if x.is_dir():print(x.name,'-',EvidenceStore(x.name).get_alert('cli')['title'])
        return 0
    if a.cmd=='model-check':
        try:
            m=get_model();print('model:',model_name())
            if model_name()=='offline':print('Offline reference model selected');return 0
            result=m.invoke('Reply with the single word OK.');print('reply:',str(result.content)[:100]);print('LLM reachable - agents will use it');return 0
        except Exception as e:print('LLM call failed:',type(e).__name__,str(e)[:160]);return 2
    from .memory import LessonMemory
    mem=LessonMemory()
    if a.cmd=='reset-memory':mem.reset();print('memory cleared');return 0
    if a.cmd=='lessons':print(json.dumps([vars(x) for x in mem.load()],indent=2));return 0
    if a.cmd=='agent':
        from .agents import ObservabilityAgent,ApplicationAgent,InfrastructureAgent,DatabaseAgent
        from .agents.base import AgentContext
        from .models import ReEvaluationRequest
        store=EvidenceStore(a.incident)
        cls={'observability':ObservabilityAgent,'application':ApplicationAgent,'infrastructure':InfrastructureAgent,'database':DatabaseAgent}[a.name]
        ctx=AgentContext(onset=store.get_alert('cli')['fired_at'],request=ReEvaluationRequest(a.name,'simulated focus',a.focus) if a.focus else None)
        f=cls().investigate(store,ctx)
        print(f)
        for e in f.evidence:print('verified=',store.verify(e))
        return 0
    from .loop import run_diagnosis
    if a.cmd in ('trace','judge-once'):
        dx=run_diagnosis(a.incident,max_iterations=1 if a.cmd=='judge-once' else a.max_iter,memory=LessonMemory(enabled=not getattr(a,'no_memory',False)))
        print(dx.status,len(dx.iterations));return 0
    from .report import build,to_markdown
    out=Path('out')/a.incident;out.mkdir(parents=True,exist_ok=True)
    guard=ActionGuard(out/'audit.jsonl')
    try:dx=run_diagnosis(a.incident,max_iterations=a.max_iter,memory=LessonMemory(enabled=not a.no_memory),guard=guard)
    except ReadOnlyViolation as e:print('STOPPED - read-only violation:',e);return 2
    report=build(dx,EvidenceStore(a.incident,guard));print(to_markdown(report))
    decision=a.decision or (input('Decision [confirm/reject/more-info]: ') if os.isatty(0) else 'more-info')
    report['human_decision']={'decision':decision,'reviewer':a.reviewer}
    if decision=='confirm' and dx.status=='converged':
        from .memory import lesson_from
        lesson=lesson_from(a.incident,report['root_cause_category'],set(dx.tags),dx.checks_that_resolved,a.reviewer)
        if lesson.pattern and lesson.check:mem.add(lesson)
    (out/'report.json').write_text(json.dumps(report,indent=2));(out/'report.md').write_text(to_markdown(report))
    return 0
if __name__=='__main__':raise SystemExit(main())
