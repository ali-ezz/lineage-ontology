#!/usr/bin/env python3
"""Lineage Explorer – a local web app over the Lineage ontology.

    python app/server.py [--port 8404] [--host 127.0.0.1]

HermiT reasons once at start-up (a few seconds); the server starts listening
only when the results are cached, so /api/health answering means "ready".
The ontology files are never written: edits are in memory and undone by Reset.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lineage_app.kb import BREAKS, KnowledgeBase  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"


def create_app(kb: KnowledgeBase | None = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    t0 = time.time()
    kb = kb or KnowledgeBase()
    app.config["KB"] = kb
    app.config["STARTUP_SECONDS"] = round(time.time() - t0, 2)

    def bootstrap():
        with kb.lock:
            return {"tree": kb.tree(), "stats": {**kb.stats(), "startup_seconds": app.config["STARTUP_SECONDS"]},
                    "options": kb.options(), "places": kb.places(), "timeline": kb.timeline(),
                    "edits": kb.edit_log()}

    @app.errorhandler(KeyError)
    def not_found(e):
        return jsonify(error=f"Not found: {e.args[0] if e.args else e}"), 404

    @app.errorhandler(ValueError)
    def bad_request(e):
        return jsonify(error=str(e)), 400

    @app.get("/")
    def index():
        return send_from_directory(STATIC, "index.html")

    @app.get("/static/<path:name>")
    def static_files(name):
        resp = send_from_directory(STATIC, name)
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.get("/api/health")
    def health():
        return jsonify(ok=True, app="lineage-explorer", reasoning_seconds=kb.state["seconds"])

    @app.get("/api/bootstrap")
    def api_bootstrap():
        return jsonify(bootstrap())

    @app.get("/api/tree")
    def api_tree():
        with kb.lock:
            return jsonify(kb.tree())

    @app.get("/api/stats")
    def api_stats():
        with kb.lock:
            return jsonify(kb.stats())

    @app.get("/api/person/<pid>")
    def api_person(pid):
        with kb.lock:
            return jsonify(kb.card(pid))

    @app.get("/api/why")
    def api_why():
        a = request.args
        with kb.lock:
            return jsonify(kb.why(a["s"], a["p"], a["o"]))

    @app.get("/api/relationship")
    def api_relationship():
        with kb.lock:
            return jsonify(kb.relationship(request.args["a"], request.args["b"]))

    @app.get("/api/queries")
    def api_queries():
        return jsonify(kb.query_list())

    @app.get("/api/query/<path:qid>")
    def api_query(qid):
        year = request.args.get("year", type=int)
        with kb.lock:
            return jsonify(kb.run_query(qid, year))

    @app.post("/api/dl")
    def api_dl():
        expr = (request.get_json(force=True) or {}).get("expr", "").strip()
        if not expr:
            raise ValueError("Type a class expression, e.g. Person and hasChild min 2 Person")
        return jsonify(kb.dl(expr))

    @app.post("/api/sparql")
    def api_sparql():
        text = (request.get_json(force=True) or {}).get("query", "").strip()
        if not text:
            raise ValueError("Type a SPARQL SELECT query.")
        try:
            return jsonify(kb.sparql(text))
        except ValueError:
            raise
        except Exception as e:  # noqa: BLE001  (parse errors from rdflib)
            raise ValueError(f"SPARQL error: {e}")

    def with_state(result):
        result["state"] = bootstrap()
        return jsonify(result)

    @app.post("/api/person")
    def api_add_person():
        return with_state(kb.add_person(request.get_json(force=True) or {}))

    @app.post("/api/assert")
    def api_assert():
        d = request.get_json(force=True) or {}
        return with_state(kb.assert_fact(d.get("s", ""), d.get("p", ""), d.get("o", "")))

    @app.post("/api/break/<key>")
    def api_break(key):
        if key not in BREAKS:
            raise KeyError(key)
        return with_state(kb.break_it(key))

    @app.post("/api/reset")
    def api_reset():
        return with_state(kb.reset())

    return app


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8404)
    args = ap.parse_args()
    print("Lineage Explorer: loading the ontology and reasoning with HermiT ...", flush=True)
    app = create_app()
    print(f"Ready in {app.config['STARTUP_SECONDS']} s -> http://{args.host}:{args.port}/", flush=True)
    app.run(host=args.host, port=args.port, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
