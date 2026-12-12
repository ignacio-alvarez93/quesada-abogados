# `02_ARQUITECTURA_ERP_DATOS.md` — FUENTE MAESTRA DE ARQUITECTURA ERP, DATOS Y FRONTEND

**Proyecto:** Quesada Abogados CRM
**Naturaleza del Documento:** Fuente Maestra Consolidada 02 de 06
**Estado:** APROBADO POR DIRECCIÓN
**Trazabilidad:** Construido a partir del Registro Canónico Aprobado (`00_MASTER_INDEX.md`).
**FUENTES NORMATIVAS BASE:** `001_metodologia_trabajo.md`, `004_frontend_flet.md`, `005_modelo_datos_clientes.md`, `006_modelo_datos_expedientes.md`, `007_modelo_datos_economico_cobros.md`, `008_conciliacion_economica.md`, `009_modulo_fiscal.md`, `010_legacy_migracion_reconstruccion.md`, `013_estructura_repositorio.md`, `017_componentes_sistema.md`, `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md`, `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md`, `20261010_resolucion_modelo_integral_automatizaciones_administrativas.md`, `20261010_resolucion_panel_qcc_obligatorio_contexto_operativo_automatizaciones_administrativas.md`, `20261212_resolucion_ARCH-006_motores_transversales_composicion.md`, `20261212_resolucion_FIN-001_financial_intelligence_engine.md`.
**FUENTES INFORMATIVAS NO NORMATIVAS:** `018_informe_tecnico_cuadro_gris.md`, `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md` (secciones de estado técnico, porcentajes de avance y métricas históricas).

---

## SECCIÓN I: MARCO GENERAL Y ALCANCE

La presente Fuente Maestra consolida de forma unificada las decisiones normativas aprobadas sobre Arquitectura General del ERP, Modelo de Datos, Persistencia, Módulos Funcionales (Clientes, Expedientes, Económico, Conciliación, Fiscal, Legacy) y Frontend UI (Flet y componentes reutilizables).

Incluye asimismo el marco de motores transversales y composición (`ARCH-006`) y el dominio de inteligencia financiera (`FIN-001`), sin alterar las autoridades económicas y contables vigentes.

La Fuente Maestra no crea autoridad normativa por sí misma. Consolida las decisiones normativas aprobadas contenidas en las fuentes originales del proyecto Quesada Abogados CRM, preservando la jerarquía de capas, la centralización progresiva de la persistencia, la prohibición de lógica de datos en el frontend y el principio de una única fuente canónica de verdad por concepto.

---

## SECCIÓN II: DECISIONES NORMATIVAS APROBADAS (ARCH, DATA, UI, FIN)

### 1. ARQUITECTURA GENERAL DEL ERP (`ARCH`)

#### `ARCH-001` · Separación Estricta de Capas
* **Estado:** VIGENTE
* **Decisión vigente:** Desacoplamiento obligatorio de la arquitectura del ERP en 4 capas superpuestas e independientes:
  1. **Frontend / Presentación (Flet):** Responsable exclusivamente de la representación visual, la captura de datos de entrada, la navegación, la composición de componentes y la presentación de resultados o errores. No contiene reglas de negocio, lógica de persistencia ni consultas SQL.
  2. **Application / Services:** Coordinación de casos de uso del ERP, orquestación de flujos de trabajo, control de transacciones y comunicación entre presentación y dominio.
  3. **Dominio:** Lógica de negocio pura, cálculo de entidades, validaciones jurídicas, mappers y estados administrativos/documentales.
  4. **Persistencia / Infraestructura:** Acceso a datos, drivers de base de datos, consultas SQL/ORM, conexión centralizada y mappers de almacenamiento.
* **Origen / Fuente primaria:** `001_metodologia_trabajo.md` (Sec. 4.4) / `004_frontend_flet.md` (Sec. 5).
* **Justificación documentada:** Permitir la evolución del backend o el cambio futuro de la tecnología de frontend sin necesidad de reescribir la lógica de negocio ni las consultas a la base de datos, garantizando un sistema modular y escalable.
* **Invariantes:**
  - Queda estrictamente prohibido mezclar interfaz gráfica, lógica de negocio y acceso a la base de datos en el mismo módulo o archivo.
  - El frontend no condiciona ni limita la arquitectura del backend.
  - Las vistas UI nunca ejecutan consultas directas a la base de datos.
* **Evolución y modificaciones:** Desarrollada y profundizada por `013_estructura_repositorio.md` (Sec. 5) y `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md` (Sec. II).
* **Relaciones relevantes:** Conecta directamente con `UI-001` (Prohibición de SQL en Flet) y `ARCH-002` (Estructura física del repositorio).

#### `ARCH-002` · Estructura Física del Repositorio
* **Estado:** VIGENTE
* **Decisión vigente:** Organización obligatoria del repositorio en carpetas con responsabilidad única y acotada:
  - **`app/`:** Puntos de entrada principales y lanzadores operativos esenciales (`main.py`, `run_presentacion_asistida.py`). No se utiliza como almacén de scripts temporales.
  - **`backend/`:** Servicios de aplicación (`services/`), validadores (`validators/`) y lógica de negocio.
  - **`database/`:** Conexión centralizada (`connection.py`), esquemas SQL (`schema.sql`), migraciones versionadas y datos maestros.
  - **`frontend/`:** Vistas principales (`views/`), componentes reutilizables (`components/`) y estructuras de interfaz (`layouts/`).
  - **`docs/`:** Resoluciones normativas (`resolutions/`), informes técnicos e índices maestros del proyecto.
  - **`scripts/`:** Herramientas auxiliares técnicas de desarrollo (diagnósticos, parches, pruebas sintéticas, semillas).
  - **`tools/`:** Herramientas operativas consolidadas de uso estable por el despacho (`admin/`, `automation/`, `imports/`).
* **Origen / Fuente primaria:** `013_estructura_repositorio.md` (Sec. 3 a 10).
* **Justificación documentada:** Tratar el repositorio como una plataforma ERP modular empresarial, evitando la dispersión de archivos temporales y garantizando que cada componente o script tenga una ubicación clara según su función real.
* **Invariantes:**
  - `app/` no se utiliza para guardar scripts temporales de prueba.
  - `docs/` alberga la autoridad normativa histórica del proyecto.
  - Los scripts de desarrollo (`scripts/`) permanecen separados de las herramientas operativas estables del despacho (`tools/`).
* **Evolución y modificaciones:** Desarrolla y formaliza la estructura inicial básica planteada en `001_metodologia_trabajo.md` (Sec. 5).
* **Relaciones relevantes:** Conecta con `ARCH-001` (Separación de capas) y `SEC-001` (Seguridad en Git).

#### `ARCH-003` · Prohibición de Rutas Absolutas Personales
* **Estado:** VIGENTE
* **Decisión vigente:** Queda estrictamente prohibido incluir rutas absolutas locales de máquina (ejemplos tipo `C:\Users\Nacho\...`) como identidad canónica de recursos en el código fuente, configuraciones o registros de la base de datos.

  Todos los recursos, archivos, carpetas y configuraciones deben referenciarse mediante rutas relativas a la raíz del proyecto, identificadores lógicos externos, raíces configurables en infraestructura o variables de entorno.
* **Origen / Fuente primaria:** `001_metodologia_trabajo.md` (Sec. 4.1).
* **Justificación documentada:** Garantizar la portabilidad del ERP entre diferentes ordenadores, desarrolladores y entornos operativos sin provocar errores por falta de archivos o rutas inexistentes.
* **Invariantes:**
  - La ruta física concreta de un recurso es una propiedad del agente o entorno local, no una identidad lógica de la entidad en la base de datos.
* **Evolución y modificaciones:** Reafirmada e integrada en la normativa de gobierno de código por `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md` (Sec. XXIII).
* **Relaciones relevantes:** Conecta con `DOC-001` (Vigilancia de Box Drive) y `ARCH-004` (Arquitectura híbrida).

#### `ARCH-004` · Arquitectura Híbrida Cloud / Agentes Locales
* **Estado:** VIGENTE
* **Decisión vigente:** Definición estructural del ERP como un sistema híbrido que distingue dos tipos de componentes según sus requisitos de ejecución:
  - **Componentes Cloud-capable:** Procesos que pueden ejecutarse de forma centralizada en servidores o infraestructura Cloud (PostgreSQL/Supabase, sincronización de correos Gmail/IONOS, notificaciones programadas en outbox, Telegram, procesamiento DEHú no dependiente de certificado digital).
  - **Componentes Local-required (Agente local / Desktop):** Procesos que requieren ejecutarse en el entorno de escritorio del usuario (acceso a carpetas locales de Box Drive, automatización asistida Mercurio/Sedes con certificado digital local, OCR local, generación de documentos Word/PDF en filesystem local).
* **Origen / Fuente primaria:** `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md` (Sec. XXIV).
* **Justificación documentada:** Adaptarse a los requisitos técnicos de las sedes electrónicas públicas españolas (que exigen certificado local de usuario) sin renunciar a la centralización de datos y servicios en la nube.
* **Invariantes:**
  - No intentar cloudificar de forma prematura automatizaciones o procesos estrictamente dependientes de certificados o archivos del escritorio local.
  - No introducir dependencias innecesarias del escritorio en procesos que puedan ser ejecutados centralmente en servidores.
* **Evolución y modificaciones:** Desarrollada por `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md` (Sec. XVII).
* **Relaciones relevantes:** Conecta directamente con `DATA-010` (Transición a PostgreSQL) y `WEB-001` (Automation Runtime).


#### `ARCH-005` · `ProcedureContract` como Definición Canónica Integral del Procedimiento Administrativo
* **Estado:** VIGENTE
* **Decisión vigente:** Cada procedimiento administrativo automatizado constituye una única capacidad funcional integral y debe converger progresivamente sobre un `ProcedureContract` canónico. Dicho contrato gobierna tres proyecciones coordinadas: (1) formulario/superficie oficial, (2) formulario/datos internos CRM y (3) automatización de la sede.
* **Origen / Fuente primaria:** `20261010_resolucion_modelo_integral_automatizaciones_administrativas.md`.
* **Superficie oficial:** Cuando exista formulario oficial descargable se modelan su versión, origen, estructura, obligatoriedad, reglas y mapping; cuando no exista PDF independiente, la superficie electrónica de la sede constituye el modelo oficial y debe igualmente quedar estructurada.
* **Formulario CRM:** Reutiliza datos canónicos de Cliente, Expediente, Empresa u otros dominios, evita pedir de nuevo información disponible, incorpora validaciones, obligatoriedad, lógica condicional y bifurcaciones, y prepara los datos específicos del procedimiento.
* **Contrato conceptual mínimo:** `procedure_code`, `procedure_version`, `official_source`, `fields`, `validations`, `conditional_rules`, `branches`, mappings oficial/CRM/sede, `document_requirements`, `navigation_contract`, `readiness_contract`, `human_only_gates`, `expected_outcomes` y `evidence_contract`.
* **Invariantes:**
  - `PERSONA/CLIENTE/EXPEDIENTE` y demás dominios canónicos no se duplican dentro del formulario del procedimiento;
  - el formulario CRM es composición/preparación, no una segunda fuente de verdad;
  - no deben mantenerse definiciones contradictorias del mismo dato entre formulario oficial, CRM y automatización;
  - cada concepto debe tender a una sola definición canónica proyectada hacia los tres componentes;
  - se mantienen `ARCH-001`, `DATA-009` y `UI-001`.
* **Cierre:** La condición de procedimiento/automatización cerrada se gobierna por `WEB-005`; la evidencia REAL y la reconciliación se gobiernan por `SITE-004`; la certificación progresiva mediante TWIN se gobierna por `TWIN-007`. Para automatizaciones administrativas lanzadas desde CRM, `QCC-006` añade la proyección operativa obligatoria `QccPresentationContext`, sin crear una fuente de verdad paralela.
* **Relaciones relevantes:** `ARCH-001`, `DATA-009`, `UI-001`, `DOC-004`, `DOC-006`, `WEB-005`, `QCC-006`, `SITE-004`, `TWIN-007`.


---

#### `ARCH-006` · Arquitectura, gobierno y composición de motores transversales
* **Estado:** VIGENTE (ratificación expresa conjunta con FIN-001 registrada al aplicar la consolidación).
* **Origen / Fuente primaria:** `20261212_resolucion_ARCH-006_motores_transversales_composicion.md` (secciones 1–10).
* **Relaciones relevantes:** `FIN-001`, `FAB-002/003/004/005`, `GOV-002/003`, `GIT-003`, `DATA-008/009/010`, `SEC-001`.

**1. Objeto y fundamento**

Se establece un modelo de evolución tecnológica basado en motores transversales especializados, reutilizables y componibles, desarrollados y mantenidos mediante Fabric. El objetivo es que cada nueva capacidad incremente tanto la utilidad individual del motor como las posibilidades de creación de tecnologías compuestas y aplicaciones empresariales.

La resolución desarrolla, sin sustituirlos, GOV-002/003, DEV-002/003/004, GIT-003, FAB-001/002/003/004/005, ARCH-001/002/003/004, DATA-008/009/010 y SEC-001. Los contratos sectoriales vigentes, en particular Knowledge, el sistema documental y QCC/AUTO TWIN, conservan su autoridad y límites.

**2. Modelo arquitectónico**

Se distinguen cuatro niveles de responsabilidad:

1. **Fabric Core (motor padre):** infraestructura de desarrollo, orquestación, ejecución gobernada, recuperación, pruebas, evidencias e integración. WOF y el futuro PIE son capacidades de Fabric; su pertenencia al modelo no anticipa su implementación ni aprobación específica.
2. **Motores transversales especializados:** capacidades de dominio con contratos propios, reutilizables por varios consumidores.
3. **Tecnologías compuestas:** servicios o productos analíticos y operativos que coordinan capacidades de varios motores mediante contratos explícitos, sin duplicarlas.
4. **Aplicaciones consumidoras:** CRM, aplicaciones empresariales y otras interfaces que aplican reglas y permisos de su organización o dominio.

Fabric Core gobierna el ciclo de desarrollo de todos los niveles. No se convierte por ello en la autoridad sobre los datos de negocio ni obliga a que toda petición operativa de un motor atraviese el runtime de desarrollo de Fabric. La composición en producción empleará servicios, contratos y mecanismos de ejecución apropiados al dominio y al riesgo.

**3. Catálogo inicial**

Se fija como referencia arquitectónica un catálogo abierto de once motores contando Fabric Core. Los identificadores son conceptuales; no implican renombrar paquetes, repositorios o servicios existentes.

| Identificador | Motor | Responsabilidad principal |
|---|---|---|
| FABRIC CORE | Fabric Core | Desarrollo y evolución tecnológica gobernados. |
| KNOWLEDGE | Knowledge | Recuperación de conocimiento, fuentes, evidencia y síntesis especializada. |
| IT | Trend Intelligence | Inteligencia de mercado, demanda, tendencias y señales competitivas. |
| QCC | QCC Core | Observación, interacción y automatización web gobernadas. |
| GEO | Geospatial Intelligence | Geocodificación, territorio, distancias y análisis espacial. |
| FIN | Financial Intelligence | Cálculos, escenarios, previsión y análisis financiero empresarial. |
| DATA | Data Intelligence | Ingesta, calidad, normalización, identidad, transformación y trazabilidad de datos. |
| DOC | Document Intelligence | Extracción, clasificación, transformación y evidencia documental. |
| DEC | Decision Intelligence | Evaluación de alternativas, restricciones, incertidumbre y apoyo a decisiones. |
| COM | Communication Intelligence | Capacidades de comunicación, canales, contenidos y entrega gobernada. |
| PHILO | Philosophy | Estudios, teorías, marcos conceptuales y conocimiento estratégico contrastable. |

Fabric Core, Knowledge, IT y QCC mantienen sus contratos y programas vigentes. La inclusión de los demás motores es una decisión de arquitectura de referencia, no una declaración de existencia, madurez ni autorización para comenzar todos sus desarrollos. Cada motor nuevo requiere alcance, auditoría de reutilización, decisión de Dirección y Work Orders gobernadas. El catálogo no tiene un límite artificial de once.

PHILO no constituye autoridad normativa ni puede sustituir resoluciones de Dirección o fuentes jurídicas vigentes. DOC no sustituye los contratos del motor documental existente; DATA no crea una fuente de verdad competidora; COM no autoriza por sí solo comunicaciones externas. Se preserva la autoridad jurídica humana de Knowledge y las políticas HUMAN_ONLY de QCC.

**4. Composición de tecnologías**

Se establece como principio arquitectónico la composición de capacidades especializadas para crear tecnologías nuevas. Las siguientes combinaciones son referencias funcionales, no dependencias de implementación rígidas ni autorizaciones de desarrollo:

| Tecnología compuesta | Motores principales de referencia |
|---|---|
| Business Intelligence (BI) | FIN, DATA, IT, Knowledge, DEC; QCC como adquisición gobernada; PHILO y GEO cuando proceda. |
| Business Development | BI, GEO, IT, QCC, COM y DEC según el objetivo. |
| Consumer Intelligence | PHILO, IT, DATA, DEC, GEO, FIN, Knowledge y QCC. |
| Establishment Intelligence | GEO, QCC, IT, FIN y DATA. |
| Competitor Intelligence | IT, QCC, GEO y DATA. |
| Marketing Intelligence | IT, PHILO, COM, DATA y DEC. |
| Legal Intelligence | Knowledge, DOC y DEC, con supervisión jurídica. |
| Financial Planning | FIN, DATA y DEC. |
| Mobility Intelligence | GEO, Knowledge, IT, QCC y FIN. |
| Reporting Factory | DOC, DATA, FIN, Knowledge y COM según el informe. |

BI y Business Development se consideran tecnologías compuestas; no se crean motores redundantes para reproducir los cálculos, las fuentes o las operaciones de sus dependencias. Se admiten composiciones de tecnologías ya compuestas cuando su grafo de dependencias sea explícito, acíclico y verificable. Fabric participa en su construcción y mantenimiento, sin convertirse automáticamente en una dependencia operativa de cada consulta.

Toda composición deberá justificar un problema concreto, consumidores, capacidades utilizadas, resultado esperado, autoridad de los datos, restricciones y criterios de aceptación. Una combinación matemática de motores no constituye por sí misma una tecnología útil ni certificada.

**5. Contratos e interoperabilidad**

Todo motor deberá definir su frontera de dominio, servicios públicos, dependencias, propietarios de contratos, esquemas y versiones, semántica de entradas y salidas, errores, permisos y evidencias.

Los resultados intercambiados deberán incluir, según corresponda, identidad de organización y ámbito autorizado, versión del contrato y del cálculo, fuente y fecha de observación, unidades, moneda, supuestos, calidad, incertidumbre y trazabilidad. Los consumidores no accederán directamente a tablas internas de otro motor para eludir su contrato.

Se exige compatibilidad versionada, pruebas de contrato, idempotencia para operaciones repetibles con efectos, tratamiento explícito de datos ausentes y dependencias indisponibles, y degradación controlada. Las dependencias se declararán según necesidad efectiva; no se introducirá una plataforma distribuida, API remota, base de datos o bus nuevos sin justificación técnica. La integración física se determinará tras inspeccionar el repositorio.

Se mantiene la separación Frontend → Services/Application → Dominio → Persistencia. No habrá SQL en Flet, nuevas dependencias directas de SQLite ni rutas personales hardcodeadas. Una única autoridad canónica por concepto; las proyecciones y resultados derivados no la sustituyen. Reutilizar → extender → corregir → crear solo si resulta necesario.

**6. Datos, IA y seguridad**

Se exige aislamiento por proyecto, organización, permisos y finalidad; no se presume acceso cruzado a clientes, expedientes, documentación, datos financieros o credenciales. La reutilización de código y contratos no implica autorización para reutilizar datos. Secretos fuera de Git; minimización de datos, registros sanitizados y trazabilidad de operaciones.

Los cálculos y reglas verificables se implementarán de forma determinista. La IA podrá asistir en extracción, clasificación, explicación, propuestas y síntesis, pero no sustituir resultados deterministas, inventar fuentes ni modificar contratos. DEC y las tecnologías compuestas devolverán alternativas, evidencia, supuestos y límites; las decisiones funcionales, jurídicas, financieras de alto impacto o arquitectónicas reservadas corresponden a sus responsables humanos.

La resolución no altera las políticas WEB, QCC, SITE y TWIN vigentes ni autoriza acciones externas, accesos, escrituras, presentaciones, comunicaciones o automatizaciones fuera de sus contratos.

**7. Desarrollo, cierre y promoción**

Fabric será la vía normal de desarrollo cuando esté disponible. La Dirección Técnica define alcance, contratos, DAG, criterios y revisa evidencia; Runner y proveedores ejecutan dentro de permisos. Se mantiene la neutralidad respecto de proveedor y el uso de ramas feature/*, fix/* o hotfix/*, worktrees y ownership exclusivo.

Antes de implementar: auditoría de reutilización, baseline real y dependencias. Durante la implementación: cambios localizados, tests, control de scope, supervisión y recuperación gobernada. Para el cierre: pruebas unitarias, de contrato, integración y regresión aplicables, evidencia, diff, estado Git y revisión independiente. Las promociones y PR siguen las políticas de Fabric y Git existentes; no hay merge o push implícito. Ningún fallo autoriza a rebajar oráculos ni convertir evidencia diagnóstica en certificación.

**8. Prioridades y continuidad**

Se mantiene el cierre de WOF como prioridad tecnológica. Conforme a la decisión operativa de Dirección expresada el 12/12/2026, se congela temporalmente el nuevo desarrollo de Knowledge, IT y QCC hasta disponer del nuevo Fabric en condiciones de uso gobernado. Esta pausa se limita a nuevas evoluciones y no deroga la continuidad operativa de FAB-004: no ordena detener servicios, ejecuciones ya autorizadas, ni alterar datos o contratos. Cualquier incidencia operativa crítica seguirá el régimen vigente.

Se establece FIN como primer candidato nuevo para un carril independiente, conforme a su resolución específica FIN-001. No modificará Fabric Core ni los carriles congelados. La selección de Claude, Codex u otro proveedor y las autorizaciones de shell, presupuesto y recursos pertenecen a cada WO y no se convierten en reglas permanentes.

BI se fija como objetivo estratégico previo al lanzamiento de AETERRA: deberá integrar un conjunto suficiente de capacidades acreditadas para evaluar oportunidades, costes, demanda, riesgos y viabilidad. No es requisito que los diez motores especializados estén completamente desarrollados para construir un BI incremental. PIE y las ampliaciones de integración de PR se evaluarán tras el cierre y auditoría de WOF; no se autorizan aquí.

**9. Consumidores y titularidad**

Quesada Abogados es el primer consumidor de las capacidades transversales y AETERRA es el siguiente consumidor previsto. Global Moviliti Group es la denominación prevista de la futura matriz tecnológica y empresarial. Se distingue la infraestructura reutilizable de las aplicaciones y reglas de cada consumidor.

No se presume que Quesada Abogados pertenezca societariamente al futuro grupo. No se constituye sociedad, transfiere propiedad intelectual, atribuye titularidad jurídica, licencia código ni autoriza explotación comercial o intercambio de datos por esta resolución. Esas materias se resolverán mediante decisiones específicas conforme a FAB-004.

**10. Vigencia, trazabilidad y consolidación**

La resolución será vinculante tras ratificación de Dirección. Se incorporará como ARCH-006 a `02_ARQUITECTURA_ERP_DATOS.md` y al registro `00_MASTER_INDEX.md`, con referencias cruzadas en `01_GOBIERNO_DESARROLLO_FABRIC.md` y el roadmap `06_ESTADO_ROADMAP_ECOSISTEMA.md`. La resolución específica FIN-001 desarrollará sus principios sin sustituir las reglas económicas vigentes.

Las decisiones futuras que alteren autoridades, contratos, seguridad, catálogo o competencias deberán quedar expresamente documentadas y aprobadas. El protocolo 000 se aplicará a la consolidación documental. Este texto no modifica por sí mismo los archivos maestros ni ejecuta trabajo técnico.

**Principio rector:** motores reutilizables + composición gobernada + Fabric como infraestructura de desarrollo = nuevas tecnologías y aplicaciones empresariales sin duplicación innecesaria.

---

### 2. MODELO DE DATOS, PERSISTENCIA Y MÓDULOS DEL ERP (`DATA`)

#### `DATA-001` · Modelo Funcional de Clientes y Red de Contactos
* **Estado:** VIGENTE
* **Decisión vigente:** El cliente es la entidad central del ERP y representa el núcleo de una red de información interconectada.

  Campos mínimos obligatorios: Nombre, primer apellido, segundo apellido, nacionalidad, NIE, pasaporte, DNI, fecha de nacimiento, localidad/país de nacimiento, filiación (nombre de padre y madre), estado civil, teléfono, email, domicilio en España (localidad, código postal, provincia, número, piso) y observaciones.

  Estructura de la Red de Información:
  - **Relaciones con Contactos (Familiares/Representantes):** Relación flexible $N:M$ con tipos configurables (hijo menor, padre, madre, cónyuge, representante, familiar comunitario).
  - **Relaciones con Empresas:** Vinculación flexible $N:M$ para procedimientos de arraigo, autorizaciones de trabajo y reagrupación con medios económicos.
  - **Múltiple participación:** Un cliente puede tener uno o varios expedientes, ser cliente principal en unos y contacto/familiar en otros.
* **Origen / Fuente primaria:** `005_modelo_datos_clientes.md` (Sec. 2, 3, 5, 8, 9, 10).
* **Justificación documentada:** Evitar fichas aisladas, duplicidades, pérdida de información y datos incompletos cuando una persona participa en múltiples trámites o representa a familiares.
* **Invariantes:**
  - El cliente se diseña para evitar duplicidades de persona física aunque varíen sus documentos.
  - Las relaciones cliente-contacto y cliente-empresa deben permitir cardinalidades múltiples ($N:M$).
* **Evolución y modificaciones:** Fundamentada en la operativa real de negocio fijada en `002_funcionamiento_negocio.md` (Sec. 4 y 10).
* **Relaciones relevantes:** Conecta con `DATA-002` (Expedientes) y `OPS-001` (Flujo operativo de negocio).

#### `DATA-002` · Motor Funcional de Expedientes, Catálogo y Estados
* **Estado:** VIGENTE
* **Decisión vigente:** El expediente es la unidad principal de trabajo jurídico-administrativo del despacho. Dispone de un catálogo configurable de autorizaciones (no cerrado en código) y dos dimensiones de estado independientes:

  1. **Estado Documental (Previo a presentación):** `Pendiente de escanear`, `Incompleto`, `Completo`.
  2. **Estado Administrativo (Procesal):** `Presentado`, `Admitido`, `Pendiente en trámite`, `En trámite requerido`, `Resuelto favorable`, `Resuelto denegado`, `Archivado`, `Inadmitido`.

  *Aclaración sobre `Concluido`:* aparece en la resolución original como resultado o estado terminal del flujo `Presentado → Inadmitido → Concluido`, no como miembro del catálogo inicial de estados administrativos.

  Todo expediente requiere vinculación obligatoria a un cliente principal, asignación de responsable interno, tipo/subtipo, provincia, fecha de apertura y registro obligatorio de trazabilidad de cambios (usuario, fecha, estado anterior, estado nuevo, observaciones).
* **Origen / Fuente primaria:** `006_modelo_datos_expedientes.md` (Sec. 2, 3, 4, 7, 8, 9, 14).
* **Justificación documentada:** Desacoplar la madurez del motor general de expedientes del volumen de familias jurídicas configuradas y asegurar el seguimiento de cada trámite sin pérdida de control.
* **Invariantes:**
  - Los estados documentales y administrativos son independientes y no deben mezclarse ni sustituirse mutuamente.
  - Toda modificación de estado en un expediente debe registrar la trazabilidad correspondiente.
* **Evolución y modificaciones:** Desarrollada por `014_resolucion_box_extranjeria_v1.md` y `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md` (Sec. IV.2).
* **Relaciones relevantes:** Conecta con `DATA-001` (Clientes), `DOC-002` (Clasificación documental) y `OPS-003` (TASK/CAA).

#### `DATA-003` · Modelo Económico, Fraccionamiento de Pago y Consultas Descontables
* **Estado:** MODIFICADA
* **Decisión vigente:** **Modificada parcialmente por `DATA-004`.**

  - **Contenido VIGENTE:** El control económico se fundamenta en la Hoja de Encargo (documento económico-jurídico principal que fija honorarios pactados, forma de pago y plazos). El plazo máximo ordinario de fraccionamiento de pago de un expediente es de 3 meses. El sistema deberá detectar expedientes con pagos pendientes fuera de plazo. Contempla la gestión de consultas previas pagadas, permitiendo descontar su importe del total del expediente cuando el cliente contrata posteriormente el trámite (incluso tras transcurrir varios meses). El módulo económico responde a tres preguntas: ¿cuánto se pactó?, ¿cuánto se cobró?, ¿cuánto queda pendiente?.
  - **Contenido MODIFICADO:** Se elimina la generación automática/implícita de facturas asociada a la creación o actualización de un cobro (`create_cobro` / `update_cobro`), la cual fue calificada como deuda técnica y modificada por la regla `DATA-004` ("FACTURABLE ≠ FACTURAR").
* **Origen / Fuente primaria:** `007_modelo_datos_economico_cobros.md` (Sec. 2, 4, 5, 8, 10, 16).
* **Justificación documentada:** Garantizar la rentabilidad del despacho, detectar automáticamente impagos o retrasos y evitar el endeudamiento excesivo de los clientes.
* **Invariantes:**
  - El plazo máximo ordinario de fraccionamiento de un expediente es de 3 meses. El sistema deberá detectar expedientes con pagos pendientes fuera de plazo.
  - Las consultas previas pagadas con carácter descontable deben poder aplicarse a la hoja de encargo posterior.
* **Evolución y modificaciones:** Modificada parcialmente en el mecanismo de emisión de facturas por `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md` (Sec. XVII -> `DATA-004`).
* **Relaciones relevantes:** Conecta directamente con `DATA-004` (Facturación explícita) y `DATA-005` (Conciliación económica).

#### `DATA-004` · Regla "FACTURABLE ≠ FACTURAR" (Facturación Explícita)
* **Estado:** VIGENTE
* **Decisión vigente:** Marcar un cobro como facturable significa exclusivamente que reúne las condiciones legales y económicas para ser incluido en una factura.

  La creación y emisión de una factura requiere obligatoriamente una acción voluntaria y explícita del usuario en la interfaz o servicio. Queda expresamente prohibida la generación de facturas por inferencia implícita o mediante disparadores automáticos al registrar o actualizar un cobro.
* **Origen / Fuente primaria:** `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md` (Sec. XVII).
* **Justificación documentada:** Corregir la deuda técnica derivada de la creación automática e implícita de facturas en `create_cobro()` y `update_cobro()` en `007_modelo_datos_economico_cobros.md`, evitando descuadres fiscales y facturaciones indebidas.
* **Invariantes:**
  - Ningún servicio backend debe emitir una factura automáticamente de forma implícita al insertar o modificar un cobro.
  - Toda factura emitida debe tener base real y responder a una decisión explícita.
* **Evolución y modificaciones:** Modifica parcialmente a `DATA-003`. Reafirmada en `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md` (Sec. IV.4).
* **Relaciones relevantes:** Conecta con `DATA-003` (Modelo económico) y `DATA-005` (Conciliación).

#### `DATA-005` · Conciliación Económica Previa a la Facturación
* **Estado:** VIGENTE
* **Decisión vigente:** Se facturan exclusivamente cobros reales respaldados por dinero verificado e identificado.
  - **Cobros en banco (Santander, ING, Caja Rural, Stripe):** Se facturan únicamente si están previamente conciliados con el extracto bancario en CSV.
  - **Cobros en efectivo (Cashmatic / caja):** Se facturan únicamente si coinciden con el efectivo realmente ingresado en la cuenta bancaria (ingresos agrupados).
* **Origen / Fuente primaria:** `008_conciliacion_economica.md` (Sec. 1, 7, 10, 11).
* **Justificación documentada:** Asegurar que todo cobro registrado tenga un reflejo real en dinero y que todo dinero en cuenta bancaria tenga un origen identificado, evitando descuadres entre la contabilidad fiscal y los ingresos reales.
* **Invariantes:**
  - Todo ingreso debe estar identificado; todo cobro debe tener respaldo real.
  - Toda factura emitida debe poseer una base económica real previamente verificada.
* **Evolución y modificaciones:** Complementa las reglas de cobros de `007` y el módulo fiscal de `009`.
* **Relaciones relevantes:** Conecta con `DATA-004` (Facturación explícita) y `DATA-006` (Módulo fiscal).

#### `DATA-006` · Módulo Fiscal Interno de Coherencia Tributaria
* **Estado:** VIGENTE
* **Decisión vigente:** El módulo fiscal actúa como motor interno de verificación y control de coherencia tributaria para el régimen de autónomo (Modelos 303, 130, 111, 390, 190) comparando los datos calculados por el ERP (facturación, IVA repercutido, ingresos conciliados) con las declaraciones presentadas por la asesoría fiscal.

  El módulo NO sustituye a la asesoría fiscal ni constituye por sí mismo la contabilidad oficial del despacho.
* **Origen / Fuente primaria:** `009_modulo_fiscal.md` (Sec. 1, 2, 3, 7, 10, 14).
* **Justificación documentada:** Evitar errores tributarios, detectar incoherencias entre lo cobrado, lo facturado y lo declarado, y verificar internamente el trabajo de la asesoría antes de inspecciones.
* **Invariantes:**
  - Solo se considera ingreso válido a efectos del cálculo interno el dinero conciliado en banco o el efectivo realmente ingresado.
  - El módulo fiscal no sustituye a la contabilidad oficial.
* **Evolución y modificaciones:** Su desarrollo se pospone formalmente hasta la estabilización de los cobros y la conciliación bancaria (`20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md`).
* **Relaciones relevantes:** Conecta con `DATA-005` (Conciliación); Holded y la integración contable se gobiernan por `OPS-002 / 003_ecosistema_tecnologico.md`.

#### `DATA-007` · Migración Selectiva y Etiquetado Obligatorio de Datos Legacy
* **Estado:** VIGENTE
* **Decisión vigente:** Los datos históricos (recibos, excels y documentos anteriores al ERP desde 2020) no se importan masivamente ni de forma automática. Se someten a clasificación obligatoria en tres niveles:
  - **Fiables:** Cumplen al menos dos condiciones (cliente identificado, importe claro, relación con banco/Cashmatic o recibo físico verificable). Se autoriza su reconstrucción.
  - **Dudosos:** Información incompleta o descuadres parciales. Requieren revisión manual y no se procesan automáticamente.
  - **No Fiables:** Sin cliente identificado o sin soporte documental. No se incorporan al ERP.

  Todo dato reconstruido debe llevar el etiquetado obligatorio: `Origen: LEGACY`, `Tipo: RECONSTRUIDO`, año fiscal, nivel de fiabilidad y referencia de origen. Queda estrictamente prohibido inventar datos faltantes o alterar declaraciones fiscales presentadas.
* **Origen / Fuente primaria:** `010_legacy_migracion_reconstruccion.md` (Sec. 2, 5, 7, 9, 13, 15).
* **Justificación documentada:** Recuperar el máximo valor histórico del despacho sin comprometer la fiabilidad ni la coherencia del nuevo sistema operativo.
* **Invariantes:**
  - Prohibido inventar datos faltantes para forzar el cuadre.
  - Las facturas reconstruidas llevan marca explícita `RECONSTRUIDA` y no sustituyen documentos oficiales ni alteran declaraciones cerradas.
* **Evolución y modificaciones:** Mantiene una separación permanente entre el sistema operativo diario (ERP actual) y el sistema legacy de consulta e investigación.
* **Relaciones relevantes:** Conecta con `DATA-005` (Conciliación) y `DATA-010` (Baseline PostgreSQL).

#### `DATA-008` · Centralización de la Persistencia y Desacoplamiento de SQLite
* **Estado:** VIGENTE
* **Decisión vigente:** Queda prohibido seguir expandiendo en nuevos servicios el patrón `DEFAULT_DB_PATH = Path("database/quesada.db")` y queda prohibido introducir nuevos `sqlite3.connect(...)` dispersos por el dominio.

  Todo nuevo desarrollo deberá utilizar la infraestructura común de persistencia (`database.connection`). No deberá introducirse nueva lógica de negocio dependiente directamente de características particulares de SQLite. Deberán evitarse nuevos usos directos de `PRAGMA`, `sqlite_master`, `INSERT OR IGNORE`, `lastrowid`, `BEGIN IMMEDIATE`, funciones SQL exclusivas de SQLite y rutas hardcodeadas de `quesada.db`. Cuando una funcionalidad necesite una operación de este tipo, deberá encapsularse en infraestructura o diseñarse mediante un contrato portable. La implementación concreta podrá diferir entre SQLite y PostgreSQL.
* **Origen / Fuente primaria:** `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md` (Sec. VI y VII).
* **Justificación documentada:** Preparar la base de código para la migración a PostgreSQL/Supabase sin tener que reescribir los servicios de aplicación ni la lógica de dominio.
* **Invariantes:**
  - El conocimiento de la ubicación física de la base de datos se concentra en la capa de infraestructura.
  - Las operaciones multientidad deben ejecutarse mediante transacciones atómicas portables.
* **Evolución y modificaciones:** Complementada por `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md` (Sec. X y XV).
* **Relaciones relevantes:** Conecta con `DATA-009` (Fuente de verdad) y `DATA-010` (Baseline PostgreSQL).

#### `DATA-009` · Una Sola Fuente Canónica de Verdad por Dominio
* **Estado:** VIGENTE
* **Decisión vigente:** Cada concepto o entidad del ERP debe tener una única autoridad canónica de verdad:
  - **Expediente / Trazabilidad:** Autoridad jurídica.
  - **TASK:** Unidad canónica de trabajo.
  - **Calendar:** Proyección temporal de TASK.
  - **CAA:** Centro operativo basado en TASK.
  - **ALERT:** Información / vigilancia / fecha.
  - **notification_tracking:** Proyección administrativa del estado de espera.
  - **scheduled_notifications:** Outbox de entrega (Telegram/email).
  - **Reporting:** Proyección / consumidor.
  - **Knowledge:** Consumidor de información estructurada.

  Se prohíbe crear entidades paralelas competidoras que representen el mismo estado sin una relación explícita de autoridad.
* **Origen / Fuente primaria:** `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md` (Sec. IX y X).
* **Justificación documentada:** Impedir inconsistencias de estado y duplicidad de lógica de negocio entre servicios o entre frontend y backend.
* **Invariantes:**
  - Ninguna proyección puede convertirse en autoridad competidora de su fuente canónica.
  - Queda prohibido duplicar la misma regla de negocio en frontend y backend simultáneamente.
* **Evolución y modificaciones:** Reafirmada en `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md` (Sec. V y VI).
* **Relaciones relevantes:** Conecta con `OPS-003` (TASK/CAA) y `ARCH-001` (Separación de capas).

#### `DATA-010` · Transición a PostgreSQL/Supabase mediante Baseline Limpio y Gates Obligatorios
* **Estado:** VIGENTE
* **Decisión vigente:** PostgreSQL V1 debe comenzar mediante un baseline canónico nuevo y limpio que represente el modelo vigente del ERP y no toda la historia técnica de SQLite. Las modificaciones posteriores deben continuar mediante migraciones versionadas.

  Los nombres indicados en la resolución (`001_baseline_schema.sql`, `002_master_data.sql`, `003_initial_configuration.sql`) tienen carácter orientativo.

  **Gates obligatorios previos a PostgreSQL:** la migración está normativamente condicionada al cumplimiento de:
  - **Gate 1:** CAA V1 (evolución de la Cola de Presentación basada en TASK).
  - **Gate 2:** `task_work_sessions` (cronometraje y sesiones de trabajo).
  - **Gate 3:** Comunicaciones V1 (modelo mínimo omnicanal).
  - **Gate 4:** Frontend sin SQL de negocio.
  - **Gate 5:** Persistencia centralizada en infraestructura.
  - **Gate 6:** Baseline PostgreSQL y dataset contractual E2E ficticio.
* **Origen / Fuente primaria:** `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md` (Sec. XI, XII, XIII, XV).
* **Justificación documentada:** Garantizar que la migración a PostgreSQL/Supabase se realice sobre una base limpia, probada y libre de la deuda técnica histórica de SQLite.
* **Invariantes:**
  - La falta de desarrollo de todas las familias jurídicas NO bloquea la migración a PostgreSQL.
  - La migración de datos reales será selectiva y finalizará sin violaciones referenciales.
  - Supabase actúa como infraestructura; el backend del ERP mantiene la autoridad sobre la lógica de negocio.
  - Los Gates 1 a 6 son requisitos normativos obligatorios previos a habilitar PostgreSQL.
* **Evolución y modificaciones:** Desarrolla la estrategia de persistencia de `DATA-008`.
* **Relaciones relevantes:** Conecta con `DATA-008` (Centralización) y `ARCH-004` (Arquitectura híbrida).

---

### 3. FRONTEND Y COMPONENTES REUTILIZABLES (`UI`)

#### `UI-001` · Flet como Tecnología Oficial y Prohibición de SQL en Presentación
* **Estado:** VIGENTE
* **Decisión vigente:** Flet es la tecnología oficial de frontend del ERP. Queda expresamente prohibido ejecutar sentencias SQL (`SELECT`, `INSERT`, `UPDATE`, `DELETE`), sentencias DDL (`CREATE TABLE`, `ALTER TABLE`), comprobaciones de esquema (`PRAGMA`, `sqlite_master`), transacciones o conexiones a base de datos desde vistas (`frontend/views/`), componentes (`frontend/components/`) o layouts (`frontend/layouts/`).

  Toda vista o pantalla que necesite datos debe solicitarlo exclusivamente a un servicio backend.
* **Origen / Fuente primaria:** `004_frontend_flet.md` (Sec. 2 y 5) / `20260809_resolucion_gobierno_codigo_y_prevencion_deuda_tecnica.md` (Sec. III y IV).
* **Justificación documentada:** Preservar la separación estricta de capas, evitar que el cambio futuro de base de datos exija modificar la UI y prevenir fallos de layout o bloqueos de interfaz.
* **Invariantes:**
  - La apertura de una pantalla Flet nunca puede provocar una migración o modificación de esquema en la base de datos.
  - La UI es una herramienta funcional de trabajo, no un elemento decorativo.
* **Evolución y modificaciones:** Reafirmada por `017_componentes_sistema.md` y catalogada como Gate 4 obligatorio de migración a PostgreSQL.
* **Relaciones relevantes:** Conecta con `ARCH-001` (Separación de capas) y `UI-002` (Componentes reutilizables).

#### `UI-002` · Obligatoriedad del Catálogo Reutilizable `frontend/components/`
* **Estado:** VIGENTE
* **Decisión vigente:** Obligatoriedad de utilizar los componentes estandarizados de `frontend/components/` antes de crear nuevos bloques visuales manuales en vistas Flet.

  - **Orden de decisión obligatorio:** 1. Reutilizar componente existente -> 2. Extender existente si la necesidad es compatible -> 3. Crear nuevo componente reusable si el patrón se repetirá -> 4. Escribir UI manual solo si es un caso excepcional, local y no reutilizable.
  - **Regla de botones:** Los botones estándar deberán utilizar los componentes estándar existentes (`primary_button`, `secondary_button`, `danger_button`). Queda prohibido crear nuevos botones manuales con `ft.ElevatedButton`, `ft.OutlinedButton` o `ft.TextButton`, salvo dentro de un componente reutilizable o en casos justificados.
  - **Estándar documental oficial:** `document_file_card` (representación documental visible) + Checkbox (selección masiva) + Menú ⋮ (acciones individuales en `action_groups`) + `bulk_action_bar` (acciones sobre seleccionados) + `compact_pagination_bar` (navegación) + `document_viewer_modal` (visor).

  **Inventario oficial del sistema de componentes (`017_componentes_sistema.md`):**
  - **Uso obligatorio inmediato:** `app_button.py`, `app_text_field.py`, `app_dropdown.py`, `app_alert.py`, `app_empty_state.py`, `app_table.py`, `app_autocomplete.py`, `document_file_card.py`, `bulk_action_bar.py`, `document_viewer_modal.py`, `compact_pagination_bar.py`, `counter_chips.py`, `status_chip.py`.
  - **Uso recomendado / en expansión:** `app_action_row.py`, `app_badge.py`, `app_card.py`, `app_detail_section.py`, `app_dialog.py`, `app_filter_bar.py`, `app_loader.py`, `client_context_panel.py`, `config_section_card.py`, `economic_badge.py`, `expedient_status_badge.py`, `settings_sidebar.py`, `traceability_badge.py`.
  - **Pendientes de revisión:** `document_rule_row.py`, `listing/card_item.py`, `listing/pagination_bar.py`.
  - **Pendientes de creación prioritaria:** `panel_container.py`, `list_panel_header.py`, `confirm_dialog.py`, `form_section.py`, `section_toolbar.py`.
* **Origen / Fuente primaria:** `017_componentes_sistema.md` (Sec. 1, 2, 3, 4, 5, 6, 7, 16).
* **Justificación documentada:** Evitar la duplicación de bloques visuales, reducir la deuda técnica por componentes manuales y prevenir refactorizaciones masivas recurrentes.
* **Invariantes:**
  - Queda prohibido volver a crear tarjetas documentales o barras de acciones masivas manuales cuando exista el componente estándar.
  - Todo elemento documental visible debe representarse preferentemente mediante `document_file_card`.
  - No convertir componentes recomendados en obligatorios antes de su adopción oficial.
* **Evolución y modificaciones:** Desarrollada operativamente en `018_informe_tecnico_cuadro_gris.md` (sección no normativa) con pautas de selección y migración progresiva.
* **Relaciones relevantes:** Conecta con `UI-001` (Flet) y `UI-003` (Container expand).

#### `UI-003` · Prohibición de `ft.Container(expand=True)` como Separador Visual
* **Estado:** VIGENTE
* **Decisión vigente:** Queda prohibido utilizar `ft.Container(expand=True)` como separador visual o espaciador dentro de barras compactas, cabeceras, filas de acciones o toolbars.

  `expand=True` solo se permite cuando exista una razón estructural clara: áreas principales de contenido, columnas scrollables, contenedores raíz o paneles que ocupan el espacio restante. Para espaciar elementos en toolbars se debe usar `alignment=MainAxisAlignment.SPACE_BETWEEN`, `spacing` o `wrap=True`.
* **Origen / Fuente primaria:** `017_componentes_sistema.md` (Sec. 10).
* **Justificación documentada:** Corregir el origen técnico de los "cuadros grises" y colapsos de layout producidos al recalcular Flet alturas o anchos en contenedores expandidos sin restricción dentro de filas compactas.
* **Invariantes:**
  - No utilizar `ft.Container(expand=True)` para empujar botones, chips o menús en filas de toolbars compactas.
* **Evolución y modificaciones:** Reafirmada e ilustrada con patrones técnicos en `018_informe_tecnico_cuadro_gris.md` (sección no normativa).
* **Relaciones relevantes:** Conecta directamente con `UI-002` (Componentes del sistema).

---

### 4. INTELIGENCIA FINANCIERA TRANSVERSAL (`FIN`)

#### `FIN-001` · Institución y desarrollo del Financial Intelligence Engine
* **Estado:** VIGENTE (ratificación expresa conjunta con `ARCH-006`).
* **Origen / Fuente primaria:** `20261212_resolucion_FIN-001_financial_intelligence_engine.md` (secciones 1–9).
* **Dependencia normativa:** `ARCH-006`.

**1. Objeto**

Se instituye FIN (Financial Intelligence Engine; FIE como denominación descriptiva) como motor especializado de cálculo e inteligencia financiera empresarial, reutilizable por diferentes aplicaciones, sectores y organizaciones, y consumible por Business Intelligence y otras tecnologías compuestas.

Su objetivo es transformar datos económicos autorizados y supuestos explícitos en cálculos verificables, escenarios, previsiones, indicadores y evidencias para la decisión empresarial. En particular, deberá permitir estudiar el modelo de negocio de AETERRA antes de su lanzamiento, sin exigir datos reales de una sociedad aún no constituida ni fijar como definitivas hipótesis empresariales ilustrativas.

**2. Frontera funcional y fuentes de verdad**

FIN no es un ERP, un sistema de contabilidad oficial, un motor fiscal, una asesoría, un banco ni un agente de inversión. No sustituye Holded ni los contratos de cobros, facturación explícita, conciliación y coherencia fiscal de DATA-003/004/005/006 y OPS-002. Se mantiene la postergación del módulo fiscal vigente. FIN podrá consumir datos verificados de esos sistemas mediante adaptadores de solo lectura y contratos autorizados; no altera su fuente canónica.

FIN es autoridad sobre sus modelos, escenarios, versiones de cálculo y resultados financieros derivados, no sobre movimientos bancarios originales, facturas, expedientes, cobros o declaraciones oficiales. Se separarán hechos observados, datos conciliados, presupuestos, hipótesis, previsiones y resultados simulados. No se reconocerá un supuesto como ingreso real ni se confundirá beneficio con liquidez.

DATA aportará capacidades comunes de calidad, normalización y linaje cuando estén disponibles; DEC evaluará alternativas; BI combinará señales de mercado, conocimiento y resultados de FIN. No se duplicarán esos motores dentro de FIN. Las dependencias todavía no disponibles se representarán mediante contratos y fixtures locales, sin bloquear innecesariamente la primera fase.

**3. Capacidades objetivo**

Se definen capacidades funcionales, no una obligación de crear un servicio o submotor físico independiente por cada fila:

| Capacidad | Resultado esperado |
|---|---|
| Treasury / Cash Flow | Caja, cobros y pagos previstos, saldo, déficit y horizonte de liquidez. |
| Revenue & Cost | Ingresos, comisiones, costes fijos y variables, inversión y clasificación de supuestos. |
| Unit Economics & Profitability | Margen de contribución, punto de equilibrio, rentabilidad por producto, canal o actividad. |
| Budget & Variance | Presupuesto, real frente a previsto y desviaciones explicables. |
| Forecast & Scenarios | Proyecciones, escenarios base/adverso/favorable y análisis de sensibilidad. |
| Debt & Financing | Calendarios de amortización, principal, intereses, comisiones y servicio de deuda. |
| Financial Risk & Alerts | Indicadores de riesgo, umbrales de liquidez y alertas analíticas trazables. |
| Capital Allocation | Comparación de alternativas de inversión empresarial mediante flujos y supuestos explícitos, sin ordenar inversiones. |
| Group View | Agregación autorizada por sociedad y moneda, con tratamiento de operaciones internas cuando proceda. No equivale a consolidación contable legal. |

El núcleo inicial se concentrará en caja, ingresos, costes, márgenes, escenarios y viabilidad. Financiación, riesgos avanzados y visión de grupo evolucionarán por fases después de validar el núcleo.

**4. Contratos de cálculo y garantías**

Los cálculos monetarios utilizarán representación decimal exacta o unidades menores enteras con reglas explícitas de escala y redondeo, nunca aritmética binaria flotante como autoridad monetaria. Se declararán moneda, periodo, calendario, origen, vigencia, convención de tipos, redondeo y tratamiento de impuestos, comisiones y financiación. No se agregarán monedas sin una conversión fechada y trazable.

Los resultados separarán ingresos reconocidos y cobros, gastos y pagos, inversión y gasto corriente, principal de deuda e intereses, saldo inicial y saldo final, así como datos reales y escenarios. Se explicitará si un modelo incluye IVA, impuestos, financiación, devoluciones, depósitos de clientes, desfases de cobro/pago u otros conceptos; no se presumirá su inexistencia.

Cada resultado deberá poder reproducirse a partir de entradas, reglas y versiones identificables. Los escenarios no alterarán los hechos originales. Los datos incompletos, costes desconocidos o denominadores no válidos producirán resultados parciales con advertencia o error tipado, nunca ceros implícitos o conclusiones inventadas. La ausencia de margen positivo deberá impedir presentar un punto de equilibrio engañoso.

La IA podrá interpretar cálculos, extraer datos candidatos, explicar desviaciones o proponer escenarios, pero no será fuente de verdad aritmética ni podrá modificar resultados verificables. FIN entregará hechos, resultados, hipótesis, sensibilidad y límites; DEC/BI elaborarán evaluaciones conjuntas y Dirección adoptará las decisiones.

**5. Programa incremental y gates**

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

**6. Criterios mínimos de aceptación**

Cada WO fijará el inventario exacto de tests, sus resultados esperados y las evidencias antes de ejecutar. Según el alcance, se exigirán:

- Identidades monetarias y temporales coherentes: saldo final = saldo inicial + entradas − salidas; conciliación de sumas; principal amortizado y saldo de deuda consistentes.
- Casos de referencia independientes, límites, redondeo, valores negativos, ausencia de datos, margen nulo o negativo, escenarios adversos, conversión monetaria y reproducibilidad.
- Separación de beneficio, caja, facturación y simulación; no duplicación de ingresos, costes ni operaciones internas; tratamiento de devoluciones y desfases cuando corresponda.
- Pruebas de contrato e integración, idempotencia de importaciones cuando existan, control de acceso y aislamiento entre organizaciones, y ausencia de escrituras no autorizadas sobre datos canónicos.
- Preservación de contratos y regresiones existentes, revisión de diff y scope, tests sin fallos u omisiones injustificadas y evidencias verificables asociadas a la identidad del candidato.
- Validación del piloto AETERRA mediante supuestos explícitos, fechas, fuentes y resultados reproducibles; ninguna estimación comercial ficticia será presentada como dato real.

No se fijan porcentajes de cobertura o madurez sin inventario y baseline acreditados. No se declara cerrado un programa por código generado o tests sintéticos exclusivamente cuando procedan gates nativos o de integración.

**7. Política de datos y operaciones**

Se priorizarán fixtures sintéticos o sanitizados, acceso de mínimo privilegio y persistencia portable a PostgreSQL/Supabase según contratos existentes. No se usarán datos de clientes, cuentas bancarias, facturas o empresas sin autorización específica. Los secretos no se versionarán. Los adaptadores reales, si proceden, tendrán autorización separada, trazabilidad, modo de solo lectura y pruebas de aislamiento.

Esta resolución no autoriza iniciar pagos, emitir facturas, contratar crédito, operar mercados, acceder a cuentas bancarias, presentar impuestos, ejecutar inversiones, constituir sociedades ni activar comunicaciones externas. Los modelos financieros son apoyo a decisiones, no decisiones ejecutivas autónomas.

**8. Ejecución inicial y convivencia con WOF**

Tras ratificación de esta resolución y ARCH-006, FIN-00 será el primer trabajo autorizado en cuanto a objetivo y alcance de auditoría. Se preparará una WO provider-neutral para Fabric estable, preferentemente ejecutada por Codex mientras se renueva la cuota de Claude, con identidad de baseline, alcance y permisos explícitos. El resultado deberá identificar componentes reutilizables, propuesta de contratos, plan de fases y criterios de aceptación; no modificará código productivo.

FIN dispondrá de un carril independiente con ownership y recursos verificados, sin cambios en Fabric Core ni en Knowledge, IT o QCC durante su congelación de desarrollo. No se usará un candidato WOF no promovido como controlador. El desarrollo de FIN no deberá retrasar el cierre WOF ni ocupar recursos imprescindibles para su certificación.

La selección del proveedor no concede permisos adicionales. Si el adaptador Codex requiere shell, se comprobará el contrato efectivo y se solicitará autorización acotada para esa WO antes de cualquier ejecución. No se habilitará una shell global ni se eludirán los guards. Los cambios de implementación después de FIN-00 requerirán sus respectivas WO y scopes autorizados. No se autorizan merge, push o activación productiva por esta resolución.

**9. Vigencia y registro**

La resolución será vinculante tras ratificación por Dirección. Se propone incorporar FIN-001 como nueva decisión de dominio en `02_ARQUITECTURA_ERP_DATOS.md` y en `00_MASTER_INDEX.md`, con referencias cruzadas a ARCH-006, `01_GOBIERNO_DESARROLLO_FABRIC.md` y `06_ESTADO_ROADMAP_ECOSISTEMA.md` conforme al protocolo 000. Si el corpus crece, podrá consolidarse en una fuente maestra especializada previa decisión documental, sin duplicar decisiones canónicas.

La evolución de FIN deberá conservar DATA-003/004/005/006/008/009/010, OPS-002, ARCH-001, SEC-001, FAB-004/005, GOV-003 y GIT-003. Toda excepción o cambio arquitectónico requerirá autoridad expresa de Dirección.

**Principio rector:** FIN calcula y acredita; BI combina e interpreta; Dirección decide.

---

## SECCIÓN III: INFORMACIÓN TÉCNICA NO NORMATIVA

*(Los contenidos integrados en esta sección poseen carácter estrictamente informativo, diagnóstico, de porcentaje de avance o de guía de refactorización visual. No constituyen decisiones normativas aprobadas ni alteran el cuerpo de reglas del ERP).*

### 1. ESTADO TÉCNICO Y MÉTRICAS DE MADUREZ POR DOMINIO (NO NORMATIVO)
*(Fuente: `20260809_resolucion_estado_actual_proyecto_y_hoja_ruta_supabase.md`, Sec. III y IV)*

- **Métricas globales del sistema (Agosto 2026):**
  - Avance funcional global del ERP: ~81 %.
  - Madurez técnica global del backend: ~82 %.
  - Motor de Expedientes: ~90 % (con cobertura jurídica configurada en ~35–40 %).
  - Preparación arquitectónica para PostgreSQL / Supabase: ~66 %.
  - Implementación efectiva en PostgreSQL: 0 %.
- **Madurez funcional por dominios:**
  - Clientes: ~82 %.
  - Sistema Documental (Box Watch, Bandeja, OCR): ~87 %.
  - Económico (Hojas de encargo, cobros, conciliación): ~83 %.
  - Calendar: 100 % (funcionalmente cerrado como proyección).
  - TASK: ~90 % (pendiente estructura `task_work_sessions`).
  - Notificaciones / DEHú: ~89 %.
  - Plataforma Email: ~88 %.
  - Reporting: ~35 % (prioridad posterior a PostgreSQL).
  - Knowledge: 0 % (desarrollo previsto tras estabilización central).

---

### 2. DIAGNÓSTICO DE PANTALLAS UI Y PATRONES DE REFACTORIZACIÓN (NO NORMATIVO)
*(Fuentes: `017_componentes_sistema.md`, Sec. 4.1 y 11; `018_informe_tecnico_cuadro_gris.md`, Sec. 2 a 10)*

- **Causas identificadas del "cuadro gris" / layout roto en Flet:**
  1. Uso de `selected=True` sin `selectable=True` en `document_file_card` (provoca fondo azul/gris de resaltado en lugar del modo selección estándar).
  2. Creación manual de tarjetas documentales envolventes con `ft.Container(bgcolor="#F8FAFC")`.
  3. Uso de `ft.Container(expand=True)` como separador dentro de filas o toolbars compactas.
  4. Aplicación de `scroll=ft.ScrollMode.AUTO` en la columna raíz de la página en lugar de aplicarlo exclusivamente a la columna interna de tarjetas/cards.
  5. Despliegue de múltiples botones visibles por fila en lugar de agrupar las acciones individuales en el menú ⋮ (`action_groups`).
- **Prioridades de migración progresiva a componentes estándar:**
  - Migración de botones locales a `app_button.py`: `companies_view.py`, `company_detail_view.py`, `reporting_view.py`.
  - Componentes pendientes de revisión/limpieza: `document_rule_row.py` (mover a legacy o integrar), `listing/card_item.py` (sustituir por `document_file_card`), `listing/pagination_bar.py` (priorizar `compact_pagination_bar`).

---

### 3. DIVERGENCIA DOCUMENTAL–OPERATIVA (NO NORMATIVO)

Ninguna divergencia documental-operativa identificada en las decisiones de Arquitectura, Datos y Frontend UI del corpus actualmente consolidado. Las resoluciones históricas sobre modelos de datos (`005`, `006`, `007`) y frontend (`004`, `017`) concuerdan plenamente con las normas de gobierno de código de agosto de 2026.

---

> ESTADO: 02_ARQUITECTURA_ERP_DATOS — APROBADO POR DIRECCIÓN
