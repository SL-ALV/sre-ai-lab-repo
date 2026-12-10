"""Deterministic reference model for tests and no-key fallback. Not a hosted LLM."""
from langchain_core.language_models.fake_chat_models import FakeListChatModel
class OfflineSREModel(FakeListChatModel):
    responses:list[str]=['Reference model: run Grok for agent reasoning.']
