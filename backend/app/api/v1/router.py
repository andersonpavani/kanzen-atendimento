"""Router principal da API v1."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    attachments,
    auth,
    backlog,
    clients,
    comments,
    health,
    notifications,
    notifications_ws,
    sprints,
    tickets,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(clients.router)
api_router.include_router(tickets.router)
api_router.include_router(comments.router)
api_router.include_router(attachments.router)
api_router.include_router(notifications.router)
api_router.include_router(notifications_ws.router)
api_router.include_router(backlog.router)
api_router.include_router(sprints.router)
