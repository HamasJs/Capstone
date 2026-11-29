import asyncio

from langsmith import Client, traceable

from app.core.config import get_settings
from app.core.tracing import configure_langsmith


@traceable(name="enterprise_ai.tracing_smoke_test", run_type="chain")
async def smoke_test() -> dict[str, str]:
    return {"status": "ok", "component": "langsmith"}


async def main() -> None:
    settings = get_settings()
    if not configure_langsmith(settings):
        raise RuntimeError("LangSmith tracing is not enabled")
    await smoke_test()
    Client().flush()
    print(f"LangSmith smoke trace submitted to project: {settings.langsmith_project}")


if __name__ == "__main__":
    asyncio.run(main())
