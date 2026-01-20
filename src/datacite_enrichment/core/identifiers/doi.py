"""DOI normalization and transformation utilities."""

import re
from typing import Optional


def normalize_doi(doi: str) -> str:
    """Normalize a DOI to lowercase canonical form.

    Args:
        doi: The DOI to normalize.

    Returns:
        Normalized lowercase DOI.
    """
    if not doi:
        return ""

    # Remove common prefixes
    doi = doi.strip()
    for prefix in ["https://doi.org/", "http://doi.org/", "doi:"]:
        if doi.lower().startswith(prefix):
            doi = doi[len(prefix):]
            break

    return doi.lower()


def is_valid_doi(doi: str) -> bool:
    """Check if a string is a valid DOI format.

    Args:
        doi: String to check.

    Returns:
        True if valid DOI format, False otherwise.
    """
    if not doi:
        return False

    doi = normalize_doi(doi)

    return bool(re.match(r"^10\.\d{4,}/", doi))


def extract_doi_with_pattern(value: str, pattern: str, template: str) -> Optional[str]:
    """Extract DOI from a value using regex pattern and template.

    Args:
        value: The source value to extract from.
        pattern: Regex pattern to match (should have capture groups).
        template: Template string with {} placeholders for captured groups.

    Returns:
        Extracted DOI or None if pattern doesn't match.
    """
    if not value:
        return None

    match = re.match(pattern, value)
    if not match:
        return None

    result = template
    groups = match.groups()

    if groups:
        if "{}" in result:
            result = result.replace("{}", groups[0], 1)
        for i, group in enumerate(groups):
            result = result.replace(f"{{{i}}}", group)

    return normalize_doi(result)
