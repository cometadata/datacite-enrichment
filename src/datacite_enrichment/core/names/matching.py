"""Name matching for creator reconciliation with fuzzy matching support."""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from rapidfuzz import fuzz

from .normalization import (
    normalize_name,
    extract_tokens,
    get_canonical_name,
)


class MatchStrategy(Enum):
    """Strategy used to achieve a name match."""
    EXACT = "exact"
    INITIAL_MATCHING = "initial_matching"
    FUZZY_FAMILY = "fuzzy_family"
    FUZZY_FULL = "fuzzy_full"
    PARTIAL_GIVEN = "partial_given"
    NO_MATCH = "no_match"


@dataclass
class MatchResult:
    """Result of a name matching attempt with detailed diagnostics."""
    matched: bool
    strategy: MatchStrategy = MatchStrategy.NO_MATCH
    confidence: float = 0.0
    family_similarity: float = 0.0
    given_match_type: Optional[str] = None
    query_name: str = ""
    matched_name: str = ""
    creator_index: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "matched": self.matched,
            "strategy": self.strategy.value,
            "confidence": round(self.confidence, 3),
            "family_similarity": round(self.family_similarity, 3),
            "given_match_type": self.given_match_type,
            "query_name": self.query_name,
            "matched_name": self.matched_name,
            "creator_index": self.creator_index,
        }


@dataclass
class NameMatchingConfig:
    """Configuration for name matching behavior."""
    strategy: str = "fuzzy"  # "exact", "fuzzy", "initial_only"
    fuzzy_threshold: float = 0.80
    initial_matching: bool = True
    allow_partial_given: bool = True
    require_family_match: bool = True
    min_family_similarity: float = 0.85
    log_match_details: bool = True

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NameMatchingConfig":
        """Create config from dictionary."""
        return cls(
            strategy=data.get("strategy", "fuzzy"),
            fuzzy_threshold=data.get("fuzzy_threshold", 0.80),
            initial_matching=data.get("initial_matching", True),
            allow_partial_given=data.get("allow_partial_given", True),
            require_family_match=data.get("require_family_match", True),
            min_family_similarity=data.get("min_family_similarity", 0.85),
            log_match_details=data.get("log_match_details", True),
        )


class NameMatcher:
    """Enhanced name matching with multiple strategies.

    Supports:
    - Exact matching after normalization
    - Initial matching (T. matches Tadej)
    - Fuzzy family name matching
    - Partial given name matching
    """

    def __init__(self, config: Optional[NameMatchingConfig] = None):
        """Initialize with configuration.

        Args:
            config: Name matching configuration. Uses defaults if None.
        """
        self.config = config or NameMatchingConfig()

    def match(
        self,
        query_name: str,
        candidate_name: str,
        candidate_given: str = "",
        candidate_family: str = ""
    ) -> MatchResult:
        """Try multiple strategies to match names.

        Args:
            query_name: Name from enrichment source.
            candidate_name: Full name from record.
            candidate_given: Given name from record (optional).
            candidate_family: Family name from record (optional).

        Returns:
            MatchResult with match status and details.
        """
        result = MatchResult(
            matched=False,
            query_name=query_name,
            matched_name=candidate_name,
        )

        if not query_name or not candidate_name:
            return result

        # Strategy 1: Exact normalized match
        query_norm = normalize_name(query_name)
        candidate_norm = normalize_name(candidate_name)

        if query_norm == candidate_norm:
            result.matched = True
            result.strategy = MatchStrategy.EXACT
            result.confidence = 1.0
            result.family_similarity = 1.0
            return result

        if self.config.strategy == "exact":
            return result

        query_tokens = extract_tokens(query_name)
        candidate_tokens = extract_tokens(candidate_name)

        if not query_tokens or not candidate_tokens:
            return result

        # Infer family name if not provided (assume last token)
        if not candidate_family and candidate_tokens:
            # If name has comma, first token is family
            if "," in candidate_name:
                candidate_family = candidate_tokens[0]
            else:
                candidate_family = candidate_tokens[-1]

        candidate_family_tokens = extract_tokens(candidate_family) if candidate_family else []
        # Join all family tokens for compound family names (e.g., "de Leoni" -> "de leoni")
        candidate_family_norm = " ".join(candidate_family_tokens) if candidate_family_tokens else ""

        # Guess query family name (typically last token)
        query_family = query_tokens[-1] if query_tokens else ""

        # Check family name similarity
        # For compound family names, check if query family appears in candidate tokens
        if candidate_family_tokens and query_family:
            # First check if query family matches the full compound family name
            family_sim = fuzz.ratio(query_family, candidate_family_norm) / 100.0
            result.family_similarity = family_sim

            # Check if query family matches any individual family token
            # This handles particles: "leoni" from "de Leoni" should match
            for ft in candidate_family_tokens:
                token_sim = fuzz.ratio(query_family, ft) / 100.0
                if token_sim > family_sim:
                    family_sim = token_sim
                    result.family_similarity = family_sim

            # Also check if query family token appears in candidate tokens directly
            # This handles cases like "Chinea" vs "Alejandro Chinea Manrique De Lara"
            if query_family in candidate_tokens:
                family_sim = 1.0
                result.family_similarity = family_sim

            if self.config.require_family_match and family_sim < self.config.min_family_similarity:
                # Family doesn't match well enough, try different family position
                # Maybe query has "Given Family" but family is first token
                query_family_alt = query_tokens[0] if len(query_tokens) > 1 else query_family
                family_sim_alt = fuzz.ratio(query_family_alt, candidate_family_norm) / 100.0

                # Also check alternative against individual family tokens
                for ft in candidate_family_tokens:
                    token_sim = fuzz.ratio(query_family_alt, ft) / 100.0
                    if token_sim > family_sim_alt:
                        family_sim_alt = token_sim

                # Also check alternative in candidate tokens
                if query_family_alt in candidate_tokens:
                    family_sim_alt = 1.0

                if family_sim_alt > family_sim:
                    query_family = query_family_alt
                    family_sim = family_sim_alt
                    result.family_similarity = family_sim

                if family_sim < self.config.min_family_similarity:
                    return result

        # Strategy 2: Initial matching
        if self.config.initial_matching:
            if self._match_with_initials(query_tokens, candidate_tokens):
                result.matched = True
                result.strategy = MatchStrategy.INITIAL_MATCHING
                result.confidence = 0.90
                result.given_match_type = "initial_to_full"
                return result

        # Strategy 3: Fuzzy family + partial given
        if self.config.allow_partial_given and result.family_similarity >= self.config.min_family_similarity:
            query_given = [t for t in query_tokens if t != query_family]
            # Exclude all family tokens to handle compound family names like "de Leoni"
            candidate_given_tokens = extract_tokens(candidate_given) if candidate_given else [
                t for t in candidate_tokens if t not in candidate_family_tokens
            ]

            given_match = self._match_given_names(query_given, candidate_given_tokens)
            if given_match:
                result.matched = True
                result.strategy = MatchStrategy.PARTIAL_GIVEN
                result.confidence = 0.85 * result.family_similarity
                result.given_match_type = given_match
                return result

        # Strategy 4: Full fuzzy match
        full_similarity = fuzz.token_sort_ratio(query_name, candidate_name) / 100.0
        if full_similarity >= self.config.fuzzy_threshold:
            result.matched = True
            result.strategy = MatchStrategy.FUZZY_FULL
            result.confidence = full_similarity
            return result

        return result

    def _match_with_initials(
        self,
        query_tokens: List[str],
        candidate_tokens: List[str]
    ) -> bool:
        """Check if tokens match treating single chars as initials.

        Args:
            query_tokens: Tokens from query name.
            candidate_tokens: Tokens from candidate name.

        Returns:
            True if names match with initial expansion.
        """
        query_set = set(query_tokens)
        candidate_set = set(candidate_tokens)

        matched_query = query_set & candidate_set
        unmatched_query = query_set - matched_query
        unmatched_candidate = candidate_set - matched_query

        for qt in list(unmatched_query):
            for ct in list(unmatched_candidate):
                if self._is_initial_match(qt, ct):
                    unmatched_query.discard(qt)
                    unmatched_candidate.discard(ct)
                    break

        return len(unmatched_query) == 0

    def _is_initial_match(self, token1: str, token2: str) -> bool:
        """Check if one token is an initial or short abbreviation of the other.

        Handles:
        - Single letter initials: "T" matches "Tadej"
        - Two-letter abbreviations: "Ph" matches "Philippe"

        Args:
            token1: First token.
            token2: Second token.

        Returns:
            True if one is an initial/abbreviation that matches the other.
        """
        # Single letter initial
        if len(token1) == 1 and len(token2) > 1:
            return token2.startswith(token1)
        if len(token2) == 1 and len(token1) > 1:
            return token1.startswith(token2)

        # Two-letter abbreviation (e.g., "Ph" for "Philippe")
        if len(token1) == 2 and len(token2) > 2:
            return token2.startswith(token1)
        if len(token2) == 2 and len(token1) > 2:
            return token1.startswith(token2)

        return False

    def _match_given_names(
        self,
        query_given: List[str],
        candidate_given: List[str]
    ) -> Optional[str]:
        """Match given names with flexibility for variations.

        Args:
            query_given: Given name tokens from query.
            candidate_given: Given name tokens from candidate.

        Returns:
            Match type description if matched, None otherwise.
        """
        if not query_given or not candidate_given:
            # If either has no given name tokens, accept the match
            # (family name already matched)
            return "family_only"

        for qg in query_given:
            for cg in candidate_given:
                if qg == cg:
                    return "exact_given"
                if self._is_initial_match(qg, cg):
                    return "initial_to_full"
                # Check for nickname match (Bill -> William, etc.)
                qg_canonical = get_canonical_name(qg)
                cg_canonical = get_canonical_name(cg)
                if qg_canonical == cg_canonical:
                    return "nickname_match"
                # Check for common nickname/abbreviation
                if len(qg) > 2 and len(cg) > 2:
                    # One could be abbreviation of other
                    if cg.startswith(qg) or qg.startswith(cg):
                        return "abbreviation"
                    # Fuzzy match for typos
                    sim = fuzz.ratio(qg, cg) / 100.0
                    if sim >= 0.8:
                        return "fuzzy_given"

        # Allow match if query has subset of tokens (handle missing middle names)
        query_set = set(query_given)
        candidate_set = set(candidate_given)

        candidate_canonical = {get_canonical_name(cg) for cg in candidate_given}

        # Check if query tokens are subset or initials/nicknames match
        matched = 0
        for qt in query_given:
            if qt in candidate_set:
                matched += 1
            elif get_canonical_name(qt) in candidate_canonical:
                matched += 1
            else:
                for ct in candidate_given:
                    if self._is_initial_match(qt, ct):
                        matched += 1
                        break

        if matched > 0:
            return "partial_match"

        return None



class CreatorMatcher:
    """Matches creators from enrichment data to existing record creators.

    Builds an index of normalized creator names from an existing DataCite
    record and provides matching functionality for enrichment sources.
    """

    def __init__(
        self,
        creators: List[Dict[str, Any]],
        config: Optional[NameMatchingConfig] = None
    ):
        """Initialize with existing creators from a DataCite record.

        Args:
            creators: List of creator objects from DataCite record.
                Each creator should have at least a "name" field,
                and optionally "givenName" and "familyName".
            config: Name matching configuration.
        """
        self._creators = creators
        self._config = config or NameMatchingConfig()
        self._fuzzy_matcher = NameMatcher(self._config)
        self._normalized_index: Dict[str, int] = {}
        self._build_index()

    def _build_index(self) -> None:
        """Build normalized name to creator index mapping."""
        for idx, creator in enumerate(self._creators):
            name = creator.get("name", "")
            if name:
                normalized = normalize_name(name)
                if normalized and normalized not in self._normalized_index:
                    self._normalized_index[normalized] = idx

            given = creator.get("givenName", "")
            family = creator.get("familyName", "")
            if given and family:
                full_name = f"{given} {family}"
                normalized = normalize_name(full_name)
                if normalized and normalized not in self._normalized_index:
                    self._normalized_index[normalized] = idx

                full_name_reversed = f"{family} {given}"
                normalized_rev = normalize_name(full_name_reversed)
                if normalized_rev and normalized_rev not in self._normalized_index:
                    self._normalized_index[normalized_rev] = idx

    def find_match(self, name: str) -> Optional[int]:
        """Find matching creator index by name.

        Args:
            name: Name to search for.

        Returns:
            Index of matching creator, or None if no match found.
        """
        if not name:
            return None

        normalized = normalize_name(name)

        if normalized in self._normalized_index:
            return self._normalized_index.get(normalized)

        if self._config.strategy != "exact":
            result = self.find_match_fuzzy(name)
            if result.matched:
                return result.creator_index

        return None

    def find_match_fuzzy(self, name: str) -> MatchResult:
        """Find matching creator using fuzzy matching strategies.

        Args:
            name: Name to search for.

        Returns:
            MatchResult with match details.
        """
        if not name:
            return MatchResult(matched=False, query_name=name)

        best_result = MatchResult(matched=False, query_name=name)

        for idx, creator in enumerate(self._creators):
            candidate_name = creator.get("name", "")
            candidate_given = creator.get("givenName", "")
            candidate_family = creator.get("familyName", "")

            result = self._fuzzy_matcher.match(
                name,
                candidate_name,
                candidate_given,
                candidate_family
            )

            if result.matched:
                result.creator_index = idx
                result.matched_name = candidate_name

                if result.strategy == MatchStrategy.EXACT:
                    return result

                if result.confidence > best_result.confidence:
                    best_result = result

        return best_result

    def get_creator(self, index: int) -> Dict[str, Any]:
        """Get creator by index.

        Args:
            index: Creator index.

        Returns:
            Creator object at the given index.

        Raises:
            IndexError: If index is out of range.
        """
        return self._creators[index]

    def get_matched_creator(self, name: str) -> Optional[Dict[str, Any]]:
        """Get creator matching the given name.

        Args:
            name: Name to search for.

        Returns:
            Matching creator object, or None if no match.
        """
        index = self.find_match(name)
        if index is not None:
            return self._creators[index]
        return None

    @property
    def creator_count(self) -> int:
        """Number of creators in the index."""
        return len(self._creators)

    @property
    def indexed_names(self) -> List[str]:
        """List of all normalized names in the index."""
        return list(self._normalized_index.keys())


def match_creators(
    existing_creators: List[Dict[str, Any]],
    enrichment_authors: List[Dict[str, Any]],
    name_field: str = "name",
    config: Optional[NameMatchingConfig] = None
) -> List[Tuple[Dict[str, Any], Optional[int], Optional[MatchResult]]]:
    """Match enrichment authors to existing creators.

    Args:
        existing_creators: Creators from existing DataCite record.
        enrichment_authors: Authors from enrichment source.
        name_field: Field name containing the author name in enrichment data.
        config: Name matching configuration.

    Returns:
        List of (enrichment_author, existing_creator_index, match_result) tuples.
        enrichment_author is the full author dict from enrichment source.
        existing_creator_index is the index in existing_creators, or None if unmatched.
        match_result contains detailed match information.
    """
    matcher = CreatorMatcher(existing_creators, config)
    results = []

    for author in enrichment_authors:
        name = author.get(name_field, "")
        match_result = matcher.find_match_fuzzy(name)

        results.append((
            author,
            match_result.creator_index if match_result.matched else None,
            match_result
        ))

    return results
