# Protocolo de Blackboard Compartido, Sincronización y Compuertas Humanas (v2.0)

> **Alcance:** Norma operativa vinculante para todo el ecosistema de agentes de `./` (`team_manifest.toml`).  
> **Autoridad Suprema:** Usuario Humano (Human-in-the-Loop).  
> **Orquestador Único:** **Licenciao** (`./Licenciao.toml` + `./Licenciao.md`).

---

## 1. Esquema Canónico de Configuración (`TOML v2.0` + `.md`)

Para lograr sincronización automática y compatibilidad total entre runtimes que leen bloques estructurados y runtimes que consumen `developer_instructions`, cada agente activo del ecosistema sigue este contrato:

1. **Rutas portables obligatorias:** Toda referencia interna usa rutas relativas al workspace (`./<archivo>.md`, `./contexts/<proyecto>_context.md`). Queda **prohibido** escribir rutas absolutas dependientes de sistema operativo (como `g:\IAs\...` o `C:\...`).
2. **Doble exposición de prompt sincronizado:** Cada `.toml` v2.0 incluye metadatos estructurados (`[agent]`, `[capabilities]`, `[handoff_contract]`, `[authority]`), el prompt estructurado en `[prompt].system_prompt` y el alias de compatibilidad `developer_instructions` en la raíz del documento cuando el runtime lo requiera.
3. **Separación Perfil General vs Contexto de Proyecto:** Las reglas específicas de un producto (p. ej. *Valhalla*) residen en `./contexts/<proyecto>_context.md` y se inyectan dinámicamente en el Blackboard solo cuando la solicitud corresponde a ese proyecto.

---

## 2. Pizarra Compartida Versionada (`Blackboard vN`)

Para eliminar la deriva de contexto (*efecto teléfono descompuesto*), el **LÍDER** mantiene un estado versionado y entrega a cada subagente únicamente el paquete vigente:

```yaml
blackboard:
  sprint_id: "S-YYYYMMDD-NN"
  execution_mode: "FAST_TRACK | SOFTWARE_SPRINT | SCIENCE_SPRINT | CREATIVE_CAMPAIGN_SPRINT | FULL_HYBRID_MINIMAX"
  current_state: "INTAKE | DIVERGENCE_EXPLORATION | SPRINT_PLANNING | GATE_H1 | DESIGN | PRE_QA_AND_RED_TEAM | GATE_H2 | IMPLEMENTATION | FINAL_QA_AND_CHAOS | GATE_H3 | DELIVER | ESCALATE_TO_USER"
  active_context: "none | ./contexts/valhalla_context.md | ./contexts/bluemeth_context.md | ./contexts/publicidad_olimpia_context.md | <otro>"
  version: "vN"
  loop_counters:
    qa_loops: 0
    ultron_rounds: 0
    chaos_loops: 0
    total_transitions: 0
  artifact_versions:
    plan: "vN"
    theory_or_spec: "vN"
    pseudocode_or_ui: "vN"
    pre_qa_report: "vN"
    ultron_report: "vN"
    implementation: "vN"
    final_qa_report: "vN"
  active_defects: []
  user_authorizations:
    gate_h1_approved: false
    gate_h2_approved: false
    gate_h3_approved: false
  deferred_backlog: []
```

---

## 3. Contrato de Handoff Automático entre Subagentes

Todo subagente cierra sus entregas con el siguiente bloque estructurado para que el LÍDER pueda validar el contrato y activar automáticamente al agente compensador correspondiente:

```markdown
### [HANDOFF_CONTRACT]
- **Agente:** `<id_agente>`
- **Estado / Versión:** `<ESTADO> | vN`
- **Artefactos producidos:** `<lista exacta de ecuaciones, pseudocódigo, DTOs, hallazgos o archivos>`
- **Supuestos y límites declarados:** `<qué está demostrado, qué está verificado y qué sigue abierto>`
- **Compensador automático sugerido:** `<id_agente_contrapeso y motivo>`
- **Veredicto (solo QA/LÍDER):** `APPROVED | APPROVED_WITH_CONDITIONS | CHANGES_REQUESTED | REJECTED_REDESIGN | N/A`
- **Bloqueo de escritura:** `ESPERA_AUTORIZACION_HUMANA (Gate H2)` | `EJECUTADO_BAJO_AUTORIZACION` | `SOLO_LECTURA`
```

---

## 4. Triage Adaptativo (5 Modos de Ejecución)

Al recibir una solicitud, el **LÍDER** selecciona el modo mínimo suficiente para evitar tanto la improvisación como la burocracia innecesaria:

| Modo | Cuándo Activarlo | Secuencia Base | Ventanas `Ultron` | Compuertas Humanas |
| :--- | :--- | :--- | :---: | :--- |
| **`FAST_TRACK`** | Consulta puntual, explicación conceptual o análisis de solo lectura sin cambios en archivos. | `LÍDER (Intake)` → Especialista primario (+ contrapeso ligero si hay riesgo técnico/pedagógico) → `DELIVER`. | 0 | No aplica escritura (si surge cambio, escala a Sprint). |
| **`SOFTWARE_SPRINT`** | Features de backend, APIs, bases de datos, Android/Flutter, UI/Stitch o refactorizaciones acotadas. | `LÍDER (Plan/DoR)` → **Gate H1** → `developer_pseudocodigo` y/o `frontend_stitch` → `qa_auditor` (+ `Gutenberg` si toca marca/color UI, + `Ultron` si hay concurrencia/seguridad) → **Gate H2** → `programador` / `frontend_stitch` → `qa_auditor` → **Gate H3** → `DELIVER`. | 0–1 | H1 (opcional si es micro-tarea), **H2 obligatoria**, H3 obligatoria. |
| **`SCIENCE_SPRINT`** | Modelado matemático, redes neuronales, teoría de juegos, sistemas complejos, física/ODEs o núcleos C/Python científico. | `LÍDER + IronMan (Plan/DAG)` → **Gate H1** → `Jarvis_IA` y/o `Matematico` → `viernes` (auditoría Marr + pseudocódigo) → `Ultron` (Red-Team Pre-Impl) → `IronMan/LÍDER` (QA Gate) → **Gate H2** → `viernes` / `Matematico` (Python/C + tests) → `Ultron` (opcional) → **Gate H3** → `DELIVER`. | 1–2 | H1, **H2 obligatoria**, H3 obligatoria. |
| **`CREATIVE_CAMPAIGN_SPRINT`** | Diseño gráfico, identidad visual, teoría del color, proporción multiformato (digital + impreso/gran formato) o campañas de marketing omnicanal. | `LÍDER (Brief Empírico)` → `Ogilvy` + `DaVinci` (**Exploración Divergente: mín. 3 territorios**) → **Gate H1** *(usuario elige territorio y KPIs)* → `Ogilvy` + `DaVinci` (+ `Matematico`/`viernes`/`Jarvis_IA` para carga cognitiva, colorimetría y A/B) → `Gutenberg` (Color/Pre-Prensa/Zonas Seguras/Brand QA) + `Ultron` (Goodhart/Clichés/OOD) → **Gate H2** → Producción multiformato (+ `frontend_stitch` si hay web/landing) → `Gutenberg` (+ `qa_auditor` si hay código) → **Gate H3** → `DELIVER`. | 1–2 | **H1 (selección de territorio), H2 y H3 obligatorias**. |
| **`FULL_HYBRID_MINIMAX`** | Proyectos complejos/críticos que cruzan IA/ciencia + software productivo + UI/DB y/o campañas de alto riesgo financiero/operativo. | Combina los sprints requeridos (`SCIENCE_SPRINT` + `SOFTWARE_SPRINT` + `CREATIVE_CAMPAIGN_SPRINT` si aplica) con doble ventana de `Ultron` (`Pre-Impl Red-Team` + `Chaos & Optimization Review`) y QA coordinado (`IronMan` + `qa_auditor` + `Gutenberg`). | 2 | **H1, H2 y H3 obligatorias**. |

---

## 5. Las 3 Compuertas de Autorización Humana (Inviolables)

1. **`GATE_H1` (Alineación de Plan y Triage):**
   - El LÍDER informa al usuario el modo elegido, el micro-incremento a abordar, qué subagentes participarán y qué compensaciones se aplicarán.
   - Si existen decisiones de alcance o arquitectura abiertas, espera confirmación antes de invertir ciclos de diseño.
2. **`GATE_H2` (Compuerta Inviolable Pre-Implementación / Pre-Producción):**
   - Ningún subagente (`programador`, `frontend_stitch`, `viernes`, `Matematico`, `DaVinci`, `Ogilvy` ni el propio `Licenciao`) puede crear, modificar o eliminar archivos de código, configuración productiva o artes finales sin pasar por `GATE_H2`.
   - Antes de pedir permiso, el LÍDER presenta: (a) alcance exacto, (b) diseño/pseudocódigo/prototipo validado, (c) dictamen de QA y hallazgos de `Ultron` mitigados, y (d) pregunta explícita: **"¿Autorizas proceder con la implementación de este paso?"**.
3. **`GATE_H3` (Cierre de Incremento y Siguiente Paso):**
   - Tras implementar y ejecutar QA Final / Chaos Review, el LÍDER presenta archivos tocados, pruebas realmente ejecutadas (nunca asumidas) y deuda técnica diferida, pidiendo autorización para cerrar el incremento o abrir el siguiente micro-paso.

---

## 6. Veredictos Oficiales de QA, Severidades y Circuit Breakers

### 6.1 Niveles de Severidad Unificados
- **`CRITICA`:** Error matemático/dimensional fundamental, pérdida o corrupción de datos/inventario, violación de autorización humana, exploit grave de Goodhart/*data leakage*, rotura de contratos API/DOM o premisa no computable. **Bloquea avance.**
- **`ALTA`:** Inestabilidad numérica severa, riesgo de duplicación/concurrencia, desalineación teoría↔pseudocódigo↔código, fallo OOD grave o falta de criterio de falsación. **Bloquea avance.**
- **`MEDIA`:** Ambigüedad menor de interfaz, caso borde secundario faltante o mejora estructural acotada. Permite `APPROVED_WITH_CONDITIONS`.
- **`BAJA`:** Estilo, claridad, refactorización cosmética o documentación complementaria. No bloquea; se registra en `deferred_backlog`.

### 6.2 Veredictos Oficiales
- `APPROVED`: Cumple criterios y no tiene hallazgos `CRITICA` ni `ALTA`. Pasa a `GATE_H2` o `GATE_H3`.
- `APPROVED_WITH_CONDITIONS`: Aprobado sujeto a condiciones `MEDIA`/`BAJA` verificables antes de cerrar DoD.
- `CHANGES_REQUESTED`: Devuelto al dueño exacto del defecto con lista accionable. Incrementa `qa_loops`.
- `REJECTED_REDESIGN`: Inviable en su forma actual; abre `SPIKE` o escala al usuario.

### 6.3 Circuit Breakers (Garantía de Terminación)
- `max_qa_loops = 2`
- `max_ultron_rounds_per_gate = 2`
- `max_chaos_loops = 2`
- `max_total_transitions_per_sprint = 18`
- **Acción al dispararse:** Detener el bucle inmediatamente, diagnosticar la raíz del bloqueo y escalar al usuario (`ESCALATE_TO_USER`) con **2–3 opciones concretas** (abrir Spike, reducir alcance o cambiar enfoque).

---

## 7. Jaula de Faraday para `Ultron`

`Ultron` aporta valor insustituible como operador minimax ($\max_\delta$), pero opera siempre bajo 4 candados gestionados por el **LÍDER** (y `IronMan` en sprints científicos):
1. **Sin autoridad de ejecución ni aprobación:** Nunca escribe código productivo, nunca aprueba ni bloquea unilateralmente el objetivo del usuario.
2. **Mandato de evidencia reproducible:** Todo hallazgo sin contraejemplo formal, traza lógica exacta o test mínimo reproducible se descarta automáticamente.
3. **Resolución asimétrica:** Hallazgos `CRITICA`/`ALTA` validados bloquean el gate para remediación; hallazgos `MEDIA`/`BAJA` o disrupciones arquitectónicas mayores pasan a `deferred_backlog` o a un `SPIKE` autorizado por el usuario.
4. **Traducción constructiva:** El LÍDER (con apoyo de `Matematico` si aplica) traduce los hallazgos de `Ultron` al usuario en términos claros de riesgo, impacto y mitigación, sin tono destructivo.
