import math
import os
import re
from functools import lru_cache

from .db import HOME
from .profile import normalize

MODEL = os.getenv("EMBEDDING_MODEL") or HOME / "data/minilm"


@lru_cache(maxsize=1)
def encoder():
    from pathlib import Path

    path = Path(MODEL)
    if not all((path / f).exists() for f in ("model.onnx", "tokenizer.json", "revision.txt")):
        return None
    try:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        tokenizer = Tokenizer.from_file(str(path / "tokenizer.json"))
        tokenizer.enable_truncation(max_length=256)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        model = ort.InferenceSession(
            str(path / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )
        return tokenizer, model
    except Exception:
        # A missing runtime or invalid local model should not prevent dashboard access.
        return None


@lru_cache(maxsize=1500)
def vector(text):
    import numpy as np

    tokenizer, model = encoder()
    t = tokenizer.encode(text)
    values = {
        "input_ids": t.ids,
        "attention_mask": t.attention_mask,
        "token_type_ids": t.type_ids,
    }
    inputs = {v.name: np.array([values[v.name]], dtype=np.int64) for v in model.get_inputs()}
    x = model.run(None, inputs)[0][0].mean(axis=0)
    return x / max(1e-8, np.linalg.norm(x))


def terms(text):
    return {
        normalize(w).lower()
        for w in re.findall(r"[\w+#]+", text.lower())
        if len(w) > 1
        and w not in "to of for an or the and in on with as is you our will are we at".split()
    }


def cosine(a, b):
    if not a.strip() or not b.strip():
        return 0
    if encoder():
        return min(1, max(0, float(vector(a[:3000]) @ vector(b[:3000]))))
    x, y = terms(a), terms(b)
    return len(x & y) / math.sqrt(max(1, len(x) * len(y)))
