from pydantic import BaseModel, ConfigDict, Field


class HelloResponse(BaseModel):
    model_config = ConfigDict(title="Hello 欢迎语响应")

    message: str = Field(title="消息")
