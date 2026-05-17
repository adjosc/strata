"""Helpers for Colab notebooks (install, paths, artifact zip)."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path


def ensure_strata_installed(repo_url: str | None = None) -> None:
    """Install strata in Colab if not already importable."""
    try:
        import strata  # noqa: F401
    except ImportError:
        import subprocess
        import sys

        if repo_url:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", repo_url])
        else:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "-q", "-e", ".[dev]"],
            )


def zip_model_artifacts(model_dir: str | Path, output_zip: str | Path) -> Path:
    """Zip models/triage for download."""
    root = Path(model_dir)
    out = Path(output_zip)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in root.rglob("*"):
            if path.is_file():
                zf.write(path, path.relative_to(root.parent))
    return out


def print_config_snippet(model_dir: str = "models/triage") -> None:
    print(
        "After copying artifacts into your repo, set in config/yaml/strata.yaml:\n"
        f"  triage:\n"
        f"    classifier_backend: ml\n"
        f"    model_dir: {model_dir}\n",
    )
