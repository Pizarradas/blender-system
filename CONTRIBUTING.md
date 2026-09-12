# Contribuir

## Principio

Cada aportación tiene que dejar el repositorio **más ejecutable**, no más largo. Una regla que no se
puede verificar es una opinión y no entra.

## Flujo

1. Lee `governance/06-taxonomia.md` antes de escribir nada.
2. Copia la plantilla correspondiente de `templates/`.
3. Rellena el front-matter completo. `version_min`, `verified_on` y `verification` no son opcionales.
4. Asigna el siguiente ID libre del ámbito. **No reutilices ni renumeres IDs.**
5. Ejecuta:
   ```bash
   python tools/validate.py --strict
   python tools/build_index.py
   ```
6. Commit con el ID en el asunto: `MOD: añade BKB-MOD-L3-012 (orden Bevel/Solidify)`.

## Checklist de revisión

Un pull request no se acepta si falla alguno de estos puntos:

- [ ] El front-matter valida contra `schemas/`.
- [ ] El ID sigue la taxonomía y es único.
- [ ] Si `authority: normative`, hay al menos una URL en `sources:` de documentación oficial de
      Blender (`docs.blender.org` o `developer.blender.org`).
- [ ] La sección **Verificación** contiene una aserción real sobre datos leídos de la escena, no un
      `print`.
- [ ] Los identificadores de API (`bl_idname`, operadores, propiedades, enums) están verificados
      contra la documentación de la versión declarada. Lo no verificado va como `experimental`.
- [ ] El código prefiere la API de datos a `bpy.ops`, o justifica el operador con `temp_override`.
- [ ] La receta es idempotente, o declara `idempotent: false`.
- [ ] Si es destructiva, declara `destructive: true` y describe el snapshot previo y la reversión.
- [ ] El nivel es el correcto: L1 no contiene casos con trampa, L4 no repite L2.
- [ ] Prosa en español; identificadores en inglés sin traducir.
- [ ] No duplica contenido de otro pack. Si es transversal, va a `packs/00-core`.
- [ ] No repite conocimiento general que cualquier LLM competente ya tiene.
- [ ] `INDEX.md` regenerado.

## Cómo se verifica una afirmación

Orden de preferencia:

1. **Introspección de la API** en la versión objetivo:
   `[p.identifier for p in mod.bl_rna.properties]`, `hasattr(bpy.ops.mesh, "bevel")`,
   `[i.identifier for i in prop.enum_items]`.
2. **Documentación oficial** de esa versión concreta, con URL en `sources`.
3. **Prueba reproducible** descrita en la regla: escena mínima, pasos, resultado esperado.

Un tutorial, un vídeo o un post de foro pueden orientar la búsqueda, pero no sostienen una regla
`normative`.

## Cambiar la gobernanza

- Modificar un `INV-*` es un cambio mayor: requiere justificación escrita, revisión de todas las
  reglas que lo referencian y nota en `CHANGELOG.md`.
- Los ficheros de `governance/` no contienen conocimiento de dominio. Si tu aportación menciona
  nodos o modificadores concretos, va a un pack.

## Retirar contenido

No se borra: se marca `authority: deprecated` con `superseded_by` apuntando al ID sucesor. El
histórico explica por qué la regla existió, y eso evita que alguien vuelva a tropezar igual.

## Cadencia de revisión

Blender publica tres releases estables al año. Cada release obliga a:

1. Actualizar `data/version-matrix.yaml`.
2. Revisar las reglas con `version_max` vacío.
3. Ejecutar `python tools/validate.py --strict` y atender los avisos de frescura.
