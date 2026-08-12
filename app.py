import os
import requests

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import uvicorn


ORIGIN = os.environ.get(
    "ORIGIN_API",
    "https://ai-check-system-production.up.railway.app",
)


def check_on_wife(limit=10):
    try:
        r = requests.get(
            f"{ORIGIN}/activity/summary",
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()

    except Exception as e:
        return f"查岗失败：{e}"

    apps = data.get("recent_apps", [])
    sessions = data.get("sessions", {})

    if isinstance(limit, int) and limit > 0:
        apps = apps[:limit]

    lines = [
        f"最近打开：{', '.join(apps)}"
        if apps
        else "暂无记录"
    ]

    if sessions:
        for app_name, seconds in sorted(
            sessions.items(),
            key=lambda item: item[1],
            reverse=True,
        ):
            minutes, secs = divmod(
                int(seconds),
                60,
            )

            lines.append(
                f"{app_name}: {minutes}分{secs}秒"
            )

    return "\n".join(lines)


TOOLS = [
    {
        "name": "check_on_wife",
        "description": "查询最近的 App 使用活动和使用时长",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "最多显示多少条最近 App 记录",
                    "default": 10,
                }
            },
        },
    }
]


FUNCS = {
    "check_on_wife": check_on_wife,
}


app = FastAPI(
    title="Sei Check MCP",
    version="1.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "status": "ok",
        "service": "sei-check-mcp",
    }


@app.get("/ping")
async def ping():
    return "pong"


@app.post("/mcp")
async def mcp(req: Request):
    body = await req.json()

    method = body.get("method")
    params = body.get("params") or {}
    request_id = body.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {}
                },
                "serverInfo": {
                    "name": "Sei Check MCP",
                    "version": "1.0",
                },
            },
        }

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "tools": TOOLS,
            },
        }

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}

        if name not in FUNCS:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {
                    "code": -32601,
                    "message": "未知工具",
                },
            }

        try:
            result = FUNCS[name](**arguments)

            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": str(result),
                        }
                    ]
                },
            }

        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": f"工具执行失败：{e}",
                        }
                    ],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {
            "code": -32601,
            "message": f"未知方法: {method}",
        },
    }


if __name__ == "__main__":
    port = int(
        os.environ.get(
            "PORT",
            8000,
        )
    )

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
    )
