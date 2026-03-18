from __future__ import annotations

import asyncio
import json
import os
import time
import logging
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Iterable

from ws.manager import ws_manager
from services.orchestrator import TASK_POOL

logger = logging.getLogger(__name__)

MAX_ATTEMPT = 2


def _normalize_output_format(fmt: str) -> str:
    f = (fmt or "").strip().lower()
    if f == "jpeg":
        return "jpg"
    if f in {"png", "jpg"}:
        return f
    return "png"


def _normalize_image_url(url: str) -> str:
    u = (url or "").strip()
    if not u:
        return u
    lower = u.lower()
    if ".jpeg?" in lower:
        i = lower.index(".jpeg?")
        return u[:i] + ".jpg" + u[i + 5 :]
    if lower.endswith(".jpeg"):
        return u[:-5] + ".jpg"
    return u


def _kie_headers() -> dict[str, str]:
    api_key = (os.getenv("KIE_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("KIE_API_KEY 未配置")
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }


def _kie_base_url() -> str:
    raw = (os.getenv("KIE_BASE_URL") or "https://api.kie.ai").strip()
    if raw.startswith("`") and raw.endswith("`") and len(raw) >= 2:
        raw = raw[1:-1].strip()
    return raw.rstrip("/")


def _http_json(method: str, url: str, *, headers: dict[str, str], payload: dict | None = None) -> dict:
    logger.info(f"Kie HTTP {method} {url}")
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        logger.debug(f"Kie Payload: {payload}")

    last_exc: Exception | None = None
    for attempt in range(2):
        req = urllib.request.Request(url, data=data, method=method.upper())
        req.add_header("User-Agent", "a-plus-ai-backend/1.0")
        req.add_header("Connection", "close")
        for k, v in headers.items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            try:
                return json.loads(raw)
            except Exception as e:
                raise RuntimeError(f"Kie 响应不是合法 JSON: {raw[:300]}") from e
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace") if e.fp else str(e)
            raise RuntimeError(f"Kie HTTPError: {e.code} {raw}") from e
        except Exception as e:
            last_exc = e
            if attempt == 0:
                time.sleep(0.6)
                continue
            raise RuntimeError(f"Kie request failed: {e}") from e
    raise RuntimeError(f"Kie request failed: {last_exc}")


def _kie_create_task(*, prompt: str, aspect_ratio: str, resolution: str, output_format: str, urls: Iterable[str]) -> str:
    model_name = (os.getenv("KIE_MODEL_NAME") or "nano-banana-pro").strip() or "nano-banana-pro"
    payload = {
        "model": model_name,
        "input": {
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
            "resolution": resolution,
            "output_format": output_format,
            "image_input": list(urls),
        },
    }
    resp = _http_json(
        "POST",
        f"{_kie_base_url()}/api/v1/jobs/createTask",
        headers=_kie_headers(),
        payload=payload,
    )
    if resp.get("code") != 200:
        raise RuntimeError(f"Kie createTask failed: {resp}")
    task_id = (((resp.get("data") or {}) if isinstance(resp.get("data"), dict) else {}) or {}).get("taskId")
    if not task_id:
        raise RuntimeError(f"Kie createTask missing taskId: {resp}")
    return str(task_id)


def _kie_record_info(task_id: str) -> dict:
    url = f"{_kie_base_url()}/api/v1/jobs/recordInfo?{urllib.parse.urlencode({'taskId': task_id})}"
    resp = _http_json("GET", url, headers=_kie_headers())
    if resp.get("code") != 200:
        raise RuntimeError(f"Kie recordInfo failed: {resp}")
    data = resp.get("data")
    if not isinstance(data, dict):
        raise RuntimeError(f"Kie recordInfo invalid data: {resp}")
    return data


def _parse_result_urls(result_json: object) -> list[str]:
    if isinstance(result_json, str):
        try:
            obj = json.loads(result_json)
        except Exception:
            return []
        if isinstance(obj, dict):
            urls = obj.get("resultUrls")
            if isinstance(urls, list):
                return [str(u) for u in urls if u]
        return []
    if isinstance(result_json, dict):
        urls = result_json.get("resultUrls")
        if isinstance(urls, list):
            return [str(u) for u in urls if u]
    return []


async def call_image_model(
    drawing_prompt: str,
    *,
    aspect_ratio: str,
    resolution: str,
    output_format: str,
    urls: list[str],
) -> str:
    provider = (os.getenv("IMAGE_PROVIDER") or "kie").strip().lower()
    use_stub = (os.getenv("KIE_USE_STUB") or "").strip().lower() in {"1", "true", "yes"}
    if provider != "kie" or use_stub or not (os.getenv("KIE_API_KEY") or "").strip():
        await asyncio.sleep(0.1)
        return _normalize_image_url(
            f"https://example.com/generated/{abs(hash(drawing_prompt)) % 10_000}.{_normalize_output_format(output_format)}"
        )

    fmt = _normalize_output_format(output_format or (os.getenv("KIE_OUTPUT_FORMAT") or "png"))
    res = (resolution or "").strip()
    if not res:
        res = (os.getenv("KIE_RESOLUTION") or "").strip()
    if not res:
        res = "1k"
    res = res.lower()
    if res in {"1k", "2k", "4k"}:
        res = res.upper()
    else:
        res = "1K"
    kie_task_id = await asyncio.to_thread(
        _kie_create_task,
        prompt=drawing_prompt,
        aspect_ratio=aspect_ratio,
        resolution=res,
        output_format=fmt,
        urls=urls,
    )

    timeout_ms = os.getenv("KIE_POLL_TIMEOUT_MS")
    interval_ms = os.getenv("KIE_POLL_INTERVAL_MS")
    if timeout_ms:
        deadline = time.monotonic() + (float(timeout_ms) / 1000.0)
    else:
        deadline = time.monotonic() + float(os.getenv("KIE_POLL_TIMEOUT_SEC") or "180")
    if interval_ms:
        poll_interval = max(0.2, float(interval_ms) / 1000.0)
    else:
        poll_interval = max(0.2, float(os.getenv("KIE_POLL_INTERVAL_SEC") or "1.5"))
    while True:
        if time.monotonic() > deadline:
            raise RuntimeError(f"Kie recordInfo timeout: taskId={kie_task_id}")
        data = await asyncio.to_thread(_kie_record_info, kie_task_id)
        state = str(data.get("state") or "").lower()
        if state in {"success"}:
            urls_out = _parse_result_urls(data.get("resultJson"))
            if not urls_out:
                raise RuntimeError(f"Kie success 但无 resultUrls: taskId={kie_task_id}")
            return _normalize_image_url(urls_out[0])
        if state in {"waiting", "queuing", "generating"}:
            await asyncio.sleep(poll_interval)
            continue
        if state in {"fail", "failed"}:
            fail_msg = data.get("failMsg") or ""
            fail_code = data.get("failCode") or ""
            raise RuntimeError(f"Kie failed: code={fail_code} msg={fail_msg}")
        await asyncio.sleep(poll_interval)


async def push_ws_update(task_id: str, group: Any) -> None:
    await ws_manager.send_update(
        task_id,
        {
            "task_id": task_id,
            "flow": getattr(group, "flow", None),
            "group": group.group,
            "image_url": group.image_url,
            "status": group.status,
            "attempt": group.attempt,
            "error_message": getattr(group, "error_message", None),
        },
    )


async def generate_images(
    task_id: str,
    *,
    image_url: str,
    model_url: str | None,
    output_format: str,
    resolution: str,
    aspect_ratio: str,
    max_concurrency: int | None = None,
) -> None:
    task = TASK_POOL[task_id]

    n = max_concurrency
    if n is None:
        try:
            n = int(os.getenv("IMAGE_GEN_MAX_CONCURRENCY") or "3")
        except Exception:
            n = 3
    n = max(1, n)
    sem = asyncio.Semaphore(n)

    async def _run_one(group: Any) -> None:
        async with sem:
            while group.attempt < MAX_ATTEMPT:
                try:
                    group.attempt += 1
                    ar = getattr(group, "aspect_ratio", None) or aspect_ratio
                    fmt = getattr(group, "output_format", None) or output_format
                    res = getattr(group, "resolution", None) or resolution
                    group_model_url = getattr(group, "model_url", None) or model_url
                    urls = [image_url]
                    if group_model_url:
                        urls.append(group_model_url)
                    url = await call_image_model(
                        group.drawing_prompt,
                        aspect_ratio=ar,
                        resolution=res,
                        output_format=fmt,
                        urls=urls,
                    )
                    group.image_url = url
                    group.status = "success"
                    group.error_message = None
                    await push_ws_update(task_id, group)
                    return
                except Exception as exc:
                    group.error_message = str(exc)[:2000]
                    if group.attempt >= MAX_ATTEMPT:
                        group.status = "failed"
                        await push_ws_update(task_id, group)
                        return

    await asyncio.gather(*[_run_one(g) for g in task.groups])
