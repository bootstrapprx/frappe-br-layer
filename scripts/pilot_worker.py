"""Single bounded pass for a local simulator worker. No transaction during HTTP."""

import json
import sys
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

import frappe

from kalkulisto_br.pilot_delivery import dispatch
from kalkulisto_br.pilot_store import config


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def send(notice):
    req = Request(
        "http://127.0.0.1:56314/capacity",
        data=json.dumps(notice).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + config()["worker_key"],
        },
    )
    with build_opener(NoRedirect(), ProxyHandler({})).open(req, timeout=4) as response:
        return json.loads(response.read(4096))


if __name__ == "__main__":
    site = sys.argv[1]
    if site not in ("g1.localhost", "g1b.localhost"):
        raise RuntimeError("Disposable site required")
    frappe.init(site=site, sites_path=".")
    try:
        if not frappe.conf.db_socket.startswith("/tmp/g1.") or not config().get(
            "capacity_worker"
        ):
            raise RuntimeError("Disabled")
        frappe.connect()
        print("acknowledged" if dispatch(send) else "idle")
    finally:
        frappe.destroy()
