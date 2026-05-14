"""Генерация Python gRPC stubs из .proto в mediqueue/contracts/grpc_gen.

Запуск:
    poetry run python scripts/gen_proto.py        # из apps/backend
    python -m scripts.gen_proto                   # эквивалент

Зачем отдельный скрипт, а не Makefile:
- работает одинаково на macOS/Linux/Docker без make;
- умеет подменить абсолютные импорты на относительные в _pb2_grpc.py,
  что нужно, потому что protoc генерирует `import auth_pb2 as auth__pb2`,
  а в нашем пакете правильный путь — `from . import auth_pb2 as ...`.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_BACKEND = Path(__file__).resolve().parent.parent
PROTO_DIR = REPO_BACKEND / "proto"
OUT_DIR = REPO_BACKEND / "mediqueue" / "contracts" / "grpc_gen"


def _fix_imports(file_path: Path) -> None:
    """Заменить `import X_pb2 as ...` на `from . import X_pb2 as ...`.

    Решает классическую проблему grpcio-tools — генератор не знает про
    пакетную структуру и генерирует абсолютный импорт.
    """
    text = file_path.read_text(encoding="utf-8")
    fixed = re.sub(
        r"^import (\w+_pb2) as ",
        r"from . import \1 as ",
        text,
        flags=re.MULTILINE,
    )
    if fixed != text:
        file_path.write_text(fixed, encoding="utf-8")


def main() -> int:
    from grpc_tools import protoc  # noqa: PLC0415

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    init = OUT_DIR / "__init__.py"
    if not init.exists():
        init.write_text(
            '"""Сгенерированные gRPC-stubs (см. scripts/gen_proto.py)."""\n',
            encoding="utf-8",
        )

    proto_files = sorted(PROTO_DIR.glob("*.proto"))
    if not proto_files:
        sys.stderr.write(f"No .proto files in {PROTO_DIR}\n")
        return 1

    args = [
        "protoc",
        f"--proto_path={PROTO_DIR}",
        f"--python_out={OUT_DIR}",
        f"--grpc_python_out={OUT_DIR}",
        f"--pyi_out={OUT_DIR}",
        *[str(p) for p in proto_files],
    ]
    rc = protoc.main(args)
    if rc != 0:
        return rc

    for path in OUT_DIR.glob("*_pb2_grpc.py"):
        _fix_imports(path)

    sys.stdout.write(f"Generated {len(proto_files)} proto(s) into {OUT_DIR}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
