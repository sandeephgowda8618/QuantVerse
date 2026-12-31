"""Headline mood, scored by FinBERT, a small model trained on financial news."""
from functools import cache

import numpy as np

from ..config import settings

LABELS = ("positive", "negative", "neutral")


@cache
def _model():
    from huggingface_hub import hf_hub_download
    from onnxruntime import InferenceSession
    from tokenizers import Padding, Tokenizer, Truncation
    folder = settings.data_dir / "models"
    files = [hf_hub_download(settings.sentiment_model, f, cache_dir=folder) for f in ("tokenizer.json", "onnx/model_quantized.onnx")]
    tokenizer = Tokenizer.from_file(files[0])
    tokenizer.truncation, tokenizer.padding = Truncation(128), Padding()
    return tokenizer.compile(), InferenceSession(files[1], providers=["CPUExecutionProvider"])


def score(texts: list[str]) -> list[dict]:
    """For each text: its label, and a mood from -1 (negative) to 1 (positive)."""
    if not texts:
        return []
    tokenizer, session = _model()
    batch = tokenizer.encode_batch(texts)
    feed = {"input_ids": np.array([b.ids for b in batch]), "attention_mask": np.array([b.attention_mask for b in batch]),
            "token_type_ids": np.array([b.type_ids for b in batch])}
    logits = session.run(None, {i.name: feed[i.name] for i in session.get_inputs()})[0]
    odds = np.exp(logits - logits.max(1, keepdims=True))
    odds /= odds.sum(1, keepdims=True)
    return [dict(label=LABELS[int(p.argmax())], mood=round(float(p[0] - p[1]), 3)) for p in odds]
