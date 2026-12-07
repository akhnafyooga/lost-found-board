"""Campus Lost & Found Board - Listing API.

One entity (Listing), stored in SQLite at $DB_PATH (default /data/listings.db).
Endpoints follow the API contract in the design brief:

    POST   /api/listings        201 + listing      | 400
    GET    /api/listings        200 + array
    PATCH  /api/listings/<id>   200 + listing      | 400 | 404
    DELETE /api/listings/<id>   204                | 404
    GET    /api/health          200 (used by the Docker health check)
"""

import os
import sqlite3
import uuid
from datetime import date, datetime, timezone

from flask import Flask, g, jsonify, request

DB_PATH = os.environ.get("DB_PATH", "/data/listings.db")

KINDS = {"lost", "found"}
STATUSES = {"open", "resolved"}
CREATE_FIELDS = ("kind", "title", "location", "observed_date")
PATCH_FIELDS = {"location", "status"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    id            TEXT PRIMARY KEY,
    kind          TEXT NOT NULL CHECK (kind IN ('lost', 'found')),
    title         TEXT NOT NULL,
    location      TEXT NOT NULL,
    observed_date TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
)
"""


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or DB_PATH

    os.makedirs(os.path.dirname(os.path.abspath(app.config["DB_PATH"])), exist_ok=True)
    with sqlite3.connect(app.config["DB_PATH"]) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(SCHEMA)

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    def bad_request(message):
        return jsonify(error=message), 400

    def not_found(listing_id):
        return jsonify(error=f"listing {listing_id} not found"), 404

    def get_listing(listing_id):
        row = db().execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        return dict(row) if row else None

    def now():
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def json_body():
        body = request.get_json(silent=True)
        return body if isinstance(body, dict) else None

    def check_text(body, field):
        value = body.get(field)
        if not isinstance(value, str) or not value.strip():
            return f"'{field}' is required and must not be blank"
        if len(value) > 200:
            return f"'{field}' must be at most 200 characters"
        return None

    @app.get("/api/health")
    def health():
        db().execute("SELECT 1")
        return jsonify(status="ok")

    @app.get("/api/listings")
    def list_listings():
        rows = db().execute("SELECT * FROM listings ORDER BY created_at DESC").fetchall()
        return jsonify([dict(r) for r in rows])

    @app.post("/api/listings")
    def create_listing():
        body = json_body()
        if body is None:
            return bad_request("request body must be a JSON object")

        if body.get("kind") not in KINDS:
            return bad_request("'kind' must be 'lost' or 'found'")
        for field in ("title", "location"):
            error = check_text(body, field)
            if error:
                return bad_request(error)
        observed = body.get("observed_date")
        try:
            date.fromisoformat(observed)
            if len(observed) != 10:
                raise ValueError
        except (TypeError, ValueError):
            return bad_request("'observed_date' must be a date in YYYY-MM-DD format")

        stamp = now()
        listing = {
            "id": str(uuid.uuid4()),
            "kind": body["kind"],
            "title": body["title"].strip(),
            "location": body["location"].strip(),
            "observed_date": observed,
            "status": "open",
            "created_at": stamp,
            "updated_at": stamp,
        }
        db().execute(
            "INSERT INTO listings (id, kind, title, location, observed_date, status, created_at, updated_at)"
            " VALUES (:id, :kind, :title, :location, :observed_date, :status, :created_at, :updated_at)",
            listing,
        )
        db().commit()
        return jsonify(listing), 201

    @app.patch("/api/listings/<listing_id>")
    def update_listing(listing_id):
        if get_listing(listing_id) is None:
            return not_found(listing_id)

        body = json_body()
        if not body:
            return bad_request("send a JSON object with 'location' and/or 'status'")
        unknown = set(body) - PATCH_FIELDS
        if unknown:
            return bad_request(f"only 'location' and 'status' can be changed (got {sorted(unknown)})")

        changes = {}
        if "location" in body:
            error = check_text(body, "location")
            if error:
                return bad_request(error)
            changes["location"] = body["location"].strip()
        if "status" in body:
            if body["status"] not in STATUSES:
                return bad_request("'status' must be 'open' or 'resolved'")
            changes["status"] = body["status"]

        changes["updated_at"] = now()
        assignments = ", ".join(f"{field} = :{field}" for field in changes)
        db().execute(f"UPDATE listings SET {assignments} WHERE id = :id", {**changes, "id": listing_id})
        db().commit()
        return jsonify(get_listing(listing_id))

    @app.delete("/api/listings/<listing_id>")
    def delete_listing(listing_id):
        cur = db().execute("DELETE FROM listings WHERE id = ?", (listing_id,))
        db().commit()
        if cur.rowcount == 0:
            return not_found(listing_id)
        return "", 204

    @app.errorhandler(404)
    def route_not_found(_err):
        return jsonify(error="not found"), 404

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return jsonify(error="method not allowed"), 405

    return app
