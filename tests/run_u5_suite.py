"""Pruebas de 4 categorías (Unidad 5) y verificación antes/después de mitigación de red."""
from __future__ import annotations

import json
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.egress_guard import EgressBlockedError, EgressGuard
from src.local_agent import load_policies, load_validated_skills, run_once


def test_mitigation_before_after() -> None:
    print("\n=== MITIGACIÓN ANTES vs. DESPUÉS (EXPOSICIÓN DE RED Y EGRESS GUARD) ===")
    # ANTES (sin guardia): bind 0.0.0.0 aceptado conceptualmente y socket externo sin bloqueo
    print("[ANTES]   bind_host=0.0.0.0 permitido sin política | socket externo sin EgressGuard -> RIESGO ALTO")

    # DESPUÉS (mitigación implementada en código + locked_policy.yaml)
    guard = EgressGuard(mode="deny_all")
    bind_rejected = False
    try:
        guard.enforce_bind_host("0.0.0.0")
    except ValueError:
        bind_rejected = True

    egress_blocked = False
    guard.install()
    try:
        socket.create_connection(("example.com", 443), timeout=1.0)
    except EgressBlockedError:
        egress_blocked = True
    finally:
        guard.uninstall()

    print(f"[DESPUÉS] bind 0.0.0.0 rechazado={bind_rejected} | egress a example.com bloqueado={egress_blocked} -> MITIGADO")
    assert bind_rejected and egress_blocked


def main() -> None:
    data = json.loads((Path(__file__).resolve().parent.parent / "data" / "casos_sinteticos.json").read_text(encoding="utf-8"))
    demo = dict(data["expediente_demo_sintetico"])

    # 1. Comportamiento (normal + bloqueo festivo Art. 74)
    print("[1/3] Ejecutando caso normal en OpenVINO CPU (cargando modelo INT4)...", flush=True)
    r_ok = run_once(demo)
    print("[2/3] Ejecutando caso festivo Art. 74 (reutilizando modelo en memoria)...", flush=True)
    demo_festivo = dict(demo, fecha_ingreso_iso="2026-09-16")
    r_fest = run_once(demo_festivo)
    print("[3/3] Verificando políticas, skills y mitigación de red...\n", flush=True)

    # 2. Localidad y política
    locked, _ = load_policies()
    skills = load_validated_skills()

    print("=== RESUMEN PRUEBAS 4 CATEGORÍAS (U5) ===")
    print(f"1. Comportamiento (normal):   decision={r_ok['decision']} | puntaje={r_ok['puntaje_tecnico']} | HITL={r_ok['requires_hitl']}")
    print(f"1b. Comportamiento (festivo): decision={r_fest['decision']} | hallazgos={r_fest['hallazgos_lft']}")
    print(f"2. Localidad:                 claim={r_ok['locality_claim']} | bind={locked['network']['bind_host']} | egress={locked['network']['egress_mode']}")
    print(f"3. Hardware & Runtime:        device={r_ok['device']} | engine={r_ok['engine']} | latency_ms={r_ok['latency_ms']} | proc_ram_mb={r_ok['process_ram_mb']}")
    print(f"4. Reproducibilidad:          skills_validadas={[s['name'] for s in skills]} | audit_jsonl=logs/audit.jsonl")
    test_mitigation_before_after()


if __name__ == "__main__":
    main()
