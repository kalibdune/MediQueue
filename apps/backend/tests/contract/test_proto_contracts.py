"""Контрактные тесты proto-файлов.

Проверяют, что сгенерированные gRPC stub-классы содержат тот же набор
RPC-методов, что описан в .proto, и что Python-клиенты (AuthClient/...)
покрывают весь публичный контракт.

Это страховка от расхождения proto ↔ stubs ↔ Python-клиенты при
рефакторинге: ломаются ровно эти тесты, а не «загадочно» integration в проде.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.contract


PROTO_DIR = Path(__file__).resolve().parents[2] / "proto"

EXPECTED_RPCS: dict[str, set[str]] = {
    "auth": {
        "Register",
        "Login",
        "RefreshTokens",
        "Logout",
        "ValidateToken",
        "GetMe",
    },
    "user": {
        "CreatePatient",
        "GetPatient",
        "UpdatePatient",
        "CreateSpecialty",
        "ListSpecialties",
        "CreateDoctor",
        "GetDoctor",
        "ListDoctors",
    },
    "schedule": {
        "CreateCabinet",
        "ListCabinets",
        "CreateMedicalService",
        "ListMedicalServices",
        "CreateSchedule",
        "GetSchedule",
        "ListSchedules",
        "GenerateSlots",
        "ListAvailableSlots",
        "ReserveSlot",
        "ReleaseSlot",
    },
    "appointment": {
        "BookAppointment",
        "GetAppointment",
        "CancelAppointment",
        "ConfirmAppointment",
        "CompleteAppointment",
        "ListPatientAppointments",
        "ListDoctorAppointments",
    },
    "admin": {
        "UpdateSpecialty",
        "DeleteSpecialty",
        "UpdateCabinet",
        "DeleteCabinet",
        "UpdateMedicalService",
        "DeleteMedicalService",
        "ListUsers",
        "SetUserActive",
        "ChangeUserRole",
    },
}

SERVICE_NAMES: dict[str, str] = {
    "auth": "AuthService",
    "user": "UserService",
    "schedule": "ScheduleService",
    "appointment": "AppointmentService",
    "admin": "AdminService",
}


# ---------- Источник истины: parsing .proto ----------


def _parse_proto_rpcs(proto_name: str) -> set[str]:
    """Достать имена rpc из .proto-файла регуляркой."""
    proto_path = PROTO_DIR / f"{proto_name}.proto"
    text = proto_path.read_text(encoding="utf-8")
    # `rpc <Name>(...) returns (...);`
    return set(re.findall(r"\brpc\s+(\w+)\s*\(", text))


@pytest.mark.parametrize("proto_name", sorted(EXPECTED_RPCS))
def test_proto_file_matches_expected_rpcs(proto_name: str) -> None:
    """В .proto должен быть ровно тот набор rpc, что закреплён в EXPECTED_RPCS.

    Если кто-то добавит метод в proto, но не обновит EXPECTED_RPCS — тест упадёт.
    Это явный сигнал ревьюверу: «контракт расширился, проверь клиентов».
    """
    actual = _parse_proto_rpcs(proto_name)
    expected = EXPECTED_RPCS[proto_name]
    assert actual == expected, (
        f"{proto_name}.proto RPCs diverged from EXPECTED_RPCS:\n"
        f"  added:   {actual - expected}\n"
        f"  removed: {expected - actual}"
    )


# ---------- Сгенерированные pb2_grpc stubs ----------


@pytest.mark.parametrize("proto_name", sorted(EXPECTED_RPCS))
def test_generated_stub_has_all_rpcs(proto_name: str) -> None:
    """Сгенерированный *_pb2_grpc.py содержит все методы из proto.

    grpc-tools кладёт rpc-методы как instance-атрибуты в __init__ (биндинги
    channel.unary_unary). Поэтому проверяем на инстансе, инициализированном
    фейковым каналом, у которого есть нужный фабричный метод.
    """
    import importlib

    module = importlib.import_module(f"mediqueue.contracts.grpc_gen.{proto_name}_pb2_grpc")
    stub_class = getattr(module, f"{SERVICE_NAMES[proto_name]}Stub")

    class _FakeChannel:
        def unary_unary(self, *_args: object, **_kwargs: object) -> object:
            return lambda *a, **kw: None

        def unary_stream(self, *_args: object, **_kwargs: object) -> object:
            return lambda *a, **kw: None

        def stream_unary(self, *_args: object, **_kwargs: object) -> object:
            return lambda *a, **kw: None

        def stream_stream(self, *_args: object, **_kwargs: object) -> object:
            return lambda *a, **kw: None

    stub_instance = stub_class(_FakeChannel())

    for rpc_name in EXPECTED_RPCS[proto_name]:
        assert hasattr(stub_instance, rpc_name), (
            f"{stub_class.__name__} missing rpc method: {rpc_name}"
        )


# ---------- Python-клиенты gRPC ----------

# Не все RPC обязаны быть в публичных Python-клиентах api-gateway:
# часть методов — internal (например, ValidateToken вызывается напрямую
# другими сервисами через Envoy internal, минуя AuthClient).
EXPECTED_CLIENT_METHODS: dict[str, set[str]] = {
    "auth": {"register", "login", "refresh_tokens", "logout", "get_me"},
    "user": {
        "list_specialties",
        "list_doctors",
        "get_doctor",
        "get_patient",
        "create_patient",
        "update_patient",
    },
    "schedule": {"list_available_slots", "list_schedules", "list_medical_services"},
    "appointment": {"book", "get", "cancel", "list_patient"},
    "admin": {
        "update_specialty",
        "delete_specialty",
        "update_cabinet",
        "delete_cabinet",
        "update_medical_service",
        "delete_medical_service",
        "list_users",
        "set_user_active",
        "change_user_role",
    },
}

CLIENT_CLASSES: dict[str, tuple[str, str]] = {
    "auth": ("mediqueue.common.grpc_clients.auth", "AuthClient"),
    "user": ("mediqueue.common.grpc_clients.users", "UserClient"),
    "schedule": ("mediqueue.common.grpc_clients.schedule", "ScheduleClient"),
    "appointment": ("mediqueue.common.grpc_clients.appointments", "AppointmentClient"),
    "admin": ("mediqueue.common.grpc_clients.admin", "AdminClient"),
}


@pytest.mark.parametrize("proto_name", sorted(EXPECTED_CLIENT_METHODS))
def test_python_client_exposes_expected_methods(proto_name: str) -> None:
    """Python-клиент покрывает контракт, нужный api-gateway."""
    import importlib

    module_name, class_name = CLIENT_CLASSES[proto_name]
    cls = getattr(importlib.import_module(module_name), class_name)

    for method in EXPECTED_CLIENT_METHODS[proto_name]:
        assert callable(getattr(cls, method, None)), (
            f"{class_name} missing public method: {method}"
        )


# ---------- Backward compatibility: поля сообщений ----------


@pytest.mark.parametrize(
    ("module_name", "message_name", "required_fields"),
    [
        (
            "auth_pb2",
            "TokenPair",
            {
                "access_token",
                "refresh_token",
                "token_type",
                "access_expires_at",
                "refresh_expires_at",
            },
        ),
        ("auth_pb2", "User", {"id", "email", "full_name", "role", "is_active"}),
        (
            "appointment_pb2",
            "AppointmentInfo",
            {
                "id",
                "patient_id",
                "doctor_id",
                "slot_id",
                "starts_at",
                "ends_at",
                "status",
                "idempotency_key",
            },
        ),
        (
            "user_pb2",
            "DoctorProfile",
            {"id", "user_id", "specialty_id", "specialty_name"},
        ),
    ],
)
def test_proto_message_keeps_required_fields(
    module_name: str, message_name: str, required_fields: set[str]
) -> None:
    """Поля, на которые опирается api-gateway, не должны исчезнуть из proto.

    Удаление поля — breaking change для существующих клиентов,
    переименование — тоже. Тест ловит оба случая.
    """
    import importlib

    module = importlib.import_module(f"mediqueue.contracts.grpc_gen.{module_name}")
    message_cls = getattr(module, message_name)
    fields = {f.name for f in message_cls.DESCRIPTOR.fields}
    missing = required_fields - fields
    assert not missing, (
        f"{message_name} missing required fields: {missing}. "
        f"Available: {sorted(fields)}"
    )
