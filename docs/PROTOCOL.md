# BKB Runtime Protocol 1.0

Este protocolo separa el conocimiento de Blender del proveedor de IA. Claude, Codex, un agente
local, un pipeline de CI o una aplicación humana consumen el mismo contrato.

## Capas

1. `bkb_runtime` contiene contratos, registro de recetas y ejecución headless.
2. `tools/bkb.py` ofrece una CLI estable para humanos y automatización.
3. `tools/bkb_server.py` ofrece mensajes JSON Lines sobre `stdin`/`stdout`.
4. MCP, JSON-RPC u otros protocolos son adaptadores; no contienen lógica de Blender.

## Solicitud

```json
{
  "protocol_version": "1.0",
  "request_id": "task-123",
  "operation": "probe",
  "recipe_id": "RCP-CORE-001",
  "parameters": {},
  "execution": {
    "dry_run": false,
    "blend_path": null
  }
}
```

El schema normativo está en `schemas/execution-request.schema.json`. Los campos desconocidos se
rechazan para evitar que un agente crea que una opción inventada tuvo efecto.

## Informe

El worker siempre intenta producir un informe que cumple `schemas/execution-report.schema.json`.
Incluye versión real de Blender, receta, efectos declarados, verificaciones, datos y error
estructurado. `stdout` contiene además una línea `BKB_REPORT <json>` para recuperación de emergencia.

## Transporte stdio

Cada línea de entrada y salida es un objeto JSON completo. Métodos iniciales:

| Método | Efecto |
|---|---|
| `capabilities` | Describe versión, transporte y métodos. |
| `recipes.list` | Enumera recetas ejecutables y efectos. |
| `extensions.inspect` | Valida manifiestos sin ejecutar código externo. |
| `blender.run` | Ejecuta una solicitud mediante el runner headless. |

Ejemplo:

```json
{"id":"1","method":"capabilities","params":{}}
```

No se incluyen credenciales, red ni nombres de proveedores en el núcleo.
