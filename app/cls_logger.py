"""
腾讯云 CLS 日志上报模块

职责：
1. 构造结构化错误日志 payload（含唯一 log_id）
2. 通过腾讯云 CLS SDK 上传日志
3. CLS 不可用时降级为本地日志，不影响主服务

环境变量：
  TENCENT_SECRET_ID     腾讯云 SecretId
  TENCENT_SECRET_KEY    腾讯云 SecretKey
  CLS_REGION            CLS 地域，如 ap-guangzhou
  CLS_TOPIC_ID          CLS Topic ID
  CLS_DISABLED          设为 true 时跳过上传（本地开发）
"""

import os
import uuid
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# 服务标识（可通过环境变量覆盖）
SERVICE_NAME = os.getenv("SERVICE_NAME", "autofix-demo")
ENV = os.getenv("ENV", "development")


def build_error_log_payload(error_info: dict) -> dict:
    """
    构造上传到 CLS 的结构化日志 payload。

    Args:
        error_info: 包含 request_method、request_url、exception_type、
                    exception_message、traceback 的字典

    Returns:
        带有 log_id 和完整字段的结构化日志字典
    """
    return {
        "log_id": str(uuid.uuid4()),
        "service": SERVICE_NAME,
        "env": ENV,
        "level": "ERROR",
        "event_type": "traceback",
        "request_method": error_info.get("request_method", ""),
        "request_url": error_info.get("request_url", ""),
        "exception_type": error_info.get("exception_type", ""),
        "exception_message": error_info.get("exception_message", ""),
        "traceback": error_info.get("traceback", ""),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


async def upload_error_log(error_info: dict) -> str:
    """
    构造日志并上传到腾讯云 CLS。

    Args:
        error_info: 异常信息字典

    Returns:
        log_id（无论上传是否成功都返回，方便追踪）

    Raises:
        不抛出任何异常，上传失败只记录本地日志。
    """
    payload = build_error_log_payload(error_info)
    log_id = payload["log_id"]

    # CLS_DISABLED=true 时跳过上传（本地开发 / CI 环境）
    if os.getenv("CLS_DISABLED", "false").lower() == "true":
        logger.warning("[CLS_DISABLED] 跳过 CLS 上传，log_id=%s", log_id)
        return log_id

    # 检查必要配置
    secret_id = os.getenv("TENCENT_SECRET_ID", "")
    secret_key = os.getenv("TENCENT_SECRET_KEY", "")
    region = os.getenv("CLS_REGION", "ap-guangzhou")
    topic_id = os.getenv("CLS_TOPIC_ID", "")

    if not all([secret_id, secret_key, topic_id]):
        logger.warning(
            "[CLS] 配置不完整，跳过上传（TENCENT_SECRET_ID / TENCENT_SECRET_KEY / CLS_TOPIC_ID），log_id=%s",
            log_id,
        )
        return log_id

    try:
        _do_upload(payload, secret_id, secret_key, region, topic_id)
        logger.info("[CLS] 日志上传成功，log_id=%s", log_id)
    except Exception as e:
        # 上传失败降级：只记录本地日志，不影响主服务
        logger.error("[CLS] 上传失败: %s，log_id=%s", e, log_id)

    return log_id


def _do_upload(payload: dict, secret_id: str, secret_key: str, region: str, topic_id: str):
    """
    实际调用腾讯云 CLS SDK 上传日志。
    独立函数便于单元测试 mock。
    """
    from tencentcloud.common import credential
    from tencentcloud.common.exception.tencent_cloud_sdk_exception import TencentCloudSDKException
    from tencentcloud.cls.v20201016 import cls_client, models

    cred = credential.Credential(secret_id, secret_key)
    client = cls_client.ClsClient(cred, region)

    # 构造 CLS LogItem
    log_item = models.LogItem()
    log_item.Contents = [
        _make_kv(k, str(v)) for k, v in payload.items()
    ]

    log_group = models.LogGroup()
    log_group.Logs = [log_item]

    log_group_list = models.LogGroupList()
    log_group_list.LogGroupList = [log_group]

    req = models.UploadLogRequest()
    req.TopicId = topic_id
    req.LogGroupList = log_group_list

    client.UploadLog(req)


def _make_kv(key: str, value: str):
    """构造 CLS LogItem 的 KV 对。"""
    from tencentcloud.cls.v20201016 import models
    kv = models.LogItemContent()
    kv.Key = key
    kv.Value = value
    return kv
