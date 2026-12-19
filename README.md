# VeriTalent AI — Agente Local `offline-capable` con OpenVINO GenAI (Unidad 5)

Agente de triaje curricular ciego y auditoría contractual LFT/NOM-037 diseñado para operar **sin conexión a internet tras la instalación inicial** sobre hardware real de escritorio (`AMD Ryzen 3 2200G`, `13.91 GB RAM`, `Windows 10 64-bit`).

> **Importante:** Este repositorio NO incluye pesos de modelos (`models/`), `.env`, llaves ni logs con datos protegidos (excluidos en `.gitignore`).

## Instalación reproducible desde carpeta limpia

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

## Descarga y conversión del modelo a OpenVINO IR INT4 (una sola vez, con red)

```powershell
# Requiere optimum[openvino] o ejecutar en Google Colab / Intel Tiber AI Cloud (ver HARDWARE_PLAN.md)
optimum-cli export openvino `
  --model Qwen/Qwen2.5-3B-Instruct `
  --task text-generation-with-past `
  --weight-format int4 --group-size 128 --ratio 1.0 --sym `
  models/qwen2.5-3b-int4-ov
```

## Demostración paso a paso (secuencia para el video sin cortes)

```powershell
# 1. Ejecutar tarea principal (abre Administrador de Tareas lado a lado)
python -m src.local_agent

# 2. Levantar API estrictamente en loopback y verificar exposición de red
python -m src.local_agent --serve
# En otra terminal:
netstat -ano | findstr 8765   # Debe mostrar 127.0.0.1:8765 (NUNCA 0.0.0.0)

# 3. Desactivar Wi-Fi y repetir la tarea + suite de 4 categorías y mitigación antes/después
python tests\run_u5_suite.py

# 4. Generar y verificar SBOM CycloneDX 1.5 + checksums SHA-256
python scripts\verify_package.py
```

## Documentos de gobernanza incluidos
- `HARDWARE_PLAN.md` — Perfilado real, cálculo FP32/FP16/INT8/INT4, OpenVINO GenAI vs. OVMS y plan nube.
- `SOVEREIGNTY.md` — Conteo honesto 11/13 componentes locales, flujo de datos y decisión de liberación.
- `policies/locked_policy.yaml` vs. `policies/configurable_policy.yaml` — Política como configuración.
- `sbom.json` y `CHECKSUMS.sha256` — Lista de materiales de software y verificación de integridad.
