# RESOLUCIÓN ARCH-006
## Arquitectura, gobierno y composición de motores transversales

**Fecha de emisión:** 12/12/2026
**Ámbito:** ecosistema tecnológico Quesada Abogados y evolución prevista hacia Global Moviliti Group y AETERRA.
**Autoridad:** Dirección del Proyecto.
**Versión:** 1.0 — ratificada íntegramente por Dirección mediante autorización expresa de consolidación; fecha de emisión 12/12/2026.
**Naturaleza:** resolución marco arquitectónica y de gobierno. No constituye certificación técnica ni autorización indiscriminada de ejecución.

## 1. Objeto y fundamento

Se establece un modelo de evolución tecnológica basado en motores transversales especializados, reutilizables y componibles, desarrollados y mantenidos mediante Fabric. El objetivo es que cada nueva capacidad incremente tanto la utilidad individual del motor como las posibilidades de creación de tecnologías compuestas y aplicaciones empresariales.

La resolución desarrolla, sin sustituirlos, GOV-002/003, DEV-002/003/004, GIT-003, FAB-001/002/003/004/005, ARCH-001/002/003/004, DATA-008/009/010 y SEC-001. Los contratos sectoriales vigentes, en particular Knowledge, el sistema documental y QCC/AUTO TWIN, conservan su autoridad y límites.

## 2. Modelo arquitectónico

Se distinguen cuatro niveles de responsabilidad:

1. **Fabric Core (motor padre):** infraestructura de desarrollo, orquestación, ejecución gobernada, recuperación, pruebas, evidencias e integración. WOF y el futuro PIE son capacidades de Fabric; su pertenencia al modelo no anticipa su implementación ni aprobación específica.
2. **Motores transversales especializados:** capacidades de dominio con contratos propios, reutilizables por varios consumidores.
3. **Tecnologías compuestas:** servicios o productos analíticos y operativos que coordinan capacidades de varios motores mediante contratos explícitos, sin duplicarlas.
4. **Aplicaciones consumidoras:** CRM, aplicaciones empresariales y otras interfaces que aplican reglas y permisos de su organización o dominio.

Fabric Core gobierna el ciclo de desarrollo de todos los niveles. No se convierte por ello en la autoridad sobre los datos de negocio ni obliga a que toda petición operativa de un motor atraviese el runtime de desarrollo de Fabric. La composición en producción empleará servicios, contratos y mecanismos de ejecución apropiados al dominio y al riesgo.

## 3. Catálogo inicial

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

## 4. Composición de tecnologías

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

## 5. Contratos e interoperabilidad

Todo motor deberá definir su frontera de dominio, servicios públicos, dependencias, propietarios de contratos, esquemas y versiones, semántica de entradas y salidas, errores, permisos y evidencias.

Los resultados intercambiados deberán incluir, según corresponda, identidad de organización y ámbito autorizado, versión del contrato y del cálculo, fuente y fecha de observación, unidades, moneda, supuestos, calidad, incertidumbre y trazabilidad. Los consumidores no accederán directamente a tablas internas de otro motor para eludir su contrato.

Se exige compatibilidad versionada, pruebas de contrato, idempotencia para operaciones repetibles con efectos, tratamiento explícito de datos ausentes y dependencias indisponibles, y degradación controlada. Las dependencias se declararán según necesidad efectiva; no se introducirá una plataforma distribuida, API remota, base de datos o bus nuevos sin justificación técnica. La integración física se determinará tras inspeccionar el repositorio.

Se mantiene la separación Frontend → Services/Application → Dominio → Persistencia. No habrá SQL en Flet, nuevas dependencias directas de SQLite ni rutas personales hardcodeadas. Una única autoridad canónica por concepto; las proyecciones y resultados derivados no la sustituyen. Reutilizar → extender → corregir → crear solo si resulta necesario.

## 6. Datos, IA y seguridad

Se exige aislamiento por proyecto, organización, permisos y finalidad; no se presume acceso cruzado a clientes, expedientes, documentación, datos financieros o credenciales. La reutilización de código y contratos no implica autorización para reutilizar datos. Secretos fuera de Git; minimización de datos, registros sanitizados y trazabilidad de operaciones.

Los cálculos y reglas verificables se implementarán de forma determinista. La IA podrá asistir en extracción, clasificación, explicación, propuestas y síntesis, pero no sustituir resultados deterministas, inventar fuentes ni modificar contratos. DEC y las tecnologías compuestas devolverán alternativas, evidencia, supuestos y límites; las decisiones funcionales, jurídicas, financieras de alto impacto o arquitectónicas reservadas corresponden a sus responsables humanos.

La resolución no altera las políticas WEB, QCC, SITE y TWIN vigentes ni autoriza acciones externas, accesos, escrituras, presentaciones, comunicaciones o automatizaciones fuera de sus contratos.

## 7. Desarrollo, cierre y promoción

Fabric será la vía normal de desarrollo cuando esté disponible. La Dirección Técnica define alcance, contratos, DAG, criterios y revisa evidencia; Runner y proveedores ejecutan dentro de permisos. Se mantiene la neutralidad respecto de proveedor y el uso de ramas feature/*, fix/* o hotfix/*, worktrees y ownership exclusivo.

Antes de implementar: auditoría de reutilización, baseline real y dependencias. Durante la implementación: cambios localizados, tests, control de scope, supervisión y recuperación gobernada. Para el cierre: pruebas unitarias, de contrato, integración y regresión aplicables, evidencia, diff, estado Git y revisión independiente. Las promociones y PR siguen las políticas de Fabric y Git existentes; no hay merge o push implícito. Ningún fallo autoriza a rebajar oráculos ni convertir evidencia diagnóstica en certificación.

## 8. Prioridades y continuidad

Se mantiene el cierre de WOF como prioridad tecnológica. Conforme a la decisión operativa de Dirección expresada el 12/12/2026, se congela temporalmente el nuevo desarrollo de Knowledge, IT y QCC hasta disponer del nuevo Fabric en condiciones de uso gobernado. Esta pausa se limita a nuevas evoluciones y no deroga la continuidad operativa de FAB-004: no ordena detener servicios, ejecuciones ya autorizadas, ni alterar datos o contratos. Cualquier incidencia operativa crítica seguirá el régimen vigente.

Se establece FIN como primer candidato nuevo para un carril independiente, conforme a su resolución específica FIN-001. No modificará Fabric Core ni los carriles congelados. La selección de Claude, Codex u otro proveedor y las autorizaciones de shell, presupuesto y recursos pertenecen a cada WO y no se convierten en reglas permanentes.

BI se fija como objetivo estratégico previo al lanzamiento de AETERRA: deberá integrar un conjunto suficiente de capacidades acreditadas para evaluar oportunidades, costes, demanda, riesgos y viabilidad. No es requisito que los diez motores especializados estén completamente desarrollados para construir un BI incremental. PIE y las ampliaciones de integración de PR se evaluarán tras el cierre y auditoría de WOF; no se autorizan aquí.

## 9. Consumidores y titularidad

Quesada Abogados es el primer consumidor de las capacidades transversales y AETERRA es el siguiente consumidor previsto. Global Moviliti Group es la denominación prevista de la futura matriz tecnológica y empresarial. Se distingue la infraestructura reutilizable de las aplicaciones y reglas de cada consumidor.

No se presume que Quesada Abogados pertenezca societariamente al futuro grupo. No se constituye sociedad, transfiere propiedad intelectual, atribuye titularidad jurídica, licencia código ni autoriza explotación comercial o intercambio de datos por esta resolución. Esas materias se resolverán mediante decisiones específicas conforme a FAB-004.

## 10. Vigencia, trazabilidad y consolidación

La resolución será vinculante tras ratificación de Dirección. Se incorporará como ARCH-006 a `02_ARQUITECTURA_ERP_DATOS.md` y al registro `00_MASTER_INDEX.md`, con referencias cruzadas en `01_GOBIERNO_DESARROLLO_FABRIC.md` y el roadmap `06_ESTADO_ROADMAP_ECOSISTEMA.md`. La resolución específica FIN-001 desarrollará sus principios sin sustituir las reglas económicas vigentes.

Las decisiones futuras que alteren autoridades, contratos, seguridad, catálogo o competencias deberán quedar expresamente documentadas y aprobadas. El protocolo 000 se aplicará a la consolidación documental. Este texto no modifica por sí mismo los archivos maestros ni ejecuta trabajo técnico.

**Principio rector:** motores reutilizables + composición gobernada + Fabric como infraestructura de desarrollo = nuevas tecnologías y aplicaciones empresariales sin duplicación innecesaria.
