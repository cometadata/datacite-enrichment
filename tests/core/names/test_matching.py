from datacite_enrichment.core.names.matching import (
    NameMatcher,
    NameMatchingConfig,
    MatchResult,
    MatchStrategy,
    CreatorMatcher,
    match_creators,
)


def test_match_strategy_enum():
    assert MatchStrategy.EXACT.value == "exact"
    assert MatchStrategy.FUZZY_FULL.value == "fuzzy_full"


def test_match_result_to_dict():
    result = MatchResult(matched=True, strategy=MatchStrategy.EXACT, confidence=1.0)
    d = result.to_dict()
    assert d["matched"] is True
    assert d["strategy"] == "exact"


def test_name_matcher_exact_match():
    matcher = NameMatcher()
    result = matcher.match("John Smith", "John Smith")
    assert result.matched is True
    assert result.strategy == MatchStrategy.EXACT


def test_name_matcher_normalized_match():
    matcher = NameMatcher()
    result = matcher.match("Smith, John", "John Smith")
    assert result.matched is True


def test_name_matcher_initial_match():
    matcher = NameMatcher()
    result = matcher.match("J. Smith", "John Smith")
    assert result.matched is True
    assert result.strategy == MatchStrategy.INITIAL_MATCHING


def test_name_matcher_fuzzy_match():
    config = NameMatchingConfig(strategy="fuzzy", fuzzy_threshold=0.8)
    matcher = NameMatcher(config)
    result = matcher.match("Jon Smith", "John Smith")
    assert result.matched is True


def test_creator_matcher():
    creators = [
        {"name": "John Smith", "givenName": "John", "familyName": "Smith"},
        {"name": "Jane Doe"},
    ]
    matcher = CreatorMatcher(creators)
    assert matcher.find_match("John Smith") == 0
    assert matcher.find_match("Jane Doe") == 1
    assert matcher.find_match("Unknown Person") is None


def test_match_creators_function():
    existing = [{"name": "John Smith"}, {"name": "Jane Doe"}]
    enrichment = [{"name": "J. Smith"}, {"name": "Unknown"}]
    results = match_creators(existing, enrichment)
    assert len(results) == 2
    assert results[0][1] == 0  # J. Smith matched to index 0
    assert results[1][1] is None  # Unknown not matched
