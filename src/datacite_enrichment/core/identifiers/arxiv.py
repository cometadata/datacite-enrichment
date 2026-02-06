"""arXiv identifier utilities."""

import re
from typing import Optional


def arxiv_id_to_doi(arxiv_id: str) -> Optional[str]:
    """Convert arXiv ID to arXiv DOI format."""
    if not arxiv_id:
        return None

    arxiv_id = arxiv_id.strip()

    match = re.match(r"arXiv:(.+)", arxiv_id, re.IGNORECASE)
    if match:
        arxiv_num = match.group(1)
        return f"10.48550/arxiv.{arxiv_num}".lower()

    if re.match(r"^\d{4}\.\d{4,5}(v\d+)?$", arxiv_id):
        return f"10.48550/arxiv.{arxiv_id}".lower()

    # Old-style arXiv IDs (e.g., "hep-th/9901001")
    if re.match(r"^[a-z-]+/\d+$", arxiv_id, re.IGNORECASE):
        return f"10.48550/arxiv.{arxiv_id}".lower()

    return None
