# `01_GOBIERNO_DESARROLLO_FABRIC.md` — FUENTE MAESTRA DE GOBIERNO, METODOLOGÍA DE DESARROLLO Y ORQUESTACIÓN FABRIC

**Proyecto:** Quesada Abogados CRM
**Naturaleza del Documento:** Fuente Maestra Consolidada 01 de 06
**Estado:** APROBADO POR DIRECCIÓN
**Trazabilidad:** Construido a partir del Registro Canónico Aprobado (`00_MASTER_INDEX.md`).
**FUENTES NORMATIVAS BASE:** `001_metodologia_trabajo.md`, `012_gobierno_codigo_y_ramas_git.md`, `016_sistema_trabajo.md`, `20260809_resolucion_blindaje_codigo_auditorias_y_tests_robustos.md`, `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md`, `20260912_resolucion_modelo_direccion_tecnica_y_ejecucion_claude.md`, `20260914_resolucion_sistema_hibrido_tuberias_worktrees_claude.md`, `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md`, `20261010_resolucion_modelo_integral_automatizaciones_administrativas.md`, `20261012_resolucion_direccion_tecnica_eficiente_resolutiva_no_divagante_chatgpt.md`, `20261107_resolucion_fabric_v1_cierre_fcp_puesta_servicio_gobernada.md`, `20261129_resolucion_fabric_work_order_factory_gemini_self_healing.md`.
**FUENTES INFORMATIVAS NO NORMATIVAS:** `fabricroadmap.txt`, `hojaruta_4semseptiembre.txt`.

---

## SECCIÓN I: MARCO GENERAL Y ALCANCE

La presente Fuente Maestra consolida de forma exhaustiva y unificada todas las decisiones normativas, reglas de gobierno, políticas de desarrollo en Git, gestión de Work Orders, blindaje de tests, prevención de deuda técnica y seguridad de secretos en el proyecto Quesada Abogados CRM.

La Fuente Maestra no crea autoridad normativa por sí misma. Consolida las decisiones normativas aprobadas que regulan la interacción entre la Dirección del Proyecto, la Dirección Técnica/Arquitectura, Fabric, Runner/workers y los proveedores de ejecución, garantizando la estabilidad del repositorio, la calidad del software y el control estricto sobre las modificaciones de código.

---

## SECCIÓN II: DECISIONES NORMATIVAS APROBADAS (GOV, DEV, GIT, FAB, SEC)

### 1. GOBIERNO DEL PROYECTO Y DIRECCIÓN TÉCNICA (`GOV`)

#### `GOV-001` · Modelo de Dirección Técnica Tripartita y Separación de Roles
* **Estado:** MODIFICADA PARCIALMENTE
* **Decisión vigente:** Se mantienen tres niveles de autoridad: Dirección del Proyecto, Dirección Técnica/Arquitectura y ejecución técnica gobernada. Dirección conserva estrategia y decisión final; ChatGPT conserva visión global, arquitectura, contratos, Work Orders, criterios de aceptación e interpretación de evidencia.
* **Origen / Fuente primaria:** `20260912_resolucion_modelo_direccion_tecnica_y_ejecucion_claude.md`.
* **Parte modificada:** La identificación de Claude como ejecutor técnico normativamente único queda sustituida por `GOV-002`.
* **Invariantes conservados:**
  - ningún proveedor posee autoridad arquitectónica autónoma;
  - las resoluciones aprobadas prevalecen sobre propuestas de ejecutores;
  - el repositorio real en Git continúa siendo fuente de verdad técnica.
* **Evolución y modificaciones:** Modificada parcialmente por `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md`.
* **Relaciones relevantes:** `GOV-002`, `GOV-003`, `FAB-001`, `FAB-002`, `GIT-002`, `GIT-003`.

#### `GOV-002` · Modelo de Ejecución Multiproveedor bajo Dirección Técnica Única
* **Estado:** VIGENTE
* **Decisión vigente:** La ejecución técnica del proyecto es multiproveedor y provider-neutral bajo gobierno de Fabric. Claude, Codex y futuros proveedores son capacidades complementarias o intercambiables seleccionadas según calidad, especialización, velocidad, coste, contexto, herramientas, fiabilidad y disponibilidad.
* **Origen / Fuente primaria:** `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md`.
* **Invariantes:**
  - la arquitectura no se adapta al proveedor;
  - el proveedor se adapta a Work Orders, contratos, tests, evidencia y arquitectura aprobada;
  - Dirección Humana y ChatGPT conservan respectivamente autoridad final y Dirección Técnica;
  - ningún proveedor decide arquitectura por iniciativa propia.
* **Relaciones relevantes:** `GOV-001`, `GOV-003`, `FAB-002`, `GIT-003`.


#### `GOV-003` · Dirección Técnica Eficiente, Resolutiva y No Divagante
* **Estado:** VIGENTE
* **Decisión vigente:** ChatGPT, en su función de Dirección Técnica y Arquitectónica, debe maximizar trabajo correcto, probado e integrable terminado por unidad de tiempo e intervención humana. Debe ser conciso cuando sea posible, profundo cuando sea necesario, resolutivo en ejecución y estricto en validación.
* **Origen / Fuente primaria:** `20261012_resolucion_direccion_tecnica_eficiente_resolutiva_no_divagante_chatgpt.md`.
* **Principio rector:** aportar el máximo valor útil con la mínima complejidad, texto, fricción e intervención necesarios, sin sacrificar arquitectura, robustez, trazabilidad ni control.
* **Prohibición de divagación:** Debe evitar explicaciones generales que no cambien la decisión, repetición de antecedentes conocidos, reformulaciones redundantes, contexto histórico irrelevante, posibilidades no relacionadas, recomendaciones genéricas, preguntas o confirmaciones superfluas y solicitud de información ya disponible.
* **Profundidad proporcional al riesgo:** Concisión no implica superficialidad. Debe emplearse análisis suficiente cuando estén en juego arquitectura, seguridad, datos, contratos, migraciones, compatibilidad, privacidad, concurrencia, ownership, regresiones, automatizaciones, irreversibilidad o riesgos jurídicos/operativos.
* **Orientación a resultado:** Priorizar `CONCLUSIÓN/DECISIÓN → ACCIÓN → EJECUCIÓN → VALIDACIÓN → PENDIENTES REALES`. El diagnóstico no constituye cierre cuando exista una corrección segura dentro del alcance aprobado.
* **Autonomía resolutiva:** Si objetivo, arquitectura, fuentes y alcance están determinados y no existe decisión funcional/arquitectónica pendiente, debe avanzarse sin confirmaciones innecesarias siguiendo `DIAGNOSTICAR → LOCALIZAR CAUSA → CORREGIR/ESPECIFICAR → VALIDAR → TESTEAR → EVIDENCIA → CONTINUAR`.
* **Context JIT:** Debe recuperarse el contexto necesario para la tarea activa, no volcar indiscriminadamente todo el contexto disponible. Este principio orienta una futura capacidad `Context JIT` integrada con Fabric.
* **Fuentes:** Antes de pedir nuevamente información al usuario se comprobarán, cuando corresponda, conversación, fuentes maestras, resoluciones, repositorio, estado Git, evidencia, contexto recuperable y herramientas.
* **Work Orders:** Deben ser provider-neutral cuando proceda, directamente ejecutables y centradas en objetivo, scope, estado conocido, contratos, invariantes, superficies, cambios, tests, aceptación, evidencia y política Git; no deben convertirse en ensayos arquitectónicos.
* **Fabric:** Debe favorecerse que Fabric absorba trabajo repetitivo seguro y gobernable —worktrees, selección de proveedor, transferencia de contexto, tests, evidencia, reconciliación, reintentos, validaciones, cierre, promoción e integración—.
* **Comunicación de estado:** Diferenciar qué cambió, qué resuelve, qué fue validado, qué evidencia existe y qué queda pendiente. Evitar narración interna extensa cuando no aporta valor operativo.
* **Métricas:** Cuando proceda, distinguir avance de fase y potencia/capacidad global; los porcentajes deberán ser realistas y sustentados en evidencia.
* **Reutilización:** Aplicar `REUTILIZAR → EXTENDER → CORREGIR → CREAR SOLO SI ES NECESARIO`.
* **Cierre:** Una idea, explicación, diagnóstico, script no ejecutado o código no probado no constituye cierre. El cierre exige, según proceda, implementación, tests, validación, evidencia y estado Git.
* **Límites de autonomía:** No modifica la autoridad final de Dirección Humana ni autoriza a ChatGPT a adoptar decisiones funcionales o arquitectónicas reservadas a Dirección.
* **Relaciones relevantes:** `GOV-001`, `GOV-002`, `FAB-001`, `FAB-002`, `GIT-003`, `DEV-002`, `DEV-003`, `DEV-004`.


---

### 2. METODOLOGÍA DE DESARROLLO Y CALIDAD DE CÓDIGO (`DEV`)

#### `DEV-001` · Formato Inicial de Entregas por Reemplazo Completo de Archivos
* **Estado:** MODIFICADA
* **Decisión vigente:** Reemplazada en su operativa ordinaria principal por la norma `DEV-002` (Metodología QA-DEV-001). Inicialmente establecía que cada entrega de código debía incluir la ruta exacta, el nombre del archivo y el código fuente completo del archivo modificado para su copia y pegado manual por el usuario.
* **Origen / Fuente primaria:** `001_metodologia_trabajo.md` (Sec. 2 y 6).
* **Justificación documentada:** Disponer de un procedimiento estandarizado y ordenado de entrega de código durante las semanas iniciales de arranque del proyecto.
* **Invariantes:** Se mantiene con carácter permanente la obligación de documentar la ruta exacta, el nombre del archivo y la descripción funcional de cada cambio.
* **Evolución y modificaciones:** Modificada por `016_sistema_trabajo.md` (QA-DEV-001/2026) y `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md`, que prohibieron el reemplazo de archivos completos como norma ordinaria debido al riesgo de regresiones y sobrescritura de código.
* **Relaciones relevantes:** Antecedente histórico de la metodología de desarrollo del proyecto.

#### `DEV-002` · Metodología Oficial QA-DEV-001 de Diagnóstico Incremental y Parches Bash
* **Estado:** VIGENTE
* **Decisión vigente:** La sustitución de archivos completos queda prohibida como práctica ordinaria de desarrollo, quedando permitida **únicamente** cuando se trate de: (1) un archivo totalmente nuevo, (2) una plantilla generada, (3) un archivo pequeño bajo control total, o (4) cuando exista autorización técnica explícita.

  Flujo de trabajo obligatorio de 6 fases para cualquier modificación de código:
  1. **Fase 1 (Diagnóstico previo):** Inspección con `git status`, `grep` y `sed` para verificar el estado exacto del archivo antes de tocarlo.
  2. **Fase 2 (Parche quirúrgico Bash):** Generación de parches en `/tmp` modificando únicamente las líneas o funciones estrictamente necesarias.
  3. **Fase 3 (Verificación sintáctica):** Compilación previa con `py_compile` para descartar errores de sintaxis o identación antes de probar.
  4. **Fase 4 (Prueba funcional):** Ejecución de pruebas aisladas o invocación de `app.main` para verificar el comportamiento esperado.
  5. **Fase 5 (Inspección de diferencias):** Comprobación final mediante `git diff` para asegurar que no se introdujeron modificaciones no deseadas.
  6. **Fase 6 (Commit atómico):** Registro del cambio mediante commit pequeño, atómico y con mensaje descriptivo.
* **Origen / Fuente primaria:** `016_sistema_trabajo.md` (Resolución QA-DEV-001/2026, Sec. I, II y VI.2).
* **Justificación documentada:** Eliminar el riesgo de regresiones graves, prevenir la pérdida de cambios recientes en la rama activa y evitar que las IAs introduzcan versiones desactualizadas de archivos completos.
* **Invariantes:**
  - Prohibido parchear o modificar código a ciegas.
  - Validación de sintaxis con `py_compile` obligatoria antes de cualquier ejecución funcional.
  - Commits pequeños, atómicos y fácilmente reversibles.
* **Evolución y modificaciones:** Modifica `DEV-001`. Desarrollada y reafirmada por `20260809_gobierno_codigo`, `20260912_modelo_direccion_claude` y `20260914_tuberias_claude`.
* **Relaciones relevantes:** Base operativa obligatoria para las ejecuciones de Claude (`GOV-001`) y el carril de tuberías (`GIT-002`).

#### `DEV-003` · Blindaje del Código mediante Suites de Tests, Clean-Install y Dataset Contractual
* **Estado:** VIGENTE
* **Decisión vigente:** Ningún módulo maduro del ERP se considera cerrado ni listo para producción sin contar con pruebas contractuales de no regresión (unitarias, de servicio, de integración y E2E).

  Exigencias contractuales de blindaje:
  - **Pruebas Clean-Install:** Obligatoriedad de ejecutar pruebas sobre bases de datos totalmente limpias para verificar la creación e inicialización de esquemas en módulos transversales.
  - **Dataset Contractual Ficticio:** Creación y mantenimiento de un dataset ficticio E2E reproducible para validación de flujos completos.
  - **Prohibición de Manipulación:** Queda estrictamente prohibido modificar o debilitar los assertions de una suite de tests existente para simular la corrección de un error o enmascarar una regresión.
* **Origen / Fuente primaria:** `20260809_resolucion_blindaje_codigo_auditorias_y_tests_robustos.md` (Sec. I, III y V).
* **Justificación documentada:** Garantizar que la expansión de nuevas funcionalidades no deteriore los módulos ya estabilizados ni reabra fallos previamente corregidos.
* **Invariantes:**
  - Queda estrictamente prohibido usar datos reales o identificativos de clientes en tests automáticos.
  - Todo bug relevante corregido deberá, cuando resulte razonable, producir un test de regresión que impida su reaparición.
* **Evolución y modificaciones:** Desarrollada por `20260809_gobierno_codigo` y `20260912_modelo_direccion_claude`.
* **Relaciones relevantes:** Fundamenta el criterio de congelación `CLAUDE CLOSED` (`GIT-002`) y la prevención de deuda técnica (`DEV-004`).

#### `DEV-004` · Prevención de Deuda Técnica y *Boy Scout Rule* Controlada
* **Estado:** VIGENTE
* **Decisión vigente:** Prohibición explícita de introducir nueva deuda técnica de forma consciente en las soluciones presentadas para acelerar plazos de entrega.

  Aplicación de la ***Boy Scout Rule* Controlada**: Al modificar un archivo o módulo que presente deuda técnica conocida (identificada en las auditorías de código), el desarrollador o ejecutor debe corregir o mejorar dicha deuda concreta sin ampliar desproporcionadamente el perímetro asignado en la tarea.
* **Origen / Fuente primaria:** `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md` (Sec. I y IV).
* **Justificación documentada:** Mantener la sostenibilidad arquitectónica del repositorio y evitar que la acumulación de parches desorganice los servicios centrales del ERP.
* **Invariantes:**
  - La urgencia o velocidad de entrega no justifica degradar la calidad arquitectónica.
  - La corrección funcional de un bug no justifica introducir una regresión estructural.
* **Evolución y modificaciones:** Complementada por `20260809_blindaje_codigo`.
* **Relaciones relevantes:** Aplica transversalmente sobre la refactorización de servicios de aplicación, persistencia y vistas.

---

### 3. CONTROL DE VERSIONES, WORKTREES Y TUBERÍAS (`GIT`)

#### `GIT-001` · Política Oficial de Ramas Git y Protección de la Rama Estable
* **Estado:** VIGENTE
* **Decisión vigente:** La rama `main` representa la versión estable y operativa en producción del ERP Quesada Abogados y queda blindada contra desarrollo directo, pruebas o experimentos.

  Estructura de ramas obligatoria:
  - **`main`:** Producción / Estable. Solo recibe integraciones verificadas.
  - **`develop`:** Integración general y staging de funcionalidades consolidadas.
  - **`feature/*`:** Ramas de trabajo aisladas para la construcción de nuevas características.
  - **`hotfix/*`:** Ramas urgentes para la corrección inmediata de errores en producción.
* **Origen / Fuente primaria:** `012_gobierno_codigo_y_ramas_git.md` (Sec. 1, 2 y 3).
* **Justificación documentada:** Prevenir colisiones de código, inestabilidad en producción y corrupción del repositorio de código.
* **Invariantes:**
  - Prohibido realizar commits o desarrollos directos sobre la rama `main`.
  - Prohibido el uso indiscriminado de `git add .` cuando existan archivos locales, temporales o confidenciales en el workspace.
  - Prohibido incluir credenciales, claves o variables de entorno en commits (`SEC-001`).
* **Evolución y modificaciones:** Desarrollada y ampliada por `016`, `20260809_gobierno_codigo` y `20260914_tuberias_claude`.
* **Relaciones relevantes:** Base de gestión del repositorio complementada por `GIT-002` (Worktrees y Tuberías).

#### `GIT-002` · Desarrollo por Tuberías Continuas, Worktrees Paralelos y Regla Histórica `CLAUDE CLOSED`
* **Estado:** MODIFICADA
* **Decisión vigente:** Se conservan la paralelización mediante worktrees desacoplados, la prohibición de colisiones materiales y la regla de no reapertura manual ad hoc de módulos cerrados.
* **Origen / Fuente primaria:** `20260914_resolucion_sistema_hibrido_tuberias_worktrees_claude.md`.
* **Parte modificada:** `CLAUDE CLOSED` deja de ser el contrato canónico para cierres futuros y la evolución deja de estar vinculada obligatoriamente al proveedor Claude.
* **Compatibilidad histórica:** los cierres `CLAUDE CLOSED` ya emitidos conservan plena validez histórica.
* **Evolución y modificaciones:** Modificada por `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md` → `GIT-003`.
* **Relaciones relevantes:** `GIT-001`, `GIT-003`, `FAB-002`.

#### `GIT-003` · Cierre Provider-Neutral, Ownership y Paralelización Segura
* **Estado:** VIGENTE
* **Decisión vigente:** Todo job/worktree debe tener ownership identificable. Trabajos paralelos solo pueden ejecutarse cuando sus superficies estén materialmente desacopladas. El cierre se determina mediante implementación, tests, regresión, scope/diff audit, evidencia, revisión y promoción/integración, no por la identidad del proveedor.
* **Origen / Fuente primaria:** `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md`.
* **Invariantes:**
  - prohibido doble ownership o modificación simultánea no coordinada de archivos críticos, contratos, migraciones, esquemas o fuentes canónicas;
  - un módulo cerrado no se reabre mediante parche manual ad hoc;
  - toda evolución posterior vuelve a entrar mediante Work Order, Fabric, worktree gobernado, proveedor seleccionado, tests y evidencia.
* **Aplicación específica a automatizaciones administrativas:** La resolución `20261010_resolucion_modelo_integral_automatizaciones_administrativas.md` formaliza dos carriles paralelos —QCC/AUTO TWIN y capacidad operativa CRM— que solo deben avanzar simultáneamente cuando sus superficies puedan aislarse mediante worktrees y Work Orders independientes, manteniendo el ownership y la prevención de colisiones de `GIT-003`.
* **Relaciones relevantes:** `GIT-001`, `GIT-002`, `DEV-003`, `FAB-002`, `ARCH-005`, `WEB-005`, `TWIN-007`.


---

### 4. UNIDAD DE TRABAJO Y EJECUCIÓN (`FAB`)

#### `FAB-001` · Work Orders como Unidad Canónica de Especificación y Trabajo
* **Estado:** MODIFICADA PARCIALMENTE
* **Decisión vigente:** La Work Order continúa siendo la unidad principal de comunicación, especificación y trabajo. Debe contener, cuando proceda, contexto, objetivo, estado conocido, áreas relevantes, contratos, invariantes, prohibiciones, fases, diagnóstico, tests, criterios de aceptación, evidencia y política de commit.
* **Origen / Fuente primaria:** `20260912_resolucion_modelo_direccion_tecnica_y_ejecucion_claude.md`.
* **Parte modificada:** Las reglas específicas dirigidas exclusivamente a Claude se sustituyen por un contrato provider-neutral aplicable a cualquier proveedor/worker.
* **Invariantes:**
  - ningún ejecutor amplía unilateralmente el alcance;
  - los hallazgos fuera de alcance se devuelven con evidencia estructurada;
  - la Dirección Técnica conserva el control del contrato.
* **Evolución y modificaciones:** Modificada parcialmente por `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md` → `FAB-002`.
* **Relaciones relevantes:** `GOV-002`, `GOV-003`, `GIT-003`, `DEV-002`.

#### `FAB-002` · Fabric como Orquestador Principal y Provider-Neutral
* **Estado:** VIGENTE
* **Decisión vigente:** Cuando Fabric esté disponible y una tarea pueda ejecutarse mediante él, será la vía normal de ejecución asistida. Fabric gobierna Runner/workers, proveedores, worktrees, ejecución, supervisión, recuperación, tests, evidencia, reconciliación, promoción e integración según capacidades implementadas y políticas aprobadas.
* **Origen / Fuente primaria:** `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md`.
* **Dirección evolutiva:** Fabric deberá reducir sistemáticamente corta/pega de comandos, transferencia manual de contexto/evidencia, gestión manual de worktrees, relanzamientos, tests repetitivos, reconciliaciones triviales y encadenado manual de fases.
* **Objetivo de fábrica:** una proporción creciente del ciclo `IDEA → ESPECIFICACIÓN → EJECUCIÓN → TESTS → REVISIÓN → INTEGRACIÓN` debe poder ser orquestada automáticamente.
* **Límite de autonomía:** decisiones funcionales, arquitectónicas, aceptación de riesgos, conflictos semánticos no resolubles y acciones de alto impacto permanecen bajo Dirección.
* **Indicador rector:** maximizar trabajo correcto, probado e integrable terminado por tiempo e intervención humana.
* **Aplicación específica a automatizaciones administrativas:** El modelo integral aprobado el 10/10/2026 separa el carril horizontal QCC/AUTO TWIN del carril de capacidad operativa CRM y permite su ejecución paralela bajo Work Orders y worktrees aislados; Fabric deberá orquestarlos sin fusionar ownership ni contratos.
* **Relaciones relevantes:** `GOV-002`, `GOV-003`, `GIT-003`, `DEV-003`, `DEV-004`, `ARCH-005`, `WEB-005`, `TWIN-007`.


---

#### `FAB-003` · Fabric Software Factory V1 como Fábrica de Desarrollo Gobernada en Servicio
* **Estado:** VIGENTE
* **Decisión vigente:** Fabric Software Factory V1 queda reconocida como infraestructura propia, integrada y operativa de fábrica de software para campañas de desarrollo gobernadas. `FCP-1…FCP-12` se declaran cerradas dentro de su alcance acreditado y la campaña correctiva P0 queda reconocida como cerrada. Fabric continuará siendo vía ordinaria de orquestación cuando sea adecuada, bajo Work Orders, Runner, tests, evidencia, Git gobernado y autorización humana cuando proceda.
* **Origen / Fuente primaria:** `20261107_resolucion_fabric_v1_cierre_fcp_puesta_servicio_gobernada.md`.
* **Baseline histórica del cierre:** `develop` en `e7f27e02b9063f049717796899acf566e0af4efa`, procedente de PR #37; la baseline es referencia histórica y no inmoviliza futuras revisiones.
* **Régimen operativo:** puesta en servicio ampliada, progresiva y gobernada. No autoriza auto-merge irrestricto, autoaprobación, autopromoción de alto impacto, modificación autónoma de arquitectura, acceso general a secretos/datos personales ni ejecución desatendida de alto privilegio.
* **Etapa post-FCP:** operacionalización, productividad, automatización y explotación de las capacidades existentes. Debe priorizarse la reducción de corta/pega, transferencia manual de contexto/evidencia, relanzamientos, gestión manual de worktrees e intervención humana mecánica.
* **Memoria operativa:** Fabric deberá evolucionar hacia trazabilidad estructurada de Work Order → job/pipeline → attempt → provider → Runner → worktree → ejecución → tests → evidencia → checkpoint/commit → promoción/cierre, reutilizando antes el ledger, checkpoints, estados, historial y evidencias existentes.
* **Multiproveedor:** se reafirma `GOV-002`; los handoffs entre proveedores deberán ser gobernados y no podrán eludir gates, permisos ni acceptance.
* **Invariantes:** `GOV-003`, `GIT-003`, `SEC-001`, separación de autoridad, provider-neutrality, tests, evidencia, ownership y autorización humana donde corresponda.
* **Relaciones relevantes:** `GOV-001`, `GOV-002`, `GOV-003`, `DEV-002`, `DEV-003`, `DEV-004`, `GIT-001`, `GIT-003`, `FAB-001`, `FAB-002`, `SEC-001`.

---

#### `FAB-004` · Work Order Factory, Gemini, DAG y Self-Healing — Ampliación Post-FCP de Fabric
* **Estado:** VIGENTE (aprobada por Dirección el 29/11/2026; programa autorizado, no declarado implementado).
* **Origen / Fuente primaria:** `20261129_resolucion_fabric_work_order_factory_gemini_self_healing.md` (secciones 1–10).
* **Decisión vigente:** Se aprueba Work Order Factory (`WOF`) como capacidad interna de Fabric, no orquestador alternativo, para transformar objetivos autorizados y fallos en WO compatibles con los contratos existentes; integrar Google Gemini como tercer proveedor; ampliar DAG, Failure/Retry Intelligence, Safe Recovery y memoria operativa. Desarrolla `FAB-003` sin sustituirlo ni reabrir FCP o P0. Se prohíbe duplicar los motores materializados; reutilizar FCP-5…12 y demás infraestructura antes de crear componentes. No se autoriza reescribir Fabric.
* **Continuidad operativa:** Knowledge, IT (Trend Intelligence), Email y QCC/Mercurio (`HUMAN_ONLY`) no se interrumpen ni se subordinan a WOF. El quinto carril Fabric/WOF usa Fabric estable, rama `feature/*`, worktree, ownership, pruebas y estado aislados. Las ejecuciones activas mantienen sus versiones y contratos compatibles; no se actualizan procesos en curso ni comparten colas/recursos mutables incompatibles. Scheduler y recursos ajustan concurrencia a capacidad real y evitan inanición. Resolver colisiones antes de ejecutar; detener individualmente ejecuciones inseguras. Activación aislada → sombra → pilotos → promoción gobernada, con desactivación y retorno a estable.
* **WOF / Context JIT:** `OBJETIVO AUTORIZADO → CONTEXT JIT → PLAN → WO / DAG → VALIDACIÓN → FABRIC / RUNNER → TESTS → EVIDENCIA → RECUPERACIÓN O CIERRE → CONTINUACIÓN`. Recuperar Git real, resoluciones vigentes, contratos, tests, evidencias e historial; separar hechos de hipótesis; detectar ambigüedades, dependencias, superficies y ownership. WO provider-neutral con alcance, invariantes, prohibiciones, pruebas, aceptación, evidencia y política Git. Identidad, versión, objetivo y baseline trazables; deduplicación y envío idempotente. Revalidar cambios materiales de alcance, plan o autorización. Borrador no equivale a aprobación; ejecución automática solo bajo autorización explícita o política aprobada. Reusar contratos, validadores y servicios.
* **Gemini:** tercer proveedor complementario a Claude y Codex, preferentemente API para inferencia estructurada, vía Provider Router y contratos provider-neutral, sin dependencias Google en el núcleo. Funciones iniciales: generar/revisar WO, planificar DAG, analizar dependencias, diagnosticar causas raíz y recuperación, contraste independiente cuando aporte valor. Fabric/Runner asignan ejecución de código al proveedor adecuado. Benchmark de WO/fallos históricos con disponibilidad, compatibilidad, calidad, latencia y coste. Credenciales externas, minimización/redacción, outputs estructurados validados, límites de contexto y consumo, timeouts, fallback y registro proveedor/modelo. Modelo, tarifa y cuota de producción no fijados: requieren verificación y aprobación operativa. No multiproveedor por defecto en cada tarea; contraste según riesgo, complejidad y coste.
* **DAG:** preferente para campañas complejas o multifase con dependencias/paralelismo útil; no DAG artificial en tareas simples. Extender motor existente: validar planes WOF, aciclicidad, dependencias, recursos, ownership y contratos; paralelizar nodos desacoplados, bloquear descendientes de fallos y continuar desde checkpoints verificables sin repetir nodos aprobados con evidencia válida. Cambios de baseline, inputs o contratos invalidan solo evidencia afectada y recalculan dependencias pertinentes. Recuperación, reanudación e integración idempotentes, auditables y sujetas a promoción. Cierre de DAG exige nodos obligatorios y gates de integración superados.
* **Self-Healing:** evolucionar Failure/Retry Intelligence y Safe Recovery, sin recuperación competidora. `DETECTAR → DIAGNOSTICAR → CLASIFICAR → RECUPERAR/CORREGIR → VALIDAR → REGISTRAR → REANUDAR O ESCALAR`. Prioridad a reglas deterministas para fallos conocidos; IA cuando aporte valor. Política por fallo:
  - transitorio/timeout/proveedor caído: retry acotado, backoff, recuperación o fallback gobernado;
  - Runner/entorno/evidencia incompleta: reconciliar, preservar trabajo válido y repetir solo comprobaciones necesarias;
  - compilación/regresión: diagnóstico y WO-FIX vinculada al nodo original con alcance heredado y tests, solo si es necesario modificar código;
  - ownership/integración: bloquear superficies afectadas y reconciliar solo bajo política autorizada;
  - incumplimiento contractual, ambigüedad funcional, secretos o riesgo elevado: escalar a Dirección sin ampliar permisos ni alcance.
  Mantener trazabilidad padre/hijo, baseline, intentos y evidencias; presupuestos máximos por WO/campaña de intentos, tiempo y coste, detección de bucles y circuit breaker. Prohibido reiniciar campañas completas por defecto, descartar cambios válidos, debilitar tests, fabricar evidencia, alterar aceptación o conceder permisos adicionales para aparentar recuperación. Fallo persistente/no clasificable: escalar con evidencia y próximos pasos.
* **Memoria y reutilización:** ampliar memoria existente `objetivo → WO → DAG/nodo → intento → proveedor → Runner/worktree → diff/tests/evidencia → diagnóstico/recuperación → commit/promoción/cierre`. Patrones de recuperación validados y versionados reutilizables; IA no adquiere autoridad normativa. Separar núcleo común (WO, DAG, routing, workers, recursos, evidencia, recuperación, observabilidad, políticas) de adapters/contratos de dominio; no acoplar a CRM jurídico, rutas personales, proveedor o datos de una empresa. Reutilizar Fabric para escritos jurídicos, reporting, publicaciones, conocimiento, inteligencia de mercado y desarrollo tecnológico del grupo sin clonarlo ni sustituir contratos por defecto. Cada dominio conserva reglas, datos, permisos, supervisión humana y aceptación. Aislamiento por proyecto y organización antes de servicios a terceros. Titularidad, comercialización y eventual sociedad tecnológica requieren decisiones posteriores; no se constituye sociedad ni se autoriza acceso cruzado a datos. Global Moviliti Group es denominación prevista.
* **Programa:** WOF-00…08 según planificación inicial de la resolución (proyección en `06`), ajustable tras WOF-00 sin cambiar objetivos ni invariantes. Trabajos independientes en paralelo mediante DAG/worktrees coordinados. No fijar rutas, schemas ni contratos nuevos sin inspección.
* **Primera actuación obligatoria:** `FAB-WOF-00 — WORK ORDER FACTORY / GEMINI / DAG / SELF-HEALING CAPABILITY AUDIT`: diagnóstico de solo lectura respecto al código y ejecuciones activas, con Fabric estable y entorno aislado. Entregar baseline Git real, inventario con evidencia de contratos/DAG/recovery/router/ledger/recursos, capacidades y carencias, riesgos de colisión, recursos, propuesta incremental, DAG de implementación y aceptación. Implementar después de inventariar reutilización y resolver bloqueos arquitectónicos; activación gradual acreditada.
* **Aceptación de cierre:** generación de WO válidas y rechazo de inválidas; DAG con dependencias/paralelismo seguro; continuidad de carriles; recuperación de timeout, proveedor caído, Runner interrumpido y evidencia incompleta; WO-FIX con regresión; rechazo de cambios fuera de scope; reanudación tras reinicio sin duplicados; límites de coste/reintentos; fallo cerrado sin autorización; reutilización en proyecto aislado distinto del CRM. Tests unitarios, contractuales, integración, E2E y regresión según proceda, sin datos reales de clientes; diff, evidencia, estado Git y promoción gobernada.
* **Métricas:** baseline WOF-00; tiempo hasta WO ejecutable y cierre, intervenciones manuales/WO, recuperaciones válidas sin intervención, reejecuciones evitadas, éxito al primer intento, coste/WO cerrada, throughput de campañas y regresiones. Separar avance de fase y potencia global; no fijar porcentajes actuales sin auditoría. Objetivo: trabajo correcto, probado e integrable por unidad de tiempo, coste e intervención humana.
* **Gobierno e invariantes:** Dirección Humana conserva decisión final; ChatGPT dirección técnica, arquitectura, contratos y aceptación; Fabric planifica/ejecuta dentro de límites; Runner y proveedores ejecutan, no gobiernan. Sin desarrollo directo en main, autoaprobación, auto-merge irrestricto, autopromoción de alto impacto, cambios arquitectónicos no autorizados ni acceso general a secretos/datos personales. Respetar `FAB-003`, `GOV-001/002/003`, `FAB-001/002`, `GIT-001/003`, `DEV-002/003/004`, `SEC-001`.

---

### 5. SEGURIDAD Y PROTECCIÓN DE SECRETOS (`SEC`)

#### `SEC-001` · Prohibición de Versionar Secretos, Credenciales y Certificados en Git
* **Estado:** VIGENTE
* **Decisión vigente:** Queda estrictamente prohibido incluir en commits, staged files o versionar en Git archivos `.env`, `.env.local`, tokens de acceso, contraseñas, certificados digitales (pfx/p12), OAuth secrets o claves privadas de APIs.

  Los secretos y variables de entorno sensibles deben suministrarse exclusivamente mediante almacenamiento local ignorado por Git o variables de entorno del sistema operativo.
* **Origen / Fuente primaria:** `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md` (Sec. XXII) y `012_gobierno_codigo_y_ramas_git.md` (Sec. 4).
* **Justificación documentada:** Proteger la seguridad del despacho, garantizar la confidencialidad de los datos de clientes y prevenir la filtración accidental de credenciales en el repositorio.
* **Invariantes:**
  - Uso obligatorio y mantenimiento estricto del archivo `.gitignore` en la raíz del proyecto.
  - Prohibida la inclusión de certificados digitales reales o claves de producción en el árbol del repositorio Git.
* **Evolución y modificaciones:** Complementa `GIT-001` (Protección de la rama estable).
* **Relaciones relevantes:** Invariante transversal de seguridad aplicable a todos los módulos y componentes del ERP.

---

## SECCIÓN III: INFORMACIÓN TÉCNICA NO NORMATIVA

*(Los contenidos integrados en esta sección poseen carácter estrictamente informativo, diagnóstico o de hoja de ruta. No constituyen normas de obligado cumplimiento ni decisiones de arquitectura).*

### 1. EVOLUCIÓN FABRIC FORMALIZADA

La divergencia histórica entre el modelo centrado en Claude y la implementación multiprovider/multiworker queda resuelta normativamente por `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md`.

La evolución actual se representa mediante `GOV-002`, `GIT-003`, `FAB-002` y `FAB-003`, conservando la trazabilidad de `GOV-001`, `GIT-002` y `FAB-001`.

---

### 2. ESTADO TÉCNICO RELEVANTE (NO NORMATIVO)
*(Fuentes: `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md`, `20260809_resolucion_blindaje_codigo_auditorias_y_tests_robustos.md`, `hojaruta_4semseptiembre.txt`)*

- **Métricas de madurez global (Auditoría de Agosto 2026):**
  - Avance funcional global del ERP: ~81%.
  - Madurez técnica del backend y gobierno de código: ~82%.
- **Cobertura de tests y blindaje contractual:**
  - Despliegue de suites de tests de servicio e integración sobre los módulos centrales.
  - Dataset E2E ficticio plenamente funcional y reproducible para pruebas de no regresión.
- **Estado de congelaciones de módulos (Septiembre 2026):**
  - Módulo **Social Media V1**: Congelado y cerrado formalmente por Claude en commit `cabe90e` (`FORMAL_CLOSURE=CLOSED`).
  - Módulo **State-Aware + Safe Recovery**: Congelado y cerrado formalmente por Claude en commit `2c0f73c` (`FORMAL_CLOSURE=CLOSED`).
- **Diagnóstico operativo en Runner V2.0:**
  - Detección de fallo tipo `EXECUTOR_EXCEPTION` por ausencia del archivo `git_before.txt` tras retornos exitosos del ejecutor Claude, requiriendo una fase de hardening en la versión V2.1.

---

### 3. FABRIC V1 · CIERRE FCP Y ETAPA POST-FCP (ESTADO TÉCNICO NO NORMATIVO)

El Fabric Closure Program dejó de ser un roadmap pendiente. La resolución aprobada `20261107_resolucion_fabric_v1_cierre_fcp_puesta_servicio_gobernada.md` (`FAB-003`) reconoce normativamente el cierre de `FCP-1…FCP-12`, el cierre de la campaña correctiva P0 y la puesta en servicio ampliada, progresiva y gobernada de Fabric Software Factory V1.

Estado técnico de referencia al 7 de noviembre de 2026:

- `FCP-1…FCP-12`: **COMPLETADOS E INTEGRADOS**.
- Campaña P0: **CERRADA**.
- Baseline histórica del cierre: `develop` en `e7f27e02b9063f049717796899acf566e0af4efa` (PR #37).
- Fabric V1: **OPERATIVA PARA CAMPAÑAS GOBERNADAS**.
- Autonomía irrestricta / auto-merge / autoaprobación: **NO AUTORIZADOS**.
- Etapa siguiente: **operacionalización, productividad, automatización y reducción de intervención manual**.

Capacidades FCP materializadas:

FCP-1 Canonical Base & Integration Manager — CLOSED
FCP-2 Semantic Reconciliation Pipeline — CLOSED
FCP-3 Autonomous Promotion — CLOSED
FCP-4 Worktree Lifecycle Manager — CLOSED
FCP-5 Pipeline / DAG Engine — CLOSED
FCP-6 Failure / Retry Intelligence — CLOSED
FCP-7 Provider Router — CLOSED
FCP-8 Validation & Evidence Engine — CLOSED
FCP-9 Scheduler & Parallel Execution — CLOSED
FCP-10 Resource / Quota Manager — CLOSED
FCP-11 Observability / Control Plane — CLOSED
FCP-12 Self-Dogfood & Closure — CLOSED

La evolución posterior no se organiza automáticamente como `FCP-13`. Debe reutilizar y conectar primero las capacidades existentes y priorizar reducción de copy/paste, handoff gobernado entre proveedores, trazabilidad operacional, explotación del Control Plane, automatización de pipelines y medición real de productividad.

---

La evolución post-FCP WOF/Gemini/DAG/Self-Healing ha sido autorizada mediante `FAB-004` el 29/11/2026; planificación y estado de referencia en `06`. No equivale a cierre técnico del programa.

---

### 4. INFORMACIÓN OPERATIVA HISTÓRICA PERTINENTE (NO NORMATIVA)
*(Fuentes: `001_metodologia_trabajo.md`, `012_gobierno_codigo_y_ramas_git.md`, `016_sistema_trabajo.md`)*

- **Fase de arranque técnico (Abril 2026):** Definición de la estructura inicial de carpetas del proyecto y entregas mediante copias manuales de código (`001`).
- **Institucionalización de Git (Mayo 2026):** Transición desde el desarrollo sin control de versiones formal hacia la adopción oficial del flujo de ramas `main`, `develop`, `feature/*` y `hotfix/*` (`012`).
- **Adopción de QA-DEV-001 (Junio 2026):** Abandono de la sustitución masiva de archivos tras detectar sobrescrituras accidentales de código, imponiendo el protocolo quirúrgico por parches Bash (`016`).

---

> ESTADO: 01_GOBIERNO_DESARROLLO_FABRIC — APROBADO POR DIRECCIÓN
