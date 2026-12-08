# FAB-005 · Adenda 01 — Dogfood Knowledge y resiliencia operativa de Fabric Core

**Fecha:** 08/12/2026
**Estado:** APROBADA POR DIRECCIÓN (ratificación expresa del 08/12/2026). Requisitos autorizados, no certificados como implementados.
**Resolución matriz:** FAB-005 (vigente, aprobada el 01/12/2026).
**Relaciones:** FAB-003, FAB-004, GOV-001/002/003, GIT-003 y SEC-001, según FAB-005.

## 1. Objeto

Incorporar al programa existente WOF / Advanced Self-Healing las doce incidencias del informe de Knowledge R6 de 08/12/2026. El corpus pasa de 18 a 30 referencias de requisitos tras la aprobación de esta adenda. No se presupone que sean causas independientes, defectos acreditados del núcleo ni funcionalidades pendientes en todos los casos.

Se mantienen FAB-005, su arquitectura, las fases WOF-00…08, DAG-04A/B/C/D y DAG-05. Las responsabilidades de Provider Manager, Worktree Manager, Checkpoint Manager, Process Supervisor, Artifact Guard y Validation Engine se asignarán a capacidades existentes o extensiones justificadas tras triage, sin crear un orquestador paralelo ni un nuevo carril de desarrollo. Las capacidades transversales pertenecen a Fabric Core; WOF las consume y coordina dentro de sus contratos.

## 2. Corpus adicional y aceptación mínima propuesta

| ID original | Prioridad propuesta relativa al programa | Correspondencia preliminar | Aceptación mínima adicional |
|---|---|---|---|
| FAB-INC-01 | P1 | IT-WOF-03 / WOF-SELF-03 / D2B | Distinguir bytes, blob, contenido canónico y checkout; preservar atributos Git y diff --check; detectar cambios reales y evitar falsos positivos LF/CRLF. |
| FAB-INC-02 | P1 | DAG-04B/C | Reproducir timeout y creación parcial; recuperar idempotentemente solo recursos propios acreditados; no retirar worktrees activos ni aceptar ramas ajenas. |
| FAB-INC-03 | P1 | Runner / D2B | Prevenir cachés dentro del ámbito protegido; reproducir propagación a hijos y 55 .pyc sintéticos; conservar el guard, aislar artefactos solo bajo política autorizada. |
| FAB-INC-04 | P0 | IT-WOF-02/05 / DAG-04A/C | Diferenciar proveedor, Runner, producto, aceptación y cierre; reproducir contradicciones, preservar resultados históricos y admitir únicamente nueva aceptación vinculada autorizada. |
| FAB-INC-05 | P0 | IT-WOF-07 / WOF-SELF-06 / B3.2 | Reproducir cuota agotada y retorno; fallback compatible y autorizado, aplazamiento y liberación segura de capacidad; sin doble ejecución ni exceder presupuesto. |
| FAB-INC-06 | P0 | DAG-04B/C | Distinguir actividad, espera por cuota, plazo de implementación y aceptación; reproducir timeout externo de 6000 s mediante reloj sintético; heartbeat y límites explícitos; no interpretar silencio como muerte. |
| FAB-INC-07 | P0 | WOF-SELF-01/02 | Reproducir producto parcial y acumulado tras varios intentos; verificar origen, contenido, scope, terminación y aceptación; recuperar sin repetir implementación cuando proceda. |
| FAB-INC-08 | P1 | Process Supervision / IT-WOF-08 | Correlacionar identidad y fecha de inicio del proceso, contención, worker y worktree; tolerar fallos de observadores Windows sin atribuir ownership por nombre o PID aislado. |
| FAB-INC-09 | P0 | IT-WOF-08 / DAG-04B | Demostrar coexistencia de carriles desacoplados y bloqueo de conflictos reales; incertidumbre acotada al recurso afectado cuando el aislamiento esté acreditado; no terminar procesos ajenos ni prometer exclusión global de no participantes. |
| FAB-INC-10 | P1 | WOF-SELF-08 / D3 | Sustituir pasos mecánicos por operaciones nativas reutilizables con recibos, idempotencia y límites; medir lanzadores e intervenciones humanas evitados. |
| FAB-INC-11 | P1 | WOF-SELF-05 / DAG-04D | Reutilizar recibos válidos según árbol, dependencias, inputs, entorno y frescura; ejecutar pendientes e invalidados; mantener gates conjuntos obligatorios. |
| FAB-INC-12 | P1 (triage operativo inmediato) | Resource/Quota / Worktree inventory | Medir espacio disponible y ocupación; admisión con margen de recursos y retención gobernada; inventario de activos, históricos y desconocidos; ninguna eliminación automática por antigüedad. |

Estas correspondencias son hipótesis arquitectónicas a contrastar, no declaraciones de implementación o certificación. Cada caso conservará el ID original, evidencia y causa acreditada o hipótesis. El triage asignará REUSE / EXTEND / MISSING / OUT_OF_SCOPE conforme a FAB-005, especificando diferencias entre controlador estable, candidato y lanzadores auxiliares.

## 3. Continuidad y prioridades

1. Continuar el cierre de WOF-SELF-01: revisar evidencias de la ejecución que reporta 166 tests y checkpoint `e52876359a175c6e9129600df38443723c7d56c6`; piloto de procedencia con Git real y validación de pins. No declarar certificación antes de los gates.
2. Triage incremental de las 12 referencias; reutilizar el inventario existente. Identificar carencias concretas en reconciliación de estados, recuperación y aceptación (DAG-04A/C).
3. Priorizar ownership y recuperación de worktrees, cuotas, heartbeats y timeouts en los contratos existentes de DAG-04B/C, según riesgos y dependencias acreditados.
4. Continuar D2B (perfiles de ejecución y piloto real), D3 (recuperación nativa e integración) y D4 (certificación), incorporando las observaciones pendientes de D2A y los casos del informe. Integrar gestión de recursos y almacenamiento donde corresponda sin duplicar Resource/Quota.
5. Completar las capacidades pendientes de C, D y DAG-05; conservar los gates conjuntos de FAB-005 y las condiciones de activación. No aplazar indefinidamente la puesta en servicio ni declarar que la adenda acredita implementación.

El dato de aproximadamente 4 GB libres procede de diagnósticos recogidos en el informe y no acredita el espacio disponible actual. Antes de nuevas operaciones intensivas de disco, comprobar espacio e inventariar de solo lectura worktrees, artefactos y evidencias. Si no existe margen suficiente, bloquear la operación afectada y escalar una propuesta de retención/archivado autorizada. No borrar candidatos, evidencias ni worktrees por esta adenda.

## 4. Gobierno y certificación

Se preservan la separación de carriles, controlador estable, historial inmutable, autoridad de Dirección, scopes, presupuestos, ownership, contención, política de proveedores y aceptación independiente. No se autoriza merge, push, activación, cambios globales de Git, limpieza destructiva, modificación de carriles activos ni WO productiva por la mera aprobación de esta adenda.

No se repiten regresiones completas ya acreditadas sin necesidad técnica: se verifica identidad, dependencias, entorno y vigencia; se conservan solo recibos reutilizables y se ejecutan los controles afectados y gates conjuntos que procedan. Cada defecto real de código requiere WO-FIX gobernada; incidencias de entorno admiten recuperación determinista limitada. No se relajan oráculos ni se transforma retrospectivamente FAILED/BLOCKED en SUCCESS.

DAG-05 incorpora los 30 casos de referencia al corpus de validación mediante fixtures sanitizadas, trazabilidad caso→contrato→prueba→resultado, pilotos en aislamiento y regresiones aplicables. Registrar métricas con denominadores: tiempo activo y espera, recuperaciones, intervención manual, regresiones evitadas, bloqueos injustificados, contención, throughput, ocupación de disco y cuota de suscripción. Distinguir consumo de cuota de cargos adicionales facturados. No fijar porcentajes de capacidad sin baseline acreditada.

## 5. Fuente y alcance

- Informe «FABRIC · Informe de incidencias y necesidades de robustecimiento», Knowledge R6, 08/12/2026, archivo recibido `Markdown pegado.md`, SHA-256 `ae33a74c2b9c1c2cc5dea96fcec620a378c38c45dee5400983ad7edfeb05f185` (bytes del archivo recibido).
- `01_GOBIERNO_DESARROLLO_FABRIC.md`, FAB-005, secciones 1–8; `06_ESTADO_ROADMAP_ECOSISTEMA.md`, programa DAG-04/DAG-05.
- Registro de ejecución WOF-SELF-01 comunicado el 08/12/2026: revisión del ZIP y piloto aún pendientes.

El informe de Knowledge no es una auditoría exhaustiva de Fabric Core. Esta adenda convierte sus incidencias en requisitos de triage y aceptación; no acredita sus causas ni ordena reimplementar componentes existentes. Tras aprobación, consolidar referencias en 00_MASTER_INDEX, 01_GOBIERNO_DESARROLLO_FABRIC y 06_ESTADO_ROADMAP_ECOSISTEMA sin alterar las decisiones históricas.
