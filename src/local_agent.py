"""Agente local offline-capable VeriTalent AI con OpenVINO GenAI (Unidad 5).

Características verificables en el video de demostración:
  - Carga política bloqueada (locked_policy.yaml) y ajustable (configurable_policy.yaml)
  - Valida skills locales con frontmatter YAML (divulgación progresiva)
  - Instala EgressGuard (modo deny_all) y enlaza servidor HTTP SOLO a 127.0.0.1:8765
  - Ejecuta inferencia local en CPU con openvino_genai.LLMPipeline (Qwen2.5-3B-Instruct INT4)
    o verificación determinista local cuando se prueba en carpeta limpia sin pesos descargados
  - Mide latencia y uso real de CPU/RAM (psutil) y escribe auditoría estructurada JSONL
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List, Tuple

import psutil
import yaml

from src.audit_logger import StructuredAuditLogger
from src.egress_guard import EgressGuard

ROOT_DIR = Path(__file__).resolve().parent.parent
_PIPELINE_CACHE: Dict[Tuple[str, str], Any] = {}


def load_policies() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    with open(ROOT_DIR / "policies" / "locked_policy.yaml", "r", encoding="utf-8") as f1:
        locked = yaml.safe_load(f1)
    with open(ROOT_DIR / "policies" / "configurable_policy.yaml", "r", encoding="utf-8") as f2:
        configurable = yaml.safe_load(f2)
    if locked.get("policy_tier") != "locked":
        raise RuntimeError("locked_policy.yaml inválido o alterado.")
    return locked, configurable


def load_validated_skills() -> List[Dict[str, Any]]:
    """Carga únicamente encabezados YAML (divulgación progresiva) y valida metadatos."""
    skills: List[Dict[str, Any]] = []
    for md_path in sorted((ROOT_DIR / "skills").glob("*/SKILL.md")):
        raw = md_path.read_text(encoding="utf-8")
        if not raw.startswith("---"):
            raise ValueError(f"Skill sin frontmatter YAML: {md_path}")
        parts = raw.split("---", 2)
        meta = yaml.safe_load(parts[1])
        for req in ("name", "description", "version", "offline_compatible"):
            if req not in meta:
                raise ValueError(f"Skill '{md_path}' sin campo obligatorio '{req}'")
        skills.append({"name": meta["name"], "version": meta["version"], "requires_hitl": meta.get("requires_hitl", False)})
    return skills


def evaluate_local_rules(payload: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Ejecuta las skills deterministas locales (triaje ciego + auditoría LFT offline)."""
    data = json.loads((ROOT_DIR / "data" / "casos_sinteticos.json").read_text(encoding="utf-8"))
    vac = data["vacantes"].get(payload["vacancy_id"])
    if not vac:
        return {"decision": "falta_informacion", "puntaje_tecnico": 0, "hallazgos_lft": ["Vacante no encontrada."]}

    req_skills = set(vac["habilidades_clave"])
    cand_skills = {s.lower() for s in payload.get("habilidades", [])}
    cov = len(req_skills & cand_skills) / max(len(req_skills), 1)
    exp_ok = payload["anios_experiencia"] >= vac["exp_min_anios"]
    sal = float(payload["salario_propuesto_mxn"])
    banda_ok = vac["banda_min_mxn"] <= sal <= vac["banda_max_mxn"]
    puntaje = int(round((0.5 * cov + 0.3 * (1.0 if exp_ok else 0.4) + 0.2 * (1.0 if banda_ok else 0.3)) * 100))

    thr = cfg["hr_thresholds"]
    hallazgos: List[str] = []
    try:
        iso_date = date.fromisoformat(payload["fecha_ingreso_iso"]).isoformat()
    except ValueError:
        return {"decision": "falta_informacion", "puntaje_tecnico": puntaje, "hallazgos_lft": ["Fecha ISO inválida."]}

    if sal < thr["salario_minimo_mensual_mxn"]:
        hallazgos.append("BLOQUEO Art. 90 LFT: salario inferior al mínimo vigente.")
    if int(payload["periodo_prueba_dias"]) > thr["max_periodo_prueba_general_dias"]:
        hallazgos.append("BLOQUEO Art. 39-A LFT: periodo de prueba excede 30 días.")
    if int(payload.get("vacaciones_dias", 12)) < thr["min_vacaciones_anio1_dias"]:
        hallazgos.append("BLOQUEO Art. 76 LFT: vacaciones menores a 12 días.")
    if int(payload.get("aguinaldo_dias", 15)) < thr["min_aguinaldo_dias"]:
        hallazgos.append("BLOQUEO Art. 87 LFT: aguinaldo menor a 15 días.")
    if vac["modalidad"] == "Remoto" and not payload.get("incluye_clausula_nom037", False):
        hallazgos.append("BLOQUEO NOM-037: falta cláusula de teletrabajo.")
    if iso_date in data["festivos_mx_2026_art74"]:
        hallazgos.append(f"BLOQUEO Art. 74 LFT: {iso_date} es festivo oficial ({data['festivos_mx_2026_art74'][iso_date]}).")

    if puntaje < thr["min_technical_score"]:
        decision = "rechazar_tecnico"
    elif hallazgos:
        decision = "bloqueo_legal_lft"
    else:
        decision = "pendiente_aprobacion_hitl"

    return {
        "decision": decision,
        "puntaje_tecnico": puntaje,
        "hallazgos_lft": hallazgos if hallazgos else ["Cumple Art. 90, 39-A, 74, 76, 87 LFT y NOM-037."],
    }


def generate_local_llm_justification(summary_input: Dict[str, Any], cfg: Dict[str, Any]) -> Tuple[str, str]:
    """Invoca OpenVINO GenAI LLMPipeline en CPU cuando el modelo INT4 local está presente."""
    model_dir = ROOT_DIR / os.getenv("MODEL_LOCAL_DIR", "models/qwen2.5-3b-int4-ov")
    device = os.getenv("OPENVINO_DEVICE", "CPU")
    prompt = (
        "Redacta en máximo 3 líneas en español un dictamen ejecutivo ciego para Legal/RRHH "
        f"basado exclusivamente en este resultado auditado: {json.dumps(summary_input, ensure_ascii=False)}"
    )
    if model_dir.exists():
        try:
            import openvino_genai as ov_genai  # type: ignore

            cache_key = (str(model_dir), device)
            pipe = _PIPELINE_CACHE.get(cache_key)
            if pipe is None:
                pipe = ov_genai.LLMPipeline(str(model_dir), device)
                _PIPELINE_CACHE[cache_key] = pipe
            text = pipe.generate(prompt, max_new_tokens=int(cfg["inference"]["max_new_tokens"]))
            return str(text).strip(), f"openvino_genai:{device}"
        except Exception as exc:  # noqa: BLE001
            return (
                f"Dictamen determinista (OpenVINO no inicializado: {type(exc).__name__}). "
                f"Decisión: {summary_input['decision']} | Puntaje: {summary_input['puntaje_tecnico']}/100."
            ), "deterministic_local_fallback"
    return (
        f"Dictamen local (modo verificación sin pesos descargados en {model_dir.name}): "
        f"decisión={summary_input['decision']}, puntaje={summary_input['puntaje_tecnico']}/100, "
        f"LFT={'; '.join(summary_input['hallazgos_lft'])}. Requiere aprobación humana HITL."
    ), "deterministic_local_fallback"


def run_once(payload: Dict[str, Any]) -> Dict[str, Any]:
    locked, configurable = load_policies()
    skills = load_validated_skills()
    guard = EgressGuard(
        mode=locked["network"]["egress_mode"],
        allowed_domains=locked["network"]["allowed_egress_domains"],
    )
    guard.install()
    logger = StructuredAuditLogger(ROOT_DIR / configurable["audit"]["log_file"])

    t0 = time.perf_counter()
    try:
        rule_res = evaluate_local_rules(payload, configurable)
        narrative, engine = generate_local_llm_justification(rule_res, configurable)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        proc = psutil.Process()
        result = {
            "locality_claim": "offline-capable",
            "bind_host": locked["network"]["bind_host"],
            "device": os.getenv("OPENVINO_DEVICE", "CPU"),
            "engine": engine,
            "skills_loaded": [s["name"] for s in skills],
            "candidate_id_ciego": payload.get("candidate_id_ciego", "ANON"),
            "decision": rule_res["decision"],
            "puntaje_tecnico": rule_res["puntaje_tecnico"],
            "hallazgos_lft": rule_res["hallazgos_lft"],
            "dictamen_ejecutivo": narrative,
            "requires_hitl": locked["governance"]["require_hitl_before_offer"],
            "latency_ms": elapsed_ms,
            "process_ram_mb": round(proc.memory_info().rss / (1024 * 1024), 1),
            "system_ram_used_pct": psutil.virtual_memory().percent,
            "egress_blocked_count": len(guard.blocked_attempts),
        }
        logger.write(result)
        return result
    finally:
        guard.uninstall()


def serve_loopback(port: int) -> None:
    locked, _ = load_policies()
    guard = EgressGuard(mode=locked["network"]["egress_mode"])
    host = guard.enforce_bind_host(locked["network"]["bind_host"])
    guard.install()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                body = json.dumps({"status": "ok", "bind": f"{host}:{port}", "locality": "offline-capable"}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.end_headers()

        def do_POST(self) -> None:  # noqa: N802
            if self.path == "/evaluate":
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                out = run_once(payload)
                body = json.dumps(out, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.end_headers()

        def log_message(self, fmt: str, *args: Any) -> None:
            return

    server = HTTPServer((host, port), Handler)
    print(f"[VeriTalent Local] Escuchando SOLO en http://{host}:{port} (verifica con: netstat -ano | findstr {port})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[VeriTalent Local] Servidor detenido limpiamente.")
    finally:
        guard.uninstall()


def main() -> None:
    parser = argparse.ArgumentParser(description="Agente local offline-capable VeriTalent AI (Unidad 5)")
    parser.add_argument("--serve", action="store_true", help="Levanta servidor HTTP en 127.0.0.1:8765")
    parser.add_argument("--port", type=int, default=int(os.getenv("LOCAL_BIND_PORT", "8765")))
    args = parser.parse_args()

    if args.serve:
        serve_loopback(args.port)
    else:
        demo = json.loads((ROOT_DIR / "data" / "casos_sinteticos.json").read_text(encoding="utf-8"))["expediente_demo_sintetico"]
        res = run_once(demo)
        print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
