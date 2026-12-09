"""Servidor MCP mínimo para las pruebas: una herramienta «eco» y otra que falla."""
import json
import os
import sys

for line in sys.stdin:
    message = json.loads(line)
    if "id" not in message:
        continue
    method, result = message["method"], {}
    if method == "initialize":
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "eco"}}
    elif method == "tools/list":
        result = {"tools": [{"name": "eco", "description": "Repite el texto",
                             "inputSchema": {"type": "object", "properties": {"texto": {"type": "string"}},
                                             "required": ["texto"]}},
                            {"name": "falla", "description": "Siempre falla", "inputSchema": {"type": "object"}}]}
    elif method == "tools/call" and message["params"]["name"] == "muere":
        sys.exit(0)        # se cae a mitad de una llamada
    elif method == "tools/call" and message["params"]["name"] == "eco":
        text = message["params"]["arguments"]["texto"] + os.environ.get("SUFIJO", "")
        result = {"content": [{"type": "text", "text": text}]}
    else:
        result = {"content": [{"type": "text", "text": "roto"}], "isError": True}
    print("aviso suelto que no es JSON", flush=True)
    print(json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}), flush=True)
