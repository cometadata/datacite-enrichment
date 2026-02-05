"""Configuration dataclasses for enrichment converters."""

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

logger = logging.getLogger(__name__)


@dataclass
class NameIdentifierConfig:
    """Configuration for a name identifier."""
    name_identifier: str
    name_identifier_scheme: str
    scheme_uri: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NameIdentifierConfig":
        """Create from dictionary (supports camelCase keys from YAML)."""
        return cls(
            name_identifier=data.get("nameIdentifier", data.get("name_identifier", "")),
            name_identifier_scheme=data.get("nameIdentifierScheme", data.get("name_identifier_scheme", "")),
            scheme_uri=data.get("schemeURI", data.get("scheme_uri")),
        )


@dataclass
class AffiliationConfig:
    """Configuration for an affiliation."""
    name: str
    affiliation_identifier: Optional[str] = None
    affiliation_identifier_scheme: Optional[str] = None
    scheme_uri: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AffiliationConfig":
        """Create from dictionary (supports camelCase keys from YAML)."""
        return cls(
            name=data.get("name", ""),
            affiliation_identifier=data.get("affiliationIdentifier", data.get("affiliation_identifier")),
            affiliation_identifier_scheme=data.get("affiliationIdentifierScheme", data.get("affiliation_identifier_scheme")),
            scheme_uri=data.get("schemeURI", data.get("scheme_uri")),
        )


@dataclass
class SourceConfig:
    """Configuration for an enrichment source (contributor structure)."""
    name: str
    contributor_type: str = "Producer"
    name_type: Optional[str] = None
    given_name: Optional[str] = None
    family_name: Optional[str] = None
    name_identifiers: List[NameIdentifierConfig] = field(default_factory=list)
    affiliation: List[AffiliationConfig] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SourceConfig":
        """Create from dictionary (supports camelCase keys from YAML)."""
        name_identifiers = []
        for ni in data.get("nameIdentifiers", data.get("name_identifiers", [])):
            name_identifiers.append(NameIdentifierConfig.from_dict(ni))

        affiliations = []
        for aff in data.get("affiliation", []):
            affiliations.append(AffiliationConfig.from_dict(aff))

        return cls(
            name=data.get("name", ""),
            contributor_type=data.get("contributorType", data.get("contributor_type", "Producer")),
            name_type=data.get("nameType", data.get("name_type")),
            given_name=data.get("givenName", data.get("given_name")),
            family_name=data.get("familyName", data.get("family_name")),
            name_identifiers=name_identifiers,
            affiliation=affiliations,
        )


@dataclass
class ResourceConfig:
    """Configuration for a resource (relatedIdentifier structure)."""
    related_identifier: str
    related_identifier_type: str
    relation_type: str
    resource_type_general: Optional[str] = None
    related_metadata_scheme: Optional[str] = None
    scheme_uri: Optional[str] = None
    # Note: scheme_type removed - not in enrichment_input_schema.json

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ResourceConfig":
        """Create from dictionary (supports camelCase keys from YAML)."""
        return cls(
            related_identifier=data.get("relatedIdentifier", data.get("related_identifier", "")),
            related_identifier_type=data.get("relatedIdentifierType", data.get("related_identifier_type", "")),
            relation_type=data.get("relationType", data.get("relation_type", "")),
            resource_type_general=data.get("resourceTypeGeneral", data.get("resource_type_general")),
            related_metadata_scheme=data.get("relatedMetadataScheme", data.get("related_metadata_scheme")),
            scheme_uri=data.get("schemeURI", data.get("scheme_uri")),
        )


# Backwards compatibility alias
ProcessResourceConfig = ResourceConfig


@dataclass
class EnrichmentConfig:
    """Configuration for enrichment sources and resources."""
    sources: List[SourceConfig]
    resources: List[ResourceConfig]

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EnrichmentConfig":
        """Create from dictionary."""
        sources = []
        for src in data.get("sources", []):
            sources.append(SourceConfig.from_dict(src))

        resources = []
        # Support both old 'processResources' and new 'resources' key
        resources_data = data.get("resources", data.get("processResources", []))
        for r in resources_data:
            resources.append(ResourceConfig.from_dict(r))

        if not sources:
            raise ValueError("At least one source is required in enrichment config")
        if not resources:
            raise ValueError("At least one resource is required in enrichment config")

        # Warn if required resource types are missing
        has_project = any(
            r.relation_type == "IsDocumentedBy" and r.resource_type_general == "Project"
            for r in resources
        )
        has_dataset = any(
            r.relation_type == "IsDerivedFrom" and r.resource_type_general == "Dataset"
            for r in resources
        )

        if not has_project:
            logger.warning(
                "Config missing required resource: IsDocumentedBy/Project (enrichment documentation)"
            )
        if not has_dataset:
            logger.warning(
                "Config missing required resource: IsDerivedFrom/Dataset (source dataset)"
            )

        return cls(sources=sources, resources=resources)


@dataclass
class DOIDerivation:
    """Configuration for how to derive target DOI from input record."""
    type: Literal["direct", "transform"]
    source_field: Optional[str] = None
    pattern: Optional[str] = None
    template: Optional[str] = None

    def __post_init__(self):
        if self.type == "transform":
            if not self.source_field:
                raise ValueError("transform type requires source_field")
            if not self.pattern:
                raise ValueError("transform type requires pattern")
            if not self.template:
                raise ValueError("transform type requires template")


@dataclass
class InputConfig:
    """Configuration for input file format."""
    format: Literal["json_array", "jsonl"] = "json_array"
    target_doi_field: Optional[str] = None


@dataclass
class OutputConfig:
    """Configuration for enrichment output."""
    field: str
    action: Literal["update", "updateChild", "insert", "deleteChild"]


@dataclass
class FilterConfig:
    """Configuration for filtering input records."""
    type: str
    field: str
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    values: Optional[List[str]] = None


@dataclass
class MappingConfig:
    """Configuration for field mapping."""
    source_field: str
    target: Optional[Dict[str, Any]] = None
    type: str = "simple"  # simple, nested_array
    match_by: Optional[str] = None
    target_subfield: Optional[str] = None
    filters: List[FilterConfig] = field(default_factory=list)

    def __post_init__(self):
        # Convert filter dicts to FilterConfig objects
        if self.filters and isinstance(self.filters[0], dict):
            self.filters = [FilterConfig(**f) for f in self.filters]


@dataclass
class NameMatchingConfig:
    """Configuration for fuzzy name matching behavior."""
    strategy: Literal["exact", "fuzzy", "initial_only"] = "fuzzy"
    fuzzy_threshold: float = 0.80
    initial_matching: bool = True
    allow_partial_given: bool = True
    require_family_match: bool = True
    min_family_similarity: float = 0.85
    log_match_details: bool = True


@dataclass
class CreatorMatchingConfig:
    """Configuration for creator name matching."""
    strategy: Literal["name_only", "position_name"] = "name_only"
    normalization: List[str] = field(default_factory=lambda: [
        "lowercase", "strip_accents", "remove_punctuation", "sort_tokens"
    ])
    name_matching: Optional[NameMatchingConfig] = None

    def __post_init__(self):
        # Convert dict to NameMatchingConfig if needed
        if isinstance(self.name_matching, dict):
            self.name_matching = NameMatchingConfig(**self.name_matching)


@dataclass
class TransformerConfig:
    """Complete configuration for a transformer."""
    enrichment: EnrichmentConfig
    input: InputConfig
    doi_derivation: DOIDerivation
    output: OutputConfig
    mapping: List[MappingConfig]
    creator_matching: Optional[CreatorMatchingConfig] = None
    duplicate_detection: Optional[Dict[str, Any]] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TransformerConfig":
        """Create TransformerConfig from a dictionary."""
        enrichment = EnrichmentConfig.from_dict(data["enrichment"])
        input_config = InputConfig(**data.get("input", {}))
        doi_derivation = DOIDerivation(**data["doi_derivation"])
        output = OutputConfig(**data["output"])

        mappings = []
        for m in data.get("mapping", []):
            mappings.append(MappingConfig(**m))

        creator_matching = None
        if "creator_matching" in data:
            creator_matching = CreatorMatchingConfig(**data["creator_matching"])

        return cls(
            enrichment=enrichment,
            input=input_config,
            doi_derivation=doi_derivation,
            output=output,
            mapping=mappings,
            creator_matching=creator_matching,
            duplicate_detection=data.get("duplicate_detection"),
        )
