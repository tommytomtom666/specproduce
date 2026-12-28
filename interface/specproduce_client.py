"""Client for the terminal app. Needs no further packages and can be copied into another Django project.

    from specproduce_client import SpecProduce
    cad = SpecProduce("http://127.0.0.1:8000", token)
    for s in cad.steps("LASER-1"):
        print(s["order"], s["part_name"], s["qty"], "ready" if s["ready"] else "waiting")
    cad.report(s["id"], "done", good=8, person="M12")
"""
import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid


class SpecProduceError(Exception):
    def __init__(self, status, text):
        super().__init__(text)
        self.status = status


class SpecProduce:
    def __init__(self, address, token, time_limit=15):
        self.basis, self.token, self.time_limit = address.rstrip("/") + "/api/v1", token, time_limit

    def _raw(self, url, data=None):
        head = {"Authorization": f"Bearer {self.token}"} | ({"Content-Type": "application/json"} if data is not None else {})
        query = urllib.request.Request(url, None if data is None else json.dumps(data).encode(), head)
        try:
            with urllib.request.urlopen(query, timeout=self.time_limit) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            try:
                text = json.loads(e.read())["error"]
            except (ValueError, KeyError):
                text = str(e)
            raise SpecProduceError(e.code, text) from e

    def _json(self, path, data=None):
        return json.loads(self._raw(self.basis + path, data))

    def workstations(self):
        return self._json("/workstations")["workstations"]

    def orders(self, status=""):
        return self._json("/orders?" + urllib.parse.urlencode({"status": status}))["orders"]

    def order(self, number):
        return self._json("/orders/" + urllib.parse.quote(number))

    def steps(self, workstation="", status="pending,running,interrupted"):
        return self._json("/steps?" + urllib.parse.urlencode({"workstation": workstation, "status": status}))["steps"]

    def step(self, id_):
        return self._json(f"/steps/{int(id_)}")

    def document(self, record):
        """Loads a document from step()["documents"] and verifies the checksum."""
        content = self._raw(record["url"])
        if hashlib.sha256(content).hexdigest() != record["sha256"]:
            raise SpecProduceError(0, f"{record['file']} does not match the released state")
        return content

    def report_(self, id_, kind, good=0, scrap=0, person="", remark="", key=None):
        """kind: started, partial_qty, interrupted or done. When retrying after a network error, pass the same key."""
        return self._json(f"/steps/{int(id_)}/feedback", {"kind": kind, "good": good, "scrap": scrap, "person": person, "remark": remark,
                                                                 "key": key or str(uuid.uuid4())})
