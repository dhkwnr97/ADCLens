"""Paired comparison of frozen and last-block ESM-2 contact classifiers."""

import argparse
import os
import random
import time
import urllib.request
from collections import Counter
from importlib.metadata import version
from pathlib import Path

import numpy as np
import torch
import torch.distributed as dist
from sklearn.metrics import average_precision_score
from torch import nn
from torch.nn.parallel import DistributedDataParallel
from transformers import EsmModel

from adclens.io import digest, save

from .study import ARCHIVE_SHA, dataset

WEIGHTS = Path(".local/esm-weights")
REV = "c731040fcd8d73dceaa04b0a8e6329b345b0f5df"
SHA = {
    "model.safetensors": "24c5fa474c48f3b754b86efe752d5f189d2bcd88190fa2270fc92b2ef3034189",
    "config.json": "facb9355e8252149f6f99dff5fd1e32e890c3c655362b261d0c81cd6b5839c85",
    "vocab.txt": "0b82cc0a7c7cf9e567b1e5892d793285b9fbae822c964ca48696f7db44598e03",
}
SEEDS = (17, 29, 43)
BATCH = 16
EPOCHS = 6
HEAD_LR = 0.005
BLOCK_LR = 0.00005


def verify(fetch=False):
    for name, checksum in SHA.items():
        path = WEIGHTS / name
        if fetch and not path.exists():
            WEIGHTS.mkdir(parents=True, exist_ok=True)
            url = f"https://huggingface.co/biohub/esm2_t6_8M_UR50D/resolve/{REV}/{name}"
            with urllib.request.urlopen(url, timeout=90) as response:
                path.write_bytes(response.read())
        if not path.exists() or digest(path) != checksum:
            raise ValueError(f"missing or corrupt file: {path}")


def encode(chains, vocab):
    """One residue per token. -1 excludes incomplete negatives, special tokens and pads."""
    width = max(len(seq) for seq, _ in chains) + 2
    ids = torch.full((len(chains), width), vocab["<pad>"])
    labels = torch.full(ids.shape, -1.0)
    for i, (seq, targets) in enumerate(chains):
        if not seq or len(seq) != len(targets):
            raise ValueError("sequence-label mismatch")
        ids[i, : len(seq) + 2] = torch.tensor(
            [vocab["<cls>"], *(vocab[aa] for aa in seq), vocab["<eos>"]]
        )
        labels[i, 1 : len(seq) + 1] = torch.tensor([-1 if y is None else int(y) for y in targets])
    return ids, labels


def batch_indices(size, seed, rank, world):
    """Shard a common permutation with equal steps, no duplicates and no discarded chains."""
    if not 0 <= rank < world or BATCH % world or size % world:
        raise ValueError("world size must divide global batch size and training chain count")
    order = list(range(size))
    random.Random(seed).shuffle(order)
    batches = []
    for start in range(0, size, BATCH):
        indices = order[start : start + BATCH]
        width = len(indices) // world
        batches.append(indices[rank * width : (rank + 1) * width])
    return batches


class ContactModel(nn.Module):
    def __init__(self, base, partial):
        super().__init__()
        self.base = base.requires_grad_(False)
        self.base.encoder.layer[-1].requires_grad_(partial)
        self.head = nn.Linear(base.config.hidden_size, 1)

    def forward(self, ids):
        mask = ids.ne(self.base.config.pad_token_id)
        features = self.base(ids, attention_mask=mask).last_hidden_state
        return self.head(features).squeeze(-1)


def metrics(labels, scores):
    """Pool observable residues, then give each paired complex equal weight."""
    y = labels.cpu().numpy()
    s = scores.cpu().numpy()
    valid = y >= 0
    per_pair = []
    for i in range(0, len(y), 2):
        block = slice(i, i + 2)
        keep = valid[block]
        target = y[block][keep]
        if target.sum():
            per_pair.append(average_precision_score(target, s[block][keep]))
    return {
        "pooled_ap": float(average_precision_score(y[valid], s[valid])),
        "macro_ap": float(np.mean(per_pair)),
        "macro_pairs": len(per_pair),
        "_per_pair": per_pair,
    }


def paired_summary(tuned, control):
    """Resample one seed-averaged difference per distinct development cluster."""
    delta = np.mean(tuned, axis=0) - np.mean(control, axis=0)
    samples = np.random.default_rng(2718).choice(delta, size=(10000, len(delta)))
    return {
        "difference": float(delta.mean()),
        "percentile_95": np.quantile(samples.mean(axis=1), [0.025, 0.975]).tolist(),
    }


def position_scores(fit, dev, labels):
    totals, positives = Counter(), Counter()
    for i, (_, ys, positions) in enumerate(fit):
        for pos, y in zip(positions, ys, strict=True):
            if y is not None:
                totals[i % 2, pos] += 1
                positives[i % 2, pos] += int(y)
    prior = positives.total() / totals.total()
    scores = torch.zeros_like(labels)
    for i, (_, _, positions) in enumerate(dev):
        for j, pos in enumerate(positions, start=1):
            key = i % 2, pos
            scores[i, j] = (positives[key] + 5 * prior) / (totals[key] + 5)
    return scores


def combine(logits, position):
    """Fixed ranking heuristic. These sums have no calibrated probability interpretation."""
    return logits + torch.logit(position.to(logits.device), eps=1e-6)


def fit_model(train, dev, seed, partial, device, rank, world, position=None):
    torch.manual_seed(seed)
    base, info = EsmModel.from_pretrained(
        WEIGHTS,
        local_files_only=True,
        use_safetensors=True,
        add_pooling_layer=False,
        output_loading_info=True,
    )
    if info["missing_keys"] or info["mismatched_keys"] or info["error_msgs"]:
        raise ValueError("incomplete checkpoint")
    model = ContactModel(base, partial).to(device)
    # Both arms use the same dropout-free features. eval() still allows gradients.
    model.eval()
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)
    network = model
    if world > 1:
        devices = [device.index] if device.type == "cuda" else None
        network = DistributedDataParallel(model, device_ids=devices, broadcast_buffers=False)
    last = base.encoder.layer[-1]
    initial = [p.detach().clone() for p in last.parameters()]
    groups = [{"params": model.head.parameters(), "lr": HEAD_LR}]
    if partial:
        groups.append({"params": last.parameters(), "lr": BLOCK_LR})
    optimizer = torch.optim.AdamW(groups, weight_decay=0.01)
    x, y = train
    weight = (y == 0).sum() / (y == 1).sum()
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=weight, reduction="sum")
    start = time.perf_counter()
    for epoch in range(EPOCHS):
        for idx in batch_indices(len(x), seed + epoch, rank, world):
            optimizer.zero_grad(set_to_none=True)
            logits = network(x[idx])
            targets = y[idx]
            keep = targets >= 0
            count = keep.sum()
            if world > 1:
                dist.all_reduce(count)
            # DDP averages gradients. Normalize by the global count of observed residues.
            loss = loss_fn(logits[keep], targets[keep]) * world / count
            loss.backward()
            optimizer.step()
    with torch.no_grad():
        change = (
            sum((p - p0).square().sum() for p, p0 in zip(last.parameters(), initial, strict=True))
            .sqrt()
            .item()
        )
        if not np.isfinite(change) or (change > 0) != partial:
            raise RuntimeError("unexpected final-block parameter change")
        elapsed = time.perf_counter() - start
        scores = torch.cat([model(batch) for batch in dev[0].split(BATCH)])
    return {
        "arm": "last_block" if partial else "frozen",
        "seed": seed,
        "trainable": sum(p.numel() for p in model.parameters() if p.requires_grad),
        "last_block_delta_l2": change,
        "training_seconds": elapsed,
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(device)
        if device.type == "cuda"
        else None,
        **metrics(dev[1], scores),
        **(
            {"combined": metrics(dev[1], combine(scores, position))} if position is not None else {}
        ),
    }


def run(device, rank, world, audit=False):
    vocab = (WEIGHTS / "vocab.txt").read_text().splitlines()
    prepared = os.environ.get("ADCLENS_ESM_SPLIT")
    if prepared:
        from .prepared import load

        fit, dev, rejected, fingerprint = load(Path(prepared))
    else:
        fit, dev, rejected, fingerprint = dataset()
    report = {
        "input_mode": "verified_subset" if prepared else "archive",
        "archive_sha256": ARCHIVE_SHA,
        "split_sha256": fingerprint,
        "checkpoint": REV,
        "files": SHA,
        "rejected": rejected,
        "device_rank0": torch.cuda.get_device_name(device) if device.type == "cuda" else "cpu",
        "cuda_runtime": torch.version.cuda,
        "world_size": world,
        "versions": {
            pkg: version(pkg)
            for pkg in ("torch", "transformers", "numpy", "scikit-learn", "biopython", "scipy")
        },
        "global_batch": BATCH,
        "epochs": EPOCHS,
        "head_lr": HEAD_LR,
        "block_lr": BLOCK_LR,
        "runs": [],
    }
    data = {}
    for side, rows in [("fit", fit), ("dev", dev)]:
        ids, labels = encode(
            [(seq, ys) for seq, ys, _ in rows], {v: i for i, v in enumerate(vocab)}
        )
        data[side] = ids.to(device), labels.to(device)
        valid = labels[labels >= 0]
        if len(valid.unique()) != 2:
            raise ValueError("both contact classes required")
        report[side] = {
            "pairs": len(rows) // 2,
            "observed": len(valid),
            "masked": sum(len(r[0]) for r in rows) - len(valid),
            "positives": int(valid.sum()),
            "prevalence": int(valid.sum()) / len(valid),
        }
    labels = data["dev"][1].cpu()
    prior = position_scores(fit, dev, labels)
    report["position_control"] = metrics(labels, prior)
    per_pair = {"last_block": [], "frozen": []}
    combined = {"last_block": [], "frozen": []}
    position = report["position_control"].pop("_per_pair")
    for seed in SEEDS:
        for partial in [False, True]:
            result = fit_model(
                data["fit"],
                data["dev"],
                seed,
                partial,
                device,
                rank,
                world,
                prior if audit else None,
            )
            if audit:
                combined[result["arm"]].append(result["combined"].pop("_per_pair"))
            per_pair[result["arm"]].append(result.pop("_per_pair"))
            report["runs"].append(result)
            if rank == 0:
                print(result, flush=True)
    if rank == 0:
        report["last_block_minus_control_macro_ap"] = {
            "frozen": paired_summary(per_pair["last_block"], per_pair["frozen"]),
            "position": paired_summary(per_pair["last_block"], [position]),
        }
        if audit:
            report["combined_minus_position_macro_ap"] = {
                arm: paired_summary(v, [position]) for arm, v in combined.items()
            }
        suffix = "-position" if audit else ""
        save(Path(f"reports/esm/{device.type}-{world}{suffix}.json"), report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-only", action="store_true")
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--position-audit", action="store_true")
    args = parser.parse_args()
    verify(args.fetch_only)
    if args.fetch_only:
        return
    world = int(os.environ.get("WORLD_SIZE", 1))
    rank = int(os.environ.get("RANK", 0))
    if args.cpu:
        device = torch.device("cpu")
    else:
        local = int(os.environ.get("LOCAL_RANK", 0))
        if int(os.environ.get("LOCAL_WORLD_SIZE", world)) > torch.cuda.device_count():
            raise RuntimeError("one visible CUDA device per local process is required")
        torch.cuda.set_device(local)
        device = torch.device("cuda", local)
    torch.use_deterministic_algorithms(True)
    if world > 1:
        dist.init_process_group("gloo" if args.cpu else "nccl")
    try:
        run(device, rank, world, args.position_audit)
    finally:
        if world > 1:
            dist.destroy_process_group()


if __name__ == "__main__":
    main()
