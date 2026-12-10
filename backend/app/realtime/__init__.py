"""Camada de tempo real (WebSocket) das notificações."""

from app.realtime.hub import NotificationHub, notification_hub

__all__ = ["NotificationHub", "notification_hub"]
