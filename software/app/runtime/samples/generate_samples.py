"""Materialize reproducible 16 kHz PCM WAV fixtures for manual or automated verification."""

from __future__ import annotations

import json
from pathlib import Path

from runtime.audio import REPRODUCIBLE_SAMPLES, get_reproducible_sample_wav, inspect_wav_bytes


def export_samples(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for sample_id, spec in REPRODUCIBLE_SAMPLES.items():
        _, wav_bytes = get_reproducible_sample_wav(sample_id)
        wav_path = output_dir / f"{sample_id}.wav"
        wav_path.write_bytes(wav_bytes)
        manifest[sample_id] = {
            "file": wav_path.name,
            "title": spec.title,
            "language": spec.language,
            "expected_transcript": spec.expected_transcript,
            "wav_metadata": inspect_wav_bytes(wav_bytes).to_dict(),
        }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "fixtures"
    out = export_samples(target)
    print(f"Exported reproducible WAV fixtures to {out}")
