import base64
import http.client
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from usbstick import __version__
from usbstick import config as config_mod
from usbstick import image as img
from usbstick.gadget import FakeGadget
from usbstick.library import Library
from usbstick.manager import Manager
from usbstick.server import make_server

from helpers import needs_mtools, wait_for


@needs_mtools
class ServerTest(unittest.TestCase):
    env_extra: dict = {}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        env = {
            "USBSTICK_DATA_DIR": self.tmp.name,
            "USBSTICK_GADGET": "fake",
            "USBSTICK_HOST": "127.0.0.1",
            "USBSTICK_PORT": "8080",
            "USBSTICK_IMAGE_SIZE_MB": "64",
            "USBSTICK_APPLY_DELAY": "0.2",
            "USBSTICK_IDLE_SECONDS": "0.3",
            "USBSTICK_REPLUG_PAUSE": "0",
            **self.env_extra,
        }
        self.cfg = config_mod.load(env)
        self.gadget = FakeGadget()
        self.lib = Library(self.cfg.files_dir)
        self.manager = Manager(self.lib, self.gadget, self.cfg.images_dir, self.cfg.image_size_mb, self.cfg.label,
                               self.cfg.apply_delay, self.cfg.idle_seconds, self.cfg.replug_pause, poll_interval=0.02)
        self.manager.start()
        # Port 0: freien Port vom System nehmen
        self.cfg = self.cfg.__class__(**{**self.cfg.__dict__, "port": 0})
        self.server = make_server(self.cfg, self.lib, self.manager)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.manager.stop()
        self.tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            res = conn.getresponse()
            data = res.read()
            return res.status, res.getheader("Content-Type", ""), data
        finally:
            conn.close()

    def json(self, method, path, **kw):
        status, _, data = self.request(method, path, **kw)
        return status, (json.loads(data) if data else None)


class ApiTest(ServerTest):
    def test_index_and_health(self):
        status, ctype, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"USB-Stick-Simulator", body)
        self.assertEqual(self.request("GET", "/health")[2], b"ok")

    def test_upload_list_apply_delete(self):
        payload = b"\x00\x01PWMB" * 1000
        status, info = self.json("PUT", "/api/files/" + "Gr%C3%B6%C3%9Fe%20Teil.pwmb", body=payload)
        self.assertEqual(status, 201)
        self.assertEqual(info["name"], "Groesse Teil.pwmb")
        self.assertEqual(info["size"], len(payload))

        status, data = self.json("GET", "/api/files")
        self.assertEqual([f["name"] for f in data["files"]], ["Groesse Teil.pwmb"])

        wait_for(lambda: self.gadget.attached_image()
                 and set(img.list_image(self.gadget.attached_image())) == {"Groesse Teil.pwmb"},
                 message="Datei auf dem Stick")
        st = wait_for(lambda: (s := self.json("GET", "/api/status")[1])["phase"] == "idle" and s)
        self.assertFalse(st["pending"])
        self.assertEqual([f["name"] for f in st["stickFiles"]], ["Groesse Teil.pwmb"])

        status, _ = self.json("DELETE", "/api/files/Groesse%20Teil.pwmb")
        self.assertEqual(status, 204)
        self.assertEqual(self.json("DELETE", "/api/files/Groesse%20Teil.pwmb")[0], 404)
        wait_for(lambda: img.list_image(self.gadget.attached_image()) == {}, message="Stick leer")

    def test_apply_endpoint(self):
        status, data = self.json("POST", "/api/apply?force=1")
        self.assertEqual(status, 202)
        self.assertTrue(data["force"])

    def test_upload_requires_length(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.putrequest("PUT", "/api/files/a.pwmb")
        conn.putheader("Transfer-Encoding", "chunked")
        conn.endheaders()
        conn.send(b"0\r\n\r\n")
        res = conn.getresponse()
        self.assertEqual(res.status, 411)
        conn.close()

    def test_upload_too_big(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.putrequest("PUT", "/api/files/gross.pwmb")
        conn.putheader("Content-Length", str(100 * 1024 * 1024))
        conn.endheaders()  # Body wird gar nicht erst geschickt
        res = conn.getresponse()
        self.assertEqual(res.status, 413)
        conn.close()
        self.assertEqual(self.lib.list(), [])

    def test_invalid_name(self):
        self.assertEqual(self.json("PUT", "/api/files/...", body=b"x")[0], 400)

    def test_unknown_path(self):
        self.assertEqual(self.json("GET", "/api/nope")[0], 404)


class AuthTest(ServerTest):
    env_extra = {"USBSTICK_WEB_USER": "thomas", "USBSTICK_WEB_PASSWORD": "geheim"}

    def test_requires_auth(self):
        status, _, _ = self.request("GET", "/api/status")
        self.assertEqual(status, 401)
        self.assertEqual(self.request("GET", "/health")[0], 200, "Health ohne Anmeldung")
        bad = base64.b64encode(b"thomas:falsch").decode()
        self.assertEqual(self.request("GET", "/", headers={"Authorization": f"Basic {bad}"})[0], 401)
        good = base64.b64encode(b"thomas:geheim").decode()
        self.assertEqual(self.request("GET", "/api/status", headers={"Authorization": f"Basic {good}"})[0], 200)


def validate(spec, schema, value, where="$"):
    """Kleiner Schema-Prüfer für die Teile von JSON Schema, die openapi.py benutzt."""
    if "$ref" in schema:
        schema = spec["components"]["schemas"][schema["$ref"].rsplit("/", 1)[-1]]
    types = schema.get("type")
    if types is not None:
        types = types if isinstance(types, list) else [types]
        checks = {
            "object": lambda v: isinstance(v, dict),
            "array": lambda v: isinstance(v, list),
            "string": lambda v: isinstance(v, str),
            "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
            "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
            "boolean": lambda v: isinstance(v, bool),
            "null": lambda v: v is None,
        }
        if not any(checks[t](value) for t in types):
            raise AssertionError(f"{where}: {value!r} ist nicht {types}")
    if "enum" in schema and value not in schema["enum"]:
        raise AssertionError(f"{where}: {value!r} nicht in {schema['enum']}")
    if "const" in schema and value != schema["const"]:
        raise AssertionError(f"{where}: {value!r} != {schema['const']!r}")
    if "minimum" in schema and value < schema["minimum"]:
        raise AssertionError(f"{where}: {value!r} < {schema['minimum']}")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        missing = set(schema.get("required", [])) - value.keys()
        if missing:
            raise AssertionError(f"{where}: fehlt {sorted(missing)}")
        if schema.get("additionalProperties") is False and value.keys() - props.keys():
            raise AssertionError(f"{where}: nicht dokumentiert {sorted(value.keys() - props.keys())}")
        for key, sub in props.items():
            if key in value:
                validate(spec, sub, value[key], f"{where}.{key}")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            validate(spec, schema["items"], item, f"{where}[{i}]")


class OpenApiTest(ServerTest):
    """Die Beschreibung muss zu den echten Antworten passen."""

    def setUp(self):
        super().setUp()
        status, ctype, data = self.request("GET", "/api/openapi.json")
        self.assertEqual(status, 200)
        self.assertIn("application/json", ctype)
        self.spec = json.loads(data)
        self.called = set()

    def operation(self, method, path):
        """(Pfad-Vorlage, Operation) aus der Beschreibung für einen echten Pfad."""
        for template, item in self.spec["paths"].items():
            pattern = "^" + re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(template)) + "$"
            if re.match(pattern, path) and method.lower() in item:
                return template, item[method.lower()]
        self.fail(f"{method} {path} ist nicht dokumentiert")

    def check(self, method, path, **kw):
        """Anfrage schicken, Status und Antwort gegen die Beschreibung prüfen."""
        status, ctype, data = self.request(method, path, **kw)
        template, op = self.operation(method, urlsplit(path).path)
        self.called.add((method.lower(), template))
        self.assertIn(str(status), op["responses"], f"{method} {path}: Status {status} nicht dokumentiert")
        content = op["responses"][str(status)].get("content")
        if not content:
            self.assertEqual(data, b"", f"{method} {path}: Antwort ohne dokumentierten Inhalt")
            return status, None
        media = ctype.split(";")[0].strip()
        self.assertIn(media, content, f"{method} {path}: Content-Type {ctype}")
        if media == "application/json":
            body = json.loads(data)
            if "schema" in content[media]:
                validate(self.spec, content[media]["schema"], body, f"{method} {path}")
            return status, body
        return status, data

    def test_spec(self):
        self.assertEqual(self.spec["openapi"], "3.1.0")
        self.assertEqual(self.spec["info"]["version"], __version__)
        self.assertNotIn("security", self.spec, "ohne Anmeldung keine Security")
        refs = re.findall(r'"\$ref": "#/components/schemas/([^"]+)"', json.dumps(self.spec))
        self.assertTrue(refs)
        for ref in refs:
            self.assertIn(ref, self.spec["components"]["schemas"])
        self.assertEqual(self.spec["components"]["schemas"]["Status"]["properties"]["phase"]["enum"],
                         ["idle", "pending", "manual", "building", "waiting", "swapping", "error"])

    def test_every_operation_matches(self):
        for path in ("/", "/health", "/api/docs", "/api/openapi.json"):
            self.assertEqual(self.check("GET", path)[0], 200, path)
        _, st = self.check("GET", "/api/status")
        self.assertEqual(st["stickFiles"], [])

        status, info = self.check("PUT", "/api/files/Teil%20A.pm3", body=b"PM3" * 100)
        self.assertEqual(status, 201)
        self.assertEqual(info["name"], "Teil A.pm3")
        self.assertEqual(self.check("PUT", "/api/files/...", body=b"x")[0], 400)
        self.assertEqual(self.check("POST", "/api/apply")[0], 202)
        wait_for(lambda: (s := self.json("GET", "/api/status")[1])["phase"] == "idle" and s["stickFiles"],
                 message="Datei auf dem Stick")
        _, st = self.check("GET", "/api/status")
        self.assertEqual([f["name"] for f in st["stickFiles"]], ["Teil A.pm3"])
        self.assertIsNotNone(st["lastApply"])
        _, files = self.check("GET", "/api/files")
        self.assertEqual(files["files"][0]["name"], "Teil A.pm3")

        self.assertEqual(self.check("DELETE", "/api/files/Teil%20A.pm3")[0], 204)
        self.assertEqual(self.check("DELETE", "/api/files/Teil%20A.pm3")[0], 404)

        documented = {(m, p) for p, item in self.spec["paths"].items() for m in item}
        self.assertEqual(self.called, documented, "jeder dokumentierte Endpunkt wurde aufgerufen")

    def test_upload_errors_documented(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.putrequest("PUT", "/api/files/gross.pm3")
        conn.putheader("Content-Length", str(100 * 1024 * 1024))
        conn.endheaders()
        res = conn.getresponse()
        body = json.loads(res.read())
        conn.close()
        responses = self.operation("PUT", "/api/files/gross.pm3")[1]["responses"]
        self.assertIn(str(res.status), responses)
        validate(self.spec, responses[str(res.status)]["content"]["application/json"]["schema"], body)

    def test_docs_page(self):
        status, ctype, body = self.request("GET", "/api/docs")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"/api/openapi.json", body)


class OpenApiAuthTest(ServerTest):
    env_extra = {"USBSTICK_WEB_USER": "thomas", "USBSTICK_WEB_PASSWORD": "geheim"}

    def test_spec_with_auth(self):
        self.assertEqual(self.request("GET", "/api/openapi.json")[0], 401)
        self.assertEqual(self.request("GET", "/api/docs")[0], 401)
        good = base64.b64encode(b"thomas:geheim").decode()
        status, _, data = self.request("GET", "/api/openapi.json", headers={"Authorization": f"Basic {good}"})
        self.assertEqual(status, 200)
        spec = json.loads(data)
        self.assertEqual(spec["security"], [{"basic": []}])
        self.assertEqual(spec["components"]["securitySchemes"]["basic"]["scheme"], "basic")
        self.assertEqual(spec["paths"]["/health"]["get"]["security"], [])
        self.assertIn("401", spec["paths"]["/api/status"]["get"]["responses"])
        self.assertNotIn("401", spec["paths"]["/health"]["get"]["responses"])


class ConfigTest(unittest.TestCase):
    def test_defaults(self):
        cfg = config_mod.load({})
        self.assertEqual(cfg.gadget, "configfs")
        self.assertTrue(cfg.readonly)
        self.assertEqual(cfg.label, "PHOTON")
        self.assertEqual(cfg.files_dir, Path("/var/lib/usb-stick-simulator/files"))

    def test_invalid(self):
        for env in ({"USBSTICK_LABEL": "VIEL_ZU_LANGER_NAME"}, {"USBSTICK_GADGET": "usb"},
                    {"USBSTICK_IMAGE_SIZE_MB": "10"}, {"USBSTICK_WEB_USER": "nur-name"},
                    {"USBSTICK_READONLY": "vielleicht"}):
            with self.subTest(env=env), self.assertRaises(config_mod.ConfigError):
                config_mod.load(env)


del ServerTest  # Basisklasse nicht selbst ausführen

if __name__ == "__main__":
    unittest.main()
