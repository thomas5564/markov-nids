"""Train either MLP from an explicitly declared Network A training dataset."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform

import joblib
import numpy as np
import sklearn
import yaml

from evaluation.metrics import classification_metrics
from models.data import sha256, training_data
from models.mlp import WindowMLP
from models.diagnostics import training_diagnostics


def train(manifest_path, config_path, variant, output):
    config_path, output = Path(config_path), Path(output)
    config = yaml.safe_load(config_path.read_text())
    x, y, manifest = training_data(manifest_path, variant)
    model = WindowMLP(variant, config["classifier"]).fit(x, y)
    metadata = {
        "schema_version": 1, "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "variant": variant, "features": list(model.features), "settings": model.settings,
        "training_dataset": manifest, "training_rows": len(y),
        "class_counts": {str(label): int((y == label).sum()) for label in (0, 1)},
        "config_sha256": sha256(config_path), "config": config,
        "manifest_sha256": sha256(manifest_path),
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "sklearn": sklearn.__version__},
        "loss_history": model.loss_history,
        "training_metrics": classification_metrics(y, model.predict(x)),
        "training_diagnostics": training_diagnostics(model, x, y),
        "metrics_note": "Training fit diagnostics only; these are not held-out performance results.",
    }
    sidecar = output.with_suffix(output.suffix + ".json")
    if output.exists() or sidecar.exists():
        raise FileExistsError("Use a new output path to preserve previous results")
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "metadata": metadata}, output)
    sidecar.write_text(json.dumps(metadata, indent=2, allow_nan=False) + "\n")
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--variant", choices=("baseline", "enhanced"), required=True)
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    metadata = train(args.manifest, args.config, args.variant, args.output)
    print(json.dumps({"output": args.output, "training_metrics": metadata["training_metrics"],
                      "fit_warnings": metadata['training_diagnostics']['warnings']}, indent=2))


if __name__ == "__main__":
    main()
