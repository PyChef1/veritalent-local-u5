# HARDWARE_PLAN.md — Perfil Real de Máquina y Ajuste de Modelo (VeriTalent AI · Unidad 5)

## 1. Perfil real de máquina (verificado en Windows 10)
| Componente | Especificación medida | Capacidad para inferencia OpenVINO |
| :--- | :--- | :--- |
| **Sistema Operativo** | Microsoft Windows 10 Home Single Language (64-bit, Build 19045) | Compatible con `openvino-genai` Python x86_64 |
| **CPU** | **AMD Ryzen 3 2200G** (4 núcleos / 4 hilos, 3.50 GHz, x86_64 AVX2) | **Dispositivo seleccionado (`device="CPU"`)** vía oneDNN/AVX2 |
| **Memoria RAM** | **13.91 GB utilizables** (16 GB físicos; ~2 GB reservados a Vega 8; ~6.1 GB libres típicos) | Margen seguro de ~7.5 GB cerrando aplicaciones pesadas |
| **GPU / NPU** | AMD Radeon RX 550 (2 GB VRAM) + Vega 8 (2 GB compartidos) · **Sin NPU / Sin Intel GPU** | No aplicable a OpenVINO `GPU`/`NPU` (2 GB VRAM insuficientes) |
| **Almacenamiento** | Unidad `C:` 930.8 GB totales (**311.2 GB libres**) | Holgado para pesos OpenVINO IR INT4 (~1.85 GB) |

## 2. Selección del modelo, cuantización y cálculo de memoria
- **Modelo elegido:** `Qwen/Qwen2.5-3B-Instruct` (Licencia Apache-2.0, Hugging Face Model Card: `https://huggingface.co/Qwen/Qwen2.5-3B-Instruct`). Elegido por ser el modelo más pequeño con alta fidelidad en español y seguimiento estricto de políticas JSON.
- **Compresión INT4 (NNCF / Optimum-Intel):**
```bash
optimum-cli export openvino \
  --model Qwen/Qwen2.5-3B-Instruct \
  --task text-generation-with-past \
  --weight-format int4 --group-size 128 --ratio 1.0 --sym \
  models/qwen2.5-3b-int4-ov
```
- **Estimación de memoria (Qwen2.5-3B-Instruct vs. 13.91 GB RAM disponibles):**
  - **FP32 (sin comprimir):** ~12.36 GB pesos + 1.5 GB KV/runtime = **13.9 GB** → **No cabe** (provoca *swap* y OOM).
  - **FP16 (original HF):** ~6.18 GB pesos + 1.4 GB KV/runtime = **7.6 GB** → Ajustado al límite del SO.
  - **INT8:** ~3.20 GB pesos + 1.1 GB KV/runtime = **4.3 GB** → Cabe, pero mayor consumo de ancho de banda de memoria.
  - **INT4 (elegido):** **~1.85 GB pesos** + ~1.25 GB KV cache (contexto 4K) y runtime = **~3.10 GB pico total** → **Cabe con >4.5 GB de margen seguro** incluso grabando pantalla en OBS durante la demo.

## 3. Elección de runtime: OpenVINO GenAI vs. OVMS
Se selecciona **OpenVINO GenAI (`openvino_genai.LLMPipeline`) incrustado en Python** en lugar de **OVMS (OpenVINO Model Server)** porque: (a) esta máquina no tiene Docker instalado y corre un único flujo local para RRHH/Legal; (b) evita el overhead adicional de contenedor y serialización gRPC/REST del servidor de modelos; y (c) simplifica la instalación reproducible desde `README.md` y la demostración sin cortes.

## 4. Limitación de latencia y respaldo en la nube
- **Limitación documentada:** Al ejecutar en 4 núcleos CPU (`Ryzen 3 2200G`), la generación INT4 alcanza ~6–10 tokens/s (latencia total de ~15–28 s para respuestas de 180–250 tokens). No se oculta: se acota `max_new_tokens: 256` en `configurable_policy.yaml` y se delegan los cálculos exactos LFT a reglas deterministas locales (<15 ms).
- **Opción de respaldo en la nube (si se requiere exportar INT4 o correr modelos 7B–8B que exceden 13.91 GB):** ejecutar el comando `optimum-cli export openvino` en **Google Colab (T4 16 GB VRAM)** o **Intel Tiber AI Cloud** y descargar únicamente la carpeta `qwen2.5-3b-int4-ov` (1.85 GB) para inferencia 100 % offline en esta PC.
