from app.services.retrieval_service import RequestScopedRetrieval


class _Retrieval:
    def __init__(self):
        self.calls = 0

    def get_career_skills(self, career_id):
        self.calls += 1
        return [career_id]

    def get_user_profile(self, user_id):
        self.calls += 1
        return {"user_id": user_id}


def test_kb_results_are_reused_only_within_one_workflow_scope():
    source = _Retrieval()
    retrieval = RequestScopedRetrieval(source)

    with retrieval.request_scope():
        first = retrieval.get_career_skills("C001")
        second = retrieval.get_career_skills("C001")
        assert first is second
        assert source.calls == 1

    with retrieval.request_scope():
        assert retrieval.get_career_skills("C001") == ["C001"]
        assert source.calls == 2


def test_user_specific_methods_are_not_cached():
    source = _Retrieval()
    retrieval = RequestScopedRetrieval(source)
    with retrieval.request_scope():
        retrieval.get_user_profile(7)
        retrieval.get_user_profile(7)
    assert source.calls == 2
