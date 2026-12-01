# RESOLUCIÓN DE DIRECCIÓN · FABRIC WOF — DOGFOOD, SELF-HEALING Y REGRESIÓN RECUPERABLE

**Proyecto:** Quesada Abogados / Global Moviliti Group (denominación prevista del grupo)
**Fecha:** 1 de diciembre de 2026
**Identificador canónico:** FAB-005
**Programa:** Work Order Factory (WOF) · Evolución post-FCP de Fabric Software Factory
**Estado:** APROBADA POR DIRECCIÓN (ratificación expresa del 01/12/2026). La implementación, aceptación y activación de cada capacidad requieren sus propios gates.
**Naturaleza:** Desarrollo complementario de FAB-004; no sustituye FAB-003 ni reabre FCP-1…12 o la campaña histórica P0.

## 1. Objeto y decisión

Se dispone incorporar al programa vigente de Work Order Factory el corpus de incidencias reales recogidas durante el desarrollo paralelo de Trend Intelligence (IT DAG01–04) y del propio WOF (DAG01–03). Los dieciocho casos enumerados en esta resolución pasan a constituir requisitos de diagnóstico, planificación y validación del programa, sujetos al inventario de capacidades existentes y a los contratos vigentes.

El objetivo es reducir la intervención manual, la repetición de trabajo válido, el consumo innecesario de proveedores y los bloqueos recuperables, sin sacrificar seguridad, robustez, trazabilidad ni control de Dirección. Fabric deberá evolucionar hacia una fábrica que diagnostique, recupere, valide y encadene trabajo correcto e integrable, no simplemente una infraestructura que ejecute más código.

Se desarrollan FAB-004, FAB-003, FAB-001/002, GOV-001/002/003, GIT-001/003, DEV-002/003/004 y SEC-001. Se reutilizarán los motores de FCP-5…12 (DAG, Failure/Retry Intelligence, Provider Router, Validation & Evidence, Scheduler, Resource/Quota, Control Plane y Self-Dogfood), Runner y las capacidades WOF ya implementadas. Queda prohibido crear un orquestador o taxonomía de estados paralelos por defecto.

## 2. Corpus de dogfood obligatorio

Las prioridades P0/P1 de esta relación son relativas al backlog WOF, no al P0 histórico de FAB-003. Los identificadores son referencias de requisitos y no obligan a crear nuevos enums ni módulos. Cada caso debe mapearse a evidencia, contrato, implementación y prueba existente antes de decidir si requiere cambios.

### 2.1. Incidencias procedentes de IT

| ID | Prioridad | Requisito y aceptación mínima |
|---|---|---|
| IT-WOF-01 | P0 | **Preflight bajo identidad efectiva.** Distinguir rechazo de Git por ownership de un fallo de implementación. Reproducir `dubious ownership` antes del despacho o edición cuando sea detectable; recuperar solo el nodo afectado tras corrección autorizada. No permitir `safe.directory=*`, cambios globales de permisos ni escalado automático. |
| IT-WOF-02 | P0 | **Verdict y evidencia.** Validar salida estructurada y separar estado de proveedor, Runner, aceptación, diff y decisión de cierre. Una respuesta malformada o contradictoria no certifica. Evidencia íntegra, scope válido y aceptación independiente previamente autorizada pueden generar un nuevo recibo vinculado, sin alterar el estado original ni sustituir el contrato de verdict unilateralmente. |
| IT-WOF-03 | P1 | **Identidad Git y LF/CRLF.** Distinguir huella de bytes originales, blob, contenido canónico y checkout. Aceptar diferencias exclusivamente de fin de línea cuando la política y atributos Git lo permitan; rechazar cambios de contenido, BOM no permitido o binarios diferentes. Conservar huellas y evitar cherry-picks duplicados. |
| IT-WOF-04 | P0 | **Gates de aceptación.** Separar pruebas del nodo, gate de integración y regresión de campaña, con inputs, dependencias, baseline y autoridad explícitos. Dos nodos desacoplados pueden completar sus pruebas locales; el gate conjunto debe ejecutarse sobre el árbol combinado después de ambos. Si no puede determinarse la dependencia, exigir revisión. No eliminar guards ni certificar campaña con gate obligatorio pendiente o fallido. |
| IT-WOF-05 | P0 | **Correlación de resultados.** Identidad inequívoca de campaña/nodo/intento, proceso, proveedor, worktree y checkpoint. Probar resultados contradictorios, orden permutado, duplicados, reinicio e intento tardío. No escoger el registro más reciente o el PASS favorable sin vinculación autoritativa. Recuperar solo artefactos íntegros con proceso detenido, scope y aceptación vigente. |
| IT-WOF-06 | P0 | **Regresiones reales y WO-FIX.** Reproducir los fallos adversariales de agrupación por capitalización (Will/will y Grant/grant) documentados en IT. Bloquear promoción, corregir con scope y presupuesto heredados, conservar fixtures, oráculos y umbrales, revalidar consumidores afectados. Cualquier ampliación de alcance requiere autorización. El checkpoint no aceptado no es elegible por sí mismo. |
| IT-WOF-07 | P1 | **Disponibilidad y cuotas.** Reutilizar router y clasificación existentes; probar agotamiento y retorno de cuota, proveedor incompatible, timeout y fallback. Separar intentos de trabajo/disponibilidad, respetar presupuestos, backoff y circuit breaker; no duplicar ejecuciones ni reenviar nodos exitosos. |
| IT-WOF-08 | P0 | **Ownership e inventario escalable.** Reproducir 396 worktrees sintéticos, incluidos cuatro pendientes y 77 históricos solapados. Distinguir activos, históricos, huérfanos y desconocidos mediante evidencia actual de proceso/lease/generación; detectar conflictos reales, cobertura incompleta, carrera de adquisición, lease vencido con proceso vivo, interrupción y reinicio. No bloquear por coincidencias históricas resueltas cuando exista evidencia, ni retirar worktrees automáticamente. |
| IT-WOF-09 | P1 | **Control Plane accionable.** Adaptar consultas a contratos CLI/versiones, formatos UTC, raíces y paginación; probar JSON corrupto, truncación y evidencia antigua. Devolver errores sanitizados, referencias y frescura explícita. No elevar observación incompleta a certificación de ownership o autorización. Diagnóstico determinista sin IA cuando sea suficiente. |
| IT-WOF-10 | P1 | **Cierre y promoción gobernada.** Encadenar preflight, reconciliación, validación, recibo y preparación de PR por servicios existentes. Separar candidato local, listo para revisión, autorizado, PR creado y merge verificado. Probar deltas desacoplados, conflicto, remoto adelantado, cambio de scope y evidencia caducada. Sin host vivo privilegiado ni bypass de FCP-3; ausencia de capacidad de promoción genera bloqueo y expediente para operador, no éxito simulado. |

### 2.2. Incidencias del propio WOF

| ID | Prioridad | Requisito y aceptación mínima |
|---|---|---|
| WOF-SELF-01 | P0 | **Trabajo heredado entre intentos.** Reproducir el rechazo de checkpoint de DAG02 Gemini por archivos heredados. Reconciliar únicamente trabajo autorizado con hashes y origen comprobables; no admitir dirty desconocido ni perder cambios válidos. |
| WOF-SELF-02 | P0 | **Timeout con producto existente.** Reproducir DAG02 Composer. Preservar el producto, verificar terminación de proceso y descendientes, scope y aceptación independiente autorizada; recuperar sin repetir implementación si es suficiente. Mantener el fallo histórico. |
| WOF-SELF-03 | P1 | **Identidad LF/CRLF en recuperación.** Reproducir DAG02 FIX1 y reutilizar la solución de IT-WOF-03, sin confundir equivalencia de checkout con identidad de bytes. |
| WOF-SELF-04 | P0 | **Aislamiento de proveedores en tests.** Reproducir esperas por cuota en regresiones Director DAG02/03. Inyección de ejecutores sintéticos, guard independiente y evidencia de cero llamadas al ejecutor real durante regresión offline. Conservar regresiones y controles de producción; no presentar el guard como sandbox universal. |
| WOF-SELF-05 | P0 | **Regresión recuperable.** Registrar resultados por suite, identificar el test bloqueado, aplicar límites y acreditar contención/terminación del árbol de procesos; reutilizar pruebas válidas y recuperar las pendientes o invalidadas sin repetir la campaña. |
| WOF-SELF-06 | P1 | **Compatibilidad antes del despacho.** Reproducir `CAPABILITY_MISMATCH` de Codex en DAG03 con cero intentos. Elegir proveedor alternativo compatible dentro de autorización y presupuesto; no relajar capacidades ni duplicar trabajo. |
| WOF-SELF-07 | P1 | **Reanudación idempotente.** Reproducir fast-forward ya aplicado en DAG03. Reconocer estados anterior y posterior legítimos mediante identidad Git y evidencias; continuar sin reset, doble merge o cherry-pick duplicado. Bloquear estados ajenos o ambiguos. |
| WOF-SELF-08 | P1 | **Reducción de lanzadores auxiliares.** Reutilizar servicios y operaciones de preflight, ejecución, recuperación, regresión y cierre, con diagnóstico accionable, idempotencia y recibos. Medir la reducción de pasos manuales; no sustituir un conjunto de scripts por otro conjunto duplicado. |

Los 18 casos podrán compartir capacidades y pruebas parametrizadas. No se ordena construir 18 motores independientes. Se conservarán los originales de evidencia, sus hashes y el enlace entre caso, diagnóstico, requisito, prueba y resultado.

## 3. Secuencia de desarrollo y dependencias

Se mantiene la planificación por fases WOF-00…08 establecida en FAB-004. Los DAG siguientes son agrupaciones de ejecución, no una arquitectura alternativa ni una declaración de cierre de fases.

1. **DAG-03, lote 1:** terminar la regresión y consolidación en curso, revisar evidencias y preparar la integración gobernada. No ampliar su alcance por este backlog. El último HEAD conocido al preparar el backlog era `8c48c881edafccca6f0f44cbf1cbd7cbf0b46cba`; nueve suites WOF y Director aceptados, tres suites nativas pendientes de resultado. Este dato es histórico, no una certificación actual.
2. **WOF-05C:** completar la integración end-to-end de los nueve motores. Sus gates deberán preservar el aislamiento de aceptación, separación entre preview, autorización y ejecución, y evidencia nativa. No activar Gemini real sin configuración, política, presupuesto y benchmark autorizados.
3. **FAB-WOF-06-IT-DOGFOOD-TRIAGE:** auditoría de solo lectura, ampliada a los 18 casos, antes de implementar DAG-04. Por caso: referencia de evidencia, causa acreditada o hipótesis, contrato, módulo, tests existentes, clasificación REUSE / EXTEND / MISSING / OUT_OF_SCOPE, ownership, dependencias, riesgo, aceptación y propuesta de coste. No modificar código ni otros carriles durante el diagnóstico. Revalidar baseline real; no repetir íntegramente WOF-00 sin necesidad.
4. **DAG-04:** Advanced Self-Healing y recuperación, en los bloques de la sección 4, sujetos al resultado del triage y a WO autorizadas.
5. **DAG-05:** WOF-07/08, memoria operativa, métricas, encadenamiento de cierre, benchmark de Gemini en sombra, corpus de los 18 casos, pilotos aislados, regresión y certificación final.

## 4. Programa DAG-04 — Advanced Self-Healing

| Bloque | Objetivo | Entregable y gate |
|---|---|---|
| DAG-04A · Evidence & Acceptance | Identidad, verdict, correlación, checkpoints y gates | Recibos verificables, resultados contradictorios no certificables, aceptación local y conjunta diferenciadas. Incluye identidad LF/CRLF y recuperación de producto cuando proceda. |
| DAG-04B · Operational Intelligence | Preflight, compatibilidad, ownership, inventario y observabilidad | Diagnóstico accionable bajo identidad real del worker; inventario con cobertura, frescura y conflictos; compatibilidad previa y capacidad gobernada. |
| DAG-04C · Recovery & WO-FIX | Clasificación, recuperación determinista, fallback, WO-FIX y reanudación | Recuperación selectiva con presupuestos, reconciliación de estados, invalidación de evidencia afectada y tests de regresión; escalado de riesgos o incertidumbre. |
| DAG-04D · Regression Recovery | Aislamiento, contención, recuperación de pruebas y cierre reutilizable | Recibos por suite, diagnóstico de test bloqueado, contención acreditada, cero llamadas reales en regresión offline y recuperación idempotente. |

A y B podrán desarrollarse en paralelo solo si el triage acredita ownership y contratos desacoplados. C y D consumirán contratos ya integrados o explícitamente fijados, con dependencias reales satisfechas. Una arista de DAG no transfiere automáticamente código entre worktrees. Se definirá un gate conjunto obligatorio sobre un árbol combinado; no se declarará cerrado DAG-04 con pruebas obligatorias pendientes.

## 5. Gobierno de recuperación y aceptación

El ciclo será DETECTAR → DIAGNOSTICAR → CLASIFICAR → RECUPERAR/CORREGIR → VALIDAR → REGISTRAR → REANUDAR O ESCALAR.

- **Entorno, disponibilidad o fallos de protocolo:** primero diagnóstico y recuperación deterministas, con reintentos limitados, backoff y fallback compatible. No consumir una WO de código si basta una operación segura de recuperación autorizada.
- **Defectos de código:** WO-FIX vinculada al objetivo, nodo, intento y baseline, con alcance y presupuesto heredados, pruebas originales y regresiones. No relajar oráculos ni umbrales para obtener aceptación.
- **Conflicto, riesgo, falta de autorización o evidencia ambigua:** fallo cerrado y escalado a Dirección; no ampliar permisos, decidir arquitectura o adoptar el PASS más favorable.

El historial de intentos y estados es inmutable. Una recuperación emitirá un nuevo recibo vinculado; nunca convertirá retrospectivamente FAILED o BLOCKED en SUCCESS. La reutilización de evidencia exige identidad comprobada del árbol relevante, baseline, inputs, dependencias, comandos, entorno relevante y alcance, así como vigencia. Se invalidarán solo las comprobaciones y descendientes afectados por cambios materiales; las independientes y válidas se preservarán.

Los límites de trabajo, disponibilidad, tiempo y coste serán explícitos, con circuit breaker. Se acreditará la terminación de procesos propios y descendientes antes de recuperar operaciones cuya seguridad dependa de ello; no terminar procesos ajenos. El aislamiento de pruebas no se confundirá con una garantía universal de sandbox.

## 6. Continuidad, recursos y autoridad

Se mantiene el quinto carril Fabric/WOF separado de Knowledge, IT, Email y QCC/Mercurio. El controlador estable, colas, estados y worktrees de los otros carriles quedan protegidos; no se actualizarán ejecuciones en curso ni se modificará `main` directamente. Se respetarán las políticas HUMAN_ONLY de QCC y los controles Git de FAB-003/004 y GIT-003.

Se reconoce que la admisión atómica solo puede acreditarse respecto de participantes del mecanismo común. La observación de ocupación externa no garantiza exclusión global frente a carriles no participantes. No se afirmará tal garantía ni se inferirá inactividad por antigüedad o coincidencia histórica. Ante ownership desconocido, fallar cerrado respecto al alcance afectado. El retiro de worktrees requiere procedimiento gobernado.

La aprobación del corpus y de los objetivos de mejora no autoriza por sí misma cada WO, ampliación de scope, acceso a secretos, activación de proveedor vivo, modificación de configuración global, host privilegiado, autoaprobación ni promoción. Dirección Humana conserva la decisión final; ChatGPT dirige arquitectura, contratos y aceptación; Fabric planifica y ejecuta dentro de las autorizaciones; Runner y proveedores ejecutan, no gobiernan.

## 7. Memoria, métricas y certificación DAG-05

WOF deberá convertir las incidencias en patrones versionados y reproducibles, conservando el historial y la trazabilidad. Los 18 casos se materializarán como fixtures sintéticas y pruebas de regresión según el resultado del triage, incluyendo fallos inyectados, concurrencia, reinicio, compatibilidad, rollback y reanudación. No copiar datos reales de clientes, secretos ni rutas personales a fixtures o prompts. Gemini podrá contrastar diagnósticos históricos en sombra bajo política autorizada, sin autoridad de aprobación o ejecución por sí mismo.

Se medirán, con denominadores y cobertura explícitos:

- Tiempo objetivo→WO válida y WO→cierre; éxito al primer intento y throughput de trabajo correcto e integrable.
- Intervenciones humanas y lanzadores específicos por WO/campaña; recuperaciones deterministas y asistidas por IA.
- Intentos de trabajo frente a disponibilidad, fallback, coste por WO cerrada y reejecuciones evitadas.
- Latencia y cobertura de ownership, conflictos reales y falsos bloqueos; verdict inválido, resultados ambiguos y gates mal ubicados.
- Timeouts, eficacia de contención, reutilización válida de evidencia y cierre/promoción acreditados.

Se partirá de las mediciones disponibles de WOF-00 y se completará la baseline faltante antes de fijar umbrales cuantitativos o declarar mejoras porcentuales. Separar avance de fase y potencia global. El cierre exige resultados verificables del corpus, tests de integración y regresión según proceda, diff, Git, evidencias, rollback y promoción gobernada. No se presupone que una fase esté implementada por su numeración ni que los 18 casos estén resueltos por esta resolución.

## 8. Fuentes, límites y registro documental

**Fuentes directas:**

- `FAB_WOF_DOGFOOD_BACKLOG_20261201.md`, 01/12/2026, backlog consolidado IT + WOF. SHA-256: `0d7d5ca3faf5f693927fc8b1b24bc4d2276191df8659c397b1db88c979d99326`.
- `FAB_WOF_INFORME_LECCIONES_IT_DAG01_04_20261201 (1).md`, 01/12/2026, identificador FAB-WOF-DOGFOOD-IT-01. SHA-256: `3257c26fb4132da77a8406536a582513406522938315d70e1b7112c60ab9e6bd`.
- `20261129_resolucion_fabric_work_order_factory_gemini_self_healing.md` (FAB-004); fuentes maestras `01_GOBIERNO_DESARROLLO_FABRIC.md` y `06_ESTADO_ROADMAP_ECOSISTEMA.md`.

El informe IT aporta referencias a evidencias primarias y resultados de suites seleccionadas, no certificación integral del CRM ni de ownership actual. No se han reabierto individualmente todos esos artefactos ni inspeccionado el repositorio vivo para redactar esta resolución. Las causas no demostradas permanecerán como hipótesis hasta el triage. No se acredita promoción IT ni cierre actual de DAG-03 por este texto.

**Consolidación normativa:** incorporar esta resolución como fuente original. Al consolidar conforme a `000_PROTOCOLO_CONSOLIDACION_NOTEBOOKLM.md`, registrar el identificador FAB-005 (previa comprobación de unicidad) en `00_MASTER_INDEX.md`, incorporar la decisión complementaria en `01_GOBIERNO_DESARROLLO_FABRIC.md` y reflejar secuencia y gates en `06_ESTADO_ROADMAP_ECOSISTEMA.md`. Conservar FAB-003 y FAB-004, históricos y referencias a los dos informes. No reemplazar otras fuentes maestras ni convertir evidencia histórica o planificación en estado técnico certificado. Si el identificador ya estuviera ocupado en una fuente no disponible, asignar el siguiente libre sin alterar la sustancia.

**Principio final:** cada incidencia real de Fabric debe convertirse, cuando proceda, en una capacidad reutilizable, una regresión verificable o una regla de escalado. El resultado perseguido es más trabajo correcto, probado e integrable por unidad de tiempo y coste, con menor intervención manual y sin sacrificar robustez ni autoridad de Dirección.
