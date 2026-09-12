# Extender BKB sin degradar su fiabilidad

BKB separa dos tipos de crecimiento: **conocimiento candidato** y **extensiones ejecutables**. Ningún
tutorial, vídeo o módulo externo adquiere autoridad por el mero hecho de estar disponible.

## Ciclo del conocimiento

```text
inbox → triaged → testing → accepted
                         ↘ rejected
```

1. Captura la fuente y claims comprobables en `knowledge/inbox/`.
2. Clasifica dominios, versión y riesgo.
3. Diseña un experimento mínimo en una copia o escena de prueba.
4. Ejecuta contra las versiones objetivo y conserva el `BKB_REPORT`.
5. Promueve cada claim aceptado a regla, receta o dato; enlaza sus IDs en `promoted_to`.

Una fuente no oficial puede originar una buena hipótesis, pero no sostiene por sí sola una regla
`normative`. La autoridad procede de documentación oficial, introspección y reproducción.

Captura asistida:

```bash
python tools/new_knowledge.py \
  --title "Técnica de bevel" \
  --source "https://example.com/tutorial" \
  --kind tutorial \
  --domain MOD \
  --claim "El orden Boolean → Bevel evita artefactos en esta precondición"
```

## Extensiones ejecutables

Una extensión vive fuera del núcleo y contiene `bkb-extension.json`:

```json
{
  "schema_version": "1.0",
  "id": "studio-pipeline",
  "version": "1.0.0",
  "title": "Pipeline interno del estudio",
  "domains": ["CORE", "SHD"],
  "knowledge": ["knowledge/AGENTS.md"],
  "recipe_modules": ["recipes/register.py"]
}
```

Cada módulo de recetas expone una función `register()` y registra instancias de `Recipe` mediante
`bkb_runtime.register_recipe`. El descubrimiento solo lee metadatos. La activación ejecuta Python y,
por tanto, exige confianza explícita en la extensión y su código.

Las extensiones no pueden reemplazar recetas existentes por defecto. Los IDs duplicados fallan para
evitar que una dependencia altere silenciosamente el comportamiento del núcleo.

## Compatibilidad

- El protocolo runtime y el schema de extensión se versionan de forma independiente del contenido.
- Los consumidores deben consultar `capabilities` antes de asumir métodos.
- Los campos desconocidos se rechazan; una ampliación incompatible requiere nueva versión.
- El núcleo no lee variables ni formatos propios de un proveedor de IA.

