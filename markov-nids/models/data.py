"""Explicit dataset provenance contract for classifier training.

Manifests are trusted declarations of run membership, not inferred labels.
Paths are relative to the manifest. CSV SHA-256 hashes bind them to actual data.
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from models.mlp import FEATURES, feature_names


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_dataset(manifest_path, network, role, features):
    manifest_path = Path(manifest_path).resolve()
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("network") != network or manifest.get("role") != role:
        raise ValueError(f"Expected {network} {role} manifest")
    runs = manifest.get("run_ids")
    if not isinstance(runs, list) or not runs or any(not isinstance(r, str) or not r for r in runs) or len(set(runs)) != len(runs):
        raise ValueError("Manifest needs unique nonempty run_ids")
    path = (manifest_path.parent / manifest["csv"]).resolve()
    if sha256(path) != manifest.get("sha256"):
        raise ValueError("Dataset SHA-256 does not match manifest")
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream)
        required = set(features) | {"IS_SCAN", "run_id"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"CSV requires columns: {sorted(required)}")
        rows = list(reader)
    if not rows or {r["run_id"] for r in rows} != set(runs):
        raise ValueError("CSV run IDs must match manifest exactly")
    if any(r["IS_SCAN"] not in ("0", "1") for r in rows):
        raise ValueError("IS_SCAN must be 0 or 1")
    x = np.array([[float(r[f]) for f in features] for r in rows])
    y = np.array([int(r["IS_SCAN"]) for r in rows])
    if not np.isfinite(x).all() or (x < 0).any():
        raise ValueError("Features must be finite and nonnegative")
    if any(not float(r[f]).is_integer() for r in rows for f in FEATURES):
        raise ValueError("Aggregate count features must be integers")
    return x, y, manifest, path


def window_starts(csv_path):
    """Window start times of a dataset CSV, in file order."""
    with Path(csv_path).open(newline="") as stream:
        return np.array([float(r["window_start"]) for r in csv.DictReader(stream)])


def training_data(manifest_path, variant):
    x, y, manifest, path = read_dataset(manifest_path, "network_a", "training", feature_names(variant))
    if variant == "enhanced":
        calibration = manifest.get("markov_calibration_manifest")
        if not calibration:
            raise ValueError("Enhanced data requires markov_calibration_manifest")
        calibration_path = Path(manifest_path).resolve().parent / calibration
        _, labels, cal, cal_path = read_dataset(calibration_path, "network_a", "calibration", FEATURES)
        if labels.any():
            raise ValueError("Markov calibration must be benign only")
        if path == cal_path or manifest["sha256"] == cal["sha256"] or set(manifest["run_ids"]) & set(cal["run_ids"]):
            raise ValueError("Calibration and training must use separate runs")
        from markov.pipeline import verify_augmentation
        verify_augmentation(manifest_path, x, manifest)
        manifest = {**manifest, "verified_markov_calibration": cal}
    return x, y, manifest
