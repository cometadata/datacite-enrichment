from datacite_enrichment.core.names.normalization import (
    normalize_name,
    normalize_name_simple,
    transliterate_cyrillic,
    strip_title_prefix,
    strip_suffix,
    get_canonical_name,
    extract_tokens,
    split_camel_case,
    CYRILLIC_TO_LATIN,
    NICKNAME_MAP,
)


def test_normalize_name_handles_accents():
    result = normalize_name("José García")
    assert "garcia" in result
    assert "jose" in result


def test_normalize_name_sorts_tokens():
    # Both should normalize to same sorted tokens
    assert normalize_name("Smith, John") == normalize_name("John Smith")


def test_normalize_name_simple_preserves_order():
    result = normalize_name_simple("John Smith")
    assert result == "john smith"


def test_transliterate_cyrillic():
    assert transliterate_cyrillic("Иванов") == "Ivanov"
    assert transliterate_cyrillic("Петров") == "Petrov"


def test_strip_title_prefix():
    assert strip_title_prefix("Dr. John Smith") == "John Smith"
    assert strip_title_prefix("Prof. Jane Doe") == "Jane Doe"
    assert strip_title_prefix("John Smith") == "John Smith"


def test_strip_suffix():
    assert strip_suffix("John Smith, Ph.D.") == "John Smith"
    assert strip_suffix("Robert Jones Jr.") == "Robert Jones"
    assert strip_suffix("John Smith") == "John Smith"


def test_get_canonical_name():
    assert get_canonical_name("Bill") == "william"
    assert get_canonical_name("Bob") == "robert"
    assert get_canonical_name("John") == "john"  # No mapping


def test_extract_tokens():
    tokens = extract_tokens("Dr. John Smith, Ph.D.")
    assert "john" in tokens
    assert "smith" in tokens


def test_split_camel_case():
    assert split_camel_case("HengShuai") == "Heng Shuai"
    assert split_camel_case("John") == "John"
