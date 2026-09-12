# AGENTS.md — Blender Agent Knowledge Base (BKB)

> Manifiesto raíz. Si eres un agente conectado a Blender, **este fichero se lee entero y siempre**.
> El resto se carga a demanda según el routing de más abajo.
>
> Convención de idioma: **la prosa va en español; los identificadores, operadores, nodos, rutas de
> API y nombres de datos van en inglés y nunca se traducen** (`bpy.ops.mesh.bevel`, `Set Position`,
> `Principled BSDF`, `Armature`). Ver `governance/07-glosario.md`.

---

## 1. Qué es esto

Base de conocimiento operativa para que un agente ejecute tareas en Blender **sin fricción y de forma
verificable**. No es un manual de usuario ni una copia de la documentación oficial: es el conjunto de
**decisiones, invariantes, recetas verificadas y criterios de verificación** que un agente necesita
para no equivocarse.

Tres capas, y esa jerarquía es la que manda:

| Capa | Ubicación | Función |
|---|---|---|
| **Gobernanza** | `governance/` | Cómo se decide, qué está permitido, cómo se verifica, cómo se versiona. |
| **Conocimiento** | `packs/*/L1..L4` | Qué hay que saber, ordenado por nivel de profundidad. |
| **Ejecución** | `packs/*/recipes/`, `packs/*/data/` | Procedimientos reproducibles y datos consultables por código. |

---

## 2. Orden de carga obligatorio

Antes de tocar la escena, en este orden:

1. `governance/00-principios.md` — jerarquía de autoridad y regla de no invención.
2. `governance/02-contrato-de-version.md` — resuelve la versión real de Blender y comprueba el drift.
3. `governance/03-invariantes.md` — reglas duras que no se negocian.
4. `governance/01-ciclo-operativo.md` — el bucle PLAN → PROBE → ACT → VERIFY → REPORT.
5. El `AGENTS.md` del pack o packs que el routing indique.

Nunca cargues los cuatro packs completos "por si acaso". Cargar contexto irrelevante degrada la
precisión igual que no tener contexto.

---

## 3. Routing por intención

| La tarea menciona… | Carga |
|---|---|
| Cualquier tarea, sin excepción | `packs/00-core/AGENTS.md` |
| Mesh, topología, bevel, retopo, booleanos, UV, sculpt, modificadores de mesh | `packs/10-modeling/AGENTS.md` |
| Geometry Nodes, procedural, instancing, atributos, scatter, simulation zones | `packs/20-geometry-nodes/AGENTS.md` |
| Materiales, shader nodes, texturas, luces, cámara, EEVEE, Cycles, compositing, output | `packs/30-shading-render/AGENTS.md` |
| Keyframes, actions, armature, skinning, constraints, drivers, NLA, rigid body, cloth | `packs/40-animation-rigging-physics/AGENTS.md` |

Reglas de routing:

- **Duda entre dos packs → carga los dos `AGENTS.md`, no los cuerpos.** Los `AGENTS.md` de pack son
  cortos por diseño y te dirán qué módulo leer.
- **Tarea de más de un dominio** (p. ej. "genera un edificio procedural y renderízalo") → carga en
  cascada y declara el orden de dependencia en el PLAN.
- **Nada encaja** → aplica `governance/00-principios.md` §4 (procedimiento para hueco de
  conocimiento). No improvises en silencio.

---

## 4. Reglas duras (resumen ejecutable)

El texto normativo completo está en `governance/03-invariantes.md`. Estas diez no se saltan nunca:

1. **Resuelve la versión antes de actuar.** `bpy.app.version` decide qué reglas aplican. Una receta
   sin `version_min` compatible no se ejecuta.
2. **`bpy.ops` solo con contexto garantizado.** Si puedes hacerlo por la API de datos
   (`bpy.data`, `object.modifiers.new`, `mesh.vertices`), hazlo por la API de datos.
3. **Nunca asumas el estado de la escena.** Inspecciona antes de mutar (fase PROBE).
4. **Nunca asumas nombres.** Referencia objetos por puntero obtenido de una consulta, no por
   `bpy.data.objects["Cube"]` a ciegas.
5. **Una mutación, una verificación.** Toda operación que cambia datos va seguida de una aserción
   sobre esos datos.
6. **Nada destructivo sin snapshot.** Ver `governance/05-limites-y-seguridad.md`.
7. **Unidades y escala explícitas.** Declara el sistema de unidades y respeta la escala del proyecto.
8. **Determinismo.** Semillas fijadas, sin dependencia del orden de selección del usuario.
9. **Idempotencia o marcado.** Una receta se puede reejecutar sin duplicar datos, o declara
   `idempotent: false` en su front-matter.
10. **Sin fuente, sin norma.** Toda afirmación normativa lleva `sources:` y `verified_on:`.

---

## 5. Definición de "hecho"

Una tarea no está terminada hasta que las cinco condiciones son ciertas:

- [ ] El resultado cumple el criterio de aceptación declarado en el PLAN.
- [ ] Las aserciones de la fase VERIFY pasan sobre datos leídos de la escena, no sobre la intención.
- [ ] No hay data-blocks huérfanos ni objetos temporales creados por el proceso.
- [ ] El REPORT enumera qué cambió, con qué IDs de regla/receta y sobre qué versión de Blender.
- [ ] Si algo se apartó de una norma, queda registrada la desviación y su motivo.

---

## 6. Estructura del repositorio

```
AGENTS.md                  ← estás aquí
README.md                  ← versión para humanos
governance/                ← capa de control
schemas/                   ← JSON Schema del front-matter de reglas y recetas
templates/                 ← plantillas obligatorias para contribuir
data/version-matrix.yaml   ← versiones soportadas y su estado
tools/validate.py          ← valida front-matter, IDs, enlaces y cobertura
tools/build_index.py       ← genera INDEX.md a partir del front-matter
packs/<NN-dominio>/
  AGENTS.md                ← routing del pack (corto, siempre cargable)
  L1-fundamentos.md        ← modelo mental mínimo
  L2-operativo.md          ← tareas habituales
  L3-avanzado.md           ← casos con trampa
  L4-produccion.md         ← escala, rendimiento, pipeline
  pitfalls.md              ← fallos observados y su remedio
  rules/                   ← reglas normativas atómicas
  recipes/                 ← procedimientos verificables
  data/                    ← YAML/JSON consultable por código
```

---

## 7. Cómo contribuir sin romper la gobernanza

1. Usa `templates/RULE.template.md` o `templates/RECIPE.template.md`. El front-matter es obligatorio.
2. Asigna el ID según `governance/06-taxonomia.md`. Los IDs no se reutilizan ni se renumeran.
3. Ejecuta `python tools/validate.py` y `python tools/build_index.py` antes del commit.
4. Toda regla nueva declara su `verification:`. Una regla que no se puede comprobar es una opinión.
5. Ver `CONTRIBUTING.md` para el checklist de revisión completo.
