import pytest
import torch
from torch import nn

from ben3.model import _match_dinov3_keys, select_hypothesis


@pytest.mark.parametrize(
    ("checkpoint_prefix", "model_prefix"),
    [
        ("encoder.layer", "encoder.model.layer"),
        ("encoder.model.layer", "encoder.layer"),
    ],
)
def test_dinov3_prefix_translation_preserves_strict_loading(checkpoint_prefix, model_prefix):
    model = nn.Module()
    model.encoder = nn.Module()
    parent = model.encoder
    if model_prefix == "encoder.model.layer":
        parent.model = nn.Module()
        parent = parent.model
    parent.layer = nn.ModuleList([nn.LayerNorm(2)])

    checkpoint = {
        f"{checkpoint_prefix}.0.weight": torch.tensor([2.0, 3.0]),
        f"{checkpoint_prefix}.0.bias": torch.tensor([4.0, 5.0]),
    }
    model.load_state_dict(_match_dinov3_keys(checkpoint.copy(), model), strict=True)
    torch.testing.assert_close(parent.layer[0].weight, checkpoint[f"{checkpoint_prefix}.0.weight"])

    with pytest.raises(RuntimeError, match="Missing key"):
        incomplete = {f"{checkpoint_prefix}.0.weight": torch.ones(2)}
        model.load_state_dict(_match_dinov3_keys(incomplete, model), strict=True)


def test_hypothesis_selection_is_per_image_and_can_be_overridden():
    masks = torch.arange(6.0).reshape(2, 3, 1, 1)
    scores = torch.tensor([[0, 2, 1], [0, 1, 2]])
    torch.testing.assert_close(select_hypothesis(masks, scores).flatten(), torch.tensor([1.0, 5.0]))
    torch.testing.assert_close(select_hypothesis(masks, scores, 0), masks[:, 0])
    with pytest.raises(ValueError, match="hypothesis"):
        select_hypothesis(masks, scores, -1)
