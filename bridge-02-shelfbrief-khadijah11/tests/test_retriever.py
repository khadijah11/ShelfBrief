import pytest
from unittest.mock import Mock

from src.shelfbrief.retriever import (
    validate_embedding_model,
    MODEL_NAME,
)


def test_matching_embedding_canary_passes():
    """
    Matching model name, dimension, and canary embedding
    should pass validation.
    """

    canary_vector = [0.1, 0.2, 0.3]

    model = Mock()

    model.encode.side_effect = [
        [0.1, 0.2, 0.3],  # dimension test
        canary_vector,     # canary test
    ]

    metadata = {
        "embedding_model": MODEL_NAME,
        "embedding_dim": 3,
        "canary_text": "ShelfBrief embedding compatibility canary v1",
        "canary_embedding": canary_vector,
    }

    validate_embedding_model(model, metadata)


def test_missing_embedding_canary_fails_closed():
    """
    Missing canary metadata should reject the index.
    """

    model = Mock()

    model.encode.return_value = [0.1, 0.2, 0.3]

    metadata = {
        "embedding_model": MODEL_NAME,
        "embedding_dim": 3,
    }

    with pytest.raises(
        ValueError,
        match="missing embedding canary",
    ):
        validate_embedding_model(model, metadata)


def test_mismatching_embedding_canary_fails_closed():
    """
    A stored canary that does not match the current model
    embedding should reject the index.
    """

    model = Mock()

    model.encode.side_effect = [
        [0.1, 0.2, 0.3],  # dimension test
        [0.9, 0.8, 0.7],  # current canary
    ]

    metadata = {
        "embedding_model": MODEL_NAME,
        "embedding_dim": 3,
        "canary_text": "ShelfBrief embedding compatibility canary v1",
        "canary_embedding": [0.1, 0.2, 0.3],
    }

    with pytest.raises(
        ValueError,
        match="Embedding canary mismatch",
    ):
        validate_embedding_model(model, metadata)