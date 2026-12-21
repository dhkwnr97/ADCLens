"""Synthetic checks. No archive, pretrained weights or GPU needed."""

import pytest
import torch
from transformers import EsmConfig, EsmModel

from .pilot import ContactModel, batch_indices, encode, metrics, paired_summary
from .study import select


def row(i):
    return {
        "ab_ag_split": "train",
        "agtypes": "PROTEIN",
        "Hchain": "H",
        "Lchain": "L",
        "agchains": "A",
        **{
            k: f"{k}_{i}"
            for k in (
                "cif_file PDB_ID ab_ag_cluster ab_cluster HEAVY_ID LIGHT_ID "
                "agclusters VH_numerable_seq VL_numerable_seq agresolvedseqs"
            ).split()
        },
    }


def test_selection_is_order_independent_and_train_only():
    rows = [row(i) for i in range(8)] + [dict(row(8), ab_ag_split="test")]
    src = select(rows, 5, 3)
    assert src == select(rows[::-1], 5, 3)
    assert "cif_file_8" not in src
    assert list(src.values()).count("fit") == 5
    with pytest.raises(ValueError, match="insufficient"):
        select(rows, 6, 3)


@pytest.mark.parametrize("key", ["ab_ag_cluster", "agclusters", "VH_numerable_seq", "PDB_ID"])
def test_shared_guards_block_selection(key):
    with pytest.raises(ValueError, match="insufficient"):
        select([row(1), {**row(2), key: row(1)[key]}], 1, 1)


def test_ambiguous_official_cluster_is_rejected():
    with pytest.raises(ValueError, match="overlap"):
        select([row(1), dict(row(1), ab_ag_split="test"), row(2)], 1, 1)


def test_mask_and_padding_alignment():
    vocab = {"<cls>": 0, "<pad>": 1, "<eos>": 2, "C": 3, "G": 4}
    ids, targets = encode([("CG", [None, True]), ("G", [False])], vocab)
    assert ids.tolist() == [[0, 3, 4, 2], [0, 4, 2, 1]]
    assert targets.tolist() == [[-1, -1, 1, -1], [-1, 0, -1, -1]]
    with pytest.raises(ValueError):
        encode([("CG", [False])], vocab)


def test_distributed_batches_match_single_worker_with_no_padding():
    full = batch_indices(20, 11, 0, 1)
    shards = [batch_indices(20, 11, rank, 2) for rank in range(2)]
    assert sorted(i for batch in full for i in batch) == list(range(20))
    for a, b, c in zip(full, *shards, strict=True):
        assert a == b + c
    with pytest.raises(ValueError):
        batch_indices(21, 11, 0, 2)


def test_metrics_ignore_masked_tokens_and_pool_chains_in_pairs():
    labels = torch.tensor([[1, -1], [0, -1], [1, -1], [0, -1]])
    scores = torch.tensor([[2, 99], [1, 99], [0, 99], [3, 99]])
    result = metrics(labels, scores)
    assert result["macro_pairs"] == 2
    assert result["macro_ap"] == 0.75
    assert result["pooled_ap"] == 0.5


def test_bootstrap_pairs_structures_after_averaging_seeds():
    result = paired_summary([[0.5, 0.25], [1, 0.75]], [[0.5, 0.25]])
    assert result == {"difference": 0.25, "percentile_95": [0.25, 0.25]}


@pytest.mark.parametrize("partial", [True, False])
def test_only_expected_layers_receive_gradients(partial):
    base = EsmModel(
        EsmConfig(
            vocab_size=33,
            num_hidden_layers=2,
            num_attention_heads=2,
            hidden_size=8,
            intermediate_size=16,
            pad_token_id=1,
            mask_token_id=32,
        ),
        add_pooling_layer=False,
    )
    model = ContactModel(base, partial)
    model(torch.tensor([[0, 5, 6, 2]]))[0, 1].backward()
    assert model.head.weight.grad is not None
    assert all(p.grad is None for p in base.encoder.layer[0].parameters())
    assert all((p.grad is not None) == partial for p in base.encoder.layer[-1].parameters())


def test_position_fusion_masks_special_tokens_and_keeps_order_at_zero():
    from .pilot import combine

    p = torch.tensor([[0.0, 0.2, 0.5, 0.8, 0.0]])
    score = combine(torch.zeros_like(p), p)
    assert torch.isfinite(score).all()
    assert score[0, 1] < score[0, 2] < score[0, 3]
    assert score[0, 2] == 0
    assert combine(torch.ones_like(p), p)[0, 2] == 1
