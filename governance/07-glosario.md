---
id: GOV-007
title: Glosario ES ↔ EN y política de idioma
authority: normative
applies_to: all
verified_on: 2026-09-12
---

# Glosario y política de idioma

## Política

- **Prosa, explicaciones, motivos y criterios: español.**
- **Todo lo que se escribe en código o aparece en la interfaz original: inglés literal.** Nombres de
  tipos, operadores, nodos, sockets, propiedades, enums, modos, data-blocks y rutas de API no se
  traducen nunca, ni entre comillas ni entre paréntesis.
- Al mencionar un concepto por primera vez en un módulo: término español seguido del término inglés
  entre paréntesis. Después, solo el inglés si es un identificador.

Motivo: la API, la documentación oficial y el ecosistema de agentes están en inglés. Traducir un
identificador convierte una instrucción ejecutable en una adivinanza.

## Correspondencias

| Español | Inglés (canónico) | Nota |
|---|---|---|
| bloque de datos | data-block / `ID` | `bpy.data.<colección>` |
| objeto | `Object` | contenedor con transformación |
| datos del objeto | `Object.data` | `Mesh`, `Curve`, `Armature`… |
| malla | `Mesh` | |
| vértice / arista / cara | `vertex` / `edge` / `polygon` | en `bmesh`: `verts`, `edges`, `faces` |
| bucle de cara | `loop` / `corner` | dominio `CORNER` en atributos |
| modificador | `Modifier` | stack ordenado |
| nodo / grupo de nodos | `Node` / `NodeGroup` | |
| socket / conexión | `socket` / `link` | |
| atributo | `attribute` | con dominio y tipo |
| dominio | `domain` | `POINT`, `EDGE`, `FACE`, `CORNER`, `CURVE`, `INSTANCE` |
| campo | `field` | Geometry Nodes: valor por elemento |
| instancia | `instance` | frente a geometría realizada |
| realizar instancias | `Realize Instances` | operación costosa |
| colección | `Collection` | no "grupo" |
| capa de vista | `View Layer` | |
| grafo de dependencias | `depsgraph` | `evaluated_depsgraph_get()` |
| evaluado | `evaluated` | `obj.evaluated_get(dg)` |
| hueso de edición / de pose | `EditBone` / `PoseBone` | distintos objetos, distinto momento |
| esqueleto | `Armature` | |
| grupo de vértices | `Vertex Group` | pesos de deformación |
| restricción | `Constraint` | no "constreñimiento" |
| controlador | `Driver` | relación paramétrica |
| acción | `Action` | contenedor de F-Curves |
| ranura de acción | action slot | obligatoria a partir de 4.4 |
| fotograma clave | `keyframe` | |
| curva de animación | `F-Curve` | `data_path` + `array_index` |
| motor de render | render engine | `CYCLES`, EEVEE |
| muestras | `samples` | |
| transformada de vista | view transform | AgX, Standard… |
| espacio de color | color space | `sRGB`, `Non-Color` |
| horneado | `bake` | destructivo por defecto |
| propiedad personalizada | Custom Property | distinto de `bpy.props` desde 5.0 |
| huérfano | orphan data | `users == 0` |
| enlazar / anexar | `link` / `append` | link mantiene dependencia externa |
| anulación de librería | Library Override | |
| sin cabeza | headless | `blender --background` |

## Falsos amigos

| No digas | Di | Por qué |
|---|---|---|
| "grupo" para `Collection` | `Collection` | los *groups* desaparecieron en 2.8 |
| "capa" para bone layers | bone collection | sustituidos en 4.0 |
| "secuencia" para VSE | `Strip` | `Sequence` se renombró en 4.4 |
| "textura" para un nodo de imagen | `ShaderNodeTexImage` | `Texture` es otro data-block, casi legacy |
| "aplicar" para activar un modificador | añadir / habilitar | *apply* es destructivo |
| "material del objeto" sin más | slot en `Object` o en `Object.data` | el destino del link cambia el resultado |
