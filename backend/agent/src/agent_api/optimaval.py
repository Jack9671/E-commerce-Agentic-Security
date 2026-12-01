"""Expose protected Optimaval management alongside native conversation endpoints."""  # Share the existing account authentication.

import asyncio  # Keep store and document processing off the event loop.
from typing import Any, Literal  # Type visibility, categories, and saved diagnostics.
from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile  # Declare protected metadata and upload endpoints.
from pydantic import BaseModel  # Publish response contracts in custom documentation.
from agent_api.dependencies import current_account, no_request_body  # Reuse bearer authentication and strict bodyless deletes.
from agent_services.authentication import Account  # Resolve current role from the agent_database.
from agent_services.agent_conversations import account_usage, thread_diagnostics  # Keep graph inspection resource-free.
from agent_services.documents import MAX_FILE_BYTES, delete_document, list_documents, upload_document  # Reuse indexed document agent_services.
from agent_services.errors import ServiceError  # Sanitize oversized file failures.
from agent_services.business import require_role  # Reject customers before reading uploaded bytes.
from agent_services.geocoding import ReverseLocationRequest, ReverseLocationResponse, reverse_location  # Keep provider ownership in the agent team.

router: APIRouter = APIRouter(prefix="/api/optimaval", tags=["Optimaval"])  # Keep native thread/run routes unchanged.


@router.post("/location/reverse", response_model=ReverseLocationResponse)  # Keep precise coordinates out of incoming access-log URLs.
async def reverse_location_endpoint(position: ReverseLocationRequest, response: Response, account: Account = Depends(current_account)) -> ReverseLocationResponse:  # Authenticate either customer or seller before lookup.
    response.headers["Cache-Control"] = "no-store"  # Keep location responses out of browser and proxy caches.
    return await reverse_location(position)  # Never construct a graph or call a model.


class MemoryRecord(BaseModel):  # Expose exactly the three canonical memory categories.
    type: Literal["semantic", "episodic", "procedural"]  # Restrict the clear action's category.
    description: str  # Explain the category in simple terms.
    entries: dict[str, str]  # Return the account's saved facts or instructions.
    entry_count: int  # Support empty and populated cards.
    updated_at: str | None  # Preserve empty-account and legacy timestamps.


class MemoryResponse(BaseModel):  # Describe delayed reflection separately from saved data.
    memories: list[MemoryRecord]  # Always return three entries in canonical order.
    pending: bool  # Report known work in this backend process.
    reflection_delay_seconds: float  # Explain the current delay.


class DocumentRecord(BaseModel):  # List files without returning their contents.
    document_id: str  # Use the catalog identity for selected deletion.
    filename: str  # Display the original label only.
    visibility: Literal["public", "private"]  # Explain retrieval scope.
    status: str  # Include processing and failure states.
    size_bytes: int | None  # Legacy seed files may lack size metadata.
    chunk_count: int  # Explain completed indexing.
    created_at: str  # Show the persistent catalog creation timestamp.
    updated_at: str  # Show the latest catalog change.
    error: str | None = None  # Return sanitized indexing failures only.


class DocumentsResponse(BaseModel):  # Publish the metadata-list response.
    documents: list[DocumentRecord]  # Include only the current seller's files.
    limits: dict[str, int]  # Keep UI limits synchronized with the server.


class UploadResponse(DocumentRecord):  # Report a completed upload or an identical earlier result.
    reused: bool  # Avoid duplicate indexing charges.


@router.get("/usage")  # Read aggregate counts without acquiring a run lease.
def usage_endpoint(account: Account = Depends(current_account)) -> dict[str, Any]:  # Derive account scope from authentication.
    return account_usage(account.account_id)  # Never accept another account identifier.


@router.get("/threads/{thread_id}/diagnostics")  # Read the current owner's saved diagnostic snapshot.
async def diagnostics_endpoint(thread_id: str, account: Account = Depends(current_account)) -> dict[str, Any]:  # Authenticate before native checkpoint access.
    return await thread_diagnostics(thread_id, account.account_id)  # Do not execute or compile a graph.


@router.get("/memory", response_model=MemoryResponse)  # Expose only canonical account memory.
def memory_endpoint(account: Account = Depends(current_account)) -> dict[str, Any]:  # FastAPI runs the synchronous store operation in its worker pool.
    from agent._internal.custom_middlewares.long_term_memory.long_term_memory import list_account_memory  # Avoid eager provider construction.
    return list_account_memory(account.account_id)  # Always return three cards without embedding calls.


@router.delete("/memory/{memory_type}", status_code=204, dependencies=[Depends(no_request_body)])  # Reject caller-supplied identity fields.
def clear_memory_endpoint(memory_type: Literal["semantic", "episodic", "procedural"], account: Account = Depends(current_account)) -> Response:  # Restrict deletion to one complete type.
    from agent._internal.custom_middlewares.long_term_memory.long_term_memory import clear_account_memory  # Share reflection synchronization.
    clear_account_memory(account.account_id, memory_type)  # Clear canonical and derived data together.
    return Response(status_code=204)  # Confirm only a completed clear.


@router.get("/documents", response_model=DocumentsResponse)  # List owned seller files only.
def documents_endpoint(account: Account = Depends(current_account)) -> dict[str, Any]:  # Keep database reads off the event loop.
    return list_documents(account)  # Enforce seller role in the shared service.


@router.post("/documents", response_model=UploadResponse, status_code=201)  # Upload one bounded file using multipart form data.
async def upload_endpoint(request: Request, file: UploadFile = File(...), visibility: Literal["public", "private"] = Form("private"), account: Account = Depends(current_account)) -> dict[str, Any]:  # Keep owner identity out of the form contract.
    try:  # Close and remove transient upload storage on every exit.
        require_role(account, "seller")  # Reject before file processing.
        form: Any = await request.form()  # Inspect the parsed form without reading the file twice.
        if set(form.keys()) - {"file", "visibility"} or len(form.getlist("file")) != 1 or len(form.getlist("visibility")) > 1:  # Reject undeclared fields and ambiguous repeated values.
            raise ServiceError(422, "unexpected_fields", "Only file and visibility are accepted.")  # Keep multipart contracts strict.
        data: bytes = await file.read(MAX_FILE_BYTES + 1)  # Bound memory before extraction and embeddings.
        if len(data) > MAX_FILE_BYTES:  # Stop oversized uploads before processing.
            raise ServiceError(413, "invalid_file_size", "Choose a file no larger than 5 MiB.")  # Omit file contents.
        return await asyncio.to_thread(upload_document, account, visibility, file.filename or "", data)  # Finish indexing without blocking unrelated requests.
    finally:  # Original-file retention is outside this version.
        await file.close()  # Remove the transient spooled file.


@router.delete("/documents/{document_id}", status_code=204, dependencies=[Depends(no_request_body)])  # Delete one selected owned file.
def delete_document_endpoint(document_id: str, account: Account = Depends(current_account)) -> Response:  # Coordinate multiple selections in the frontend.
    delete_document(account, document_id)  # Hide retrieval first, then remove text and vectors.
    return Response(status_code=204)  # Confirm successful cleanup.
