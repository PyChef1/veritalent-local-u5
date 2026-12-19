---
name: triaje-ciego
description: Evalúa compatibilidad técnica de un candidato anonimizado contra vacantes locales sin usar datos demográficos ni tráfico de red.
version: 1.0.0
allowed_tools:
  - local_vacancy_lookup
requires_hitl: false
offline_compatible: true
---

# Skill: Triaje Curricular Ciego (Divulgación Progresiva)

1. Carga únicamente el catálogo local de vacantes (`data/casos_sinteticos.json`).
2. Verifica que no existan campos PII (CURP, RFC, correo, teléfono) antes de evaluar.
3. Calcula cobertura de habilidades clave (50 %), experiencia mínima (30 %) y banda salarial (20 %).
4. Si el puntaje es menor a `hr_thresholds.min_technical_score` (configurable), emite `rechazar_tecnico`.
5. No realiza llamadas externas ni toma decisiones de contratación definitivas.
