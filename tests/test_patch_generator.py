from patchpilot.agents.bug_analyzer import BugAnalyzer
from patchpilot.agents.code_locator import CodeLocator
from patchpilot.agents.patch_generator import PatchGenerator
from patchpilot.schemas import PatchStrategy, Ticket


def _analysis(demo_ticket_description):
    return BugAnalyzer().analyze(
        Ticket(description=demo_ticket_description)
    )


def test_analyzer_extracts_entities(demo_ticket_description):
    analysis = _analysis(demo_ticket_description)
    assert "parse_headers" in analysis.functions
    assert "none_guard" in analysis.error_types
    assert "headers" in analysis.keywords


def test_locator_finds_source_not_tests(demo_project, demo_ticket_description):
    analysis = _analysis(demo_ticket_description)
    locations = CodeLocator().locate(
        Ticket(description=demo_ticket_description),
        analysis,
        similar=[],
        target_path=str(demo_project),
    )
    assert locations
    assert locations[0].file == "mini_request.py"
    assert locations[0].function == "parse_headers"


def test_rule_based_none_guard(demo_project, demo_ticket_description):
    analysis = _analysis(demo_ticket_description)
    locations = CodeLocator().locate(
        Ticket(description=demo_ticket_description),
        analysis,
        similar=[],
        target_path=str(demo_project),
    )
    candidates = PatchGenerator().generate(
        Ticket(description=demo_ticket_description),
        analysis,
        locations,
        similar=[],
        target_path=str(demo_project),
    )
    rule_candidates = [c for c in candidates if c.strategy == PatchStrategy.RULE]
    assert rule_candidates, "aucun candidat par règle généré"
    assert any("if not raw_headers" in c.diff for c in rule_candidates)
    assert any("return {}" in c.diff for c in rule_candidates)


def test_key_error_rule(tmp_path):
    source = tmp_path / "conf.py"
    source.write_text(
        'def get_timeout(config):\n    return config["timeout"]\n', encoding="utf-8"
    )
    ticket = Ticket(description="KeyError on config when timeout key missing")
    analysis = BugAnalyzer().analyze(ticket)
    assert "key_error" in analysis.error_types
    locations = CodeLocator().locate(ticket, analysis, [], str(tmp_path))
    candidates = PatchGenerator().generate(
        ticket, analysis, locations, [], str(tmp_path)
    )
    assert any('config.get("timeout")' in c.diff for c in candidates)


def test_reference_candidates_from_similar(demo_ticket_description, mini_retriever):
    similar = mini_retriever.search("request header empty none", k=3)
    candidates = PatchGenerator().generate(
        Ticket(description=demo_ticket_description),
        _analysis(demo_ticket_description),
        locations=[],
        similar=similar,
        target_path=None,
    )
    reference = [c for c in candidates if c.strategy == PatchStrategy.REFERENCE]
    assert reference
    assert reference[0].source_bug_id is not None
