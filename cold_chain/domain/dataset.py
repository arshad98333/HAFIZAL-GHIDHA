"""Shared deterministic split for training and evaluation."""

import hashlib


def is_holdout(state_id: str) -> bool:
    if not state_id:
        raise ValueError("A stable state_id is required for dataset splitting")
    bucket = int(hashlib.sha256(state_id.encode()).hexdigest()[:8], 16) % 100
    return bucket < 5
