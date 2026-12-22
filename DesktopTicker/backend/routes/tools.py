from fastapi import APIRouter, HTTPException

from backend.tools.registry import list_tools, run_tool

router = APIRouter(prefix="/api/v1")


@router.get("/tools")
async def tools():
    return {"tools": list_tools()}


@router.post("/tools/{name}")
async def exec_tool(name: str, args: dict | None = None):
    try:
        result = await run_tool(name, args or {})
        return {"ok": True, "name": name, "result": result}
    except KeyError:
        raise HTTPException(status_code=404, detail=f"未知工具: {name}")
