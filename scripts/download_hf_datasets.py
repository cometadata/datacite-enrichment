#!/usr/bin/env python3
"""Download HuggingFace datasets for datacite-enrichment."""

from huggingface_hub import snapshot_download
from pathlib import Path

data_dir = Path(__file__).parent.parent / "data"
data_dir.mkdir(exist_ok=True)

datasets = [
    ("cometadata/arxiv-author-affiliations-matched-ror-ids", "hf_author_affiliations"),
    ("cometadata/arxiv-preprint-matching-results", "hf_preprint_matching"),
    ("cometadata/datacite-procedural-resource-type-general-reclassifications", "hf_resource_type"),
]

for repo_id, local_name in datasets:
    print(f"Downloading {repo_id}...")
    snapshot_download(repo_id, local_dir=data_dir / local_name, repo_type="dataset")
    print(f"  -> Saved to {data_dir / local_name}")

print("\nAll datasets downloaded successfully!")
