"""Tests for author affiliation enrichment with full subfield preservation."""

import copy
from unittest.mock import MagicMock

from datacite_enrichment.config.models import (
    CreatorMatchingConfig,
    DOIDerivation,
    EnrichmentConfig,
    InputConfig,
    MappingConfig,
    NameMatchingConfig,
    OutputConfig,
    ResourceConfig,
    SourceConfig,
    TransformerConfig,
)
from datacite_enrichment.converters.author_affiliations import (
    AuthorAffiliationsTransformer,
)


def _make_config():
    return TransformerConfig(
        enrichment=EnrichmentConfig(
            sources=[SourceConfig(name="Test", contributor_type="Producer")],
            resources=[ResourceConfig(
                related_identifier="10.1234/project",
                related_identifier_type="DOI",
                relation_type="IsDocumentedBy",
                resource_type_general="Project",
            )],
        ),
        input=InputConfig(format="jsonl", target_doi_field="doi"),
        doi_derivation=DOIDerivation(type="direct"),
        output=OutputConfig(field="creators", action="updateChild"),
        mapping=[MappingConfig(source_field="prediction")],
        creator_matching=CreatorMatchingConfig(
            strategy="name_only",
            name_matching=NameMatchingConfig(strategy="exact"),
        ),
    )


def _make_index(creators):
    index = MagicMock()
    index.has_doi.return_value = True
    index.get_creators.return_value = creators
    return index


def test_enriched_value_preserves_existing_unmatched_affiliations():
    """Existing affiliations without predictions are preserved as-is in enrichedValue."""
    creators = [
        {
            "name": "Doe, Jane",
            "nameType": "Personal",
            "givenName": "Jane",
            "familyName": "Doe",
            "affiliation": [
                {"name": "University of Oxford"},
                {"name": "Stanford University"},
            ],
        }
    ]
    index = _make_index(creators)
    transformer = AuthorAffiliationsTransformer(_make_config(), index)

    input_record = {
        "doi": "10.1234/test",
        "prediction": [{
            "name": "Doe, Jane",
            "affiliations": [
                {"affiliation": "MIT", "ror_id": "https://ror.org/042nb2s44"},
            ],
        }],
    }

    result = transformer.transform(input_record)
    assert not result.skipped
    assert len(result.enrichments) == 1

    enriched = result.enrichments[0].enriched_value
    affs = enriched["affiliation"]

    # All 3 affiliations present: 2 existing + 1 new
    assert len(affs) == 3

    # Existing preserved as-is
    oxford = next(a for a in affs if a["name"] == "University of Oxford")
    assert "affiliationIdentifier" not in oxford

    stanford = next(a for a in affs if a["name"] == "Stanford University")
    assert "affiliationIdentifier" not in stanford

    # New prediction enriched with ROR
    mit = next(a for a in affs if a["name"] == "MIT")
    assert mit["affiliationIdentifier"] == "https://ror.org/042nb2s44"
    assert mit["affiliationIdentifierScheme"] == "ROR"


def test_enriched_value_preserves_existing_ror_affiliations():
    """Existing affiliations with ROR IDs are preserved as raw in enrichedValue.

    Mirrors the 'Klemm, Anna' regression test from the Rust repo.
    """
    creators = [
        {
            "name": "Klemm, Anna",
            "affiliation": [
                {
                    "name": "University of Oxford",
                    "affiliationIdentifier": "https://ror.org/052gg0110",
                    "affiliationIdentifierScheme": "ROR",
                    "schemeUri": "https://ror.org",
                },
                {"name": "MIT"},
            ],
        }
    ]
    index = _make_index(creators)
    transformer = AuthorAffiliationsTransformer(_make_config(), index)

    input_record = {
        "doi": "10.1234/test",
        "prediction": [{
            "name": "Klemm, Anna",
            "affiliations": [
                {"affiliation": "MIT", "ror_id": "https://ror.org/042nb2s44"},
            ],
        }],
    }

    result = transformer.transform(input_record)
    assert not result.skipped
    assert len(result.enrichments) == 1

    enriched = result.enrichments[0].enriched_value
    original = result.enrichments[0].original_value
    enriched_affs = enriched["affiliation"]
    original_affs = original["affiliation"]

    # Both affiliations in originalValue
    assert len(original_affs) == 2

    # Both affiliations in enrichedValue
    assert len(enriched_affs) == 2

    # Oxford preserved as-is (existing ROR kept)
    oxford = next(a for a in enriched_affs if a["name"] == "University of Oxford")
    assert oxford["affiliationIdentifier"] == "https://ror.org/052gg0110"
    assert oxford["affiliationIdentifierScheme"] == "ROR"

    # MIT enriched with new ROR
    mit = next(a for a in enriched_affs if a["name"] == "MIT")
    assert mit["affiliationIdentifier"] == "https://ror.org/042nb2s44"
    assert mit["affiliationIdentifierScheme"] == "ROR"


def test_no_enrichment_when_only_existing_ror():
    """Author with only existing ROR affiliations and no new matches produces no enrichment.

    Mirrors has_new_ror_match filtering from the Rust repo.
    """
    creators = [
        {
            "name": "Doe, Jane",
            "affiliation": [
                {
                    "name": "University of Oxford",
                    "affiliationIdentifier": "https://ror.org/052gg0110",
                    "affiliationIdentifierScheme": "ROR",
                    "schemeUri": "https://ror.org",
                },
            ],
        }
    ]
    index = _make_index(creators)
    transformer = AuthorAffiliationsTransformer(_make_config(), index)

    # Prediction matches existing affiliation that already has ROR
    input_record = {
        "doi": "10.1234/test",
        "prediction": [{
            "name": "Doe, Jane",
            "affiliations": [
                {"affiliation": "University of Oxford", "ror_id": "https://ror.org/052gg0110"},
            ],
        }],
    }

    result = transformer.transform(input_record)
    assert result.skipped or len(result.enrichments) == 0


def test_creator_subfields_preserved_in_enriched_value():
    """Non-affiliation creator subfields (nameType, nameIdentifiers, etc.) preserved."""
    creators = [
        {
            "name": "Doe, Jane",
            "nameType": "Personal",
            "givenName": "Jane",
            "familyName": "Doe",
            "nameIdentifiers": [
                {
                    "nameIdentifier": "0000-0001-2345-6789",
                    "nameIdentifierScheme": "ORCID",
                    "schemeUri": "https://orcid.org",
                }
            ],
            "affiliation": [{"name": "MIT"}],
        }
    ]
    index = _make_index(creators)
    transformer = AuthorAffiliationsTransformer(_make_config(), index)

    input_record = {
        "doi": "10.1234/test",
        "prediction": [{
            "name": "Doe, Jane",
            "affiliations": [
                {"affiliation": "MIT", "ror_id": "https://ror.org/042nb2s44"},
            ],
        }],
    }

    result = transformer.transform(input_record)
    assert not result.skipped

    enriched = result.enrichments[0].enriched_value
    assert enriched["nameType"] == "Personal"
    assert enriched["givenName"] == "Jane"
    assert enriched["familyName"] == "Doe"
    assert enriched["nameIdentifiers"][0]["nameIdentifier"] == "0000-0001-2345-6789"


def test_existing_non_ror_identifier_preserved_when_unmatched():
    """Existing affiliation with non-ROR identifier preserved as raw when no prediction matches."""
    creators = [
        {
            "name": "Doe, Jane",
            "affiliation": [
                {
                    "name": "MIT",
                    "affiliationIdentifier": "https://isni.org/isni/0000000123456789",
                    "affiliationIdentifierScheme": "ISNI",
                },
                {"name": "Stanford University"},
            ],
        }
    ]
    index = _make_index(creators)
    transformer = AuthorAffiliationsTransformer(_make_config(), index)

    input_record = {
        "doi": "10.1234/test",
        "prediction": [{
            "name": "Doe, Jane",
            "affiliations": [
                {"affiliation": "Stanford University", "ror_id": "https://ror.org/00f54p054"},
            ],
        }],
    }

    result = transformer.transform(input_record)
    assert not result.skipped

    enriched_affs = result.enrichments[0].enriched_value["affiliation"]
    assert len(enriched_affs) == 2

    # MIT with ISNI preserved as-is
    mit = next(a for a in enriched_affs if a["name"] == "MIT")
    assert mit["affiliationIdentifier"] == "https://isni.org/isni/0000000123456789"
    assert mit["affiliationIdentifierScheme"] == "ISNI"

    # Stanford enriched with ROR
    stanford = next(a for a in enriched_affs if a["name"] == "Stanford University")
    assert stanford["affiliationIdentifier"] == "https://ror.org/00f54p054"
