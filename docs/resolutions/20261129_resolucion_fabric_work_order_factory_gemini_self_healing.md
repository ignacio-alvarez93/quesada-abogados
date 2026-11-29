# RESOLUCIÓN DE DIRECCIÓN · AMPLIACIÓN DE FABRIC SOFTWARE FACTORY

**Proyecto:** Quesada Abogados / Global Moviliti Group (denominación prevista del grupo)
**Fecha:** 29 de noviembre de 2026
**Programa:** Work Order Factory (WOF) · Gemini · DAG · Self-Healing
**Estado:** APROBADA POR DIRECCIÓN (ratificación expresa del 29/11/2026).
**Identificador canónico:** `FAB-004`
**Naturaleza:** Evolución post-FCP de Fabric; no reapertura del FCP ni sustitución de su arquitectura.

## 1. Objeto y fundamento

Se dispone iniciar la ampliación de Fabric Software Factory para automatizar progresivamente la generación, validación, ejecución, recuperación y encadenamiento de Work Orders (WO), incorporar Google Gemini como tercer proveedor de IA y reforzar las capacidades DAG y Self-Healing existentes.

La ampliación desarrolla las decisiones GOV-001/002/003, FAB-001/002/003, GIT-001/003, DEV-002/003/004 y SEC-001. Se preserva el cierre de FCP-1…FCP-12 y P0 reconocido por la resolución de 7 de noviembre de 2026. No se duplicarán los motores ya materializados: en particular FCP-5 (Pipeline/DAG), FCP-6 (Failure/Retry Intelligence), FCP-7 (Provider Router), FCP-8 (Validation & Evidence), FCP-9 (Scheduler), FCP-10 (Resource/Quota), FCP-11 (Control Plane) y FCP-12 (Self-Dogfood), ni el resto de infraestructura reutilizable.

**Objetivo rector:** maximizar trabajo correcto, probado e integrable por unidad de tiempo, coste e intervención humana, convirtiendo Fabric en infraestructura tecnológica reutilizable para Quesada Abogados y las futuras factorías del grupo.

## 2. Continuidad operativa y paralelización

No se interrumpirán ni subordinarán a la finalización de WOF los siguientes carriles activos:

| Carril | Alcance |
|---|---|
| 1. Knowledge | Desarrollo de la plataforma de conocimiento. |
| 2. IT | Desarrollo de Trend Intelligence. |
| 3. Email | Desarrollo de comunicaciones y correo del CRM. |
| 4. QCC / Mercurio | Automatizaciones administrativas gobernadas, respetando HUMAN_ONLY. |
| 5. Fabric / WOF | Ampliación transversal de la infraestructura de desarrollo. |

El quinto carril utilizará Fabric estable para su propio desarrollo, con rama feature/*, worktree, ownership, entorno de pruebas y estado operativo aislados. Las ejecuciones existentes conservarán su versión y contratos compatibles; no se actualizarán procesos en curso ni se compartirán colas o recursos mutables incompatibles. El scheduler y el gestor de recursos deberán proteger la continuidad de los cuatro carriles, ajustar concurrencia a capacidad real y evitar inanición de trabajos.

La nueva capacidad se activará progresivamente mediante pruebas aisladas, modo sombra, pilotos y promoción gobernada; deberá existir mecanismo de desactivación y retorno a la versión estable. Los conflictos de ownership se resolverán antes de ejecutar. La continuidad no exime de detener individualmente una ejecución insegura.

## 3. Work Order Factory

Se establece WOF como capacidad interna de Fabric, no como orquestador alternativo. Debe transformar objetivos y fallos en WO compatibles con el contrato existente, sin asumir autoridad arquitectónica.

El flujo objetivo será:

**OBJETIVO AUTORIZADO → CONTEXT JIT → PLAN → WO / DAG → VALIDACIÓN → FABRIC / RUNNER → TESTS → EVIDENCIA → RECUPERACIÓN O CIERRE → CONTINUACIÓN.**

WOF deberá recuperar contexto del Git real, resoluciones vigentes, contratos, tests, evidencias e historial; distinguir hechos de hipótesis; detectar ambigüedades, dependencias, superficies y ownership; generar WO provider-neutral con alcance, invariantes, prohibiciones, pruebas, aceptación, evidencia y política Git; y entregar únicamente planes válidos y autorizados a Fabric. Cada WO deberá ser identificable, versionada, trazable a su objetivo y baseline, con deduplicación y envío idempotente. Si cambia materialmente el alcance, el plan o la autorización, deberá revalidarse antes de ejecutar.

La generación de borradores no equivale a aprobación. La ejecución automática solo procederá dentro de una autorización explícita o política previamente aprobada. Se reutilizarán los contratos, validadores y servicios existentes antes de crear componentes nuevos.

## 4. Integración de Google Gemini

Se incorpora Gemini como tercer proveedor, complementario a Claude y Codex, preferentemente mediante API para tareas de inferencia estructurada. Su integración deberá respetar el Provider Router y los contratos provider-neutral existentes, sin imponer dependencias de Google al núcleo de Fabric.

Funciones iniciales: generación y revisión de WO, planificación DAG, análisis de dependencias, diagnóstico de causas raíz, propuesta de estrategias de recuperación y revisión técnica independiente cuando resulte útil. La ejecución de código seguirá asignándose al proveedor adecuado mediante Fabric/Runner.

Se seleccionarán modelos y niveles de razonamiento mediante benchmark sobre WO y fallos históricos representativos, verificando disponibilidad, compatibilidad, calidad, latencia y coste. Se exigirán configuración externa de credenciales, minimización y redacción de datos sensibles, outputs estructurados validados, límites de contexto y consumo, timeouts, fallback y registro por proveedor/modelo. No se fija todavía una versión concreta del modelo, tarifa ni cuota de producción; quedarán sujetas a verificación y aprobación operativa.

No se utilizarán varios proveedores para cada tarea por defecto: el router seleccionará el más adecuado y recurrirá a contraste independiente según riesgo, complejidad y coste.

## 5. DAG como mecanismo preferente de campañas

Los desarrollos complejos y multiphase deberán expresarse preferentemente como DAG de WO cuando existan dependencias o paralelismo útil; una tarea simple no requiere un DAG artificial.

Se ampliará el motor DAG existente para consumir planes validados de WOF, verificar aciclicidad, dependencias, recursos, ownership y contratos; paralelizar nodos desacoplados; bloquear descendientes de nodos fallidos; y continuar desde checkpoints verificables sin repetir nodos aprobados cuya evidencia siga siendo válida. Toda modificación de baseline, inputs o contratos deberá invalidar únicamente la evidencia afectada y recalcular las dependencias pertinentes.

La recuperación, reanudación e integración deberán ser idempotentes, auditables y compatibles con las políticas de promoción. Un DAG no se declara cerrado hasta que sus nodos obligatorios y validaciones de integración hayan superado sus gates.

## 6. Ampliación de Self-Healing y autorrecuperación

Se evolucionará Failure/Retry Intelligence y Safe Recovery, sin crear un sistema de recuperación competidor. El flujo será: DETECTAR → DIAGNOSTICAR → CLASIFICAR → RECUPERAR/CORREGIR → VALIDAR → REGISTRAR → REANUDAR O ESCALAR.

| Fallo | Actuación |
|---|---|
| Transitorio, timeout o proveedor no disponible | Retry acotado, backoff, recuperación o fallback gobernado. |
| Runner, entorno o evidencia incompleta | Reconciliar estado, preservar trabajo válido y repetir solo comprobaciones necesarias. |
| Compilación o regresión funcional | Diagnóstico y WO-FIX vinculada al nodo original, con alcance heredado y tests. |
| Conflicto de ownership o integración | Bloquear las superficies afectadas y reconciliar únicamente mediante política autorizada. |
| Incumplimiento contractual, ambigüedad funcional, secretos o riesgo elevado | Escalar a Dirección; no ampliar permisos ni alcance. |

Las reglas deterministas tendrán prioridad sobre inferencia de IA para fallos conocidos. Gemini y otros proveedores se utilizarán cuando aporten valor al diagnóstico. WOF generará WO-FIX cuando exista una necesidad real de modificar código. Se conservará trazabilidad padre/hijo, baseline, intentos y evidencias.

Se establecerán presupuestos máximos de intentos, tiempo y coste por WO y campaña, detección de bucles y circuit breaker. Se prohíbe reiniciar campañas completas por defecto, descartar cambios válidos, debilitar tests, fabricar evidencias, modificar reglas de aceptación o conceder permisos adicionales para aparentar recuperación. El fallo persistente o no clasificable se elevará con evidencia y próximos pasos.

## 7. Memoria operativa, reutilización y futuras factorías

Se ampliará la memoria operativa existente: objetivo → WO → DAG/nodo → intento → proveedor → Runner/worktree → diff/tests/evidencia → diagnóstico/recuperación → commit/promoción/cierre. Las soluciones validadas podrán reutilizarse como patrones de recuperación versionados; ninguna sugerencia de IA adquirirá autoridad normativa automáticamente.

Fabric deberá separar el núcleo común de orquestación (WO, DAG, routing, workers, recursos, evidencia, recuperación, observabilidad y políticas) de los adapters y contratos de cada dominio. Se evitarán dependencias del núcleo respecto al CRM jurídico, rutas locales personales, un proveedor específico o datos de una empresa.

Esta capacidad deberá ser reutilizable por futuras factorías de escritos jurídicos, reporting, publicaciones, conocimiento, inteligencia de mercado y desarrollo tecnológico del grupo. La creación de factorías especializadas no implica clonar Fabric ni sustituir sus contratos por defecto. Cada dominio conservará sus reglas, datos, permisos, supervisión humana y criterios de aceptación. Se exigirá aislamiento por proyecto y organización antes de prestar servicios a terceros.

La titularidad del software, comercialización externa y eventual sociedad tecnológica del grupo se regirán por decisiones posteriores; esta resolución no constituye una sociedad ni autoriza acceso cruzado a datos empresariales.

## 8. Programa de ejecución WOF

| Fase | Entregable y gate principal |
|---|---|
| WOF-00 | Auditoría de baseline, contratos, DAG, recovery, router, ledger y recursos. Inventario de reutilización, riesgos y superficies. |
| WOF-01 | Contrato y validación de WO; estados, autorización, idempotencia y compatibilidad con WO existentes. |
| WOF-02 | Context JIT y recuperación trazable de información, con minimización de datos. |
| WOF-03 | Adapter Gemini, benchmark y generación/revisión estructurada de WO en modo sombra. |
| WOF-04 | Generación y validación de DAG, ownership, dependencias y asignación gobernada. |
| WOF-05 | Ejecución y encadenamiento de WO autorizadas mediante Fabric/Runner. |
| WOF-06 | Diagnóstico, clasificación, reanudación selectiva y WO-FIX con presupuesto de recuperación. |
| WOF-07 | Memoria operativa, patrones validados, métricas y reutilización interproyecto. |
| WOF-08 | Pilotos, regresión, pruebas de fallos y concurrencia, compatibilidad, rollback y cierre formal. |

La secuencia es la planificación inicial del programa; podrá agruparse o dividirse tras WOF-00, sin alterar sus objetivos ni invariantes. Los trabajos independientes podrán ejecutarse en paralelo mediante DAG y worktrees coordinados. No se fijan rutas, schemas o contratos técnicos nuevos sin inspeccionar los existentes.

## 9. Gobierno, aceptación y métricas

Dirección Humana conserva la decisión final; ChatGPT conserva la dirección técnica, arquitectura, contratos y criterios de aceptación; Fabric planifica y ejecuta dentro de límites; Runner y proveedores ejecutan, no gobiernan. Se mantienen FAB-003 y los gates de Git: sin desarrollo directo en main, autoaprobación, auto-merge irrestricto, autopromoción de alto impacto, cambios de arquitectura no autorizados ni acceso general a secretos o datos personales.

El cierre de WOF exigirá evidencia de: generación y rechazo de WO válidas/inválidas respectivamente; DAG con dependencias y paralelismo seguro; continuidad de los carriles activos; recuperación de timeout, proveedor caído, Runner interrumpido y evidencia incompleta; WO-FIX con regresión; rechazo de cambios fuera de scope; reanudación tras reinicio sin duplicados; límites de coste/reintentos; fallo cerrado ante ausencia de autorización; y reutilización en un proyecto aislado distinto del CRM. Se ejecutarán tests unitarios, contractuales, integración, E2E y regresión según proceda, sin datos reales de clientes. El cierre requerirá diff, evidencia, estado Git y promoción gobernada.

Se medirá, contra baseline recogida en WOF-00: tiempo hasta WO ejecutable, tiempo total hasta cierre, intervenciones manuales por WO, porcentaje de recuperaciones válidas sin intervención, reejecuciones evitadas, éxito al primer intento, coste por WO cerrada, throughput de campañas y regresiones. Se separará avance de fase de potencia global; no se fijan porcentajes actuales sin auditoría.

## 10. Primera actuación y vigencia

Se ordena preparar y ejecutar `FAB-WOF-00 — WORK ORDER FACTORY / GEMINI / DAG / SELF-HEALING CAPABILITY AUDIT`, en modo diagnóstico de solo lectura respecto al código y las ejecuciones activas, utilizando la infraestructura estable y un entorno aislado. Deberá devolver baseline Git real, inventario con evidencias, mapa de capacidades existentes y faltantes, riesgos de colisión, recursos, propuesta de arquitectura incremental, DAG de implementación y criterios de aceptación.

No se autoriza una reescritura de Fabric. La primera implementación surgirá del inventario de reutilización y de la resolución de los bloqueos arquitectónicos reales. La activación productiva será gradual y acreditada.

**Principio final:** Fabric debe evolucionar utilizando el propio Fabric, mientras continúa construyendo el CRM y sus automatizaciones. Cada mejora deberá aumentar la capacidad de desarrollar, recuperar, mantener y reutilizar software para el conjunto del grupo, sin sacrificar robustez, trazabilidad ni control humano.

**Trazabilidad documental:** resolución `20261107_resolucion_fabric_v1_cierre_fcp_puesta_servicio_gobernada.md`; `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md`; `20261012_resolucion_direccion_tecnica_eficiente_resolutiva_no_divagante_chatgpt.md`; fuentes maestras `01_GOBIERNO_DESARROLLO_FABRIC.md`, `06_ESTADO_ROADMAP_ECOSISTEMA.md` y registro `00_MASTER_INDEX.md`. Tras ratificación, actualizar incrementalmente índice y fuentes maestras afectadas, conservando históricos.
