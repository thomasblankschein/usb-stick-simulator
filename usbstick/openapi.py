"""OpenAPI-3.1-Beschreibung der HTTP-API (ausgeliefert unter /api/openapi.json).

Von Hand gepflegt: Bei Änderungen an server.py oder Manager.status() hier mitziehen –
OpenApiTest in tests/test_server.py ruft jeden Endpunkt auf, prüft Statuscodes und Antworten
gegen die Schemas und meldet Abweichungen.
"""

from __future__ import annotations

PHASES = ["idle", "pending", "manual", "building", "waiting", "swapping", "error"]


def _json(schema_ref: str, description: str) -> dict:
    return {"description": description,
            "content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{schema_ref}"}}}}


def _err(description: str) -> dict:
    return _json("Error", description)


_NAME_PARAM = {
    "name": "name",
    "in": "path",
    "required": True,
    "description": "Dateiname, URL-kodiert (z. B. `Halter%20v2.pm3`). Beim Hochladen wird er für FAT "
                   "bereinigt: nur ASCII (Umlaute → ae/oe/ue/ss), keine Pfade, keine Sonderzeichen außer "
                   "` ._-()+`, höchstens 100 Zeichen.",
    "schema": {"type": "string"},
    "example": "Halter v2.pm3",
}


def spec(version: str, auth: bool) -> dict:
    """Die OpenAPI-Beschreibung; `auth` = HTTP Basic ist eingeschaltet."""
    unauthorized = {"401": _err("Anmeldung erforderlich (HTTP Basic)")} if auth else {}
    doc: dict = {
        "openapi": "3.1.0",
        "info": {
            "title": "USB-Stick-Simulator",
            "version": version,
            "description": (
                "Dateien für den Stick am Drucker verwalten. Änderungen landen nicht sofort auf dem "
                "Stick: Nach `applyDelay` (oder per `POST /api/apply`) wird ein neues Image gebaut und "
                "erst getauscht, wenn der Drucker `idleSeconds` lang nichts gelesen hat – außer mit "
                "`force=1`. Ein Tausch während des Drucks bricht den Druck ab."
            ),
        },
        "servers": [{"url": "/", "description": "dieser Simulator"}],
        "tags": [
            {"name": "Stick", "description": "Zustand und Übernahme"},
            {"name": "Dateien", "description": "Ablage, aus der das Image gebaut wird"},
            {"name": "Allgemein"},
        ],
        "paths": {
            "/api/status": {
                "get": {
                    "tags": ["Stick"],
                    "summary": "Zustand des Simulators",
                    "operationId": "getStatus",
                    "responses": {"200": _json("Status", "Zustand"), **unauthorized},
                },
            },
            "/api/files": {
                "get": {
                    "tags": ["Dateien"],
                    "summary": "Dateien in der Ablage",
                    "operationId": "listFiles",
                    "responses": {"200": _json("FileList", "Dateien, nach Name sortiert"), **unauthorized},
                },
            },
            "/api/files/{name}": {
                "put": {
                    "tags": ["Dateien"],
                    "summary": "Datei hochladen",
                    "description": "Rohdaten im Body (kein Multipart), `Content-Length` ist Pflicht. "
                                   "Eine gleichnamige Datei – auch in anderer Groß-/Kleinschreibung – wird "
                                   "ersetzt. Die Antwort nennt den tatsächlich gespeicherten Namen.",
                    "operationId": "uploadFile",
                    "parameters": [_NAME_PARAM],
                    "requestBody": {
                        "required": True,
                        "content": {"application/octet-stream": {"schema": {"type": "string",
                                                                              "format": "binary"}}},
                    },
                    "responses": {
                        "201": _json("FileInfo", "Gespeichert"),
                        "400": _err("Ungültiger Name, ungültige Länge oder Upload abgebrochen"),
                        **unauthorized,
                        "411": _err("Content-Length fehlt (chunked wird nicht unterstützt)"),
                        "413": _err("Datei passt nicht mehr auf den Stick"),
                        "507": _err("Zu wenig Platz auf der SD-Karte"),
                    },
                },
                "delete": {
                    "tags": ["Dateien"],
                    "summary": "Datei löschen",
                    "operationId": "deleteFile",
                    "parameters": [_NAME_PARAM],
                    "responses": {
                        "204": {"description": "Gelöscht"},
                        **unauthorized,
                        "404": _err("Datei nicht gefunden"),
                    },
                },
            },
            "/api/apply": {
                "post": {
                    "tags": ["Stick"],
                    "summary": "Änderungen sofort übernehmen",
                    "description": "Baut das Image sofort. Ohne `force` wird erst getauscht, wenn der "
                                   "Drucker nichts mehr liest. **Mit `force=1` wird sofort abgezogen – "
                                   "ein laufender Druck bricht ab.**",
                    "operationId": "apply",
                    "parameters": [{
                        "name": "force",
                        "in": "query",
                        "required": False,
                        "description": "`1` oder `true`: auch tauschen, wenn der Drucker gerade liest",
                        "schema": {"type": "string", "enum": ["0", "1", "true", "false"], "default": "0"},
                    }],
                    "responses": {"202": _json("ApplyResult", "Angenommen, läuft im Hintergrund"),
                                  **unauthorized},
                },
            },
            "/health": {
                "get": {
                    "tags": ["Allgemein"],
                    "summary": "Lebenszeichen (ohne Anmeldung)",
                    "operationId": "health",
                    "security": [],
                    "responses": {"200": {"description": "Simulator läuft",
                                          "content": {"text/plain": {"schema": {"type": "string",
                                                                                "const": "ok"}}}}},
                },
            },
            "/api/openapi.json": {
                "get": {
                    "tags": ["Allgemein"],
                    "summary": "Diese Beschreibung",
                    "operationId": "openapi",
                    "responses": {"200": {"description": "OpenAPI 3.1",
                                          "content": {"application/json": {"schema": {"type": "object"}}}},
                                  **unauthorized},
                },
            },
            "/api/docs": {
                "get": {
                    "tags": ["Allgemein"],
                    "summary": "Testseite für die API",
                    "operationId": "docs",
                    "responses": {"200": {"description": "HTML", "content": {"text/html": {}}}, **unauthorized},
                },
            },
            "/": {
                "get": {
                    "tags": ["Allgemein"],
                    "summary": "Web-Oberfläche",
                    "operationId": "index",
                    "responses": {"200": {"description": "HTML", "content": {"text/html": {}}}, **unauthorized},
                },
            },
        },
        "components": {
            "schemas": {
                "FileInfo": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["name", "size", "mtime"],
                    "properties": {
                        "name": {"type": "string", "description": "FAT-sicherer Name"},
                        "size": {"type": "integer", "minimum": 0, "description": "Bytes"},
                        "mtime": {"type": "number", "description": "Änderungszeit, Unix-Sekunden"},
                    },
                },
                "FileList": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["files"],
                    "properties": {"files": {"type": "array", "items": {"$ref": "#/components/schemas/FileInfo"}}},
                },
                "Status": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["version", "phase", "pending", "applyIn", "autoApply", "gadget", "attached",
                                 "hostConnected", "lastReadAgo", "idleSeconds", "printerBusy", "stickFiles",
                                 "lastApply", "lastError", "capacity", "used"],
                    "properties": {
                        "version": {"type": "string"},
                        "phase": {"type": "string", "enum": PHASES,
                                  "description": "idle = nichts zu tun, pending = Übernahme folgt nach "
                                                 "`applyIn` s, manual = Knopf drücken, building = Image wird "
                                                 "gebaut, waiting = Drucker liest, swapping = Tausch läuft, "
                                                 "error = siehe `lastError`"},
                        "pending": {"type": "boolean", "description": "Ablage weicht vom Stick ab"},
                        "applyIn": {"type": ["number", "null"],
                                    "description": "Sekunden bis zur automatischen Übernahme"},
                        "autoApply": {"type": "boolean", "description": "Übernahme ohne Knopf (applyDelay > 0)"},
                        "gadget": {"type": "string", "enum": ["configfs", "fake"]},
                        "attached": {"type": "boolean", "description": "Ein Image hängt am Gadget"},
                        "hostConnected": {"type": ["boolean", "null"],
                                          "description": "Drucker hat den Stick eingebunden; null = unbekannt"},
                        "lastReadAgo": {"type": ["number", "null"],
                                        "description": "Sekunden seit dem letzten Lesezugriff"},
                        "idleSeconds": {"type": "number",
                                        "description": "so lange ohne Lesezugriff, bevor getauscht wird"},
                        "printerBusy": {"type": "boolean", "description": "Drucker gilt als aktiv"},
                        "stickFiles": {"type": "array", "items": {"$ref": "#/components/schemas/FileInfo"},
                                       "description": "Dateien im gesteckten Image"},
                        "lastApply": {"type": ["string", "null"], "format": "date-time"},
                        "lastError": {"type": ["string", "null"]},
                        "capacity": {"type": "integer", "description": "nutzbare Bytes im Image (geschätzt)"},
                        "used": {"type": "integer", "description": "von der Ablage belegte Bytes"},
                    },
                },
                "ApplyResult": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["ok", "force"],
                    "properties": {"ok": {"type": "boolean", "const": True}, "force": {"type": "boolean"}},
                },
                "Error": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["error"],
                    "properties": {"error": {"type": "string"}},
                },
            },
        },
    }
    if auth:
        doc["components"]["securitySchemes"] = {"basic": {"type": "http", "scheme": "basic"}}
        doc["security"] = [{"basic": []}]
    return doc
