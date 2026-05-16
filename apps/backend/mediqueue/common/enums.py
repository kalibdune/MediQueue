"""Перечисления, разделяемые между всеми модулями.

Держим здесь, чтобы один и тот же enum использовался и в pydantic-схемах
(на границе HTTP), и в gRPC-валидации, и в логике (use_cases). DB-уровень
по-прежнему хранит строки — миграция на postgres ENUM не нужна,
.value сохраняется напрямую.
"""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    """Роли пользователей в системе.

    Совпадает по значениям с тем, что хранится в auth.auth_users.role
    и кодируется в JWT-токене.
    """

    PATIENT = "patient"
    DOCTOR = "doctor"
    ADMIN = "admin"


class Currency(StrEnum):
    """Валюта для цен медицинских услуг.

    В DB лежит price_cents (integer, минорные единицы), валюта вынесена
    в отдельное поле, чтобы при необходимости показать прайс в нужной валюте.
    Дефолт для проекта — RUB.
    """

    RUB = "RUB"
    USD = "USD"
    EUR = "EUR"


class AppointmentStatus(StrEnum):
    """Состояние записи на приём.

    Соответствует CHECK-constraint в appointments.appointments.status и
    кортежу APPOINTMENT_STATUSES в infrastructure/models.py.
    """

    CREATED = "created"
    CONFIRMED = "confirmed"
    CANCELLED_BY_PATIENT = "cancelled_by_patient"
    CANCELLED_BY_CLINIC = "cancelled_by_clinic"
    COMPLETED = "completed"
    NO_SHOW = "no_show"
