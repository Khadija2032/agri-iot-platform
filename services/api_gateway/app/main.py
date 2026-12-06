from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import get_settings
from app.proxy import forward_request

settings = get_settings()
app = FastAPI(
    title="Agri IoT API Gateway",
    description=(
        "Single REST entry point for Agri IoT microservices. "
        "Business logic remains inside each downstream service."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
SERVICES = {
    "devices": settings.device_service_url,
    "ingestion": settings.ingestion_service_url,
    "analysis": settings.analysis_service_url,
    "alerts": settings.alert_service_url,
    "monitoring": settings.monitoring_service_url,
}

@app.get("/health", tags=["Gateway"])
async def health():
    return {"status": "ok", "service": settings.service_name}

@app.get("/api/v1", tags=["Gateway"])
async def gateway_index():
    routes = {
        f"/api/v1/{name}/{{path}}": f"{url} / {{path}}"
        for name, url in SERVICES.items()
        if name != "alerts"
    }
    routes["/api/v1/alerts"] = f"{SERVICES['alerts']} /api/v1/alerts"
    routes["/api/v1/alerts/{path}"] = (
        f"{SERVICES['alerts']} /api/v1/alerts/{{path}}"
    )
    return {
        "service": settings.service_name,
        "routes": routes,
        "docs": "/docs",
    }

def register_proxy(
    service_name: str,
    upstream_url: str,
    upstream_path_prefix: str = "",
):
    normalized_prefix = upstream_path_prefix.strip("/")

    def get_upstream_path(path: str) -> str:
        normalized_path = path.strip("/")
        if not normalized_prefix:
            return path
        if not normalized_path or normalized_path == normalized_prefix:
            return normalized_prefix
        if normalized_path == "health":
            return normalized_path
        if normalized_path.startswith(normalized_prefix + "/"):
            return normalized_path
        return f"{normalized_prefix}/{normalized_path}"

    async def proxy_endpoint(path: str, request: Request):
        return await forward_request(
            request=request,
            upstream_base_url=upstream_url,
            upstream_path=get_upstream_path(path),
            timeout_seconds=settings.request_timeout_seconds,
        )

    # The empty-path route supports service root endpoints.
    async def proxy_root(request: Request):
        return await forward_request(
            request,
            upstream_url,
            get_upstream_path(""),
            settings.request_timeout_seconds,
        )

    app.add_api_route(
        f"/api/v1/{service_name}",
        proxy_root,
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
        include_in_schema=False,
    )
    app.add_api_route(
        f"/api/v1/{service_name}/{{path:path}}",
        proxy_endpoint,
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
        include_in_schema=False,
    )

for name, url in SERVICES.items():
    if name == "alerts":
        register_proxy(name, url, upstream_path_prefix="/api/v1/alerts")
    else:
        register_proxy(name, url)

@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal API Gateway error", "service": settings.service_name},
    )
