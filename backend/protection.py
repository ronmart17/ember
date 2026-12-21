"""Keep the API to this computer's own app: the scrim ledger is private.

The server only listens on localhost, but any website open in the coach's browser could still
call it. Requests that a foreign page makes are refused, and so are foreign host names pointed
at this computer (DNS rebinding).
"""

from __future__ import annotations

import re

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

LOCAL_ORIGIN = r"https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?"


def protect(app: FastAPI) -> None:
    @app.middleware("http")
    async def refuse_other_sites(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin is None:  # images, links and forms of another page do not say where they come from
            foreign = request.headers.get("sec-fetch-site") == "cross-site"
        else:
            foreign = not re.fullmatch(LOCAL_ORIGIN, origin)
        if foreign:
            return JSONResponse({"detail": "Ember only answers its own app"}, status_code=403)
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware, allow_origin_regex=LOCAL_ORIGIN, allow_methods=["*"], allow_headers=["Content-Type"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"])
