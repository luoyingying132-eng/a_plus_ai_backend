from __future__ import annotations

import asyncio
import json
import uuid
import logging
from typing import List

from fastapi import APIRouter, HTTPException

from models.marketing import MarketingClothingAnalysisRequest
from models.stage2 import APlusImageAgentRequest, SecondaryImageAgentRequest
from models.task import (
    APlusImageAgentGenerateRequest,
    APlusImageAgentGenerateResponse,
    GenerateAPlusTaskRequest,
    GenerateOnlyTaskRequest,
    GenerateOnlyPlan,
    ImageResult,
    MarketingClothingAnalysisResponse,
    SecondaryImageAgentGenerateRequest,
    SecondaryImageAgentGenerateResponse,
    TaskExecution,
    TaskStatus,
)
from services.agent_runner import run_a_plus_image_agent, run_marketing_clothing_analysis, run_secondary_image_agent
from services.orchestrator import TASK_POOL, run_full_pipeline, run_generation_pipeline


logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/generate-a-plus-task")
async def generate_a_plus_task(request: GenerateAPlusTaskRequest) -> dict:
    task_id = str(uuid.uuid4())
    task = TaskExecution(task_id=task_id, status=TaskStatus.ANALYZING, groups=[])
    TASK_POOL[task_id] = task
    asyncio.create_task(run_full_pipeline(task_id, request))
    return {"task_id": task_id, "status": task.status}


@router.post("/generate-only")
async def generate_only(request: GenerateOnlyTaskRequest) -> dict:
    task_id = str(uuid.uuid4())
    task = TaskExecution(task_id=task_id, status=TaskStatus.GENERATING, groups=[])
    TASK_POOL[task_id] = task
    asyncio.create_task(run_generation_pipeline(task_id, request))
    return {"task_id": task_id, "status": task.status}


@router.get("/task/{task_id}", response_model=TaskExecution)
async def get_task(task_id: str) -> TaskExecution:
    task = TASK_POOL.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="task not found")
    return task


@router.post("/a-plus-image-agent-generate", response_model=APlusImageAgentGenerateResponse)
async def a_plus_image_agent_generate(request: APlusImageAgentGenerateRequest) -> APlusImageAgentGenerateResponse:
    """A+图片代理生图执行（阶段二+阶段三）"""
    logger.info(f"Received a-plus-image-agent-generate request for {request.image_url}")
    # 处理营销分析字段（支持字符串和直接传入的对象）
    if isinstance(request.marketing_analysis, str):
        try:
            marketing_obj = json.loads(request.marketing_analysis)
            logger.info("Successfully parsed marketing_analysis as JSON from string")
        except Exception:
            logger.warning("marketing_analysis is not a valid JSON string, will treat as plain text")
            marketing_obj = request.marketing_analysis
    else:
        marketing_obj = request.marketing_analysis
        logger.info("marketing_analysis provided as direct object")

    # 创建任务
    task_id = str(uuid.uuid4())
    logger.info(f"Created task {task_id}")
    task = TaskExecution(task_id=task_id, status=TaskStatus.PLANNING, groups=[])
    TASK_POOL[task_id] = task

    async def _run_pipeline():
        logger.info(f"Starting pipeline for task {task_id}")
        try:
            # 阶段二：视觉策划
            stage2_request = APlusImageAgentRequest(
                image_url=request.image_url,
                marketing_analysis=request.marketing_analysis,
                aspect_ratio=request.aspect_ratio,
                count=request.count,
                brand_color=request.brand_color,
                model_url=request.model_url,
            )
            
            # 执行视觉策划
            logger.info(f"Running stage 2 for task {task_id}")
            visual_plan = await asyncio.to_thread(run_a_plus_image_agent, stage2_request)
            logger.info(f"Stage 2 completed for task {task_id}")
            
            # 准备阶段三的prompts
            prompts = [g.drawing_prompt for g in visual_plan.groups]
            
            # 阶段三：图片生成
            stage3_request = GenerateOnlyTaskRequest(
                prompts=prompts[:request.count] if (request.count and request.count > 0) else prompts,
                image_url=request.image_url,
                aspect_ratio=request.aspect_ratio,
                model_url=request.model_url,
                output_format=request.output_format,
                resolution=request.resolution,
                max_concurrency=request.max_concurrency,
            )
            
            # 执行图片生成
            await run_generation_pipeline(task_id, stage3_request)
            
            # 更新任务状态
            task.status = TaskStatus.COMPLETED
            
        except Exception as exc:
            logger.exception(f"Pipeline failed for task {task_id}: {exc}")
            task.status = TaskStatus.FAILED
            # 记录错误信息到任务中
            if task.groups:
                task.groups[-1].error_message = str(exc)
            else:
                # 如果还没有 groups，可以创建一个通用的错误提示
                from models.task import ImageGroupExecution
                task.groups = [ImageGroupExecution(group=0, drawing_prompt="pipeline error", status="failed", error_message=str(exc))]

    # 异步执行完整流程
    asyncio.create_task(_run_pipeline())
    
    return APlusImageAgentGenerateResponse(
        task_id=task_id,
        status=task.status,
        marketing_analysis=marketing_obj,
        visual_plan={},  # 将在任务完成后填充
        generated_images=[],  # 将在任务完成后填充
    )


@router.post("/marketing-clothing-analysis", response_model=MarketingClothingAnalysisResponse)
async def marketing_clothing_analysis(request: MarketingClothingAnalysisRequest) -> MarketingClothingAnalysisResponse:
    """营销服装分析 - 独立的阶段一接口"""
    # 创建任务
    task_id = str(uuid.uuid4())
    task = TaskExecution(task_id=task_id, status=TaskStatus.ANALYZING, groups=[])
    TASK_POOL[task_id] = task
    
    try:
        # 执行营销分析
        marketing_output = await asyncio.to_thread(run_marketing_clothing_analysis, request)
        
        # 更新任务状态
        task.status = TaskStatus.COMPLETED
        
        return MarketingClothingAnalysisResponse(
            task_id=task_id,
            status=task.status,
            marketing_analysis=marketing_output
        )
        
    except Exception as exc:
        task.status = TaskStatus.FAILED
        logger.error(f"营销分析失败: {exc}")
        raise HTTPException(status_code=500, detail=f"营销分析失败: {str(exc)}") from exc


@router.post("/secondary-image-agent-generate", response_model=SecondaryImageAgentGenerateResponse)
async def secondary_image_agent_generate(request: SecondaryImageAgentGenerateRequest) -> SecondaryImageAgentGenerateResponse:
    """辅助图片代理生图执行（阶段二+阶段三）"""
    logger.info(f"Received secondary-image-agent-generate request for {request.image_url}")
    # 处理营销分析字段（支持字符串和直接传入的对象）
    if isinstance(request.marketing_analysis, str):
        try:
            marketing_obj = json.loads(request.marketing_analysis)
            logger.info("Successfully parsed marketing_analysis as JSON from string")
        except Exception:
            logger.warning("marketing_analysis is not a valid JSON string, will treat as plain text")
            marketing_obj = request.marketing_analysis
    else:
        marketing_obj = request.marketing_analysis
        logger.info("marketing_analysis provided as direct object")

    # 创建任务
    task_id = str(uuid.uuid4())
    task = TaskExecution(task_id=task_id, status=TaskStatus.PLANNING, groups=[])
    TASK_POOL[task_id] = task

    async def _run_pipeline():
        try:
            # 阶段二：视觉策划
            stage2_request = SecondaryImageAgentRequest(
                image_url=request.image_url,
                marketing_analysis=request.marketing_analysis,
                aspect_ratio=request.aspect_ratio,
                count=request.count,
                brand_color=request.brand_color,
                model_url=request.model_url,
            )
            
            # 执行视觉策划
            visual_plan = await asyncio.to_thread(run_secondary_image_agent, stage2_request)
            
            # 准备阶段三的prompts
            prompts = [g.drawing_prompt for g in visual_plan.groups]
            
            # 阶段三：图片生成
            stage3_request = GenerateOnlyTaskRequest(
                prompts=prompts[:request.count] if (request.count and request.count > 0) else prompts,
                image_url=request.image_url,
                aspect_ratio=request.aspect_ratio,
                model_url=request.model_url,
                output_format=request.output_format,
                resolution=request.resolution,
                max_concurrency=request.max_concurrency,
            )
            
            # 执行图片生成
            await run_generation_pipeline(task_id, stage3_request)
            
            # 更新任务状态
            task.status = TaskStatus.COMPLETED
            
        except Exception as exc:
            task.status = TaskStatus.FAILED
            # 记录错误信息到任务中
            if task.groups:
                task.groups[-1].error_message = str(exc)

    # 异步执行完整流程
    asyncio.create_task(_run_pipeline())
    
    return SecondaryImageAgentGenerateResponse(
        task_id=task_id,
        status=task.status,
        marketing_analysis=marketing_obj,
        visual_plan={},  # 将在任务完成后填充
        generated_images=[],  # 将在任务完成后填充
    )
