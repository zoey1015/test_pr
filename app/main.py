"""
FastAPI Demo Web Service
GET /divide 对 b=0 做前置参数校验，作为客户端输入错误返回 422，
不再触发未处理异常，也不会写 CLS ERROR 日志。
"""

import traceback
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from app.cls_logger import upload_error_log

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("AutoFix Demo Web Service 启动")
    yield
    logger.info("AutoFix Demo Web Service 关闭")


app = FastAPI(
    title="AutoFix Demo Web Service",
    description="用于演示 AutoFix Agent 的可复现 Bug 服务",
    version="1.0.0",
    lifespan=lifespan,
)


# ── 全局异常处理器 ────────────────────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    捕获所有未预期异常，提取结构化信息后上传腾讯云 CLS，统一返回 500。
    上传失败不影响响应，服务继续正常返回 500。
    可预期的客户端输入错误（如除零）应在路由层校验，不走这里。
    """
    tb = traceback.format_exc()
    error_info = {
        "request_method": request.method,
        "request_url": str(request.url.path),
        "exception_type": type(exc).__name__,
        "exception_message": str(exc),
        "traceback": tb,
    }

    # 异步上传 CLS，失败只记录本地日志，不抛异常
    try:
        log_id = await upload_error_log(error_info)
        logger.error(
            "未处理异常已上传 CLS",
            extra={"log_id": log_id, **error_info},
        )
    except Exception as upload_err:
        logger.error(
            "CLS 上传失败（服务继续运行）: %s | 原始异常: %s",
            upload_err,
            error_info["exception_message"],
        )

    return JSONResponse(
        status_code=500,
        content={
            "error": error_info["exception_type"],
            "message": error_info["exception_message"],
        },
    )


# ── 路由 ─────────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    """健康检查"""
    return {"status": "ok", "service": "autofix-demo"}


@app.get("/divide")
def divide(a: int, b: int):
    """
    除法接口。
    b=0 是可预期的客户端输入错误，前置校验后返回 422，不触发未处理异常。
    """
    if b == 0:
        raise HTTPException(
            status_code=422,
            detail="division by zero: 除数 b 不能为 0",
        )
    return {"result": a / b}
