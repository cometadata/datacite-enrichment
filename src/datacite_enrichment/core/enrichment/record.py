"""Enrichment record dataclasses."""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional


def _iso_timestamp() -> str:
    """Get current UTC timestamp in ISO format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class NameIdentifier:
    name_identifier: str
    name_identifier_scheme: str
    scheme_uri: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "nameIdentifier": self.name_identifier,
            "nameIdentifierScheme": self.name_identifier_scheme,
        }
        if self.scheme_uri:
            result["schemeUri"] = self.scheme_uri
        return result


@dataclass
class Affiliation:
    name: str
    affiliation_identifier: Optional[str] = None
    affiliation_identifier_scheme: Optional[str] = None
    scheme_uri: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result = {"name": self.name}
        if self.affiliation_identifier:
            result["affiliationIdentifier"] = self.affiliation_identifier
        if self.affiliation_identifier_scheme:
            result["affiliationIdentifierScheme"] = self.affiliation_identifier_scheme
        if self.scheme_uri:
            result["schemeUri"] = self.scheme_uri
        return result


@dataclass
class Source:
    name: str
    contributor_type: str = "Producer"
    name_type: Optional[str] = None  # "Personal" or "Organizational"
    given_name: Optional[str] = None
    family_name: Optional[str] = None
    name_identifiers: List[NameIdentifier] = field(default_factory=list)
    affiliation: List[Affiliation] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "name": self.name,
            "contributorType": self.contributor_type,
        }
        if self.name_type:
            result["nameType"] = self.name_type
        if self.given_name:
            result["givenName"] = self.given_name
        if self.family_name:
            result["familyName"] = self.family_name
        if self.name_identifiers:
            result["nameIdentifiers"] = [ni.to_dict() for ni in self.name_identifiers]
        if self.affiliation:
            result["affiliation"] = [a.to_dict() for a in self.affiliation]
        return result


@dataclass
class Resource:
    related_identifier: str
    related_identifier_type: str
    relation_type: str
    resource_type_general: Optional[str] = None
    related_metadata_scheme: Optional[str] = None
    scheme_uri: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "relatedIdentifier": self.related_identifier,
            "relatedIdentifierType": self.related_identifier_type,
            "relationType": self.relation_type,
        }
        if self.resource_type_general:
            result["resourceTypeGeneral"] = self.resource_type_general
        if self.related_metadata_scheme:
            result["relatedMetadataScheme"] = self.related_metadata_scheme
        if self.scheme_uri:
            result["schemeUri"] = self.scheme_uri
        return result


@dataclass
class EnrichmentRecord:
    doi: str
    contributors: List[Source]
    resources: List[Resource]
    action: Literal["update", "updateChild", "insert", "deleteChild"]
    field: str
    original_value: Optional[Dict[str, Any]] = None
    enriched_value: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "doi": self.doi,
            "contributors": [c.to_dict() for c in self.contributors],
            "resources": [r.to_dict() for r in self.resources],
            "action": self.action,
            "field": self.field,
        }

        # Include originalValue for update, updateChild, and deleteChild actions
        if self.action in ("update", "updateChild", "deleteChild") and self.original_value is not None:
            result["originalValue"] = self.original_value

        # Include enrichedValue for insert, update, and updateChild actions (not deleteChild)
        if self.action != "deleteChild" and self.enriched_value is not None:
            result["enrichedValue"] = self.enriched_value

        return result

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


@dataclass
class EnrichmentBatch:
    doi: str
    enrichments: List[EnrichmentRecord] = field(default_factory=list)

    def add(self, enrichment: EnrichmentRecord) -> None:
        self.enrichments.append(enrichment)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "doi": self.doi,
            "enrichments": [e.to_dict() for e in self.enrichments]
        }
