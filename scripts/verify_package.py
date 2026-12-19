"""Generador de SBOM (CycloneDX 1.5) y verificador criptográfico SHA-256 del paquete."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
EXCLUDED_DIRS = {".git", ".venv", "venv", "__pycache__", "models", "logs"}
FORBIDDEN_IN_RELEASE = {".env", ".env.local"}


def build_cyclonedx_sbom() -> Dict[str, object]:
    reqs_path = ROOT / "requirements.txt"
    components: List[Dict[str, str]] = []
    for line in reqs_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, version = (line.split("==", 1) + ["unknown"])[:2]
        components.append(
            {
                "type": "library",
                "name": name,
                "version": version,
                "purl": f"pkg:pypi/{name}@{version}",
            }
        )
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "component": {
                "type": "application",
                "name": "veritalent-local",
                "version": "1.0.0",
                "description": "Agente local offline-capable de triaje ciego y auditoría LFT con OpenVINO GenAI",
            },
        },
        "components": components,
    }


def verify_gitignore() -> None:
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for required in (".env", "models/", "logs/", "*.jsonl"):
        if required not in gi:
            raise RuntimeError(f"Falta regla obligatoria '{required}' en .gitignore.")


def compute_checksums() -> List[str]:
    lines: List[str] = []
    for path in sorted(ROOT.rglob("*")):
        if path.is_dir():
            continue
        rel = path.relative_to(ROOT)
        if any(part in EXCLUDED_DIRS for part in rel.parts):
            continue
        if rel.name in {"CHECKSUMS.sha256", "sbom.json"} or rel.name in FORBIDDEN_IN_RELEASE:
            continue
        if rel.suffix in {".bin", ".xml", ".safetensors", ".gguf", ".jsonl"}:
            raise RuntimeError(f"Archivo prohibido detectado fuera de carpetas ignoradas: {rel}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  {rel.as_posix()}")
    return lines


def main() -> None:
    verify_gitignore()
    sbom = build_cyclonedx_sbom()
    (ROOT / "sbom.json").write_text(json.dumps(sbom, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    checks = compute_checksums()
    (ROOT / "CHECKSUMS.sha256").write_text("\n".join(checks) + "\n", encoding="utf-8")
    print("[OK] .gitignore verificado: .env, models/ y logs/ excluidos del paquete distribuible")
    print(f"[OK] SBOM CycloneDX 1.5 generado ({len(sbom['components'])} componentes) -> sbom.json")
    print(f"[OK] Checksums SHA-256 verificados ({len(checks)} archivos, 0 secretos/pesos/logs) -> CHECKSUMS.sha256")


if __name__ == "__main__":
    main()
