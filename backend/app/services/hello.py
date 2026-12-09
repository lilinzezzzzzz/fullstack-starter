from functools import cache


class HelloService:
    """Hello 示例的业务行为。"""

    def greet(self) -> str:
        return "Hello World"


@cache
def new_hello_service() -> HelloService:
    # @cache 仅适用于不持有 AsyncSession 等请求态资源的无状态 Service；
    # 注入 SessionDep 的业务 Service 工厂必须按请求创建新实例，严禁加 @cache。
    return HelloService()
