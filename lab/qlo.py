"""Tiny QloApps webservice client shared by seed.py and checks.py.

Reads QLO_URL / QLO_KEY from lab/.env (or the environment). The key is sent
as HTTP basic-auth user and is never printed. Every call is timed and kept in
`Api.calls` so scripts can report latency per call.
"""
import json
import os
import pathlib
import time
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import requests

LAB = pathlib.Path(__file__).resolve().parent


def load_env():
    env = {}
    f = LAB / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    for k in ("QLO_URL", "QLO_KEY"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    if not env.get("QLO_URL") or not env.get("QLO_KEY"):
        raise SystemExit("QLO_URL/QLO_KEY missing: run lab/up.sh first")
    return env


class ApiError(Exception):
    def __init__(self, method, path, status, body):
        self.method, self.path, self.status, self.body = method, path, status, body
        super().__init__(f"{method} {path} -> HTTP {status}: {body[:600]}")


def to_xml(resource, fields):
    """dict -> PrestaShop-style XML. Values:
    - scalar            -> <k>v</k>
    - {"lang": {1:"x"}} -> <k><language id="1">x</language></k>
    - list of dicts     -> association: <k><item>..</item></k> (item name via "_item")
    """
    def node(k, v):
        if isinstance(v, dict) and "lang" in v:
            inner = "".join(f'<language id="{i}">{escape(str(t))}</language>' for i, t in v["lang"].items())
            return f"<{k}>{inner}</{k}>"
        if isinstance(v, dict) and "_item" in v:
            item = v["_item"]
            inner = "".join(f"<{item}>" + "".join(node(a, b) for a, b in it.items()) + f"</{item}>" for it in v["items"])
            return f"<{k}>{inner}</{k}>"
        if isinstance(v, dict):
            return f"<{k}>" + "".join(node(a, b) for a, b in v.items()) + f"</{k}>"
        if v is None:
            return f"<{k}></{k}>"
        return f"<{k}>{escape(str(v))}</{k}>"

    return '<?xml version="1.0" encoding="UTF-8"?><prestashop><%s>%s</%s></prestashop>' % (
        resource, "".join(node(k, v) for k, v in fields.items()), resource)


class Api:
    def __init__(self):
        env = load_env()
        self.base = env["QLO_URL"].rstrip("/") + "/api/"
        self.s = requests.Session()
        self.s.auth = (env["QLO_KEY"], "")
        self.s.trust_env = False  # local container: never go through a proxy
        self.calls = []

    def request(self, method, path, params=None, data=None, json_body=None, raw=False, ok=(200, 201)):
        params = dict(params or {})
        if not raw:
            params.setdefault("output_format", "JSON")
        headers = {}
        body = None
        if json_body is not None:
            body = json.dumps(json_body)
            headers["Content-Type"] = "application/json"
        elif data is not None:
            body = data.encode("utf-8")
            headers["Content-Type"] = "application/xml"
        t0 = time.perf_counter()
        r = self.s.request(method, self.base + path, params=params, data=body, headers=headers, timeout=120)
        ms = (time.perf_counter() - t0) * 1000
        self.calls.append({"method": method, "path": path, "params": {k: v for k, v in params.items() if k != "output_format"},
                           "status": r.status_code, "ms": round(ms, 1)})
        if r.status_code not in ok:
            raise ApiError(method, path, r.status_code, r.text)
        if raw:
            return r
        txt = r.text.strip()
        if not txt:
            return {}
        try:
            return r.json()
        except ValueError:
            raise ApiError(method, path, r.status_code, "non-JSON response: " + txt[:400])

    def get(self, path, **params):
        r = self.request("GET", path, params=params)
        # QloApps answers an empty collection with `[]` instead of {"resource": []}
        return {} if r == [] else r

    def post_xml(self, path, resource, fields):
        return self.request("POST", path, data=to_xml(resource, fields))

    def put_xml(self, path, resource, fields):
        return self.request("PUT", path, data=to_xml(resource, fields))

    def post_json(self, path, body):
        return self.request("POST", path, json_body=body)

    def put_json(self, path, body):
        return self.request("PUT", path, json_body=body)

    def last_ms(self):
        return self.calls[-1]["ms"] if self.calls else None


def lang_value(v, id_lang=1):
    """Pick a language value from WS JSON ([{id,value}] or plain string)."""
    if isinstance(v, list):
        for e in v:
            if int(e.get("id", 0)) == id_lang:
                return e.get("value")
        return v[0].get("value") if v else None
    return v


def xml_text(xml, tag):
    el = ET.fromstring(xml).find(".//" + tag)
    return el.text if el is not None else None


def kelly_adapter():
    """The Kelly QloApps adapter (kelly/qloapps_adapter.py), configured from lab/.env."""
    import sys
    sys.path.insert(0, str(LAB.parent / "kelly"))
    from qloapps_adapter import QloAppsAdapter
    env = load_env()
    s = requests.Session()
    s.trust_env = False  # local container: never go through a proxy
    return QloAppsAdapter(env["QLO_URL"], env["QLO_KEY"], session=s)
