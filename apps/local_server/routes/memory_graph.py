"""Memory graph API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from apps.local_server.dependencies.runtime import get_runtime_service
from apps.local_server.schemas.memory_graph import (
    MemoryEdgeCreateRequest,
    MemoryEdgeListResponse,
    MemoryEdgeResponse,
    MemoryGraphExportResponse,
    MemoryGraphStatsResponse,
    MemoryNodeCreateRequest,
    MemoryNodeListResponse,
    MemoryNodeResponse,
    MemoryNodeUpdateRequest,
)
from apps.local_server.services.runtime_service import RuntimeService
from nova_core.memory_graph.errors import (
    MemoryGraphDisabledError,
    MemoryGraphError,
    MemoryGraphNotFoundError,
    MemoryGraphValidationError,
)

router = APIRouter()


def _service(service: RuntimeService):
    memory_graph = service.runtime.memory_graph_service
    if memory_graph is None:
        raise HTTPException(status_code=404, detail="Memory graph is unavailable")
    return memory_graph


def _handle_error(exc: MemoryGraphError) -> HTTPException:
    if isinstance(exc, MemoryGraphDisabledError):
        return HTTPException(status_code=403, detail=str(exc))
    if isinstance(exc, MemoryGraphNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, MemoryGraphValidationError):
        return HTTPException(status_code=400, detail=str(exc))
    return HTTPException(status_code=500, detail="Memory graph request failed safely")


@router.post("/memory/nodes", response_model=MemoryNodeResponse)
async def create_memory_node(
    request_body: MemoryNodeCreateRequest,
    service: RuntimeService = Depends(get_runtime_service),
) -> MemoryNodeResponse:
    try:
        node = _service(service).create_node(**request_body.model_dump())
        return MemoryNodeResponse.model_validate(node.to_dict())
    except MemoryGraphError as exc:
        raise _handle_error(exc) from exc


@router.get("/memory/nodes", response_model=MemoryNodeListResponse)
async def list_memory_nodes(
    q: str | None = None,
    type: str | None = None,
    tag: str | None = None,
    include_archived: bool = False,
    limit: int = Query(default=50, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    service: RuntimeService = Depends(get_runtime_service),
) -> MemoryNodeListResponse:
    try:
        nodes = _service(service).list_nodes(
            q=q,
            type=type,
            tag=tag,
            include_archived=include_archived,
            limit=limit,
            offset=offset,
        )
        return MemoryNodeListResponse(nodes=[MemoryNodeResponse.model_validate(node.to_dict()) for node in nodes])
    except MemoryGraphError as exc:
        raise _handle_error(exc) from exc


@router.get("/memory/nodes/{node_id}", response_model=MemoryNodeResponse)
async def get_memory_node(node_id: str, service: RuntimeService = Depends(get_runtime_service)) -> MemoryNodeResponse:
    try:
        return MemoryNodeResponse.model_validate(_service(service).get_node(node_id).to_dict())
    except MemoryGraphError as exc:
        raise _handle_error(exc) from exc


@router.patch("/memory/nodes/{node_id}", response_model=MemoryNodeResponse)
async def update_memory_node(
    node_id: str,
    request_body: MemoryNodeUpdateRequest,
    service: RuntimeService = Depends(get_runtime_service),
) -> MemoryNodeResponse:
    try:
        node = _service(service).update_node(node_id, request_body.model_dump(exclude_unset=True))
        return MemoryNodeResponse.model_validate(node.to_dict())
    except MemoryGraphError as exc:
        raise _handle_error(exc) from exc


@router.delete("/memory/nodes/{node_id}")
async def delete_memory_node(node_id: str, service: RuntimeService = Depends(get_runtime_service)) -> dict:
    try:
        deleted = _service(service).delete_node(node_id)
        return {"node_id": node_id, "deleted": deleted}
    except MemoryGraphError as exc:
        raise _handle_error(exc) from exc


@router.post("/memory/edges", response_model=MemoryEdgeResponse)
async def create_memory_edge(
    request_body: MemoryEdgeCreateRequest,
    service: RuntimeService = Depends(get_runtime_service),
) -> MemoryEdgeResponse:
    try:
        edge = _service(service).create_edge(**request_body.model_dump())
        return MemoryEdgeResponse.model_validate(edge.to_dict())
    except MemoryGraphError as exc:
        raise _handle_error(exc) from exc


@router.get("/memory/nodes/{node_id}/edges", response_model=MemoryEdgeListResponse)
async def list_memory_node_edges(
    node_id: str,
    include_archived: bool = False,
    service: RuntimeService = Depends(get_runtime_service),
) -> MemoryEdgeListResponse:
    try:
        edges = _service(service).list_node_edges(node_id, include_archived=include_archived)
        return MemoryEdgeListResponse(edges=[MemoryEdgeResponse.model_validate(edge.to_dict()) for edge in edges])
    except MemoryGraphError as exc:
        raise _handle_error(exc) from exc


@router.delete("/memory/edges/{edge_id}")
async def delete_memory_edge(edge_id: str, service: RuntimeService = Depends(get_runtime_service)) -> dict:
    try:
        deleted = _service(service).delete_edge(edge_id)
        return {"edge_id": edge_id, "deleted": deleted}
    except MemoryGraphError as exc:
        raise _handle_error(exc) from exc


@router.get("/memory/graph/export", response_model=MemoryGraphExportResponse)
async def export_memory_graph(service: RuntimeService = Depends(get_runtime_service)) -> MemoryGraphExportResponse:
    try:
        return MemoryGraphExportResponse.model_validate(_service(service).export_graph())
    except MemoryGraphError as exc:
        raise _handle_error(exc) from exc


@router.get("/memory/graph/stats", response_model=MemoryGraphStatsResponse)
async def memory_graph_stats(service: RuntimeService = Depends(get_runtime_service)) -> MemoryGraphStatsResponse:
    try:
        return MemoryGraphStatsResponse.model_validate(_service(service).stats())
    except MemoryGraphError as exc:
        raise _handle_error(exc) from exc
