# RESOLUCIÓN FIN-001
## Institución y desarrollo del Financial Intelligence Engine (FIN)

**Fecha de emisión:** 12/12/2026
**Ámbito:** motores transversales del ecosistema tecnológico.
**Autoridad:** Dirección del Proyecto.
**Versión:** 1.0 — ratificada íntegramente por Dirección mediante autorización expresa de consolidación; fecha de emisión 12/12/2026.
**Dependencia normativa:** ARCH-006, Arquitectura, gobierno y composición de motores transversales, de la misma fecha; ratificada conjuntamente con FIN-001 mediante la autorización expresa de consolidación.
**Naturaleza:** autorización de programa de desarrollo incremental; no equivale a implementación, activación productiva o autorización de operaciones financieras.

## 1. Objeto

Se instituye FIN (Financial Intelligence Engine; FIE como denominación descriptiva) como motor especializado de cálculo e inteligencia financiera empresarial, reutilizable por diferentes aplicaciones, sectores y organizaciones, y consumible por Business Intelligence y otras tecnologías compuestas.

Su objetivo es transformar datos económicos autorizados y supuestos explícitos en cálculos verificables, escenarios, previsiones, indicadores y evidencias para la decisión empresarial. En particular, deberá permitir estudiar el modelo de negocio de AETERRA antes de su lanzamiento, sin exigir datos reales de una sociedad aún no constituida ni fijar como definitivas hipótesis empresariales ilustrativas.

## 2. Frontera funcional y fuentes de verdad

FIN no es un ERP, un sistema de contabilidad oficial, un motor fiscal, una asesoría, un banco ni un agente de inversión. No sustituye Holded ni los contratos de cobros, facturación explícita, conciliación y coherencia fiscal de DATA-003/004/005/006 y OPS-002. Se mantiene la postergación del módulo fiscal vigente. FIN podrá consumir datos verificados de esos sistemas mediante adaptadores de solo lectura y contratos autorizados; no altera su fuente canónica.

FIN es autoridad sobre sus modelos, escenarios, versiones de cálculo y resultados financieros derivados, no sobre movimientos bancarios originales, facturas, expedientes, cobros o declaraciones oficiales. Se separarán hechos observados, datos conciliados, presupuestos, hipótesis, previsiones y resultados simulados. No se reconocerá un supuesto como ingreso real ni se confundirá beneficio con liquidez.

DATA aportará capacidades comunes de calidad, normalización y linaje cuando estén disponibles; DEC evaluará alternativas; BI combinará señales de mercado, conocimiento y resultados de FIN. No se duplicarán esos motores dentro de FIN. Las dependencias todavía no disponibles se representarán mediante contratos y fixtures locales, sin bloquear innecesariamente la primera fase.

## 3. Capacidades objetivo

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

## 4. Contratos de cálculo y garantías

Los cálculos monetarios utilizarán representación decimal exacta o unidades menores enteras con reglas explícitas de escala y redondeo, nunca aritmética binaria flotante como autoridad monetaria. Se declararán moneda, periodo, calendario, origen, vigencia, convención de tipos, redondeo y tratamiento de impuestos, comisiones y financiación. No se agregarán monedas sin una conversión fechada y trazable.

Los resultados separarán ingresos reconocidos y cobros, gastos y pagos, inversión y gasto corriente, principal de deuda e intereses, saldo inicial y saldo final, así como datos reales y escenarios. Se explicitará si un modelo incluye IVA, impuestos, financiación, devoluciones, depósitos de clientes, desfases de cobro/pago u otros conceptos; no se presumirá su inexistencia.

Cada resultado deberá poder reproducirse a partir de entradas, reglas y versiones identificables. Los escenarios no alterarán los hechos originales. Los datos incompletos, costes desconocidos o denominadores no válidos producirán resultados parciales con advertencia o error tipado, nunca ceros implícitos o conclusiones inventadas. La ausencia de margen positivo deberá impedir presentar un punto de equilibrio engañoso.

La IA podrá interpretar cálculos, extraer datos candidatos, explicar desviaciones o proponer escenarios, pero no será fuente de verdad aritmética ni podrá modificar resultados verificables. FIN entregará hechos, resultados, hipótesis, sensibilidad y límites; DEC/BI elaborarán evaluaciones conjuntas y Dirección adoptará las decisiones.

## 5. Programa incremental y gates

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

## 6. Criterios mínimos de aceptación

Cada WO fijará el inventario exacto de tests, sus resultados esperados y las evidencias antes de ejecutar. Según el alcance, se exigirán:

- Identidades monetarias y temporales coherentes: saldo final = saldo inicial + entradas − salidas; conciliación de sumas; principal amortizado y saldo de deuda consistentes.
- Casos de referencia independientes, límites, redondeo, valores negativos, ausencia de datos, margen nulo o negativo, escenarios adversos, conversión monetaria y reproducibilidad.
- Separación de beneficio, caja, facturación y simulación; no duplicación de ingresos, costes ni operaciones internas; tratamiento de devoluciones y desfases cuando corresponda.
- Pruebas de contrato e integración, idempotencia de importaciones cuando existan, control de acceso y aislamiento entre organizaciones, y ausencia de escrituras no autorizadas sobre datos canónicos.
- Preservación de contratos y regresiones existentes, revisión de diff y scope, tests sin fallos u omisiones injustificadas y evidencias verificables asociadas a la identidad del candidato.
- Validación del piloto AETERRA mediante supuestos explícitos, fechas, fuentes y resultados reproducibles; ninguna estimación comercial ficticia será presentada como dato real.

No se fijan porcentajes de cobertura o madurez sin inventario y baseline acreditados. No se declara cerrado un programa por código generado o tests sintéticos exclusivamente cuando procedan gates nativos o de integración.

## 7. Política de datos y operaciones

Se priorizarán fixtures sintéticos o sanitizados, acceso de mínimo privilegio y persistencia portable a PostgreSQL/Supabase según contratos existentes. No se usarán datos de clientes, cuentas bancarias, facturas o empresas sin autorización específica. Los secretos no se versionarán. Los adaptadores reales, si proceden, tendrán autorización separada, trazabilidad, modo de solo lectura y pruebas de aislamiento.

Esta resolución no autoriza iniciar pagos, emitir facturas, contratar crédito, operar mercados, acceder a cuentas bancarias, presentar impuestos, ejecutar inversiones, constituir sociedades ni activar comunicaciones externas. Los modelos financieros son apoyo a decisiones, no decisiones ejecutivas autónomas.

## 8. Ejecución inicial y convivencia con WOF

Tras ratificación de esta resolución y ARCH-006, FIN-00 será el primer trabajo autorizado en cuanto a objetivo y alcance de auditoría. Se preparará una WO provider-neutral para Fabric estable, preferentemente ejecutada por Codex mientras se renueva la cuota de Claude, con identidad de baseline, alcance y permisos explícitos. El resultado deberá identificar componentes reutilizables, propuesta de contratos, plan de fases y criterios de aceptación; no modificará código productivo.

FIN dispondrá de un carril independiente con ownership y recursos verificados, sin cambios en Fabric Core ni en Knowledge, IT o QCC durante su congelación de desarrollo. No se usará un candidato WOF no promovido como controlador. El desarrollo de FIN no deberá retrasar el cierre WOF ni ocupar recursos imprescindibles para su certificación.

La selección del proveedor no concede permisos adicionales. Si el adaptador Codex requiere shell, se comprobará el contrato efectivo y se solicitará autorización acotada para esa WO antes de cualquier ejecución. No se habilitará una shell global ni se eludirán los guards. Los cambios de implementación después de FIN-00 requerirán sus respectivas WO y scopes autorizados. No se autorizan merge, push o activación productiva por esta resolución.

## 9. Vigencia y registro

La resolución será vinculante tras ratificación por Dirección. Se propone incorporar FIN-001 como nueva decisión de dominio en `02_ARQUITECTURA_ERP_DATOS.md` y en `00_MASTER_INDEX.md`, con referencias cruzadas a ARCH-006, `01_GOBIERNO_DESARROLLO_FABRIC.md` y `06_ESTADO_ROADMAP_ECOSISTEMA.md` conforme al protocolo 000. Si el corpus crece, podrá consolidarse en una fuente maestra especializada previa decisión documental, sin duplicar decisiones canónicas.

La evolución de FIN deberá conservar DATA-003/004/005/006/008/009/010, OPS-002, ARCH-001, SEC-001, FAB-004/005, GOV-003 y GIT-003. Toda excepción o cambio arquitectónico requerirá autoridad expresa de Dirección.

**Principio rector:** FIN calcula y acredita; BI combina e interpreta; Dirección decide.
