"""HTTP helpers for requests that carry a bearer token."""

from __future__ import annotations

from typing import Any
from urllib import request


class _RefuseRedirect(request.HTTPRedirectHandler):
    """Never follow a redirect: urllib would resend the Authorization header,
    even from https to http. The 3xx response is raised as an HTTPError."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


_OPENER = request.build_opener(_RefuseRedirect)


def open_without_redirects(req: request.Request, timeout: float | None = None) -> Any:
    """Like urllib.request.urlopen, but a redirect is an error instead of a resend."""

    return _OPENER.open(req, timeout=timeout)
