# SOVEREIGNTY.md — Revisión de Soberanía y Decisión de Liberación (VeriTalent AI · Unidad 5)

## 1. Afirmación precisa de localidad
VeriTalent AI (Unidad 5) es un agente **`offline-capable` con inferencia local en CPU**. **Nunca** se declara «100 % privado», porque la privacidad depende también de controles del sistema operativo, del usuario y del proceso de instalación inicial.

## 2. Conteo honesto de componentes locales (11 de 13 locales)
| # | Componente | Local en ejecución | Detalle / Tráfico de red |
| :-: | :--- | :-: | :--- |
| 1 | Inferencia LLM (`OpenVINO GenAI` · CPU) | Sí | Pesos INT4 locales en `models/` |
| 2 | Skill `triaje-ciego` | Sí | Reglas + catálogo `data/casos_sinteticos.json` |
| 3 | Skill `auditoria-lft` + festivos MX 2026 | Sí | Tabla Art. 74 embebida (sin API externa) |
| 4 | Políticas (`locked` y `configurable` YAML) | Sí | Archivos locales versionados |
| 5 | Guardia de salida (`EgressGuard` `deny_all`) | Sí | Bloquea sockets fuera de `127.0.0.1` |
| 6 | Servidor HTTP loopback (`127.0.0.1:8765`) | Sí | Inaccesible desde LAN/Internet (`netstat -ano`) |
| 7 | Auditoría estructurada (`logs/audit.jsonl`) | Sí | Escritura local con redacción PII |
| 8 | Redactor PII (`CURP/RFC/EMAIL`) | Sí | Regex local previa a logs |
| 9 | Compuerta HITL obligatoria | Sí | Bloqueada en `locked_policy.yaml` |
| 10 | Generador SBOM (`sbom.json`) | Sí | CycloneDX 1.5 local |
| 11 | Verificador SHA-256 (`CHECKSUMS.sha256`) | Sí | Integridad local sin nube |
| 12 | Descarga inicial de pesos (Hugging Face Hub) | **No** (solo setup) | Ocurre una única vez antes de operar offline |
| 13 | Instalación inicial de paquetes (`pip` / PyPI) | **No** (solo setup) | Ocurre una única vez; trazado en `sbom.json` |

**Resultado verificado:** **11 de 13 componentes son estrictamente locales** (100 % de los componentes en tiempo de ejecución operan con Wi-Fi desactivado).

## 3. Mapa de flujo de datos (reposo, tránsito y uso)
- **En reposo:** Catálogos y bitácora JSONL residen únicamente en disco local (`C:`). `.gitignore` impide subir `models/`, `.env` y `logs/*.jsonl`.
- **En tránsito:** Cero tráfico externo en ejecución (`EgressGuard` + prueba con Wi-Fi desactivado); API interna estrictamente en `127.0.0.1:8765`.
- **En uso (RAM):** Pesos INT4 (~1.85 GB) y contexto anonimizado (~1.25 GB) viven solo en RAM local durante el proceso Python.

## 4. Mitigación implementada (Antes vs. Después)
- **Antes:** Servidor escuchando en `0.0.0.0` (expuesto a toda la red Wi-Fi local) y ausencia de bloqueo de sockets salientes.
- **Después:** `locked_policy.yaml` fuerza `bind_host: "127.0.0.1"` + `EgressGuard(mode="deny_all")` rechaza `0.0.0.0` y bloquea cualquier conexión externa (`EgressBlockedError`), verificado en `tests/run_u5_suite.py` y `netstat -ano`.

## 5. Decisión de liberación basada en evidencia
> **DECISIÓN: APROBADO PARA PILOTO INTERNO CONTROLADO (CON DATOS SINTÉTICOS / ANONIMIZADOS) — NO LIBERAR A PRODUCCIÓN ABIERTA.**

**Evidencia que sustenta el piloto:** 11/13 componentes locales, prueba offline exitosa con Wi-Fi desactivado, puerto confirmado en `127.0.0.1:8765`, SBOM CycloneDX 1.5 y checksums SHA-256 sin secretos.
**Impedimentos para producción real:** (1) Windows 10 Home no incluye cifrado BitLocker de disco por defecto para proteger logs en reposo ante robo físico; (2) ausencia de autenticación de usuario/firma criptográfica en el aprobador HITL local; y (3) latencia de 15–28 s en CPU de 4 núcleos para lotes masivos de cientos de CVs.
