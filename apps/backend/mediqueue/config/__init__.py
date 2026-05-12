"""Конфигурация приложения. Все настройки читаются из env."""

from mediqueue.config.settings import Settings, get_settings

__all__ = ["Settings", "get_settings"]
