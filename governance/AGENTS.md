# AGENTS.md — Capa de gobernanza

Índice de la capa que controla cómo se decide, qué está permitido y cómo se demuestra que algo salió
bien. Los cuatro primeros son de **carga obligatoria** antes de tocar una escena.

| Fichero | ID | Contenido | Carga |
|---|---|---|---|
| `00-principios.md` | GOV-000 | Jerarquía de autoridad, no invención, coste del contexto, huecos de conocimiento, obsolescencia | **Siempre** |
| `01-ciclo-operativo.md` | GOV-001 | PLAN → PROBE → ACT → VERIFY → REPORT, con el bloque de PROBE listo para ejecutar | **Siempre** |
| `02-contrato-de-version.md` | GOV-002 | Resolución de versión, perfiles, estado de las LTS, cambios rompientes 4.4/4.5/5.0 | **Siempre** |
| `03-invariantes.md` | GOV-003 | INV-01…INV-15: reglas duras no negociables | **Siempre** |
| `04-verificacion.md` | GOV-004 | Catálogo V-GEO, V-MOD, V-NODE, V-MAT, V-ANIM, V-RENDER, V-PERF | Al entrar en VERIFY |
| `05-limites-y-seguridad.md` | GOV-005 | Clases de operación, umbrales de coste, protocolo destructivo, ficheros, add-ons, parada | Antes de algo destructivo o costoso |
| `06-taxonomia.md` | GOV-006 | Códigos de pack, niveles L1-L4, formato de IDs, front-matter, cuerpo canónico, estilo | Al escribir o citar reglas |
| `07-glosario.md` | GOV-007 | Correspondencias ES↔EN y falsos amigos | Al redactar o al interpretar al usuario |

## Reglas sobre la propia gobernanza

- La gobernanza **no** contiene conocimiento de dominio. Si un fichero de aquí menciona un nodo o un
  modificador concreto, salvo como ejemplo mínimo, está mal ubicado.
- Un pack no puede contradecir la gobernanza. Si la contradice, la gobernanza gana y se abre una
  incidencia.
- Cambiar un invariante es un cambio mayor: exige justificación escrita y revisión de todas las
  reglas que lo referencian.
- Los IDs `GOV-*` e `INV-*` son estables. No se renumeran.
