# `01_GOBIERNO_DESARROLLO_FABRIC.md` — FUENTE MAESTRA DE GOBIERNO, METODOLOGÍA DE DESARROLLO Y ORQUESTACIÓN FABRIC

**Proyecto:** Quesada Abogados CRM
**Naturaleza del Documento:** Fuente Maestra Consolidada 01 de 06
**Estado:** APROBADO POR DIRECCIÓN
**Trazabilidad:** Construido a partir del Registro Canónico Aprobado (`00_MASTER_INDEX.md`).
**FUENTES NORMATIVAS BASE:** `001_metodologia_trabajo.md`, `012_gobierno_codigo_y_ramas_git.md`, `016_sistema_trabajo.md`, `20260809_resolucion_blindaje_codigo_auditorias_y_tests_robustos.md`, `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md`, `20260912_resolucion_modelo_direccion_tecnica_y_ejecucion_claude.md`, `20260914_resolucion_sistema_hibrido_tuberias_worktrees_claude.md`, `20261005_resolucion_fabric_multiproveedor_orquestacion_y_cierre_provider_neutral.md`, `20261010_resolucion_modelo_integral_automatizaciones_administrativas.md`, `20261012_resolucion_direccion_tecnica_eficiente_resolutiva_no_divagante_chatgpt.md`, `20261107_resolucion_fabric_v1_cierre_fcp_puesta_servicio_gobernada.md`, `20261129_resolucion_fabric_work_order_factory_gemini_self_healing.md`, `20261201_resolucion_fabric_wof_dogfood_self_healing_regresion.md`, `20261208_FAB-005_ADENDA-01_KNOWLEDGE.md`, `20261212_resolucion_ARCH-006_motores_transversales_composicion.md`, `20261212_resolucion_FIN-001_financial_intelligence_engine.md`.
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
* **Evolución operativa según `ARCH-006` y `FIN-001`:** WOF mantiene prioridad de cierre. Se congela temporalmente el nuevo desarrollo Knowledge, IT y QCC hasta disponer del nuevo Fabric en condiciones de uso gobernado; no se detienen servicios, ejecuciones ya autorizadas ni se alteran datos/contratos. Email no está incluido en la congelación. FIN-00 se autoriza en objetivo y alcance de auditoría, con Fabric estable, WO y permisos explícitos, carril independiente y recursos verificados; no retrasar WOF, no modificar Fabric Core ni carriles congelados, no usar candidato WOF no promovido. No se autoriza shell global, push, merge ni activación por estas resoluciones. PIE y ampliación PR se evaluarán tras cierre y auditoría WOF; no se autorizan aquí. Autoridad normativa en `02`: `20261212_resolucion_ARCH-006_motores_transversales_composicion.md` y `20261212_resolucion_FIN-001_financial_intelligence_engine.md`.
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

#### `FAB-005` · WOF — Dogfood, Self-Healing y Regresión Recuperable
* **Estado:** VIGENTE (aprobada por Dirección el 01/12/2026; requisitos autorizados, no certificados como implementados).
* **Origen / Fuente primaria:** `20261201_resolucion_fabric_wof_dogfood_self_healing_regresion.md` (secciones 1–8).
* **Evolución complementaria vigente:** Adenda 01 de `FAB-005` (`20261208_FAB-005_ADENDA-01_KNOWLEDGE.md`, aprobada el 08/12/2026). Las cifras de 18 casos de la resolución matriz (secciones 1–8 siguientes) corresponden al corpus inicial; el corpus vigente de triage y certificación DAG-05 comprende 30 referencias (10 IT + 8 WOF + 12 Knowledge), sin presumir 30 defectos independientes. Ver Adenda 01 al final de esta decisión.
* **Relaciones relevantes:** `FAB-004`, `FAB-003`, `FAB-001/002`, `GOV-001/002/003`, `GIT-001/003`, `DEV-002/003/004` y `SEC-001`.

**1. Objeto y decisión**

Se dispone incorporar al programa vigente de Work Order Factory el corpus de incidencias reales recogidas durante el desarrollo paralelo de Trend Intelligence (IT DAG01–04) y del propio WOF (DAG01–03). Los dieciocho casos enumerados en esta resolución pasan a constituir requisitos de diagnóstico, planificación y validación del programa, sujetos al inventario de capacidades existentes y a los contratos vigentes.

El objetivo es reducir la intervención manual, la repetición de trabajo válido, el consumo innecesario de proveedores y los bloqueos recuperables, sin sacrificar seguridad, robustez, trazabilidad ni control de Dirección. Fabric deberá evolucionar hacia una fábrica que diagnostique, recupere, valide y encadene trabajo correcto e integrable, no simplemente una infraestructura que ejecute más código.

Se desarrollan FAB-004, FAB-003, FAB-001/002, GOV-001/002/003, GIT-001/003, DEV-002/003/004 y SEC-001. Se reutilizarán los motores de FCP-5…12 (DAG, Failure/Retry Intelligence, Provider Router, Validation & Evidence, Scheduler, Resource/Quota, Control Plane y Self-Dogfood), Runner y las capacidades WOF ya implementadas. Queda prohibido crear un orquestador o taxonomía de estados paralelos por defecto.

**2. Corpus de dogfood obligatorio**

Las prioridades P0/P1 de esta relación son relativas al backlog WOF, no al P0 histórico de FAB-003. Los identificadores son referencias de requisitos y no obligan a crear nuevos enums ni módulos. Cada caso debe mapearse a evidencia, contrato, implementación y prueba existente antes de decidir si requiere cambios.

**2.1. Incidencias procedentes de IT**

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

**2.2. Incidencias del propio WOF**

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

**3. Secuencia de desarrollo y dependencias**

Se mantiene la planificación por fases WOF-00…08 establecida en FAB-004. Los DAG siguientes son agrupaciones de ejecución, no una arquitectura alternativa ni una declaración de cierre de fases.

1. **DAG-03, lote 1:** terminar la regresión y consolidación en curso, revisar evidencias y preparar la integración gobernada. No ampliar su alcance por este backlog. El último HEAD conocido al preparar el backlog era `8c48c881edafccca6f0f44cbf1cbd7cbf0b46cba`; nueve suites WOF y Director aceptados, tres suites nativas pendientes de resultado. Este dato es histórico, no una certificación actual.
2. **WOF-05C:** completar la integración end-to-end de los nueve motores. Sus gates deberán preservar el aislamiento de aceptación, separación entre preview, autorización y ejecución, y evidencia nativa. No activar Gemini real sin configuración, política, presupuesto y benchmark autorizados.
3. **FAB-WOF-06-IT-DOGFOOD-TRIAGE:** auditoría de solo lectura, ampliada a los 18 casos, antes de implementar DAG-04. Por caso: referencia de evidencia, causa acreditada o hipótesis, contrato, módulo, tests existentes, clasificación REUSE / EXTEND / MISSING / OUT_OF_SCOPE, ownership, dependencias, riesgo, aceptación y propuesta de coste. No modificar código ni otros carriles durante el diagnóstico. Revalidar baseline real; no repetir íntegramente WOF-00 sin necesidad.
4. **DAG-04:** Advanced Self-Healing y recuperación, en los bloques de la sección 4, sujetos al resultado del triage y a WO autorizadas.
5. **DAG-05:** WOF-07/08, memoria operativa, métricas, encadenamiento de cierre, benchmark de Gemini en sombra, corpus de los 18 casos, pilotos aislados, regresión y certificación final.

**4. Programa DAG-04 — Advanced Self-Healing**

| Bloque | Objetivo | Entregable y gate |
|---|---|---|
| DAG-04A · Evidence & Acceptance | Identidad, verdict, correlación, checkpoints y gates | Recibos verificables, resultados contradictorios no certificables, aceptación local y conjunta diferenciadas. Incluye identidad LF/CRLF y recuperación de producto cuando proceda. |
| DAG-04B · Operational Intelligence | Preflight, compatibilidad, ownership, inventario y observabilidad | Diagnóstico accionable bajo identidad real del worker; inventario con cobertura, frescura y conflictos; compatibilidad previa y capacidad gobernada. |
| DAG-04C · Recovery & WO-FIX | Clasificación, recuperación determinista, fallback, WO-FIX y reanudación | Recuperación selectiva con presupuestos, reconciliación de estados, invalidación de evidencia afectada y tests de regresión; escalado de riesgos o incertidumbre. |
| DAG-04D · Regression Recovery | Aislamiento, contención, recuperación de pruebas y cierre reutilizable | Recibos por suite, diagnóstico de test bloqueado, contención acreditada, cero llamadas reales en regresión offline y recuperación idempotente. |

A y B podrán desarrollarse en paralelo solo si el triage acredita ownership y contratos desacoplados. C y D consumirán contratos ya integrados o explícitamente fijados, con dependencias reales satisfechas. Una arista de DAG no transfiere automáticamente código entre worktrees. Se definirá un gate conjunto obligatorio sobre un árbol combinado; no se declarará cerrado DAG-04 con pruebas obligatorias pendientes.

**5. Gobierno de recuperación y aceptación**

El ciclo será DETECTAR → DIAGNOSTICAR → CLASIFICAR → RECUPERAR/CORREGIR → VALIDAR → REGISTRAR → REANUDAR O ESCALAR.

- **Entorno, disponibilidad o fallos de protocolo:** primero diagnóstico y recuperación deterministas, con reintentos limitados, backoff y fallback compatible. No consumir una WO de código si basta una operación segura de recuperación autorizada.
- **Defectos de código:** WO-FIX vinculada al objetivo, nodo, intento y baseline, con alcance y presupuesto heredados, pruebas originales y regresiones. No relajar oráculos ni umbrales para obtener aceptación.
- **Conflicto, riesgo, falta de autorización o evidencia ambigua:** fallo cerrado y escalado a Dirección; no ampliar permisos, decidir arquitectura o adoptar el PASS más favorable.

El historial de intentos y estados es inmutable. Una recuperación emitirá un nuevo recibo vinculado; nunca convertirá retrospectivamente FAILED o BLOCKED en SUCCESS. La reutilización de evidencia exige identidad comprobada del árbol relevante, baseline, inputs, dependencias, comandos, entorno relevante y alcance, así como vigencia. Se invalidarán solo las comprobaciones y descendientes afectados por cambios materiales; las independientes y válidas se preservarán.

Los límites de trabajo, disponibilidad, tiempo y coste serán explícitos, con circuit breaker. Se acreditará la terminación de procesos propios y descendientes antes de recuperar operaciones cuya seguridad dependa de ello; no terminar procesos ajenos. El aislamiento de pruebas no se confundirá con una garantía universal de sandbox.

**6. Continuidad, recursos y autoridad**

Se mantiene el quinto carril Fabric/WOF separado de Knowledge, IT, Email y QCC/Mercurio. El controlador estable, colas, estados y worktrees de los otros carriles quedan protegidos; no se actualizarán ejecuciones en curso ni se modificará `main` directamente. Se respetarán las políticas HUMAN_ONLY de QCC y los controles Git de FAB-003/004 y GIT-003.

Se reconoce que la admisión atómica solo puede acreditarse respecto de participantes del mecanismo común. La observación de ocupación externa no garantiza exclusión global frente a carriles no participantes. No se afirmará tal garantía ni se inferirá inactividad por antigüedad o coincidencia histórica. Ante ownership desconocido, fallar cerrado respecto al alcance afectado. El retiro de worktrees requiere procedimiento gobernado.

La aprobación del corpus y de los objetivos de mejora no autoriza por sí misma cada WO, ampliación de scope, acceso a secretos, activación de proveedor vivo, modificación de configuración global, host privilegiado, autoaprobación ni promoción. Dirección Humana conserva la decisión final; ChatGPT dirige arquitectura, contratos y aceptación; Fabric planifica y ejecuta dentro de las autorizaciones; Runner y proveedores ejecutan, no gobiernan.

**7. Memoria, métricas y certificación DAG-05**

WOF deberá convertir las incidencias en patrones versionados y reproducibles, conservando el historial y la trazabilidad. Los 18 casos se materializarán como fixtures sintéticas y pruebas de regresión según el resultado del triage, incluyendo fallos inyectados, concurrencia, reinicio, compatibilidad, rollback y reanudación. No copiar datos reales de clientes, secretos ni rutas personales a fixtures o prompts. Gemini podrá contrastar diagnósticos históricos en sombra bajo política autorizada, sin autoridad de aprobación o ejecución por sí mismo.

Se medirán, con denominadores y cobertura explícitos:

- Tiempo objetivo→WO válida y WO→cierre; éxito al primer intento y throughput de trabajo correcto e integrable.
- Intervenciones humanas y lanzadores específicos por WO/campaña; recuperaciones deterministas y asistidas por IA.
- Intentos de trabajo frente a disponibilidad, fallback, coste por WO cerrada y reejecuciones evitadas.
- Latencia y cobertura de ownership, conflictos reales y falsos bloqueos; verdict inválido, resultados ambiguos y gates mal ubicados.
- Timeouts, eficacia de contención, reutilización válida de evidencia y cierre/promoción acreditados.

Se partirá de las mediciones disponibles de WOF-00 y se completará la baseline faltante antes de fijar umbrales cuantitativos o declarar mejoras porcentuales. Separar avance de fase y potencia global. El cierre exige resultados verificables del corpus, tests de integración y regresión según proceda, diff, Git, evidencias, rollback y promoción gobernada. No se presupone que una fase esté implementada por su numeración ni que los 18 casos estén resueltos por esta resolución.

**Fuentes y límites de evidencia (resolución, sección 8):**

**Fuentes directas:**

- `FAB_WOF_DOGFOOD_BACKLOG_20261201.md`, 01/12/2026, backlog consolidado IT + WOF. SHA-256: `0d7d5ca3faf5f693927fc8b1b24bc4d2276191df8659c397b1db88c979d99326`.
- `FAB_WOF_INFORME_LECCIONES_IT_DAG01_04_20261201 (1).md`, 01/12/2026, identificador FAB-WOF-DOGFOOD-IT-01. SHA-256: `3257c26fb4132da77a8406536a582513406522938315d70e1b7112c60ab9e6bd`.
- `20261129_resolucion_fabric_work_order_factory_gemini_self_healing.md` (FAB-004); fuentes maestras `01_GOBIERNO_DESARROLLO_FABRIC.md` y `06_ESTADO_ROADMAP_ECOSISTEMA.md`.

El informe IT aporta referencias a evidencias primarias y resultados de suites seleccionadas, no certificación integral del CRM ni de ownership actual. No se han reabierto individualmente todos esos artefactos ni inspeccionado el repositorio vivo para redactar esta resolución. Las causas no demostradas permanecerán como hipótesis hasta el triage. No se acredita promoción IT ni cierre actual de DAG-03 por este texto.

**Invariante de consolidación:** conserva FAB-003 y FAB-004, el cierre FCP/P0, los históricos y las referencias de evidencia; no se acredita cierre técnico por el registro documental.

---

##### FAB-005 · Adenda 01 — Dogfood Knowledge y resiliencia operativa de Fabric Core

* **Estado:** VIGENTE (ratificada por Dirección el 08/12/2026; complementaria de FAB-005, sin ID canónico nuevo).
* **Fuente complementaria:** `20261208_FAB-005_ADENDA-01_KNOWLEDGE.md` (secciones 1–5).
* **Interpretación:** el corpus vigente es de 30 referencias (15 P0 y 15 P1, prioridades relativas al programa); las correspondencias preliminares siguen siendo hipótesis a contrastar. No supone autorización de ejecución, push, merge, activación o limpieza por sí sola.

**1. Objeto**

Incorporar al programa existente WOF / Advanced Self-Healing las doce incidencias del informe de Knowledge R6 de 08/12/2026. El corpus pasa de 18 a 30 referencias de requisitos tras la aprobación de esta adenda. No se presupone que sean causas independientes, defectos acreditados del núcleo ni funcionalidades pendientes en todos los casos.

Se mantienen FAB-005, su arquitectura, las fases WOF-00…08, DAG-04A/B/C/D y DAG-05. Las responsabilidades de Provider Manager, Worktree Manager, Checkpoint Manager, Process Supervisor, Artifact Guard y Validation Engine se asignarán a capacidades existentes o extensiones justificadas tras triage, sin crear un orquestador paralelo ni un nuevo carril de desarrollo. Las capacidades transversales pertenecen a Fabric Core; WOF las consume y coordina dentro de sus contratos.

**2. Corpus adicional y aceptación mínima propuesta**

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

**3. Continuidad y prioridades**

1. Continuar el cierre de WOF-SELF-01: revisar evidencias de la ejecución que reporta 166 tests y checkpoint `e52876359a175c6e9129600df38443723c7d56c6`; piloto de procedencia con Git real y validación de pins. No declarar certificación antes de los gates.
2. Triage incremental de las 12 referencias; reutilizar el inventario existente. Identificar carencias concretas en reconciliación de estados, recuperación y aceptación (DAG-04A/C).
3. Priorizar ownership y recuperación de worktrees, cuotas, heartbeats y timeouts en los contratos existentes de DAG-04B/C, según riesgos y dependencias acreditados.
4. Continuar D2B (perfiles de ejecución y piloto real), D3 (recuperación nativa e integración) y D4 (certificación), incorporando las observaciones pendientes de D2A y los casos del informe. Integrar gestión de recursos y almacenamiento donde corresponda sin duplicar Resource/Quota.
5. Completar las capacidades pendientes de C, D y DAG-05; conservar los gates conjuntos de FAB-005 y las condiciones de activación. No aplazar indefinidamente la puesta en servicio ni declarar que la adenda acredita implementación.

El dato de aproximadamente 4 GB libres procede de diagnósticos recogidos en el informe y no acredita el espacio disponible actual. Antes de nuevas operaciones intensivas de disco, comprobar espacio e inventariar de solo lectura worktrees, artefactos y evidencias. Si no existe margen suficiente, bloquear la operación afectada y escalar una propuesta de retención/archivado autorizada. No borrar candidatos, evidencias ni worktrees por esta adenda.

**4. Gobierno y certificación**

Se preservan la separación de carriles, controlador estable, historial inmutable, autoridad de Dirección, scopes, presupuestos, ownership, contención, política de proveedores y aceptación independiente. No se autoriza merge, push, activación, cambios globales de Git, limpieza destructiva, modificación de carriles activos ni WO productiva por la mera aprobación de esta adenda.

No se repiten regresiones completas ya acreditadas sin necesidad técnica: se verifica identidad, dependencias, entorno y vigencia; se conservan solo recibos reutilizables y se ejecutan los controles afectados y gates conjuntos que procedan. Cada defecto real de código requiere WO-FIX gobernada; incidencias de entorno admiten recuperación determinista limitada. No se relajan oráculos ni se transforma retrospectivamente FAILED/BLOCKED en SUCCESS.

DAG-05 incorpora los 30 casos de referencia al corpus de validación mediante fixtures sanitizadas, trazabilidad caso→contrato→prueba→resultado, pilotos en aislamiento y regresiones aplicables. Registrar métricas con denominadores: tiempo activo y espera, recuperaciones, intervención manual, regresiones evitadas, bloqueos injustificados, contención, throughput, ocupación de disco y cuota de suscripción. Distinguir consumo de cuota de cargos adicionales facturados. No fijar porcentajes de capacidad sin baseline acreditada.

**5. Fuente y alcance**

- Informe «FABRIC · Informe de incidencias y necesidades de robustecimiento», Knowledge R6, 08/12/2026, archivo recibido `Markdown pegado.md`, SHA-256 `ae33a74c2b9c1c2cc5dea96fcec620a378c38c45dee5400983ad7edfeb05f185` (bytes del archivo recibido).
- `01_GOBIERNO_DESARROLLO_FABRIC.md`, FAB-005, secciones 1–8; `06_ESTADO_ROADMAP_ECOSISTEMA.md`, programa DAG-04/DAG-05.
- Registro de ejecución WOF-SELF-01 comunicado el 08/12/2026: revisión del ZIP y piloto aún pendientes.

El informe de Knowledge no es una auditoría exhaustiva de Fabric Core. Esta adenda convierte sus incidencias en requisitos de triage y aceptación; no acredita sus causas ni ordena reimplementar componentes existentes. Tras aprobación, consolidar referencias en 00_MASTER_INDEX, 01_GOBIERNO_DESARROLLO_FABRIC y 06_ESTADO_ROADMAP_ECOSISTEMA sin alterar las decisiones históricas.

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

La evolución actual se representa mediante `GOV-002`, `GIT-003`, `FAB-002`, `FAB-003`, `FAB-004` y `FAB-005`, conservando la trazabilidad de `GOV-001`, `GIT-002` y `FAB-001`.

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

`FAB-005` (01/12/2026) desarrolla esa ampliación con 18 requisitos de dogfood; secuencia y gates en `06`. Los casos son requisitos de validación, no resultados certificados.

Adenda 01 de `FAB-005` (08/12/2026): amplía el corpus inicial de 18 a 30 referencias; triage incremental, resiliencia de Fabric Core, continuidad WOF-SELF-01 y D2B/D3/D4, recursos y certificación DAG-05. Fuente `20261208_FAB-005_ADENDA-01_KNOWLEDGE.md`. No acredita cierre técnico.

---

### 4. INFORMACIÓN OPERATIVA HISTÓRICA PERTINENTE (NO NORMATIVA)
*(Fuentes: `001_metodologia_trabajo.md`, `012_gobierno_codigo_y_ramas_git.md`, `016_sistema_trabajo.md`)*

- **Fase de arranque técnico (Abril 2026):** Definición de la estructura inicial de carpetas del proyecto y entregas mediante copias manuales de código (`001`).
- **Institucionalización de Git (Mayo 2026):** Transición desde el desarrollo sin control de versiones formal hacia la adopción oficial del flujo de ramas `main`, `develop`, `feature/*` y `hotfix/*` (`012`).
- **Adopción de QA-DEV-001 (Junio 2026):** Abandono de la sustitución masiva de archivos tras detectar sobrescrituras accidentales de código, imponiendo el protocolo quirúrgico por parches Bash (`016`).

---

> ESTADO: 01_GOBIERNO_DESARROLLO_FABRIC — APROBADO POR DIRECCIÓN
