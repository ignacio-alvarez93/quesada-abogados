# `06_ESTADO_ROADMAP_ECOSISTEMA.md` — FUENTE MAESTRA DE ESTADO TÉCNICO, ROADMAPS Y EVOLUCIÓN DEL ECOSISTEMA

**Proyecto:** Quesada Abogados CRM
**Naturaleza del Documento:** Fuente Maestra Consolidada 06 de 06 — **EXCLUSIVAMENTE INFORMATIVA Y NO NORMATIVA**
**Estado:** APROBADO POR DIRECCIÓN
**Trazabilidad:** Construido a partir del Registro Canónico Aprobado (`00_MASTER_INDEX.md`), la resolución `20261107_resolucion_fabric_v1_cierre_fcp_puesta_servicio_gobernada.md` para el estado formal de Fabric V1, la resolución `20261129_resolucion_fabric_work_order_factory_gemini_self_healing.md` para la ampliación post-FCP, la resolución `20261201_resolucion_fabric_wof_dogfood_self_healing_regresion.md` para dogfood y regresión recuperable, la adenda `20261208_FAB-005_ADENDA-01_KNOWLEDGE.md` para Knowledge y resiliencia de Fabric Core,, las resoluciones `20261212_resolucion_ARCH-006_motores_transversales_composicion.md` y `20261212_resolucion_FIN-001_financial_intelligence_engine.md` para motores transversales y FIN, y las fuentes informativas del proyecto: `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md` (secciones de estado, porcentajes y diagnóstico histórico), `fabricroadmap.txt`, `hojaruta_4semseptiembre.txt`, `30 mejorasQCC.txt`, `QCC_15_mejoras_futuras.txt` y `AMPLIACIONQCC.txt`.

---

## SECCIÓN I: ALCANCE Y NATURALEZA NO NORMATIVA

La presente Fuente Maestra posee un carácter **ESTRICTAMENTE INFORMATIVO, DIAGNÓSTICO Y DE HOJA DE RUTA**.

1. **Ausencia de Autoridad Normativa:** Este documento no crea autoridad normativa por sí mismo, no contiene decisiones vinculantes, no crea nuevos identificadores canónicos (`GOV`, `DEV`, `GIT`, `FAB`, `SEC`, `ARCH`, `DATA`, `UI`, `DOC`, `KNOW`, `OPS`, `WEB`, `QCC`, `SITE`, `TWIN`, `FIN`) ni altera ninguna de las 75 decisiones normativas aprobadas en el Registro Canónico (`00_MASTER_INDEX.md`).
2. **Propósito:** Consolidar el inventario de estado técnico, las métricas históricas de madurez, los diagnósticos de componentes, el estado histórico de programas de desarrollo (Fabric Closure Program), los roadmaps aún evolutivos (Universal Web Twin, catálogos de mejoras QCC) y las divergencias documentales detectadas entre la normativa histórica y la evolución del código.
3. **Interpretación:** Ninguna cifra, porcentaje, fase de roadmap o diagnóstico técnico contenido en esta Fuente Maestra puede interpretarse como una regla de arquitectura ni como una obligación de desarrollo.

---

## SECCIÓN II: ESTADO HISTÓRICO DOCUMENTADO DEL ERP

*(Fuente principal: `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md`)*

### 1. Métricas Globales de Madurez (Auditoría fechada el 9 de agosto de 2026)
Las siguientes cifras reflejan el diagnóstico técnico realizado en la auditoría formal del **9 de agosto de 2026** y no deben ser presentadas como cifras actuales dinámicas sin una nueva auditoría:

- **Avance funcional global del ERP:** ~81 %.
- **Madurez técnica global del backend y gobierno:** ~82 %.
- **Motor general de Expedientes:** ~90 % (con cobertura jurídica configurada de ~35–40 %).
- **Preparación arquitectónica para PostgreSQL / Supabase:** ~66 %.
- **Implementación efectiva realizada en PostgreSQL:** 0 %.

### 2. Desglose Histórico por Dominios Funcionales (9 de agosto de 2026)
- **Clientes (`005`):** ~82 % de madurez.
- **Sistema Documental (`011`, `014`):** ~87 % (Box Watcher, Bandeja de entrada, clasificación).
- **Motor documental semántico (20260801_resolucion_sistema_nomenclaturas_y_hoja_ruta.md):** técnicamente aprobado en la fuente histórica, operativamente aún en modo legacy y preparado para despliegue progresivo por familia/tipo/subtipo.
- **Económico y Cobros (`007`, `008`):** ~83 % (Hojas de encargo, conciliación bancaria).
- **Calendar (`20260809_gobierno_codigo`):** 100 % (cerrado funcionalmente como proyección temporal).
- **TASK (`20260809_gobierno_codigo`):** ~90 % (pendiente estructura `task_work_sessions`).
- **Notificaciones / DEHú:** ~89 % (outbox y conectores).
- **Plataforma Email:** ~88 % (sincronización Gmail/IONOS).
- **Reporting:** ~35 % (prioridad pospuesta tras la migración a PostgreSQL).
- **Knowledge (`015`):** 0 % (desarrollo previsto tras la estabilización central).

*Nota de desambiguación:* Los 6 Gates de transición a PostgreSQL/Supabase descritos en dicha resolución forman parte de la decisión normativa aprobada **`DATA-010`** (Fuente Maestra `02_ARQUITECTURA_ERP_DATOS.md`) y no se duplican aquí como roadmap opcional.

---

## SECCIÓN III: ESTADO Y EVOLUCIÓN DOCUMENTADA DE FABRIC / RUNNER

*(Fuentes: `fabricroadmap.txt`, `hojaruta_4semseptiembre.txt`)*

### 1. Estado Histórico Pre-FCP de la Herramienta Interna Fabric
- **Naturaleza:** instantánea histórica anterior al cierre formal de Fabric V1; no describe el estado vigente posterior a `FAB-003`.
- **Avance técnico acumulado histórico:** ~75–80 % de madurez técnica estimada en el documento de roadmap tras el cierre del bloque `FDB`.
- **Función operativa histórica:** Herramienta interna de desarrollo diseñada para la gestión automatizada de *worktrees*, ejecución de *Work Orders* y aislamiento de entornos.
- **Estado vigente:** consultar `FAB-003` / `20261107_resolucion_fabric_v1_cierre_fcp_puesta_servicio_gobernada.md` y la Sección V.1 de esta fuente maestra.

### 2. Registro de Congelaciones y Cierre de Módulos por Claude (Septiembre 2026)
- **Módulo Social Media V1:** Declarado cerrado y congelado formalmente por Claude en el commit `cabe90e` (`FORMAL_CLOSURE=CLOSED`).
- **Módulo State-Aware + Safe Recovery:** Declarado cerrado y congelado formalmente por Claude en el commit `2c0f73c` (`FORMAL_CLOSURE=CLOSED`).

### 3. Diagnóstico Técnico en Runner V2.0 y Plan Hardening V2.1
- **Diagnóstico del fallo en V2.0:** Detección del error `EXECUTOR_EXCEPTION` producido por la ausencia del archivo de control `git_before.txt` tras retornos exitosos del ejecutor Claude.
- **Hardening V2.1:**
  - Separación explícita entre los estados `WORK_SUCCESS` (ejecución técnica completada) y `EVIDENCE_COMPLETE` (verificación de pruebas sintéticas).
  - Implementación de un *ledger* persistente de eventos para prevenir falsos *timeouts* de ejecución.

---

## SECCIÓN IV: ESTADO Y EVOLUCIÓN DOCUMENTADA DE QCC / SITE ARCHITECTURE / AUTO TWIN

*(Fuentes: `QCC_15_mejoras_futuras.txt`, `30 mejorasQCC.txt`, `AMPLIACIONQCC.txt`, `20260905_resolucion_qcc_auto_twin_arquitectura_fidelidad_sincronizacion.md`)*

### 1. Evolución Histórica de Propuestas QCC
- **Catálogo de 15 Mejoras Futuras (25/08/2026):** Documento inicial de prospección funcional (`QCC_15_mejoras_futuras.txt`) que planteaba prioridades para Self-Healing, Contract Watcher y Geometry JIT.
- **Catálogo de 30 Mejoras QCC (Posterior a agosto de 2026):** Ampliación propuesta (`30 mejorasQCC.txt`) que registra capacidades del kernel ya consolidadas (301 tests de extensión pasando, 1998 tests de suite global) frente a capacidades en evaluación (marcadas con ⚪ NUEVO).
- **Visión Universal Web Twin (`AMPLIACIONQCC.txt`):** Documento de análisis que estima la capacidad de contexto de QCC al ~91–92 % funcional y ~97 % en potencia arquitectónica, diagnosticando el defecto de transición al entrar en nuevas pantallas en Mercurio EX02 (`X → acción → B provisional`).

### 2. Estado de Materialización de Réplicas LABS / TWIN (Instantánea Diagnóstica)
- **Mercurio (Extranjería):** EX01 (Golden Reference manual), EX00, EX02, EX03, EX04, EX10 en diversos grados de captura y sincronización de estados (`revision_id`).
- **Otras Sedes Operativas:** Pruebas de concepto y capturas en Red SARA, DEHú y Nacionalidad por Residencia.

*Aclaración:* El recuento concreto de pantallas o estados materializados en un momento dado es un dato diagnóstico de estado y no constituye una norma permanente.

---

## SECCIÓN V: ROADMAPS DOCUMENTADOS DEL ECOSISTEMA

*(Salvo el roadmap documental semántico procedente de la resolución aprobada `20260801_resolucion_sistema_nomenclaturas_y_hoja_ruta.md`, los demás roadmaps de esta sección constituyen planes de trabajo informativos y no decisiones normativas por sí mismos. La autoridad normativa del roadmap semántico se consolida en `DOC-004`, `DOC-005` y `OPS-004` de la Fuente Maestra 03.)*

### 1. Fabric Closure Program (FCP) — COMPLETADO / HISTÓRICO

El roadmap de 12 fases de Fabric ha sido ejecutado e integrado. La resolución `20261107_resolucion_fabric_v1_cierre_fcp_puesta_servicio_gobernada.md` (`FAB-003`) formaliza el cierre de `FCP-1…FCP-12`, el cierre de la campaña correctiva P0 y la puesta en servicio ampliada, progresiva y gobernada de Fabric Software Factory V1.

Estado de referencia al 7 de noviembre de 2026:

- `FCP-1` a `FCP-12`: **COMPLETADOS E INTEGRADOS**.
- P0: **CERRADO**.
- Baseline histórica: `develop` en `e7f27e02b9063f049717796899acf566e0af4efa`.
- Fabric V1: **OPERATIVA PARA USO GOBERNADO**.
- Etapa post-FCP: **OPERACIONALIZACIÓN / PRODUCTIVIDAD / AUTOMATIZACIÓN / REDUCCIÓN DE INTERVENCIÓN MANUAL**.

La numeración FCP se conserva como trazabilidad histórica. La evolución posterior no implica crear automáticamente `FCP-13`.

#### Evolución post-FCP — Work Order Factory (WOF) · AUTORIZADA EL 29/11/2026

La resolución `20261129_resolucion_fabric_work_order_factory_gemini_self_healing.md` (`FAB-004`) aprueba iniciar WOF, integrar Gemini y reforzar DAG/Self-Healing sin reabrir FCP/P0. **Autorización de desarrollo ≠ implementación o cierre acreditado.** La primera actuación ordenada es `FAB-WOF-00`, auditoría de capacidades en solo lectura sobre código y ejecuciones activas, con infraestructura estable y entorno aislado. Los carriles Knowledge, IT, Email y QCC/Mercurio deben continuar; WOF constituye el quinto carril, aislado y con promoción progresiva.

Nota de evolución (12/12/2026): la continuidad operativa permanece vigente; ARCH-006 congela temporalmente solo las nuevas evoluciones de Knowledge, IT y QCC, conforme a la actualización estratégica de esta sección.

| Fase | Entregable y gate principal |
|---|---|
| WOF-00 | Auditoría de baseline, contratos, DAG, recovery, router, ledger y recursos; reutilización, riesgos y superficies. |
| WOF-01 | Contrato/validación WO, estados, autorización, idempotencia y compatibilidad. |
| WOF-02 | Context JIT y recuperación trazable con minimización de datos. |
| WOF-03 | Adapter Gemini, benchmark, generación/revisión WO estructurada en sombra. |
| WOF-04 | Generación/validación DAG, ownership, dependencias y asignación gobernada. |
| WOF-05 | Ejecución y encadenamiento de WO autorizadas vía Fabric/Runner. |
| WOF-06 | Diagnóstico, clasificación, reanudación selectiva y WO-FIX con presupuesto. |
| WOF-07 | Memoria operativa, patrones validados, métricas y reutilización interproyecto. |
| WOF-08 | Pilotos, regresión, pruebas de fallos y concurrencia, compatibilidad, rollback y cierre formal. |

Planificación inicial ajustable tras WOF-00 sin alterar objetivos ni invariantes de `FAB-004`. No se afirma ejecución ni cierre de ninguna fase sin evidencia. Métricas contra baseline WOF-00: tiempo hasta WO ejecutable y cierre, intervenciones manuales, recuperaciones válidas, reejecuciones evitadas, éxito al primer intento, coste, throughput y regresiones. La fuente normativa y criterios de aceptación se consolidan en `01`, decisión `FAB-004`.

#### FAB-005 — Dogfood, Self-Healing y Regresión Recuperable · APROBADA EL 01/12/2026

Fuente: `20261201_resolucion_fabric_wof_dogfood_self_healing_regresion.md`. Se incorporan 18 casos (10 IT + 8 WOF) como requisitos obligatorios sujetos al triage, no como capacidades acreditadas. P0/P1 se refieren al backlog WOF, no a la campaña P0 histórica. Se preservan WOF-00…08, FAB-003 y FAB-004. La secuencia siguiente es la planificación aprobada en la resolución, no un estado vivo de Git.

Nota de evolución vigente (08/12/2026): los 18 casos y la secuencia siguiente corresponden a la resolución matriz de 01/12/2026. La Adenda 01 amplía el corpus de triage y certificación a 30 referencias; ver actualización complementaria más abajo. No se repiten regresiones acreditadas sin necesidad técnica.

Se mantiene la planificación por fases WOF-00…08 establecida en FAB-004. Los DAG siguientes son agrupaciones de ejecución, no una arquitectura alternativa ni una declaración de cierre de fases.

1. **DAG-03, lote 1:** terminar la regresión y consolidación en curso, revisar evidencias y preparar la integración gobernada. No ampliar su alcance por este backlog. El último HEAD conocido al preparar el backlog era `8c48c881edafccca6f0f44cbf1cbd7cbf0b46cba`; nueve suites WOF y Director aceptados, tres suites nativas pendientes de resultado. Este dato es histórico, no una certificación actual.
2. **WOF-05C:** completar la integración end-to-end de los nueve motores. Sus gates deberán preservar el aislamiento de aceptación, separación entre preview, autorización y ejecución, y evidencia nativa. No activar Gemini real sin configuración, política, presupuesto y benchmark autorizados.
3. **FAB-WOF-06-IT-DOGFOOD-TRIAGE:** auditoría de solo lectura, ampliada a los 18 casos, antes de implementar DAG-04. Por caso: referencia de evidencia, causa acreditada o hipótesis, contrato, módulo, tests existentes, clasificación REUSE / EXTEND / MISSING / OUT_OF_SCOPE, ownership, dependencias, riesgo, aceptación y propuesta de coste. No modificar código ni otros carriles durante el diagnóstico. Revalidar baseline real; no repetir íntegramente WOF-00 sin necesidad.
4. **DAG-04:** Advanced Self-Healing y recuperación, en los bloques de la sección 4, sujetos al resultado del triage y a WO autorizadas.
5. **DAG-05:** WOF-07/08, memoria operativa, métricas, encadenamiento de cierre, benchmark de Gemini en sombra, corpus de los 18 casos, pilotos aislados, regresión y certificación final.

##### Programa DAG-04 — Advanced Self-Healing

| Bloque | Objetivo | Entregable y gate |
|---|---|---|
| DAG-04A · Evidence & Acceptance | Identidad, verdict, correlación, checkpoints y gates | Recibos verificables, resultados contradictorios no certificables, aceptación local y conjunta diferenciadas. Incluye identidad LF/CRLF y recuperación de producto cuando proceda. |
| DAG-04B · Operational Intelligence | Preflight, compatibilidad, ownership, inventario y observabilidad | Diagnóstico accionable bajo identidad real del worker; inventario con cobertura, frescura y conflictos; compatibilidad previa y capacidad gobernada. |
| DAG-04C · Recovery & WO-FIX | Clasificación, recuperación determinista, fallback, WO-FIX y reanudación | Recuperación selectiva con presupuestos, reconciliación de estados, invalidación de evidencia afectada y tests de regresión; escalado de riesgos o incertidumbre. |
| DAG-04D · Regression Recovery | Aislamiento, contención, recuperación de pruebas y cierre reutilizable | Recibos por suite, diagnóstico de test bloqueado, contención acreditada, cero llamadas reales en regresión offline y recuperación idempotente. |

A y B podrán desarrollarse en paralelo solo si el triage acredita ownership y contratos desacoplados. C y D consumirán contratos ya integrados o explícitamente fijados, con dependencias reales satisfechas. Una arista de DAG no transfiere automáticamente código entre worktrees. Se definirá un gate conjunto obligatorio sobre un árbol combinado; no se declarará cerrado DAG-04 con pruebas obligatorias pendientes.

El corpus íntegro, las reglas de recuperación y aceptación, las referencias a informes con hashes, las métricas y los límites de autorización están en `01` / `FAB-005`. No se acredita promoción IT ni cierre actual de DAG-03. No se declaran avances de fase ni potencia global sin auditoría.

#### FAB-005 · Adenda 01 — Dogfood Knowledge y resiliencia operativa de Fabric Core · APROBADA EL 08/12/2026

Fuente: `20261208_FAB-005_ADENDA-01_KNOWLEDGE.md`. Corpus vigente: 30 referencias (10 IT + 8 WOF + 12 Knowledge; 15 P0 y 15 P1 relativos al programa). Conserva WOF-00…08 y DAG-04A/B/C/D y DAG-05. Fabric Core aporta las capacidades transversales; WOF consume y coordina. Las correspondencias preliminares requieren triage; no se presume que los casos sean defectos independientes ni que falten todas las capacidades.

##### Continuidad y prioridades

1. Continuar el cierre de WOF-SELF-01: revisar evidencias de la ejecución que reporta 166 tests y checkpoint `e52876359a175c6e9129600df38443723c7d56c6`; piloto de procedencia con Git real y validación de pins. No declarar certificación antes de los gates.
2. Triage incremental de las 12 referencias; reutilizar el inventario existente. Identificar carencias concretas en reconciliación de estados, recuperación y aceptación (DAG-04A/C).
3. Priorizar ownership y recuperación de worktrees, cuotas, heartbeats y timeouts en los contratos existentes de DAG-04B/C, según riesgos y dependencias acreditados.
4. Continuar D2B (perfiles de ejecución y piloto real), D3 (recuperación nativa e integración) y D4 (certificación), incorporando las observaciones pendientes de D2A y los casos del informe. Integrar gestión de recursos y almacenamiento donde corresponda sin duplicar Resource/Quota.
5. Completar las capacidades pendientes de C, D y DAG-05; conservar los gates conjuntos de FAB-005 y las condiciones de activación. No aplazar indefinidamente la puesta en servicio ni declarar que la adenda acredita implementación.

El dato de aproximadamente 4 GB libres procede de diagnósticos recogidos en el informe y no acredita el espacio disponible actual. Antes de nuevas operaciones intensivas de disco, comprobar espacio e inventariar de solo lectura worktrees, artefactos y evidencias. Si no existe margen suficiente, bloquear la operación afectada y escalar una propuesta de retención/archivado autorizada. No borrar candidatos, evidencias ni worktrees por esta adenda.

##### Gobierno y certificación

Se preservan la separación de carriles, controlador estable, historial inmutable, autoridad de Dirección, scopes, presupuestos, ownership, contención, política de proveedores y aceptación independiente. No se autoriza merge, push, activación, cambios globales de Git, limpieza destructiva, modificación de carriles activos ni WO productiva por la mera aprobación de esta adenda.

No se repiten regresiones completas ya acreditadas sin necesidad técnica: se verifica identidad, dependencias, entorno y vigencia; se conservan solo recibos reutilizables y se ejecutan los controles afectados y gates conjuntos que procedan. Cada defecto real de código requiere WO-FIX gobernada; incidencias de entorno admiten recuperación determinista limitada. No se relajan oráculos ni se transforma retrospectivamente FAILED/BLOCKED en SUCCESS.

DAG-05 incorpora los 30 casos de referencia al corpus de validación mediante fixtures sanitizadas, trazabilidad caso→contrato→prueba→resultado, pilotos en aislamiento y regresiones aplicables. Registrar métricas con denominadores: tiempo activo y espera, recuperaciones, intervención manual, regresiones evitadas, bloqueos injustificados, contención, throughput, ocupación de disco y cuota de suscripción. Distinguir consumo de cuota de cargos adicionales facturados. No fijar porcentajes de capacidad sin baseline acreditada.

El detalle íntegro de los 12 requisitos adicionales, el informe Knowledge R6 con su hash y los límites de evidencia se conservan en `01` / `FAB-005` / Adenda 01. No constituye certificación del estado vivo ni autorización operativa.

#### Evolución estratégica — ARCH-006 y FIN-001 (emisión 12/12/2026)

Fuentes: `20261212_resolucion_ARCH-006_motores_transversales_composicion.md` y `20261212_resolucion_FIN-001_financial_intelligence_engine.md`; autoridad normativa consolidada en `02`, referencias de gobierno en `01`. Fabric Core gobierna el desarrollo; las aplicaciones y tecnologías compuestas conservan sus autoridades y no dependen necesariamente de su runtime de desarrollo. Catálogo abierto de once motores (Fabric Core + diez especializados), no declaración de implementación.

**Prioridades vigentes tras ratificación:**

Se mantiene el cierre de WOF como prioridad tecnológica. Conforme a la decisión operativa de Dirección expresada el 12/12/2026, se congela temporalmente el nuevo desarrollo de Knowledge, IT y QCC hasta disponer del nuevo Fabric en condiciones de uso gobernado. Esta pausa se limita a nuevas evoluciones y no deroga la continuidad operativa de FAB-004: no ordena detener servicios, ejecuciones ya autorizadas, ni alterar datos o contratos. Cualquier incidencia operativa crítica seguirá el régimen vigente.

Se establece FIN como primer candidato nuevo para un carril independiente, conforme a su resolución específica FIN-001. No modificará Fabric Core ni los carriles congelados. La selección de Claude, Codex u otro proveedor y las autorizaciones de shell, presupuesto y recursos pertenecen a cada WO y no se convierten en reglas permanentes.

BI se fija como objetivo estratégico previo al lanzamiento de AETERRA: deberá integrar un conjunto suficiente de capacidades acreditadas para evaluar oportunidades, costes, demanda, riesgos y viabilidad. No es requisito que los diez motores especializados estén completamente desarrollados para construir un BI incremental. PIE y las ampliaciones de integración de PR se evaluarán tras el cierre y auditoría de WOF; no se autorizan aquí.

Tras ratificación de esta resolución y ARCH-006, FIN-00 será el primer trabajo autorizado en cuanto a objetivo y alcance de auditoría. Se preparará una WO provider-neutral para Fabric estable, preferentemente ejecutada por Codex mientras se renueva la cuota de Claude, con identidad de baseline, alcance y permisos explícitos. El resultado deberá identificar componentes reutilizables, propuesta de contratos, plan de fases y criterios de aceptación; no modificará código productivo.

FIN dispondrá de un carril independiente con ownership y recursos verificados, sin cambios en Fabric Core ni en Knowledge, IT o QCC durante su congelación de desarrollo. No se usará un candidato WOF no promovido como controlador. El desarrollo de FIN no deberá retrasar el cierre WOF ni ocupar recursos imprescindibles para su certificación.

La selección del proveedor no concede permisos adicionales. Si el adaptador Codex requiere shell, se comprobará el contrato efectivo y se solicitará autorización acotada para esa WO antes de cualquier ejecución. No se habilitará una shell global ni se eludirán los guards. Los cambios de implementación después de FIN-00 requerirán sus respectivas WO y scopes autorizados. No se autorizan merge, push o activación productiva por esta resolución.

##### Programa FIN (plan inicial; sujeto a FIN-00)

| Fase propuesta | Alcance y gate |
|---|---|
| FIN-00 · Capability Audit | Inspección real de repositorios, servicios económicos, conciliación, persistencia, contratos, tests y reporting reutilizable. Clasificación REUSE / EXTEND / MISSING / OUT_OF_SCOPE; ownership, baseline Git, dependencias y WO propuestas. Solo lectura sobre código y datos de producción. |
| FIN-01 · Foundation | Contratos mínimos y tipos monetarios, periodos, hechos, supuestos, escenarios, procedencia y errores; pruebas deterministas. |
| FIN-02 · Treasury & Unit Economics | Caja, ingresos, costes, márgenes y equilibrio; comparación con casos de referencia calculados independientemente. |
| FIN-03 · Forecast & Scenario | Proyecciones temporales, presupuestos, desviaciones, sensibilidad y escenarios reproducibles. |
| FIN-04 · Debt & Risk | Calendarios de deuda, servicio financiero, riesgo y umbrales; simulación sin contratar ni mover dinero. |
| FIN-05 · Adapters & Group View | Adaptadores autorizados, lectura, normalización, aislamiento y vista analítica por sociedad; integración incremental según fuentes disponibles. |
| FIN-06 · BI Contract & AETERRA Pilot | Contrato de consumo de BI y caso de viabilidad AETERRA sobre datos sintéticos o expresamente autorizados. Regresión conjunta y auditoría. |
| FIN-07 · Closure | Validación integral del alcance implementado, seguridad, documentación, evidencias, revisión y promoción gobernada. |

La numeración de fases es orientativa; el DAG real y los límites de cada WO se decidirán tras FIN-00. No se afirma que todas las capacidades requieran código nuevo ni se autorizan refactorizaciones generales. El ID normativo FIN-001 es distinto de la fase técnica FIN-01.

No se acredita avance técnico, activación productiva o autorización de operaciones financieras. El marco no presupone pertenencia societaria de Quesada Abogados a Global Moviliti Group.


### 2. Universal Web Twin Program (UWT)

`AMPLIACIONQCC.txt` documenta un programa UWT estructurado en 12 fases (`UWT-1` a `UWT-12`) para extender QCC + AUTO TWIN desde la identificación de contexto y captura estructural hasta la exploración, sincronización, validación y certificación multi-site.

Los documentos de trabajo posteriores muestran que la nomenclatura interna y las subfases operativas han evolucionado durante la ejecución —por ejemplo, aparecen subdivisiones como `UWT-7A1`, `UWT-7A2` y trabajos de integración asociados—. Por ese motivo esta Fuente Maestra **no congela como canónico un título exacto para cada UWT-1..12**.

Los ejes técnicos documentados del programa incluyen, entre otros:

- intención de rama y aislamiento de contexto;
- captura DOM, sanitización y arquitectura estructural;
- captura visual/CSS y geometría;
- modelado semántico y contratos;
- materialización del TWIN local;
- construcción y aprendizaje del grafo de estados/transiciones;
- detección de mutaciones y diferencias;
- sincronización REAL ↔ TWIN;
- validación automatizada;
- exploración gobernada;
- robustez de selectores y self-healing;
- certificación y promoción multi-site.

La numeración concreta de subfases y su estado de ejecución debe consultarse en el documento operativo vigente de UWT y no interpretarse como arquitectura normativa.


### 3. Despliegue progresivo del motor documental semántico — ROADMAP APROBADO

La resolución `20260801_resolucion_sistema_nomenclaturas_y_hoja_ruta.md` fija la secuencia: proteger Reagrupación Familiar y No Lucrativa → completar familia Residencia → configurar Reagrupación Familiar inicial → configurar No Lucrativa → incorporar nuevos expedientes → activar diagnóstico semántico en piloto → activar eventos Box → retomar Notificaciones → integrar Calendar y CAA.

La autoridad normativa y los invariantes se conservan en `DOC-004`, `DOC-005` y `OPS-004`. Esta Fuente Maestra 06 conserva únicamente su proyección de estado y roadmap.

### 4. Hoja de Ruta Operativa Coyuntural
Plan de trabajo coyuntural para la 4ª semana de septiembre de 2026 (`hojaruta_4semseptiembre.txt`):
- Subsanación de errores en Runner V2.0.
- Desacoplamiento de Worktrees por carril de ejecución.
- Suite de tests sintéticos para el Centro de Actividades Administrativas (CAA).

---

## SECCIÓN VI: DIVERGENCIAS ENTRE NORMATIVA HISTÓRICA Y REALIDAD TÉCNICA POSTERIOR

Las siguientes divergencias son **informativas**. No modifican por sí mismas las decisiones canónicas vigentes.

1. **Fabric multiprovider / multiworker — FORMALIZADO**
   - La evolución queda formalizada por `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md` mediante `GOV-002`, `GIT-003` y `FAB-002`.
   - `GOV-001`, `GIT-002` y `FAB-001` conservan trazabilidad histórica con sus estados modificados correspondientes.

2. **Knowledge nativo — FORMALIZADO**
   - La evolución queda formalizada por `20261005_resolucion_knowledge_nativo_y_gobierno_de_conocimiento.md` mediante `KNOW-003`.
   - `KNOW-001` pasa a MODIFICADA; `KNOW-002` permanece VIGENTE.
   - NotebookLM queda como herramienta externa auxiliar y no como repositorio canónico ni dependencia operativa de Knowledge.

3. **QCC V2 / Teaching Mode / augmentación DOM — FORMALIZADO**
   - La evolución queda formalizada por `20261005_resolucion_qcc_v2_augmentacion_dom_teaching_mode.md` mediante `QCC-004` y `QCC-005`.
   - `QCC-003` permanece vigente para QCC V1.
   - QCC V2 queda limitado a augmentación controlada, reversible, idempotente y fail-open, con políticas por sitio, kill switch, separación del runtime y Teaching Mode basado en candidatos sujetos a validación.

4. **Runtime local TWIN gobernado — FORMALIZADO**
   - La separación entre observación REAL y runtime local TWIN/preproducción queda formalizada por `20261005_resolucion_runtime_twin_gobernado_preproduccion.md` mediante `TWIN-006`.
   - El TWIN local se ejecuta mediante SeleniumBase gobernado; Chrome personal puede seguir siendo superficie humana y, cuando proceda, fuente de observación autorizada mediante QCC.
   - El aislamiento de sesión/runtime no debe degradar la fidelidad funcional ni eliminar información necesaria para reproducir estados y transiciones.

5. **Sistema documental Box — FORMALIZADO**
   - La divergencia `011 ↔ 016` queda resuelta por `20261005_resolucion_box_copia_bidireccional_controlada.md` mediante `DOC-003`.
   - `DOC-001` pasa a MODIFICADA PARCIALMENTE; se permiten copias nuevas controladas y trazables ERP ↔ Box.
   - Delete, move, rename, sobrescritura silenciosa y reorganización siguen prohibidos por defecto.
   - Watchdog/Listener pasivo, Event Ledger, estabilidad de archivos y reconciliación periódica quedan incorporados como objetivo funcional del sistema documental.

6. **Motor documental semántico y nomenclaturas — FORMALIZADO**
   - La resolución `20260801_resolucion_sistema_nomenclaturas_y_hoja_ruta.md` queda consolidada mediante `DOC-004`, `DOC-005` y `OPS-004`.
   - El sistema semántico se añade como capa compatible sobre tipos/subtipos existentes, sin reutilizar IDs ni sustituir formularios, mappers, snapshots o presentación asistida.
   - La transición se realiza en sombra y por elegibilidad explícita, con legacy como comportamiento predeterminado hasta validación.
   - Trazabilidad conserva eventos procesales; el motor documental produce eventos documentales; Notificaciones, Calendar y CAA consumen esos eventos según política.

7. **Flujo Circular del Cliente V2 y Lead omnicanal — FORMALIZADO**
   - Formalizado por `20261007_resolucion_flujo_circular_cliente_v2_y_gobierno_omnicanal_leads.md` mediante `KNOW-004`, `OPS-005` y `OPS-006`.
   - `KNOW-001` queda ampliada; `OPS-001` complementada; `OPS-002` pasa a MODIFICADA PARCIALMENTE.
   - CRM Quesada Abogados es autoridad canónica del Lead; HubSpot, WhatsApp, email, redes sociales, web, partners y otras superficies son canales, fuentes o integraciones.
   - `QUALIFIED` representa consulta pagada pero no es obligatoria; `OPEN → CONVERTED` queda autorizado.
   - La aprobación normativa no presume implementado ni cerrado el dominio Lead.

8. **Modelo integral obligatorio para automatizaciones administrativas — FORMALIZADO**
   - Formalizado por `20261010_resolucion_modelo_integral_automatizaciones_administrativas.md` mediante `ARCH-005`, `WEB-005`, `SITE-004` y `TWIN-007`.
   - Cada procedimiento debe converger sobre un `ProcedureContract` y coordinar superficie/formulario oficial, formulario/datos CRM y automatización de sede.
   - Discovery y Site Architecture aportan evidencia y reconciliación; no sustituyen el contrato del procedimiento.
   - AUTO TWIN permanece como infraestructura horizontal de preproducción/certificación progresiva y puede estar parcial durante el desarrollo, sin que ello convierta automáticamente la capacidad en certificada.
   - Se formalizan dos carriles paralelos —QCC/AUTO TWIN y capacidad operativa CRM— bajo Work Orders/worktrees desacoplados.
   - La aprobación normativa no presume que procedimientos concretos estén ya cerrados ni certificados.

9. **Panel QCC obligatorio de contexto operativo y aportación documental asistida — FORMALIZADO**
   - Formalizado por `20261010_resolucion_panel_qcc_obligatorio_contexto_operativo_automatizaciones_administrativas.md` mediante `DOC-006`, `WEB-006` y `QCC-006`.
   - Toda automatización administrativa lanzada desde CRM mediante QCC debe proyectar cliente, expediente, subexpediente y documentación target.
   - `Target Presentation Folder` representa la selección documental de la actuación concreta; QCC la proyecta, pero no se convierte en autoridad documental.
   - Cada documento target debe ofrecer `COPIAR RUTA`.
   - En la fase actual, la aportación efectiva de archivos a la sede permanece manual y bajo supervisión humana.
   - El mismo `QccPresentationContext` debe poder acompañar posteriormente ejecución REAL y TWIN sin crear fuentes de verdad paralelas.
   - La aprobación normativa no presume implementado todavía el Panel QCC ni automatizada la carga documental.

10. **Dirección Técnica eficiente, resolutiva y no divagante — FORMALIZADO**
   - Formalizado por `20261012_resolucion_direccion_tecnica_eficiente_resolutiva_no_divagante_chatgpt.md` mediante `GOV-003`.
   - ChatGPT debe orientar la Dirección Técnica a trabajo correcto, probado e integrable terminado por unidad de tiempo e intervención humana.
   - Se obliga a evitar divagaciones, repetición de contexto conocido, confirmaciones superfluas y trabajo manual evitable, manteniendo profundidad cuando exista riesgo material.
   - Se incorpora el principio de Context JIT: recuperar el contexto necesario para la tarea activa en lugar de volcar indiscriminadamente todo el corpus.
   - Work Orders, coordinación con proveedores y comunicación de estado deberán priorizar ejecución, validación, evidencia y cierre.
   - La resolución no amplía la autonomía arquitectónica de ChatGPT ni modifica la autoridad final de Dirección Humana.




11. **Fabric V1 y ampliación post-FCP WOF/Gemini/DAG/Self-Healing — FORMALIZADOS**
   - `FAB-003` mantiene el cierre FCP-1…12/P0 y el servicio gobernado. `FAB-004` (`20261129_resolucion_fabric_work_order_factory_gemini_self_healing.md`) autoriza la ampliación; no presume ejecutadas sus fases, ni integrado Gemini, ni acreditada la recuperación general.
   - Primera actuación `FAB-WOF-00`; preservar continuidad y aislamiento de carriles.

12. **Dogfood IT/WOF y regresión recuperable — FORMALIZADOS**
   - `FAB-005` desarrolla `FAB-004` con 18 requisitos y secuencia DAG-03 → WOF-05C → triage → DAG-04 → DAG-05. Las fases WOF-00…08 se mantienen; no se presume cierre de ninguna fase.
   - Los informes originales se referencian en `01`; su evidencia primaria no ha sido revalidada aquí. Aceptación y promoción requieren gates propios.

13. **Dogfood Knowledge y resiliencia Fabric Core — FORMALIZADOS COMO ADENDA 01 DE FAB-005**
   - `20261208_FAB-005_ADENDA-01_KNOWLEDGE.md` amplía el corpus inicial a 30 referencias, conserva fases y gates; triage incremental y certificación DAG-05. No se presume implementación ni se autoriza ejecución, promoción o eliminación de recursos.

14. **Motores transversales y FIN — FORMALIZADOS tras ratificación conjunta**
    - `ARCH-006` y `FIN-001`: marco componible, FIN-00 como auditoría inicial; WOF mantiene prioridad, pausa de nuevas evoluciones Knowledge/IT/QCC sin detener operación autorizada. No se presume implementación ni aprobación de otros motores.

---

## SECCIÓN VII: MATERIAS CANDIDATAS A FUTURA RESOLUCIÓN FORMAL

Esta relación es **no normativa**. Identifica materias cuya realidad técnica o decisión de producto ha evolucionado y que deberían auditarse antes de dictar, en su caso, una resolución posterior:

1. **Cutover PostgreSQL/Supabase:** cuando los Gates de `DATA-010` estén acreditados, una resolución de puesta en producción podrá fijar baseline final, estrategia de migración, rollback, seguridad y fecha de autoridad de la nueva persistencia.

No se propone resolución nueva para una materia únicamente porque exista un roadmap o una idea; debe existir una decisión funcional/arquitectónica real que necesite autoridad y trazabilidad.

---

## SECCIÓN VIII: ELEMENTOS EXPLÍCITAMENTE NO CONVERTIDOS EN NORMA

En aplicación del Protocolo `000`, permanecen expresamente fuera del rango normativo:

- porcentajes de avance, potencia o madurez técnica, aunque se documenten históricamente;
- recuentos de tests, revisiones, pantallas, estados materializados o commits de trabajo;
- bugs, diagnósticos y planes coyunturales de hardening;
- fases y subfases FCP/UWT mientras solo pertenezcan a roadmap o ejecución;
- capacidades marcadas como propuestas futuras en `30 mejorasQCC.txt`, salvo aquellas formalizadas posteriormente por resolución aprobada;
- estimaciones temporales o de esfuerzo;
- la elección efectiva de Claude, Codex u otro proveedor en una ejecución concreta;
- estados de módulos o sedes que puedan cambiar con nuevas implementaciones;
- propuestas de futuras resoluciones contenidas en esta Fuente Maestra;
- cualquier evolución operativa descrita en la Sección VI que todavía carezca de una resolución posterior aprobada.

---

> ESTADO: 06_ESTADO_ROADMAP_ECOSISTEMA — APROBADO POR DIRECCIÓN
