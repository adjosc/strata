"""Modality encoders."""

from strata.training.core.encoders.base import CompositeEncoder, ModalityEncoder
from strata.training.core.encoders.image_encoder import ImageEncoder
from strata.training.core.encoders.loader import build_features_from_artifact
from strata.training.core.encoders.tabular_encoder import TabularEncoder
from strata.training.core.encoders.text_encoder import TextEncoder


def build_encoder_for_samples(
    samples: list,
    *,
    text_model: str = "sentence-transformers/all-MiniLM-L6-v2",
) -> CompositeEncoder:
    from strata.training.core.contracts import TrainingSample

    typed: list[TrainingSample] = samples
    encoders: list = [TextEncoder(model_name=text_model)]
    has_tabular = any(isinstance(s.modalities.get("tabular"), dict) for s in typed)
    has_image = any(s.modalities.get("image_path") for s in typed)
    if has_tabular:
        tab = TabularEncoder()
        tab.fit_vocab(typed)
        encoders.append(tab)
    if has_image:
        encoders.append(ImageEncoder())
    return CompositeEncoder(encoders)


__all__ = [
    "CompositeEncoder",
    "ImageEncoder",
    "ModalityEncoder",
    "TabularEncoder",
    "TextEncoder",
    "build_encoder_for_samples",
    "build_features_from_artifact",
]
