"""隔离外部遥测环境，并将固定的上下文策略桥接到仅支持环境变量的入口。"""

import os
from types import MappingProxyType
from typing import Final

FASTAPI_TELEMETRY_SETTINGS: Final[MappingProxyType[str, bool]] = MappingProxyType(
    {
        "tracing": True,
        "metrics": False,
        "logs": False,
        "operation_spans": False,
        "auto_configure": False,
    }
)
KNOWN_HTTP_METHODS: Final[tuple[str, ...]] = (
    "CONNECT",
    "DELETE",
    "GET",
    "HEAD",
    "OPTIONS",
    "PATCH",
    "POST",
    "PUT",
    "QUERY",
    "TRACE",
)
ZERO_SPAN_LIMITS: Final[MappingProxyType[str, int]] = MappingProxyType(
    {
        "max_attributes": 0,
        "max_events": 0,
        "max_links": 0,
        "max_span_attributes": 0,
        "max_event_attributes": 0,
        "max_link_attributes": 0,
        "max_attribute_length": 0,
        "max_span_attribute_length": 0,
    }
)
TELEMETRY_ENVIRONMENT_DEFAULTS: Final[MappingProxyType[str, str]] = MappingProxyType(
    {
        "OTEL_SDK_DISABLED": "false",
        "OTEL_PYTHON_SDK_INTERNAL_METRICS_ENABLED": "false",
        "OTEL_PYTHON_CONTEXT": "contextvars_context",
        "OTEL_PROPAGATORS": "tracecontext",
        "OTEL_INSTRUMENTATION_HTTP_KNOWN_METHODS": ",".join(KNOWN_HTTP_METHODS),
        "FASTAPI_OTEL_AUTO_CONFIGURE": "false",
    }
)


def clear_telemetry_environment() -> None:
    """在第三方遥测模块导入前丢弃进程继承的遥测设置，不记录其值。"""
    for name in tuple(os.environ):
        if name.startswith(("OTEL_", "FASTAPI_OTEL_")):
            del os.environ[name]


def configure_telemetry_environment() -> None:
    """在应用构建和 provider 初始化阶段写入受控白名单，不在请求期间改环境。"""
    clear_telemetry_environment()
    os.environ.update(TELEMETRY_ENVIRONMENT_DEFAULTS)
