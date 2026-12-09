from pydantic import BaseModel, ConfigDict, Field


class ErrorDetail(BaseModel):
    model_config = ConfigDict(title="错误详情条目")

    field: str = Field(title="字段")
    message: str = Field(title="消息")


class ErrorResponse(BaseModel):
    model_config = ConfigDict(title="错误响应")

    code: str = Field(title="错误码")
    message: str = Field(title="消息")
    details: list[ErrorDetail] = Field(default_factory=list, title="详情")
    trace_id: str = Field(title="链路标识")


class HealthResponse(BaseModel):
    model_config = ConfigDict(title="健康检查响应")

    status: str = Field(title="状态")
    database: str = Field(title="数据库")
