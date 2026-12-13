"""AI agents (personas that answer on WhatsApp) and the knowledge base they read from."""

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.orchestrator import AIOrchestrator
from app.auth.dependencies import Tenant, get_tenant, require_manager
from app.config.settings import get_settings
from app.core.constants import CreditReason
from app.db.session import get_db
from app.schemas.ai_schema import (
    AgentTestRequest,
    AgentTestResponse,
    AIAgentRead,
    AIAgentWrite,
    KnowledgeDocumentRead,
    KnowledgeSearch,
    KnowledgeText,
)
from app.schemas.response_schema import SuccessResponse
from app.services.ai_agent_service import AIAgentService
from app.services.credit_service import CreditService
from app.services.knowledge_service import KnowledgeService
from app.utils.response_utils import build_success_response

router = APIRouter(tags=["AI"])


# ---- Agents ----

@router.get("/ai-agents", response_model=SuccessResponse[list[AIAgentRead]])
async def list_agents(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    rows = await AIAgentService(db, tenant.business_id).list()
    return build_success_response(
        message="AI agents retrieved.",
        data=[AIAgentRead.model_validate(a).model_copy(update={"conversation_count": n}) for a, n in rows],
    )


@router.post("/ai-agents", response_model=SuccessResponse[AIAgentRead], status_code=status.HTTP_201_CREATED)
async def create_agent(payload: AIAgentWrite, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    agent = await AIAgentService(db, tenant.business_id).save(None, payload.model_dump())
    return build_success_response(message="AI agent created.", data=AIAgentRead.model_validate(agent))


@router.put("/ai-agents/{agent_id}", response_model=SuccessResponse[AIAgentRead])
async def update_agent(
    agent_id: uuid.UUID, payload: AIAgentWrite, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)
) -> dict:
    agent = await AIAgentService(db, tenant.business_id).save(agent_id, payload.model_dump())
    return build_success_response(message="AI agent updated.", data=AIAgentRead.model_validate(agent))


@router.delete("/ai-agents/{agent_id}", response_model=SuccessResponse[None])
async def delete_agent(agent_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    await AIAgentService(db, tenant.business_id).delete(agent_id)
    return build_success_response(message="AI agent deleted.")


@router.post("/ai-agents/{agent_id}/test", response_model=SuccessResponse[AgentTestResponse])
async def test_agent(
    agent_id: uuid.UUID, payload: AgentTestRequest, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)
) -> dict:
    """Asks the agent one question with its full context (catalog, documents). Costs one AI reply credit."""
    agent = await AIAgentService(db, tenant.business_id).get(agent_id)
    cost = get_settings().ai_reply_credit_cost
    credits = CreditService(db)
    if not await credits.try_consume(tenant.business_id, cost, CreditReason.AI_REPLY.value, note="Agent test"):
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail="No credits left")
    try:
        reply = await AIOrchestrator(db, tenant.business_id).preview(agent, payload.message)
    except Exception:
        await db.rollback()
        await credits.refund(tenant.business_id, cost, CreditReason.ADJUSTMENT.value, note="Refund: agent test failed")
        raise
    sources = [{"filename": s["filename"], "score": s["score"], "excerpt": s["content"][:300]} for s in reply.sources]
    return build_success_response(
        message="Agent answered.", data=AgentTestResponse(reply=reply.text, handoff=reply.handoff, sources=sources)
    )


# ---- Knowledge base ----

@router.get("/knowledge", response_model=SuccessResponse[list[KnowledgeDocumentRead]])
async def list_documents(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    documents = await KnowledgeService(db, tenant.business_id).list_documents()
    return build_success_response(message="Documents retrieved.", data=[KnowledgeDocumentRead.model_validate(d) for d in documents])


@router.post("/knowledge/upload", response_model=SuccessResponse[KnowledgeDocumentRead], status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile = File(...), tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    limit = get_settings().knowledge_max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    document = await KnowledgeService(db, tenant.business_id).add_document(file.filename or "document", file.content_type or "", data)
    return build_success_response(message="Document processed.", data=KnowledgeDocumentRead.model_validate(document))


@router.post("/knowledge/text", response_model=SuccessResponse[KnowledgeDocumentRead], status_code=status.HTTP_201_CREATED)
async def add_text(payload: KnowledgeText, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    """Adds a note or FAQ typed in the dashboard (no file needed)."""
    content = payload.content.strip()
    document = await KnowledgeService(db, tenant.business_id).add_document(
        payload.title.strip(), "text/plain", content.encode("utf-8"), text=f"{payload.title.strip()}\n\n{content}"
    )
    return build_success_response(message="Note added.", data=KnowledgeDocumentRead.model_validate(document))


@router.delete("/knowledge/{document_id}", response_model=SuccessResponse[None])
async def delete_document(document_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    await KnowledgeService(db, tenant.business_id).delete_document(document_id)
    return build_success_response(message="Document deleted.")


@router.post("/knowledge/search", response_model=SuccessResponse[list[dict]])
async def search_knowledge(payload: KnowledgeSearch, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    """Shows which passages the AI would read for a question."""
    results = await KnowledgeService(db, tenant.business_id).search(payload.query, top_k=5)
    return build_success_response(
        message="Search done.",
        data=[{"filename": r["filename"], "score": r["score"], "content": r["content"]} for r in results],
    )
