"""Compare frozen representations on archival chain identity and numbering QC."""

import json
import lzma
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
from Bio.Align import PairwiseAligner
from sklearn.metrics import balanced_accuracy_score
from sklearn.preprocessing import normalize
from transformers import AutoModel, AutoTokenizer

from .holdout import CACHE, OUT, digest
from .prepared import load

MODELS = {
    "ESM-2": (
        ".local/esm-weights",
        "24c5fa474c48f3b754b86efe752d5f189d2bcd88190fa2270fc92b2ef3034189",
    ),
    "AntiBERTy": (
        ".local/qc/AntiBERTy",
        "be926ebf2d561fe07fba27d4c49f8525353cf931c5c7f1f9ac392bbcc6fa63a2",
    ),
    "ESMC-300M": (
        ".local/qc/ESMC-300M",
        "b06a03aa359c29a889151da4a07a517f2c307c1fcc61c8b767ec5360dd40cb49",
    ),
}
HELD_SHA = "2f3041d372cf7d8e15fd67aea790b93aad9fdbc307713fadc8e36599259fb607"


def tokens(directory, name):
    if name == "ESMC-300M":
        tokenizer = AutoTokenizer.from_pretrained(
            directory, local_files_only=True, trust_remote_code=False
        )
        return lambda seq: tokenizer(seq)["input_ids"], tokenizer.pad_token_id
    vocab = {aa: i for i, aa in enumerate((directory / "vocab.txt").read_text().splitlines())}
    begin, end, pad = (
        ("[CLS]", "[SEP]", "[PAD]") if name == "AntiBERTy" else ("<cls>", "<eos>", "<pad>")
    )
    return lambda seq: [vocab[begin], *(vocab[x] for x in seq), vocab[end]], vocab[pad]


@torch.inference_mode()
def embed(name, chains):
    path, sha = MODELS[name]
    folder = Path(path)
    if digest(folder / "model.safetensors") != sha:
        raise ValueError("Checkpoint mismatch")
    encode, pad = tokens(folder, name)
    options = {} if name == "ESMC-300M" else {"add_pooling_layer": False}
    model, info = AutoModel.from_pretrained(
        folder,
        trust_remote_code=False,
        local_files_only=True,
        use_safetensors=True,
        output_loading_info=True,
        **options,
    )
    if any(info[k] for k in ("missing_keys", "mismatched_keys", "error_msgs")):
        raise ValueError("Incomplete model")
    model.eval().to("cuda")
    result = []
    for i in range(0, len(chains), 8):
        batch = chains[i : i + 8]
        ids = [torch.tensor(encode(s)) for s, *_ in batch]
        x = torch.nn.utils.rnn.pad_sequence(ids, batch_first=True, padding_value=pad).cuda()
        hidden = model(input_ids=x, attention_mask=x.ne(pad).long()).last_hidden_state.cpu().numpy()
        for vector, seq_ids, (seq, *_) in zip(hidden, ids, batch, strict=True):
            if len(seq_ids) != len(seq) + 2 or not np.isfinite(vector).all():
                raise ValueError("Token alignment or numerical error")
            result.append(vector[1 : len(seq) + 1].copy())
    return result


def index_baseline(fit, held):
    counts = defaultdict(list)
    for i, (_, _, positions) in enumerate(fit):
        for j, pos in enumerate(positions):
            counts[i % 2, j].append(pos)
    return [
        np.mean(
            [
                Counter(counts[i % 2, j]).most_common(1)[0][0] == p if counts[i % 2, j] else False
                for j, p in enumerate(positions)
            ]
        )
        for i, (_, _, positions) in enumerate(held)
    ]


def alignment_baseline(fit, held):
    """Transfer IMGT annotations from the best global alignment within each chain type."""
    aligner = PairwiseAligner(
        mode="global", match_score=2, mismatch_score=-1, open_gap_score=-5, extend_gap_score=-1
    )
    scores = []
    for i, (query, _, positions) in enumerate(held):
        ref, _, labels = max(fit[i % 2 :: 2], key=lambda item: aligner.score(item[0], query))
        target, test = aligner.align(ref, query)[0].indices
        matches = sum(
            labels[a] == positions[b]
            for a, b in zip(target, test, strict=True)
            if a >= 0 and b >= 0
        )
        scores.append(matches / len(query))
    return np.array(scores).reshape(-1, 2).mean(1)


def evaluate(fit, held, features):
    train, test = features[: len(fit)], features[len(fit) :]
    means = normalize(np.stack([v.mean(0) for v in train]))
    centers = normalize(np.stack([means[i::2].mean(0) for i in range(2)]))
    predicted = (normalize(np.stack([v.mean(0) for v in test])) @ centers.T).argmax(1)
    accuracy = balanced_accuracy_score(np.arange(len(held)) % 2, predicted)
    exact = np.empty(len(held))
    for role in range(2):
        groups = defaultdict(list)
        for (_, _, labels), matrix in zip(fit[role::2], train[role::2], strict=True):
            for p, v in zip(labels, matrix, strict=True):
                groups[p].append(v)
        names = np.array(list(groups))
        centroids = normalize(np.stack([np.mean(v, axis=0) for v in groups.values()]))
        for j in range(role, len(held), 2):
            assignment = names[(normalize(test[j]) @ centroids.T).argmax(1)]
            if len(assignment) != len(held[j][2]):
                raise ValueError("Alignment mismatch")
            exact[j] = np.mean(assignment == held[j][2])
    return float(accuracy), exact


def main():
    if digest(CACHE) != HELD_SHA:
        raise ValueError("Held-out cohort changed")
    fit = load(Path(".local/esm-split.json.xz"))[0]
    held = [chain for pair in json.loads(lzma.decompress(CACHE.read_bytes())) for chain in pair]
    baseline = np.array(index_baseline(fit, held)).reshape(-1, 2).mean(1)
    manifest = json.loads((OUT / "held-out.json").read_text())
    if manifest["cache_sha256"] != HELD_SHA:
        raise ValueError("Inconsistent cohort report")
    strict = manifest["strict_indices"]
    fresh = manifest["fresh_indices"]
    alignment = alignment_baseline(fit, held)
    report = dict(
        fresh_n=len(fresh),
        fresh_alignment=alignment[fresh].mean(),
        strict_n=len(strict),
        strict_alignment=alignment[strict].mean(),
        alignment_accuracy=alignment.mean(),
        device=torch.cuda.get_device_name(),
        complexes=len(baseline),
        index_accuracy=baseline.mean(),
    )
    for name in MODELS:
        torch.cuda.reset_peak_memory_stats()
        accuracy, exact = evaluate(fit, held, embed(name, fit + held))
        by_pair = exact.reshape(-1, 2).mean(1)
        difference = by_pair - alignment
        interval = np.quantile(
            np.random.default_rng(2718).choice(difference, (10000, len(held) // 2)).mean(1),
            [0.025, 0.975],
        )
        report[name] = dict(
            fresh_numbering=by_pair[fresh].mean(),
            strict_numbering=by_pair[strict].mean(),
            chain_balanced_accuracy=accuracy,
            numbering_accuracy=by_pair.mean(),
            difference_vs_alignment=difference.mean(),
            conditional_interval=interval.tolist(),
            peak_bytes=torch.cuda.max_memory_allocated(),
        )
        print(name, report[name], flush=True)
    (OUT / "sequence-qc.json").write_text(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
