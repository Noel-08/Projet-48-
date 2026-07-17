from patchpilot.agents.critic import CriticAgent
from patchpilot.schemas import (
    PatchCandidate,
    PatchStrategy,
    TestResult,
    TestStatus,
)

CANDIDATE = PatchCandidate(diff="...", strategy=PatchStrategy.RULE)
BEFORE = TestResult(
    status=TestStatus.FAILURE, passed=2, failed=2,
    failures=["t::test_a — boom", "t::test_b — bang"],
)


def test_critic_accepts_full_success():
    after = TestResult(status=TestStatus.SUCCESS, passed=4, failed=0)
    verdict = CriticAgent().evaluate(BEFORE, after, CANDIDATE)
    assert verdict.accept
    assert verdict.status == TestStatus.SUCCESS
    assert after.fixed == ["t::test_a", "t::test_b"]
    assert after.regressions == []


def test_critic_rejects_regressions():
    after = TestResult(
        status=TestStatus.FAILURE, passed=3, failed=1,
        failures=["t::test_c — new failure"],
    )
    verdict = CriticAgent().evaluate(BEFORE, after, CANDIDATE)
    assert not verdict.accept
    assert verdict.status == TestStatus.REGRESSION
    assert "t::test_c" in verdict.feedback


def test_critic_reports_partial_progress():
    after = TestResult(
        status=TestStatus.FAILURE, passed=3, failed=1,
        failures=["t::test_b — bang"],
    )
    verdict = CriticAgent().evaluate(BEFORE, after, CANDIDATE)
    assert not verdict.accept
    assert "Progrès partiel" in verdict.feedback
    assert after.fixed == ["t::test_a"]


def test_critic_patch_error():
    after = TestResult(status=TestStatus.PATCH_ERROR, output="hunk failed")
    verdict = CriticAgent().evaluate(BEFORE, after, CANDIDATE)
    assert not verdict.accept
    assert verdict.status == TestStatus.PATCH_ERROR
