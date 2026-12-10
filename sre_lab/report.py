"""Participant exercise 6: evidence-grounded report and proposals only."""
from .models import ProposedAction
def confidence_label(score):return 'High' if score>=.8 else 'Medium' if score>=.6 else 'Low'
def recommend(dx,store):raise NotImplementedError('recommend - Step 6')
def build(dx,store):raise NotImplementedError('build - Step 6')
def to_markdown(r):raise NotImplementedError('to_markdown - Step 6')
