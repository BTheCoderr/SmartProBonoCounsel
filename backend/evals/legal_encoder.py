"""Optional offline encoder experiment; no model downloads or runtime dependency.

Pass a locally reviewed model directory. Never send client documents here.
Mean pooling is an experimental baseline, not a validated legal retriever.
"""
from pathlib import Path


def encode(texts: list[str], model_dir: Path):
    if not model_dir.is_dir():
        raise ValueError("A local model directory is required")
    if not 1 <= len(texts) <= 32:
        raise ValueError("Batch must contain 1 to 32 texts")
    import torch
    from transformers import AutoModel, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        str(model_dir), local_files_only=True, trust_remote_code=False
    )
    model = AutoModel.from_pretrained(
        str(model_dir), local_files_only=True, trust_remote_code=False,
        use_safetensors=True,
    )
    model.eval()
    batch = tokenizer(texts, padding=True, truncation=True, max_length=512,
                      return_tensors="pt")
    with torch.inference_mode():
        hidden = model(**batch).last_hidden_state
        mask = batch["attention_mask"].unsqueeze(-1)
        pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
        return torch.nn.functional.normalize(pooled, dim=1).tolist()


def reciprocal_rank(ranked_ids: list[str], relevant_ids: set[str]) -> float:
    return next((1 / rank for rank, item in enumerate(ranked_ids, 1)
                 if item in relevant_ids), 0.0)


def recall_at_k(ranked_ids: list[str], relevant_ids: set[str], k: int) -> float:
    if k < 1 or not relevant_ids:
        raise ValueError("Positive k and relevance labels required")
    return len(set(ranked_ids[:k]) & relevant_ids) / len(relevant_ids)
