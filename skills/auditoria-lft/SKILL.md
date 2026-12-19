---
name: auditoria-lft
description: Audita localmente cumplimiento LFT (Art. 90, 39-A, 74, 76, 87) y NOM-037 usando calendario oficial MX embebido sin conexión a internet.
version: 1.0.0
allowed_tools:
  - local_lft_rules
  - local_mx_holidays_2026
requires_hitl: true
offline_compatible: true
---

# Skill: Auditoría Contractual LFT Local (Divulgación Progresiva)

1. Valida formato estricto de fecha ISO (`AAAA-MM-DD`) y compara contra la tabla embebida de días de descanso obligatorio Art. 74 LFT (2026).
2. Comprueba salario mensual >= `salario_minimo_mensual_mxn`, periodo de prueba <= `max_periodo_prueba_general_dias`, vacaciones >= 12 y aguinaldo >= 15.
3. Exige cláusula NOM-037-STPS-2023 cuando `modalidad == "Remoto"`.
4. Si todas las reglas pasan, marca `pendiente_aprobacion_hitl` (nunca libera oferta sin revisión humana).
