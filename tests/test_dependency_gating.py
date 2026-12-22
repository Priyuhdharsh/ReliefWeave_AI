from src.workflows.supervisor_worker import _is_supported


def r(status, evidence):
    return {"status": status, "evidence_status": evidence}


def test_supported_and_partial_prerequisites_do_not_block():
    assert _is_supported(r("completed", "supported"))
    assert _is_supported(r("completed", "partially_supported"))


def test_failed_blocked_or_missing_evidence_still_blocks():
    assert not _is_supported(r("failed", "supported"))
    assert not _is_supported(r("blocked", "not_found"))
    assert not _is_supported(r("completed", "not_found"))
