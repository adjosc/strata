"""Load encoders from saved artifact metadata."""

from __future__ import annotations

from typing import Any

from strata.training.core.encoders.base import CompositeEncoder
from strata.training.core.encoders.text_encoder import TextEncoder
from strata.training.core.encoders.image_encoder import ImageEncoder
from strata.training.core.encoders.tabular_encoder import TabularEncoder
from strata.training.core.encoders.wrapper import EncoderFeatureAdapter
from strata.training.triage.features import FeatureExtractor


def build_features_from_artifact(
    artifact: dict[str, Any],
    *,
    default_embed_model: str = "sentence-transformers/all-MiniLM-L6-v2",
) -> FeatureExtractor | EncoderFeatureAdapter:
    spec = artifact.get("encoder_spec")
    if not spec or spec.get("type") != "composite":
        dim = artifact.get("feature_dim")
        model_name = default_embed_model
        return FeatureExtractor(model_name=model_name)
    encoders: list = []
    for entry in spec.get("encoders", []):
        cls_name = entry.get("class", "TextEncoder")
        if cls_name == "TextEncoder":
            encoders.append(TextEncoder(model_name=default_embed_model))
        elif cls_name == "TabularEncoder":
            encoders.append(TabularEncoder(dim=entry.get("dim", 16)))
        elif cls_name == "ImageEncoder":
            encoders.append(ImageEncoder(dim=entry.get("dim", 8)))
    if not encoders:
        return FeatureExtractor(model_name=default_embed_model)
    return EncoderFeatureAdapter(CompositeEncoder(encoders))
