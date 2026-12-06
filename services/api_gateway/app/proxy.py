from urllib.parse import urlsplit, urlunsplit
import httpx
from fastapi import Request, Response, HTTPException

HOP_BY_HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length",
}

def _filtered_headers(headers):
    return {k: v for k, v in headers.items() if k.lower() not in HOP_BY_HOP_HEADERS}

async def forward_request(request: Request, upstream_base_url: str, upstream_path: str,
                          timeout_seconds: float) -> Response:
    """Forward one request while keeping method, query string, body and useful headers."""
    base = upstream_base_url.rstrip("/")
    path = "/" + upstream_path.lstrip("/")
    target = base + path
    if request.url.query:
        target += "?" + request.url.query

    body = await request.body()
    headers = _filtered_headers(request.headers)

    try:
        async with httpx.AsyncClient(timeout=timeout_seconds, follow_redirects=False) as client:
            upstream = await client.request(
                method=request.method,
                url=target,
                content=body if body else None,
                headers=headers,
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Upstream service timed out") from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Upstream service is unavailable") from exc

    response_headers = _filtered_headers(upstream.headers)
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=response_headers,
        media_type=upstream.headers.get("content-type"),
    )
