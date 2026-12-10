from pydantic import BaseModel,Field
from typing import Literal,Optional
class EvidenceOut(BaseModel):
    source: Literal['alert','deploys','app_logs','metrics','infra_events','db_stats','traces']
    locator: str
    excerpt: str
class FindingOut(BaseModel):
    hypothesis: str
    kind: Literal['cause','symptom','consequence','supporting','attribution','no_fault']
    category: Literal['application','infrastructure','database','observability','dependency','unknown']
    confidence: float=Field(ge=0,le=1)
    evidence: list[EvidenceOut]=Field(default_factory=list)
    first_signal: Optional[str]=None
    reasoning: str=''
