from __future__ import annotations

import asyncio
import json
import logging
from typing import Dict

from models.marketing import MarketingClothingAnalysisRequest
from models.stage2 import SecondaryImageAgentRequest
from models.task import (
    GenerateAPlusTaskRequest,
    GenerateOnlyTaskRequest,
    ImageGroupExecution,
    TaskExecution,
    TaskStatus,
)
from services.agent_runner import (
    run_a_plus_image_agent,
    run_marketing_clothing_analysis,
    run_secondary_image_agent,
)
from ws.manager import ws_manager


TASK_POOL: Dict[str, TaskExecution] = {}

logger = logging.getLogger(__name__)


async def _push_task_status(task_id: str, status: TaskStatus) -> None:
    await ws_manager.send_update(task_id, {"task_id": task_id, "status": status.value})


async def run_full_pipeline(task_id: str, request: GenerateAPlusTaskRequest) -> None:
    task = TASK_POOL[task_id]
    try:
        task.status = TaskStatus.ANALYZING
        await _push_task_status(task_id, task.status)
        mc_req = MarketingClothingAnalysisRequest.model_validate(
            request.model_dump(mode="json")
        )
        marketing = await asyncio.to_thread(run_marketing_clothing_analysis, mc_req)

        task.status = TaskStatus.PLANNING
        await _push_task_status(task_id, task.status)
        marketing_json = json.dumps(
            marketing.model_dump(mode="json"), ensure_ascii=False
        )
        count = max(1, min(request.count, 12))
        stage2_req = SecondaryImageAgentRequest(
            image_url=request.image_url,
            aspect_ratio=request.aspect_ratio,
            marketing_analysis=marketing_json,
            count=count,
            model_url=request.model_url,
            refer_url=None,
            brand_color=request.brand_color,
        )
        stage2_result = await asyncio.to_thread(
            run_secondary_image_agent, stage2_req
        )

        groups = []
        for g in stage2_result.groups:
            groups.append(
                ImageGroupExecution(
                    group=g.group,
                    drawing_prompt=g.drawing_prompt,
                    status="pending",
                )
            )
        task.groups = groups
        task.status = TaskStatus.GENERATING
        await _push_task_status(task_id, task.status)

        from services.image_generation_service import generate_images

        await generate_images(
            task_id,
            aspect_ratio=request.aspect_ratio,
            image_url=str(request.image_url),
            model_url=str(request.model_url) if request.model_url else None,
            output_format=request.output_format,
            resolution=request.resolution,
            max_concurrency=request.max_concurrency,
        )
        if any(g.status == "failed" for g in task.groups):
            task.status = TaskStatus.FAILED
        else:
            task.status = TaskStatus.COMPLETED
        await _push_task_status(task_id, task.status)
    except Exception:
        logger.exception("run_full_pipeline failed: task_id=%s", task_id)
        task.status = TaskStatus.FAILED
        await _push_task_status(task_id, task.status)


async def run_generation_pipeline(task_id: str, request: GenerateOnlyTaskRequest) -> None:
    task = TASK_POOL[task_id]
    try:
        task.status = TaskStatus.GENERATING

        groups = []
        idx = 0
        if request.plans:
            for plan in request.plans:
                for prompt in plan.prompts:
                    idx += 1
                    groups.append(
                        ImageGroupExecution(
                            group=idx,
                            flow=plan.flow,
                            drawing_prompt=prompt,
                            status="pending",
                            aspect_ratio=plan.aspect_ratio,
                            model_url=str(plan.model_url) if plan.model_url else None,
                            output_format=plan.output_format,
                            resolution=plan.resolution,
                        )
                    )
        else:
            for prompt in request.prompts or []:
                idx += 1
                groups.append(
                    ImageGroupExecution(
                        group=idx,
                        drawing_prompt=prompt,
                        status="pending",
                    )
                )
        task.groups = groups

        await _push_task_status(task_id, task.status)

        from services.image_generation_service import generate_images

        await generate_images(
            task_id,
            image_url=str(request.image_url),
            model_url=str(request.model_url) if request.model_url else None,
            aspect_ratio=request.aspect_ratio,
            output_format=request.output_format,
            resolution=request.resolution,
            max_concurrency=request.max_concurrency,
        )

        if any(g.status == "failed" for g in task.groups):
            task.status = TaskStatus.FAILED
        else:
            task.status = TaskStatus.COMPLETED
        await _push_task_status(task_id, task.status)
    except Exception:
        logger.exception("run_generation_pipeline failed: task_id=%s", task_id)
        task.status = TaskStatus.FAILED
        await _push_task_status(task_id, task.status)
