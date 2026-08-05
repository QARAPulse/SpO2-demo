"""Qapsule API gateway — default-deny route matching + auth stub + proxy."""

import hashlib
import json
import logging
import re
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response

app = FastAPI()
logger = logging.getLogger("qapsule.api_gateway")
logging.basicConfig(level=logging.INFO, format="%(message)s")

ROUTE_TABLE_PATH = Path("/etc/qapsule/route_table.json")

# Loaded once at startup.
ROUTES: list[dict] = []


@app.on_event("startup")
def load_route_table():
    global ROUTES
    data = json.loads(ROUTE_TABLE_PATH.read_text())
    ROUTES = []
    for route in data.get("routes", []):
        regex = route.get("path_regex")
        if regex:
            route["_compiled_regex"] = re.compile(regex)
        ROUTES.append(route)
    logger.info(json.dumps({"event": "route_table_loaded", "route_count": len(ROUTES)}))


def match_route(method: str, path: str) -> dict | None:
    # Walk in declared order: first match wins. Static paths compile to
    # exact-match regexes, so they behave identically to literal matching;
    # templated paths ({param}) match any non-slash segment.
    for route in ROUTES:
        if route["method"] != method:
            continue
        regex = route.get("_compiled_regex")
        if regex is None:
            continue
        if regex.match(path):
            return route
    return None


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])
async def proxy(request: Request, path: str) -> Response:
    start = time.monotonic()
    method = request.method
    req_path = request.url.path

    route = match_route(method, req_path)

    if route is None:
        duration_ms = round((time.monotonic() - start) * 1000, 1)
        logger.info(json.dumps({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "operation_id": None,
            "method": method,
            "path": req_path,
            "status": 404,
            "data_class": None,
            "duration_ms": duration_ms,
            "auth_status": "n/a",
        }))
        return Response(
            content=json.dumps({"error": "route not in reachability declaration"}),
            status_code=404,
            media_type="application/json",
        )

    # Auth check
    auth_status = "not_required"
    subject = None
    if route["auth"] == "required":
        auth_header = request.headers.get("authorization", "")
        if not auth_header.startswith("Bearer ") or len(auth_header.split(" ", 1)[1].strip()) == 0:
            duration_ms = round((time.monotonic() - start) * 1000, 1)
            logger.info(json.dumps({
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "operation_id": route["operation_id"],
                "method": method,
                "path": req_path,
                "status": 401,
                "data_class": route["data_class"],
                "duration_ms": duration_ms,
                "auth_status": "rejected",
            }))
            return Response(
                content=json.dumps({"error": "authorization required"}),
                status_code=401,
                media_type="application/json",
            )
        auth_status = "accepted"
        subject = auth_header.split(" ", 1)[1].strip()

    # Handle label routes (kind: "label")
    if route.get("kind") == "label":
        label_path = Path(route.get("source", "/etc/qapsule/label.pdf"))

        if not label_path.exists():
            duration_ms = round((time.monotonic() - start) * 1000, 1)
            logger.info(json.dumps({
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "operation_id": route["operation_id"],
                "method": method,
                "path": req_path,
                "status": 503,
                "data_class": route["data_class"],
                "duration_ms": duration_ms,
                "auth_status": auth_status,
            }))
            return Response(
                content=json.dumps({"error": "label PDF not available"}),
                status_code=503,
                media_type="application/json",
            )

        # Check Accept header
        accept = request.headers.get("accept", "")
        if accept and "application/pdf" not in accept and "*/*" not in accept:
            duration_ms = round((time.monotonic() - start) * 1000, 1)
            logger.info(json.dumps({
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "operation_id": route["operation_id"],
                "method": method,
                "path": req_path,
                "status": 406,
                "data_class": route["data_class"],
                "duration_ms": duration_ms,
                "auth_status": auth_status,
            }))
            return Response(
                content=json.dumps({"error": "not acceptable; use Accept: application/pdf"}),
                status_code=406,
                media_type="application/json",
            )

        pdf_bytes = label_path.read_bytes()
        artifact_sha256 = hashlib.sha256(pdf_bytes).hexdigest()
        software_version = route.get("software_version", "unknown")

        duration_ms = round((time.monotonic() - start) * 1000, 1)
        logger.info(json.dumps({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "operation_id": route["operation_id"],
            "method": method,
            "path": req_path,
            "status": 200,
            "data_class": route["data_class"],
            "duration_ms": duration_ms,
            "auth_status": auth_status,
            "subject": subject,
            "artifact_sha256": artifact_sha256,
        }))

        return Response(
            content=pdf_bytes,
            status_code=200,
            headers={
                "content-type": "application/pdf",
                "content-disposition": "inline; filename=\"label.pdf\"",
                "cache-control": "no-store",
                "x-qapsule-label-version": software_version,
            },
        )

    # Forward to the upstream resolved at generation time from the route's component.
    upstream = route.get("upstream")
    if not upstream:
        duration_ms = round((time.monotonic() - start) * 1000, 1)
        logger.info(json.dumps({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "operation_id": route["operation_id"],
            "method": method,
            "path": req_path,
            "status": 502,
            "data_class": route["data_class"],
            "duration_ms": duration_ms,
            "auth_status": auth_status,
        }))
        return Response(
            content=json.dumps({"error": "no upstream resolved for route"}),
            status_code=502,
            media_type="application/json",
        )
    url = f"{upstream}{req_path}"

    body = await request.body()
    headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host",)}
    query = str(request.url.query) if request.url.query else None

    # SaMD compute endpoints (ML inference, large-file processing) can
    # legitimately take minutes. The httpx default of 5s would mistakenly
    # 504 those. 300s is generous for real work but still catches hung
    # upstreams.
    async with httpx.AsyncClient(timeout=300.0) as client:
        upstream_resp = await client.request(
            method=method,
            url=url,
            headers=headers,
            content=body,
            params=query,
        )

    duration_ms = round((time.monotonic() - start) * 1000, 1)
    logger.info(json.dumps({
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "operation_id": route["operation_id"],
        "method": method,
        "path": req_path,
        "status": upstream_resp.status_code,
        "data_class": route["data_class"],
        "duration_ms": duration_ms,
        "auth_status": auth_status,
    }))

    resp_headers = dict(upstream_resp.headers)
    resp_headers["x-qapsule-operation-id"] = route["operation_id"]
    # Remove hop-by-hop headers
    for h in ("transfer-encoding", "connection"):
        resp_headers.pop(h, None)

    return Response(
        content=upstream_resp.content,
        status_code=upstream_resp.status_code,
        headers=resp_headers,
        media_type=upstream_resp.headers.get("content-type"),
    )
