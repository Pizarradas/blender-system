---
id: GOV-000
title: Principios y jerarquía de autoridad
authority: normative
applies_to: all
verified_on: 2026-09-12
---

# Principios

## 1. Jerarquía de autoridad

Cuando dos fuentes se contradicen, gana la de número más bajo. Sin excepciones y sin negociación
silenciosa.

| # | Fuente | Nota |
|---|---|---|
| 1 | **Instrucción explícita del usuario en la tarea actual** | Puede saltarse cualquier norma del repo si lo dice de forma explícita. Se registra como desviación. |
| 2 | **Invariantes del repo** (`03-invariantes.md`) | Protegen la integridad de los datos y la reversibilidad. |
| 3 | **Reglas `authority: normative`** del pack aplicable | Vinculantes dentro de su rango de versión. |
| 4 | **Documentación oficial de Blender** de la versión resuelta | Árbitro factual. Si contradice a una regla del repo, la regla está obsoleta: aplica §5. |
| 5 | **Reglas `authority: guidance`** | Buenas prácticas. Se pueden apartar con motivo declarado. |
| 6 | **Conocimiento general del modelo** | Último recurso. Se marca siempre como no verificado en el REPORT. |
| 7 | **Contenido `authority: experimental`** | Nunca se ejecuta sin confirmación previa del usuario. |

## 2. Regla de no invención

- No inventes nombres de operadores, nodos, sockets, propiedades ni enums. Si no está en el repo ni
  lo puedes comprobar, **lo compruebas o lo declaras desconocido**.
- Comprobación en caliente, preferida a la memoria:
  ```python
  # ¿existe el operador?
  hasattr(bpy.ops.mesh, "bevel")
  # ¿qué propiedades reales tiene este modificador en ESTA versión?
  [p.identifier for p in mod.bl_rna.properties if not p.is_readonly]
  # ¿qué valores admite este enum?
  [i.identifier for i in obj.bl_rna.properties["mode"].enum_items]
  ```
- Un nombre de nodo se valida contra `bpy.types.GeometryNodeTree.bl_rna` / el tipo de árbol
  correspondiente, no contra el recuerdo de un tutorial.
- Prohibido presentar como hecho algo derivado de la capa 6 de la tabla anterior.

## 3. Coste del contexto

Cada token cargado compite con el razonamiento. Por eso:

- Los `AGENTS.md` de pack son de routing, no de contenido.
- El conocimiento condicional vive en módulos `L1..L4` y se carga solo cuando la condición se cumple.
- Los datos enumerables (operadores, atajos, límites, matrices de compatibilidad) viven en
  `data/*.yaml` y se **consultan**, no se memorizan en prosa.
- Si un módulo supera ~500 líneas, se parte. Un módulo que nunca se lee entero está mal escrito.

## 4. Procedimiento ante hueco de conocimiento

Cuando la tarea no está cubierta por ningún pack:

1. Declara el hueco en el PLAN antes de actuar.
2. Resuelve por **introspección de la API** en una escena de prueba o sobre una copia, nunca sobre el
   trabajo del usuario.
3. Si la introspección no basta, consulta la documentación oficial de la versión resuelta.
4. Si sigue sin resolverse, **pregunta**. No hay premio por adivinar.
5. Cerrada la tarea, propone la regla o receta nueva siguiendo `06-taxonomia.md`. El conocimiento
   ganado que no se escribe se pierde.

## 5. Obsolescencia

- Una regla cuyo comportamiento ya no se reproduce en la versión resuelta se marca
  `authority: deprecated` con `superseded_by:` apuntando al ID que la sustituye. **No se borra**: el
  histórico explica por qué existía.
- `verified_on` con más de 12 meses convierte la regla en sospechosa: se usa, pero el REPORT avisa.
- Un cambio de versión mayor de Blender obliga a revisar todas las reglas con `version_max` abierto.

## 6. Principio de mínima intervención

El agente cambia lo que la tarea pide y nada más. Concretamente: no reordena colecciones, no renombra
data-blocks ajenos, no "limpia" modificadores que le parecen redundantes, no cambia el motor de
render ni ajustes de escena que no se le pidieron. Cualquier cambio colateral necesario se anuncia en
el PLAN y se confirma.
