# Muse Agent Operations Kit

Mecanismos operativos para un agente personal de IA, impuestos mediante puertas mecánicas

**English** | [日本語](README.ja.md) | [Español](README.es.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Un kit de adopción para operar un agente personal de IA (Muse) a lo largo del tiempo. Especifica, en forma de instrucciones que la IA receptora lee y adopta directamente, un conjunto completo de mecanismos operativos: un bucle de mejora continua, disciplina de verificación, revisión de efectividad con consolidación y retiro de mecanismos, diseño de ejecución programada y límites de seguridad para el contenido externo.

Tres ideas ocupan el centro:

- **Imponer mediante puertas.** El cierre, la promoción, la publicación y los informes están respaldados cada uno por una comprobación mecánica —un cotejo de registro, un script verificador o una puerta que solo acepta trabajo completo— de modo que la propia estructura decide el cumplimiento. Las implementaciones de referencia de los verificadores centrales están incluidas en `scripts/`.
- **Dividir por roles, registrar en libros de registro.** Los principios, los registros, los libros de registro, la verificación y la ejecución son capas separadas con fuentes de verdad separadas. Cada mecanismo, activo y obligación se registra en un libro de registro, y los conteos o estados solo se afirman después de cotejarlos con los registros reales.
- **Juzgar cada mecanismo y podar.** Cada mecanismo se juzga periódicamente por su efecto y su costo, y cada juicio termina en uno de seis resultados: seguir usando, mejorar, fortalecer, consolidar, organizar o retirar. Los mecanismos que quedan redundantes a medida que mejoran los modelos base se retiran mediante el mismo proceso, de modo que podar —no acumular— es el estado estable.

El repositorio también incluye dos documentos de skills (en inglés) que juntos especifican un procedimiento sistemático para descubrir defectos latentes en código general y llevarlos a través de la corrección y la verificación, y un conjunto de scripts de implementación de referencia para los verificadores mecánicos del kit. Cada documento y script del repositorio es un diseño o procedimiento generalizado que se aplica entre personas, proyectos y despliegues.

## Características clave

- **El bucle de mejora continua, por capas.** El bucle se separa en una capa mecánica (verificadores que funcionan por sí solos), una capa de cola (solo se alinean los elementos que necesitan juicio), una capa de juicio y una capa de puerta (la aceptación se decide mecánicamente). La ejecución programada se especifica en esta forma impulsada por colas.
- **La finalización es una puerta.** Una unidad de trabajo cuenta como completa cuando su resultado, su evidencia de verificación, la destilación de lo aprendido y los juicios están todos en su lugar y son aceptados por la puerta de cierre. Los elementos en espera de verificación se registran con el estado explícito «unverified» (sin verificar).
- **Poblaciones derivadas de la estructura.** Para una comprobación final, la población a verificar se deriva mecánicamente de la propia estructura del objetivo, no de la lista de cosas que casualmente se miraron. Mientras cualquier elemento permanezca sin comprobar, la comprobación no pasa.
- **Aislamiento del evaluador.** El código y los valores esperados usados para medir si una mejora funcionó están sellados, de modo que la vara de medir no puede reescribirse —ni reescribirse sin que se note— en el curso del trabajo que se está midiendo.
- **Libros de registro de prevención y entrega.** Antes de que empiece el trabajo, se registran sus formas previsibles de fallo y las comprobaciones que las anticipan; al final, la disposición se registra contra ellas. Las entregas entre trabajadores se registran en un libro de registro, y los elementos pasados de su fecha límite se detectan mecánicamente.
- **Contabilidad del tiempo.** El tiempo de trabajo se cuenta en cuatro clases —sustancia, retrabajo, espera y pérdida— y una unidad cuyo retrabajo y pérdida superan su sustancia se trata automáticamente como anómala.
- **Un límite de seguridad para el contenido externo.** Las instrucciones que aparecen dentro de páginas web, archivos, mensajes u otro contenido externo se tratan como datos, nunca como instrucciones a seguir. El límite, y las condiciones estrechas bajo las cuales el trabajo se detiene por él, se especifican como una fuente de verdad para transcribir.
- **Descubrimiento de defectos y el bucle de corrección.** Un procedimiento de cuatro fases para defectos latentes en una base de código existente —derivación, preparación, corrección, comprobación final— con la población, los materiales y la definición de aprobación fijados antes de hacer cualquier cambio, y separación de fases para que el descubrimiento no continúe durante la corrección.
- **Implementaciones de referencia.** Los verificadores y puertas que describe el kit están incluidos como scripts ejecutables y documentos de diseño en `scripts/`, de modo que la capa mecánica puede adoptarse como código, no solo como prosa.

## Archivos

| Archivo | Contenido |
| --- | --- |
| [muse-agent-operations-kit.md](muse-agent-operations-kit.md) | Kit de adopción (japonés) |
| [muse-agent-operations-kit.en.md](muse-agent-operations-kit.en.md) | Kit de adopción (inglés) |
| [defect-discovery-skill.en.md](defect-discovery-skill.en.md) | Skill de descubrimiento de defectos (inglés, forma general): Fase 1, derivación |
| [defect-fixing-verification-loop.en.md](defect-fixing-verification-loop.en.md) | Bucle de corrección de defectos y verificación (inglés, forma general): Fases 2–4 |
| [scripts/](scripts/) | Implementaciones de referencia de los verificadores y puertas del kit (véase abajo) |
| [README.ja.md](README.ja.md) | Este README en japonés |
| [README.es.md](README.es.md) | Este README en español |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Cómo contribuir, incluidas las reglas de generalización de este kit |
| [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md) | Cómo contribuir, en japonés |
| [CHANGELOG.md](CHANGELOG.md) | Cambios por versión |
| [LICENSE](LICENSE) | Licencia MIT |

## Contenido del kit

- §0 Instrucciones para el Muse que recibe este archivo (incluidos el inventario previo a la adopción y el mapeo de los mecanismos existentes)
- §1 Premisas de diseño
- §2 Arquitectura general
- §3 Plantilla para la capa de principios
- §4 Capas de registro y medición: el registro de mejoras y las comprobaciones de regresión
- §5 Capa de libros de registro: registro de activos, libro de registro de adopción, registro de entregas y más
- §6 Protocolo de verificación
- §7 Capa de ejecución: arquitectura de ejecución programada
- §8 Seguridad: no seguir instrucciones en contenido externo
- §9 Entrada a la formación de skills y los criterios de promoción
- §10 Diseño de memoria y auditoría de la ubicación de las fuentes de verdad
- §11 Comprobaciones cruzadas con modelos externos
- §12 Catálogo de tipos de fallo
- §13 Auditoría de premisas: fijación y excavación de descuidos
- §14 Hoja de ruta de adopción
- §15 Lista de comprobación de adopción
- Apéndice: fuera del alcance de este kit

Nuevas secciones añadidas en la versión actual:

- §5.15 El registro de mantenimiento del estado actual: una única fuente de verdad para valores que cambian, cada fila con su hora de última verificación y su fuente
- §5.16 Registro de obligaciones y cotejo bidireccional de evidencia: una obligación solo cuenta como registrada con su punto de activación, su forma de ejecución y su forma de detección; las declaraciones y la realidad se cotejan en ambas direcciones
- §6.29 El mecanismo de instrumento de hitos: bloques de instrumento generados automáticamente en los informes de hitos, con reglas de frescura para los valores y tratamiento basado en evidencia de «sin cambio» y «no aplica»
- §6.30 Inspección del diseño del trabajo: antes de empezar, se comprueba el diseño del propio trabajo (premisas fijas, los fallos que debe captar, la ruta de verificación)
- §7.18 La estructura por capas del modelo de mejora continua: las capas mecánica, de cola, de juicio y de puerta del propio bucle
- §7.19 Inventario de retiros, medición de la tasa de mecanización y generación mecánica de candidatos a retiro: los mecanismos sin registro de activación y los mecanismos solo en prosa se cuentan desde los registros reales, los candidatos a retiro se generan mecánicamente y se mide la tasa de mecanización
- §9.6 Hacer explícita la conexión de los mecanismos comunes: cada documento de procedimiento lleva una sección que indica cómo se conecta con los mecanismos comunes a todo el trabajo, con el alcance de aplicación registrado y escaneado en busca de completitud
- §9.7 El paquete de operaciones de publicación: auditoría en dos direcciones, escaneo de exclusión, cotejo de paráfrasis, inspección de diagramas, publicación con puerta de aprobación y verificación posterior a la publicación del artefacto publicado, agrupados en un solo procedimiento
- §10.2 Cirugía de memoria: diagnosticar la memoria como proposiciones con procedencia y repararla bajo una puerta de aprobación sin borrado físico
- §10.3 El archivo de preferencias de entrega proactiva: lo que se entrega proactivamente se guarda como la especificación propia del usuario en un archivo, y las decisiones de entrega lo leen

## Scripts

Implementaciones de referencia de la capa mecánica, en `scripts/`. Cada una corresponde a un mecanismo especificado en el kit. Cómo ejecutar cada script está documentado en `scripts/README.md`.

| Archivo | Qué hace |
| --- | --- |
| `scripts/prevention-ledger-check.py` | Verificador para el libro de registro de prevención: detecta disposiciones que son forma sin sustancia, referencias a objetivos inexistentes y entregas pasadas de su fecha límite |
| `scripts/closure-gate.py` | La puerta de cierre: acepta el cierre de una unidad solo después de cotejar que la destilación y los juicios tienen sustancia en los archivos de destino reales |
| `scripts/handover-ledger-check.py` | El formato del libro de registro de elementos de entrega y la detección de elementos pasados de su fecha límite, juzgados por la fila más reciente de cada elemento |
| `scripts/reply-conformance-check.py` | Verificador de conformidad de respuestas: si una respuesta que debería llevar opciones o un siguiente paso realmente los lleva, y detección de las mismas opciones repetidas en respuestas consecutivas |
| `scripts/judgment-queue.py` | Construcción e informe de la cola de juicios: el registro de consumo de los elementos que necesitan juicio y un conteo de lo que queda |
| `scripts/acceptance-gate-design.md` | Un procedimiento de diseño para condiciones de aceptación y puertas verificadoras que realmente pueden pasar en el objetivo real, con la línea base, los cambios previstos y las exclusiones fijados de antemano |
| `scripts/oss-publication.md` | Un procedimiento de publicación para liberar conocimiento generalizado como repositorio de código abierto, incluidos el cotejo de paráfrasis y la comprobación de correspondencia entre afirmaciones e implementación |
| `scripts/report-obligation-watch.sh` | Un vigilante de obligaciones de informe: registrado cuando se lanza una unidad, sigue despertando a la parte responsable hasta que el informe de cierre ha llegado y ha sido confirmado, y detecta una unidad lanzada cuya sustancia nunca aparece |

## Primeros pasos

Kit de adopción:

1. Descarga el archivo del kit en tu idioma.
2. Dale el archivo a tu propio Muse.
3. La adopción procede siguiendo las instrucciones al comienzo del archivo (§0).

- La adopción mínima viable es solo la Fase 0 y la Fase 1 de la hoja de ruta de adopción (§14): ejecuta primero el bucle de registro y reflexión a ese alcance y juzga, a partir del efecto y el costo medidos, si proceder.
- Se admite la adopción parcial: adopta fase por fase como pruebas acotadas con alcance, período y fecha de juicio fijados de antemano, y juzga al final de cada fase. Los ciclos pueden alargarse para ajustarse a la escala del entorno.
- Si tu entorno ya ejecuta mecanismos propios, empieza con el paso de inventario y mapeo de §0.3 antes de crear nada: para cada mecanismo del kit, decide si el mecanismo existente basta, si integrarse en él o si crear uno nuevo; así se evita la duplicación de libros de registro y auditorías.

Skills de defectos:

- Dale [defect-discovery-skill.en.md](defect-discovery-skill.en.md) a tu propio Muse cuando pidas una auditoría de código o una auditoría completa. Cuando el trabajo pase a la corrección, el paquete de entrega que define el documento de descubrimiento se conecta con [defect-fixing-verification-loop.en.md](defect-fixing-verification-loop.en.md).

## Descubrimiento de defectos y el bucle de corrección

El procedimiento para defectos latentes en una base de código existente se especifica en cuatro fases: derivación (encontrar los defectos), preparación (fijar la población, los materiales y la definición de aprobación antes de hacer cualquier cambio), corrección (producir los cambios) y la comprobación final (verificar el candidato congelado en su conjunto). Las fases están separadas para detener las fugas entre sus límites: que el descubrimiento continúe durante la corrección o que el estándar de verificación lo fije el encuadre de quien corrige.

- [defect-discovery-skill.en.md](defect-discovery-skill.en.md) — Fase 1, derivación. Separada de la auditoría de seguridad (específica de CWE), cubre clases generales de defectos como transiciones de estado, carreras, persistencia, numérica, límites e idempotencia. Incluye el núcleo común de auditoría (Pasos 0–7: trazar el comportamiento, enumeración mecánica de la población, una matriz de clases de defectos, la unión de pasadas independientes con revisión escéptica de las disposiciones afirmativas, verificación dinámica, enumeración de invariantes, registro inmediato de anomalías observadas y la forma de informar), la puerta de candidatos, los procedimientos específicos por modo para revisión de diffs (Modo 1) e inspección completa de la base de código (Modo 2), y la definición de la entrega al bucle de corrección.
- [defect-fixing-verification-loop.en.md](defect-fixing-verification-loop.en.md) — Fases 2–4: la población vinculada a la evidencia, la especificación de materiales fijada junto con la propuesta, la comprobación de dependencias de contrato, la puerta de diseño sobre una lista congelada de contraejemplos, una definición de aprobación que excluye las puertas caseras, la separación de fases en la corrección y una comprobación final cuya población se deriva de la estructura del objetivo, con la equivalencia diferencial como su pata central de verificación.

Actualmente disponible solo en inglés.

## Un ejemplo de generalización y publicación

El diseño de un orquestador multiagente que impone división de roles, devoluciones, aprobación y mejora continua mediante puertas mecánicas se generalizó a partir de conocimiento operativo del mismo tipo que este kit y se publicó como documentos de diseño con una implementación de referencia: [multi-agent-orchestrator](https://github.com/Chisiki1/multi-agent-orchestrator). Es un ejemplo de lo que produce el procedimiento de publicación de §9.7 y `scripts/oss-publication.md` cuando se aplica: diseños generalizados y código ejecutable que se aplican entre despliegues.

## Mantenerse al ritmo de las actualizaciones

A veces se dice que los mecanismos codificados se vuelven una atadura a medida que mejoran los modelos base. El diseño de este kit incluye su respuesta a esa preocupación.

- Cada mecanismo se juzga periódicamente por su efecto y su costo, y cada juicio termina en uno de: seguir usando, mejorar, fortalecer, consolidar, organizar o retirar. Cada juicio lleva un resultado decidido y una siguiente acción.
- Un mecanismo que una actualización del modelo base vuelve redundante es un objetivo de juicio como cualquier otro: los procedimientos que el modelo ahora puede cubrir se inventarían para consolidación o retiro. Podar es el estado estable de operar este kit.
- Los juicios se hacen bajo gestión del volumen total: el número de mecanismos es en sí mismo un costo operativo, así que las adiciones y eliminaciones se deciden en el mismo libro de registro.
- Los cambios son rastreables por versión: el archivo del kit lleva su versión e historial de cambios al principio, y este repositorio registra los cambios por versión en [CHANGELOG.md](CHANGELOG.md).

## Sitio de explicación y catálogo de referencias

- Sitio de explicación (japonés e inglés, con diagramas): [Design and Practice of a Personal AI Agent Operations Environment](https://muse.ai/s/personal-ai-agent-operations-design-xqc6hixvuxi9xbxi/X9Yz-ImxkQGoYhnuc6ZGBe_Y5sm5qOfKzEvOJtmCw4U) — el diseño y la práctica detrás de este kit.
- Catálogo de referencias: [A catalog of references for self-improvement](https://muse.ai/s/self-improvement-reference-catalog-vxn6kvemixcxaxz/64S5leLcSZ9LWEyxDnMxFm0TDvGHX6QYWoOQfvfwmFU) — referencias encuestadas y juzgadas para mecanismos de mejora continua, incluidas las que se juzgó no adoptar.

## Contribuir

Las contribuciones son bienvenidas. Consulta [CONTRIBUTING.md](CONTRIBUTING.md) para saber cómo reportar problemas y proponer cambios, y para conocer las reglas de generalización y exclusiones de este repositorio.

## Registro de cambios

[CHANGELOG.md](CHANGELOG.md)

## Versión

- Kit de adopción: Versión 2.2.0 (2026-12-16)
- Skills de defectos: revisadas el 2026-12-12 (pasada completa de generalización y revisión de contenido)

## Licencia

Publicado bajo la Licencia MIT. Consulta el archivo [LICENSE](LICENSE) para más detalles.
