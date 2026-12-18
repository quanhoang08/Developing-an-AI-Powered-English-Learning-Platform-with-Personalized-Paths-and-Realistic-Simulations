"""Rerank sau truy hồi (rag_service + llm_service.rerank_passages). Không cần DB, Ollama hay mạng."""
import asyncio
import json
from types import SimpleNamespace

import ollama
import pytest

from app.services import llm_service, rag_service


class FakeClient:
    """Thay ollama.Client: điểm trả về lấy theo từ khóa có trong đoạn; 'boom' giả lập std::bad_alloc (500), 'down' giả lập Ollama tắt."""

    format_seen: list = []

    def __init__(self, host=None, **_):
        pass

    def chat(self, model, messages, **kwargs):
        FakeClient.format_seen.append(kwargs.get("format"))
        text = messages[0]["content"]
        if "boom" in text:
            raise ollama.ResponseError("bad_alloc", 500)
        if "down" in text:
            raise ConnectionError("no ollama")
        passage = text.split("Passage:")[1].split("\n\nRate")[0]
        score = 9 if "answer" in passage else 2
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps({"score": score})))


@pytest.fixture(autouse=True)
def fake_ollama(monkeypatch):
    monkeypatch.setattr(llm_service.ollama, "Client", FakeClient)
    monkeypatch.setattr(llm_service, "get_settings", lambda: SimpleNamespace(
        ollama_base_url="http://x", ollama_rag_model_name="m", ollama_num_ctx=4096))


def run(coro):
    return asyncio.run(coro)


def test_rerank_orders_by_score_and_keeps_vector_order_on_ties() -> None:
    order = run(llm_service.rerank_passages("q", ["nope a", "has the answer", "nope b", "also answer here"]))
    assert order == [1, 3, 0, 2]
    assert FakeClient.format_seen[-1] == llm_service._RERANK_SCHEMA


def test_rerank_scores_failed_passage_as_zero_but_raises_when_ollama_is_down() -> None:
    assert run(llm_service.rerank_passages("q", ["boom", "answer"])) == [1, 0]
    with pytest.raises(llm_service.AIServiceError):
        run(llm_service.rerank_passages("q", ["down"]))


def chunks(*texts):
    return [SimpleNamespace(content=text) for text in texts]


def patch_retrieval(monkeypatch, candidates, enabled=True, top_k=3, n_candidates=10):
    async def nearest(db, document_id, query, limit):
        return candidates[:limit]

    monkeypatch.setattr(rag_service, "_nearest_chunks", nearest)
    monkeypatch.setattr(rag_service, "get_settings", lambda: SimpleNamespace(
        rag_rerank_enabled=enabled, rag_rerank_candidates=n_candidates, rag_rerank_top_k=top_k))


def test_retrieve_with_rerank_returns_top_k_reranked(monkeypatch) -> None:
    cands = chunks("a", "b answer", "c", "d answer", "e")
    patch_retrieval(monkeypatch, cands)
    got = run(rag_service.retrieve_relevant_chunks(None, None, "q", rerank=True))
    assert [c.content for c in got] == ["b answer", "d answer", "a"]


def test_retrieve_without_rerank_or_when_disabled_keeps_vector_order(monkeypatch) -> None:
    cands = chunks("a", "b answer", "c", "d", "e", "f")
    patch_retrieval(monkeypatch, cands)
    assert [c.content for c in run(rag_service.retrieve_relevant_chunks(None, None, "q", top_k=5))] == ["a", "b answer", "c", "d", "e"]
    patch_retrieval(monkeypatch, cands, enabled=False)
    assert [c.content for c in run(rag_service.retrieve_relevant_chunks(None, None, "q", top_k=2, rerank=True))] == ["a", "b answer"]


def test_retrieve_falls_back_to_vector_order_when_rerank_fails(monkeypatch) -> None:
    patch_retrieval(monkeypatch, chunks("a down", "b", "c", "d", "e", "f"))
    got = run(rag_service.retrieve_relevant_chunks(None, None, "q", top_k=4, rerank=True))
    assert [c.content for c in got] == ["a down", "b", "c", "d"]
