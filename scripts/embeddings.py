"""Download the public MiniLM Sentence Transformer weights, never any user data."""

import json
from pathlib import Path
from urllib.request import urlopen, urlretrieve

dest = Path(__file__).resolve().parents[1] / "data/minilm"
dest.mkdir(parents=True, exist_ok=True)
model = "sentence-transformers/all-MiniLM-L6-v2"
revision = json.load(urlopen(f"https://huggingface.co/api/models/{model}", timeout=30))["sha"]
for name in ["tokenizer.json", "onnx/model.onnx"]:
    target = dest / Path(name).name
    print(f"Downloading {name} at {revision}", flush=True)
    urlretrieve(
        f"https://huggingface.co/{model}/resolve/{revision}/{name}",
        target.with_suffix(".part"),
    )
    target.with_suffix(".part").replace(target)
(dest / "revision.txt").write_text(revision)
