from __future__ import annotations

import logging
import os
import json
from pathlib import Path
import asyncio

from dotenv import dotenv_values
from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, HTMLResponse

from models.image_plan import GenerateAPlusResponse
from models.marketing import GenerateAPlusRequest, MarketingAgentOutput, MarketingClothingAnalysisRequest
from models.stage2 import (
    APlusImageAgentRequest,
    SecondaryImageAgentRequest,
    Stage2BaseInput,
    SecondaryVisualPlanOutput,
    Stage2RunError,
    Stage2RunRequest,
    Stage2RunResponse,
    VisualPlanOutput,
)
from api.task import router as task_router
from ws.manager import ws_manager
from services.agent_runner import (
    AgentOutputParseError,
    LLMError,
    PromptLoadError,
    run_generate_a_plus,
    run_marketing_clothing_analysis,
    run_a_plus_image_agent,
    run_secondary_image_agent,
)


_BASE_DIR = Path(__file__).resolve().parent
_ENV_PATH = _BASE_DIR / ".env"
_env_values = dotenv_values(_ENV_PATH) if _ENV_PATH.exists() else {}
for k, v in _env_values.items():
    if v is None:
        continue
    os.environ[k] = str(v)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

app = FastAPI(title="AI A+ 图智能创作后端服务 (MVP)")


_TEST_UI_HTML = """
<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>AI A+ 功能测试台</title>
    <style>
      :root{
        --bg0:#07040f;
        --bg1:#0c0716;
        --panel:#0f0a1f;
        --panel2:#140b2b;
        --border:#2c155b;
        --border2:#3b1b7b;
        --text:#e9e1ff;
        --muted:#b7a9e8;
        --accent:#b35cff;
        --accent2:#6d43ff;
        --good:#31e7c3;
        --warn:#ffcc66;
        --bad:#ff5c9a;
        --shadow: 0 18px 70px rgba(0,0,0,.55);
        --radius: 14px;
        --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
        --sans: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, "Apple Color Emoji", "Segoe UI Emoji";
      }
      *{box-sizing:border-box}
      html,body{height:100%}
      body{
        margin:0;
        font-family: var(--sans);
        color: var(--text);
        background:
          radial-gradient(1100px 700px at 15% 10%, rgba(179,92,255,.22), transparent 60%),
          radial-gradient(900px 700px at 75% 12%, rgba(109,67,255,.18), transparent 62%),
          radial-gradient(900px 700px at 70% 90%, rgba(49,231,195,.10), transparent 60%),
          linear-gradient(180deg, var(--bg0), var(--bg1));
      }
      a{color:var(--accent); text-decoration:none}
      .wrap{max-width:1280px; margin:0 auto; padding:26px 18px 60px}
      .topbar{
        display:flex; gap:14px; align-items:center; justify-content:space-between;
        padding:18px 18px; border:1px solid rgba(179,92,255,.25);
        border-radius: var(--radius); background: rgba(15,10,31,.72);
        box-shadow: var(--shadow);
        backdrop-filter: blur(10px);
      }
      .brand{display:flex; align-items:center; gap:12px}
      .logo{
        width:38px; height:38px; border-radius: 12px;
        background: linear-gradient(135deg, rgba(179,92,255,.95), rgba(109,67,255,.9));
        box-shadow: 0 10px 30px rgba(179,92,255,.25);
        position:relative;
      }
      .logo:after{
        content:"";
        position:absolute; inset:8px;
        border-radius: 10px;
        border:1px solid rgba(255,255,255,.35);
      }
      .title{display:flex; flex-direction:column; gap:3px}
      .title h1{font-size:16px; margin:0; font-weight:700; letter-spacing:.2px}
      .title p{margin:0; color:var(--muted); font-size:12px}
      .actions{display:flex; gap:10px; align-items:center; flex-wrap:wrap}
      .pill{
        font-family: var(--mono);
        font-size:12px;
        color:rgba(255,255,255,.9);
        padding:8px 10px;
        border-radius:999px;
        border:1px solid rgba(179,92,255,.25);
        background: rgba(20,11,43,.58);
      }
      .btn{
        border:1px solid rgba(179,92,255,.35);
        background: linear-gradient(180deg, rgba(179,92,255,.28), rgba(109,67,255,.18));
        color: var(--text);
        padding:10px 12px;
        border-radius: 12px;
        cursor:pointer;
        transition: transform .05s ease, border-color .15s ease, filter .15s ease;
        box-shadow: 0 8px 30px rgba(109,67,255,.12);
      }
      .btn:hover{filter:brightness(1.08); border-color: rgba(179,92,255,.6)}
      .btn:active{transform: translateY(1px)}
      .btn.secondary{
        background: rgba(20,11,43,.45);
        box-shadow:none;
      }
      .grid{
        display:grid;
        grid-template-columns: 360px 1fr;
        gap: 16px;
        margin-top: 16px;
      }
      @media (max-width: 980px){
        .grid{grid-template-columns: 1fr}
      }
      .card{
        border:1px solid rgba(179,92,255,.22);
        border-radius: var(--radius);
        background: rgba(15,10,31,.72);
        box-shadow: var(--shadow);
        overflow:hidden;
      }
      .card .hd{
        display:flex; align-items:center; justify-content:space-between;
        padding:14px 14px;
        border-bottom: 1px solid rgba(179,92,255,.18);
        background: linear-gradient(180deg, rgba(179,92,255,.10), rgba(20,11,43,.0));
      }
      .card .hd .k{display:flex; flex-direction:column; gap:2px}
      .card .hd h2{margin:0; font-size:13px; font-weight:700}
      .card .hd .sub{margin:0; color:var(--muted); font-size:12px}
      .card .bd{padding:14px}
      .row{display:grid; grid-template-columns: 1fr 1fr; gap: 10px}
      @media (max-width: 980px){
        .row{grid-template-columns: 1fr}
      }
      label{display:flex; flex-direction:column; gap:6px; font-size:12px; color:var(--muted)}
      input, select, textarea{
        width:100%;
        border-radius: 12px;
        border:1px solid rgba(179,92,255,.22);
        background: rgba(20,11,43,.55);
        color: var(--text);
        padding:10px 10px;
        outline:none;
      }
      input:focus, select:focus, textarea:focus{
        border-color: rgba(179,92,255,.7);
        box-shadow: 0 0 0 4px rgba(179,92,255,.12);
      }
      textarea{min-height: 118px; resize: vertical; font-family: var(--mono); font-size: 12px; line-height: 1.45}
      .split{
        display:grid;
        grid-template-columns: 1fr 1fr;
        gap: 12px;
      }
      @media (max-width: 980px){
        .split{grid-template-columns: 1fr}
      }
      .status{
        display:flex; gap:10px; align-items:center; flex-wrap:wrap;
        padding:12px 14px;
        border-top: 1px solid rgba(179,92,255,.18);
        background: rgba(20,11,43,.45);
      }
      .tag{
        display:inline-flex; align-items:center; gap:8px;
        padding:8px 10px;
        border-radius: 999px;
        border: 1px solid rgba(179,92,255,.18);
        font-size:12px;
        color: var(--muted);
        background: rgba(15,10,31,.4);
      }
      .dot{width:8px; height:8px; border-radius:999px; background: rgba(255,255,255,.2)}
      .dot.good{background: var(--good)}
      .dot.warn{background: var(--warn)}
      .dot.bad{background: var(--bad)}
      .mono{font-family: var(--mono)}
      .hint{
        margin-top:10px;
        padding:10px 12px;
        border-radius: 12px;
        border: 1px dashed rgba(179,92,255,.25);
        color: var(--muted);
        background: rgba(20,11,43,.35);
        font-size: 12px;
        line-height: 1.5;
      }
      .flow{
        padding:14px;
      }
      .flow svg{width:100%; height:auto; display:block}
      .err{
        margin: 10px 0 0;
        padding: 10px 12px;
        border-radius: 12px;
        border: 1px solid rgba(255,92,154,.35);
        background: rgba(255,92,154,.08);
        color: rgba(255,216,232,.95);
        font-family: var(--mono);
        font-size: 12px;
        white-space: pre-wrap;
      }
      .ok{
        margin: 10px 0 0;
        padding: 10px 12px;
        border-radius: 12px;
        border: 1px solid rgba(49,231,195,.35);
        background: rgba(49,231,195,.08);
        color: rgba(214,255,248,.92);
        font-family: var(--mono);
        font-size: 12px;
        white-space: pre-wrap;
      }
      .cols{
        display:grid;
        grid-template-columns: 1fr;
        gap: 12px;
      }
      .smallbtn{
        padding:8px 10px;
        border-radius: 10px;
        font-size: 12px;
      }
      .checkline{
        display:flex; align-items:center; gap:10px; flex-wrap:wrap;
        padding:10px 12px;
        border-radius: 12px;
        border: 1px solid rgba(179,92,255,.18);
        background: rgba(20,11,43,.35);
      }
      .checkline label{
        flex-direction: row;
        align-items:center;
        gap:8px;
        margin:0;
        color: var(--text);
      }
      .checkline input[type="checkbox"]{width:16px; height:16px}
      .kbd{
        font-family: var(--mono);
        font-size: 11px;
        padding: 2px 6px;
        border-radius: 8px;
        border: 1px solid rgba(179,92,255,.18);
        background: rgba(20,11,43,.5);
        color: rgba(255,255,255,.86);
      }
    </style>
  </head>
  <body>
    <div class="wrap">
      <div class="topbar">
        <div class="brand">
          <div class="logo"></div>
          <div class="title">
            <h1>AI A+ 功能测试台</h1>
            <p>黑紫风格 · 按流程走完营销分析 → 视觉策划 → 任务执行（WebSocket 推送）</p>
          </div>
        </div>
        <div class="actions">
          <div class="pill" id="pillBase">BASE: /</div>
          <button class="btn secondary smallbtn" id="btnDebug">读取配置</button>
          <button class="btn secondary smallbtn" id="btnSaveSession">保存当前数据</button>
          <button class="btn smallbtn" id="btnOneClick">一键全流程</button>
        </div>
      </div>

      <div class="grid">
        <div class="card">
          <div class="hd">
            <div class="k">
              <h2>流程图</h2>
              <div class="sub">参考你提供的阶段 1/2/3</div>
            </div>
          </div>
          <div class="flow">
            <svg viewBox="0 0 720 480" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Flow">
              <defs>
                <linearGradient id="g1" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stop-color="#B35CFF" stop-opacity="0.38" />
                  <stop offset="1" stop-color="#6D43FF" stop-opacity="0.14" />
                </linearGradient>
                <linearGradient id="g2" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stop-color="#31E7C3" stop-opacity="0.20" />
                  <stop offset="1" stop-color="#B35CFF" stop-opacity="0.08" />
                </linearGradient>
              </defs>
              <rect x="18" y="18" width="684" height="444" rx="20" fill="rgba(15,10,31,.32)" stroke="rgba(179,92,255,.25)" />

              <rect x="44" y="50" width="632" height="112" rx="16" fill="url(#g1)" stroke="rgba(179,92,255,.45)" />
              <text x="62" y="78" fill="#E9E1FF" font-size="18" font-family="ui-sans-serif, system-ui" font-weight="700">阶段 1：营销分析</text>
              <text x="62" y="106" fill="#B7A9E8" font-size="14" font-family="ui-sans-serif, system-ui">输入：商品图 URL + 卖点</text>
              <text x="62" y="130" fill="#B7A9E8" font-size="14" font-family="ui-sans-serif, system-ui">输出：结构化营销分析 JSON（可编辑）</text>

              <rect x="44" y="188" width="632" height="170" rx="16" fill="url(#g2)" stroke="rgba(49,231,195,.38)" />
              <text x="62" y="216" fill="#E9E1FF" font-size="18" font-family="ui-sans-serif, system-ui" font-weight="700">阶段 2：视觉策划</text>
              <text x="62" y="244" fill="#B7A9E8" font-size="14" font-family="ui-sans-serif, system-ui">选择：版式 Agent（A+ / Secondary） · 比例 · 可选参考图</text>
              <text x="62" y="268" fill="#B7A9E8" font-size="14" font-family="ui-sans-serif, system-ui">输出：分组/版式 + 绘图 Prompt（JSON）</text>

              <rect x="44" y="382" width="632" height="60" rx="16" fill="rgba(109,67,255,.12)" stroke="rgba(109,67,255,.35)" />
              <text x="62" y="418" fill="#E9E1FF" font-size="18" font-family="ui-sans-serif, system-ui" font-weight="700">阶段 3：绘图执行（占位）</text>
              <text x="356" y="418" fill="#B7A9E8" font-size="14" font-family="ui-sans-serif, system-ui">导出 Prompt，接入 ComfyUI / SD</text>

              <path d="M 360 162 L 360 188" stroke="rgba(233,225,255,.35)" stroke-width="2" />
              <path d="M 360 358 L 360 382" stroke="rgba(233,225,255,.35)" stroke-width="2" />
              <circle cx="360" cy="175" r="5" fill="#B35CFF" />
              <circle cx="360" cy="370" r="5" fill="#6D43FF" />
            </svg>
          </div>
          <div class="status">
            <span class="tag"><span class="dot" id="dotCfg"></span>配置</span>
            <span class="tag"><span class="dot" id="dotMkt"></span>营销分析</span>
            <span class="tag"><span class="dot" id="dotS2"></span>视觉策划</span>
            <span class="tag"><span class="dot" id="dotS3"></span>绘图执行</span>
            <span class="tag"><span class="dot" id="dotTask"></span>任务</span>
          </div>
        </div>

        <div class="cols">
          <div class="card">
            <div class="hd">
              <div class="k">
                <h2>输入区</h2>
                <div class="sub">阶段 1 输入 + 阶段 2 运行参数</div>
              </div>
              <div style="display:flex; gap:10px; align-items:center">
                <button class="btn secondary smallbtn" id="btnLoadSample">填充示例</button>
                <button class="btn smallbtn" id="btnMarketing">1. 营销分析</button>
              </div>
            </div>
            <div class="bd">
              <div class="row">
                <label>商品图片 URL
                  <input id="inImageUrl" placeholder="https://..." />
                </label>
                <label>默认品牌色（可选）
                  <input id="inBrandColor" placeholder="#7C3AED 或 Purple" value="" />
                </label>
              </div>
              <div class="row" style="margin-top:10px">
                <label>阶段2(A+)：品牌色 brand_color（可选）
                  <input id="inBrandColorAPlus" placeholder="留空则使用默认品牌色" value="" />
                </label>
                <label>阶段2(Secondary)：品牌色 brand_color（可选）
                  <input id="inBrandColorSecondary" placeholder="留空则使用默认品牌色" value="" />
                </label>
              </div>
              <div class="row" style="margin-top:10px">
                <label>出图数量 count（阶段1/一键）
                  <select id="inCount">
                    <option value="1">1</option>
                    <option value="2">2</option>
                    <option value="3">3</option>
                    <option value="4" selected>4</option>
                  </select>
                </label>
                <label>阶段2：画面比例 aspect_ratio
                  <select id="inAspect">
                    <option>auto</option>
                    <option>1:1</option>
                    <option>2:3</option>
                    <option>3:2</option>
                    <option selected>3:4</option>
                    <option>4:3</option>
                    <option>4:5</option>
                    <option>5:4</option>
                    <option>9:16</option>
                    <option>16:9</option>
                    <option>21:9</option>
                  </select>
                </label>
              </div>
              <div class="row" style="margin-top:10px">
                <label>阶段2(A+)：出图数量 count
                  <select id="inCountAPlus">
                    <option value="" selected>（默认）</option>
                    <option value="1">1</option>
                    <option value="2">2</option>
                    <option value="3">3</option>
                    <option value="4">4</option>
                  </select>
                </label>
                <label>阶段2(A+)：画面比例 aspect_ratio
                  <select id="inAspectAPlus">
                    <option value="" selected>（默认）</option>
                    <option>auto</option>
                    <option>1:1</option>
                    <option>2:3</option>
                    <option>3:2</option>
                    <option>3:4</option>
                    <option>4:3</option>
                    <option>4:5</option>
                    <option>5:4</option>
                    <option>9:16</option>
                    <option>16:9</option>
                    <option>21:9</option>
                  </select>
                </label>
              </div>
              <div class="row" style="margin-top:10px">
                <label>生图(A+)：输出格式 output_format
                  <select id="inOutFmtAPlus">
                    <option value="" selected>（默认）</option>
                    <option value="png">png</option>
                    <option value="jpg">jpg</option>
                    <option value="jpeg">jpeg</option>
                  </select>
                </label>
                <label>生图(A+)：分辨率 resolution
                  <select id="inResAPlus">
                    <option value="" selected>（默认）</option>
                    <option value="1k">1k</option>
                    <option value="2k">2k</option>
                    <option value="4k">4k</option>
                  </select>
                </label>
              </div>
              <div class="row" style="margin-top:10px">
                <label>阶段2(Secondary)：出图数量 count
                  <select id="inCountSecondary">
                    <option value="" selected>（默认）</option>
                    <option value="1">1</option>
                    <option value="2">2</option>
                    <option value="3">3</option>
                    <option value="4">4</option>
                  </select>
                </label>
                <label>阶段2(Secondary)：画面比例 aspect_ratio
                  <select id="inAspectSecondary">
                    <option value="" selected>（默认）</option>
                    <option>auto</option>
                    <option>1:1</option>
                    <option>2:3</option>
                    <option>3:2</option>
                    <option>3:4</option>
                    <option>4:3</option>
                    <option>4:5</option>
                    <option>5:4</option>
                    <option>9:16</option>
                    <option>16:9</option>
                    <option>21:9</option>
                  </select>
                </label>
              </div>
              <div class="row" style="margin-top:10px">
                <label>生图(Secondary)：输出格式 output_format
                  <select id="inOutFmtSecondary">
                    <option value="" selected>（默认）</option>
                    <option value="png">png</option>
                    <option value="jpg">jpg</option>
                    <option value="jpeg">jpeg</option>
                  </select>
                </label>
                <label>生图(Secondary)：分辨率 resolution
                  <select id="inResSecondary">
                    <option value="" selected>（默认）</option>
                    <option value="1k">1k</option>
                    <option value="2k">2k</option>
                    <option value="4k">4k</option>
                  </select>
                </label>
              </div>
              <div class="row" style="margin-top:10px">
                <label>任务：输出格式 output_format
                  <select id="inOutFmt">
                    <option value="png">png</option>
                    <option value="jpg" selected>jpg</option>
                    <option value="jpeg">jpeg</option>
                  </select>
                </label>
                <label>任务：分辨率 resolution
                  <select id="inRes">
                    <option value="1k" selected>1k</option>
                    <option value="2k">2k</option>
                    <option value="4k">4k</option>
                  </select>
                </label>
              </div>
              <div class="checkline" style="margin-top:10px">
                <span class="mono" style="color:var(--muted)">任务：</span>
                <label><input type="checkbox" id="ckSerialGen" />按顺序生成（串行）</label>
              </div>
              <div class="row" style="margin-top:10px">
                <label>阶段2：模特图 URL（可选）
                  <input id="inModelUrl" placeholder="https://..." />
                </label>
                <label>阶段2：参考排版/参考图 URL（可选）
                  <input id="inReferUrl" placeholder="https://..." />
                </label>
              </div>
              <div style="margin-top:10px">
                <label>卖点 selling_points_raw（阶段1输入）
                  <textarea id="inSelling" placeholder="把商品卖点贴到这里（纯文本即可）"></textarea>
                </label>
              </div>

              <div class="hint">
                <div>快捷键：<span class="kbd">Ctrl</span> + <span class="kbd">Enter</span> 运行营销分析</div>
                <div>阶段 2 的输入 marketing_analysis 是“营销分析 JSON 字符串”，可直接用下方输出框编辑。</div>
              </div>

              <div id="msgInput"></div>
            </div>
          </div>

          <div class="card">
            <div class="hd">
              <div class="k">
                <h2>阶段 1 输出（可编辑）</h2>
                <div class="sub">marketing-analysis 返回结构化 JSON</div>
              </div>
              <div style="display:flex; gap:10px; align-items:center">
                <button class="btn secondary smallbtn" id="btnCopyMkt">复制</button>
                <button class="btn smallbtn" id="btnStage2">2. 视觉策划</button>
              </div>
            </div>
            <div class="bd">
              <label>marketing_analysis JSON
                <textarea id="outMarketing" placeholder="运行阶段 1 后会出现在这里，你也可以手动粘贴/修改"></textarea>
              </label>
              <div class="checkline" style="margin-top:10px">
                <span class="mono" style="color:var(--muted)">阶段2 flows：</span>
                <label><input type="checkbox" id="ckAPlus" checked />a_plus_image_agent</label>
                <label><input type="checkbox" id="ckSecondary" checked />secondary_image_agent</label>
              </div>
              <div id="msgStage1"></div>
            </div>
          </div>

          <div class="card">
            <div class="hd">
              <div class="k">
                <h2>阶段 2 输出</h2>
                <div class="sub">/stage2/run 返回分组与绘图 Prompt</div>
              </div>
              <div style="display:flex; gap:10px; align-items:center">
                <button class="btn secondary smallbtn" id="btnCopyS2">复制</button>
                <button class="btn smallbtn" id="btnGenOnly">直接生图</button>
                <button class="btn smallbtn" id="btnExportS3">3. 导出绘图 Payload</button>
              </div>
            </div>
            <div class="bd">
              <label>stage2 结果 JSON
                <textarea id="outStage2" placeholder="运行阶段 2 后会出现在这里"></textarea>
              </label>
              <div class="hint">
                <div>当前后端未直接对接 ComfyUI / SD。这里会把 prompts 整理成可复制的 Payload 供你粘贴到出图系统。</div>
              </div>
              <div id="msgStage2"></div>
            </div>
          </div>

          <div class="card">
            <div class="hd">
              <div class="k">
                <h2>阶段 3（占位）</h2>
                <div class="sub">导出 prompts/分组，便于对接出图服务</div>
              </div>
              <div style="display:flex; gap:10px; align-items:center">
                <button class="btn secondary smallbtn" id="btnCopyS3">复制</button>
              </div>
            </div>
            <div class="bd">
              <label>导出 Payload（可直接复制给 ComfyUI/SD 侧做适配）
                <textarea id="outStage3" placeholder="点击“3. 导出绘图 Payload”生成"></textarea>
              </label>
              <div id="msgStage3"></div>
            </div>
          </div>

          <div class="card">
            <div class="hd">
              <div class="k">
                <h2>组合接口测试（阶段二+阶段三）</h2>
                <div class="sub">一键完成视觉策划+图片生成</div>
              </div>
              <div style="display:flex; gap:10px; align-items:center">
                <button class="btn smallbtn" id="btnAPlusGenerate">A+图片代理生图</button>
                <button class="btn smallbtn" id="btnSecondaryGenerate">辅助图片代理生图</button>
              </div>
            </div>
            <div class="bd">
              <div class="row">
                <label>组合任务ID
                  <input id="outComboTaskId" placeholder="运行后自动填充" readonly />
                </label>
                <label>任务状态
                  <input id="outComboTaskStatus" placeholder="planning/generating/completed/..." readonly />
                </label>
              </div>
              <div style="margin-top:10px">
                <label>组合接口日志
                  <textarea id="outComboLog" placeholder="这里会显示组合接口的执行日志"></textarea>
                </label>
              </div>
              <div id="msgCombo"></div>
            </div>
          </div>

          <div class="card">
            <div class="hd">
              <div class="k">
                <h2>任务模式（异步 + WebSocket）</h2>
                <div class="sub">创建任务后通过 /ws/{task_id} 实时接收状态与单图结果</div>
              </div>
              <div style="display:flex; gap:10px; align-items:center">
                <button class="btn smallbtn" id="btnTaskStart">创建任务并连接 WS</button>
                <button class="btn secondary smallbtn" id="btnTaskStop">断开 WS</button>
              </div>
            </div>
            <div class="bd">
              <div class="row">
                <label>task_id
                  <input id="outTaskId" placeholder="运行后自动填充" readonly />
                </label>
                <label>task_status
                  <input id="outTaskStatus" placeholder="analyzing/planning/generating/..." readonly />
                </label>
              </div>
              <div style="margin-top:10px">
                <label>WebSocket 推送日志
                  <textarea id="outTaskLog" placeholder="这里会按时间追加推送事件（status / group）"></textarea>
                </label>
              </div>
              <div id="msgTask"></div>
            </div>
          </div>

        </div>
      </div>
    </div>

    <script>
      const $ = (id) => document.getElementById(id);
      const state = {
        base: "",
        debug: null,
        marketing: null,
        stage2: null,
        taskId: "",
        taskWs: null,
      };

      function setDot(id, level){
        const el = $(id);
        el.className = "dot" + (level ? (" " + level) : "");
      }

      function showMsg(containerId, kind, text){
        const el = $(containerId);
        if(!el) return;
        if(!text){
          el.innerHTML = "";
          return;
        }
        const cls = kind === "ok" ? "ok" : "err";
        el.innerHTML = '<div class="' + cls + '">' + escapeHtml(text) + '</div>';
      }

      function escapeHtml(s){
        return String(s)
          .replaceAll("&","&amp;")
          .replaceAll("<","&lt;")
          .replaceAll(">","&gt;")
          .replaceAll('"',"&quot;")
          .replaceAll("'","&#039;");
      }

      async function apiFetch(path, payload){
        const url = path;
        const init = payload === undefined
          ? { method: "GET" }
          : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) };
        const res = await fetch(url, init);
        const text = await res.text();
        let data = null;
        try { data = text ? JSON.parse(text) : null; } catch { data = text; }
        if(!res.ok){
          const msg = typeof data === "string" ? data : JSON.stringify(data, null, 2);
          throw new Error("HTTP " + res.status + " " + res.statusText + "\\n" + msg);
        }
        return data;
      }

      function buildMarketingRequest(){
        const image_url = $("inImageUrl").value.trim();
        const selling_points_raw = $("inSelling").value.trim();
        const brand_color = $("inBrandColor").value.trim() || null;
        const count = Number($("inCount").value);
        return { image_url, selling_points_raw, brand_color, count };
      }

      function buildStage2Payload(marketingAnalysisText){
        const image_url = $("inImageUrl").value.trim();
        const model_url = $("inModelUrl").value.trim() || null;
        const refer_url = $("inReferUrl").value.trim() || null;
        const aspect_ratio = $("inAspect").value.trim();
        const count = Number($("inCount").value);
        const brand_color = $("inBrandColor").value.trim() || null;
        return { image_url, aspect_ratio, marketing_analysis: marketingAnalysisText, count, model_url, refer_url, brand_color };
      }

      function buildStage2PayloadForFlow(marketingAnalysisText, flow){
        const base = buildStage2Payload(marketingAnalysisText);
        const aspect_ratio = flow === "a_plus_image_agent"
          ? ($("inAspectAPlus").value.trim() || base.aspect_ratio)
          : ($("inAspectSecondary").value.trim() || base.aspect_ratio);
        const countText = flow === "a_plus_image_agent"
          ? $("inCountAPlus").value
          : $("inCountSecondary").value;
        const count = countText ? Number(countText) : base.count;
        const brand_color = flow === "a_plus_image_agent"
          ? ($("inBrandColorAPlus").value.trim() || base.brand_color)
          : ($("inBrandColorSecondary").value.trim() || base.brand_color);
        return { ...base, aspect_ratio, count, brand_color };
      }

      function buildGenPlanForFlow(flow, prompts){
        const model_url = $("inModelUrl").value.trim() || null;
        const baseAspect = $("inAspect").value.trim();
        const baseOutFmt = $("inOutFmt").value;
        const baseRes = $("inRes").value;

        const aspect_ratio = flow === "a_plus_image_agent"
          ? ($("inAspectAPlus").value.trim() || baseAspect)
          : ($("inAspectSecondary").value.trim() || baseAspect);
        const output_format = flow === "a_plus_image_agent"
          ? ($("inOutFmtAPlus").value || baseOutFmt)
          : ($("inOutFmtSecondary").value || baseOutFmt);
        const resolution = flow === "a_plus_image_agent"
          ? ($("inResAPlus").value || baseRes)
          : ($("inResSecondary").value || baseRes);

        return { flow, prompts, aspect_ratio, model_url, output_format, resolution };
      }

      function getSelectedFlows(){
        const flows = [];
        if($("ckAPlus").checked) flows.push("a_plus_image_agent");
        if($("ckSecondary").checked) flows.push("secondary_image_agent");
        return flows;
      }

      function pretty(obj){
        return JSON.stringify(obj, null, 2);
      }

      function tryParseJson(text){
        try { return JSON.parse(text); } catch { return null; }
      }

      function copyText(text){
        if(!text) return;
        navigator.clipboard.writeText(text);
      }

      function downloadJson(obj, filename){
        const text = JSON.stringify(obj, null, 2);
        const blob = new Blob([text], { type: "application/json;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }

      async function doSaveSession(){
        showMsg("msgInput", "", "");
        try{
          const savedAt = new Date();
          const task_id = state.taskId || $("outTaskId").value.trim() || null;

          const marketingText = $("outMarketing").value.trim();
          const stage2Text = $("outStage2").value.trim();
          const stage3Text = $("outStage3").value.trim();
          const flows = getSelectedFlows();

          const input = {
            marketing_request: buildMarketingRequest(),
            stage2_payload_by_flow: marketingText ? (() => {
              const m = {};
              for(const f of flows){
                m[f] = buildStage2PayloadForFlow(marketingText, f);
              }
              return m;
            })() : null,
            stage2_flows: flows,
            task_request: buildTaskRequest()
          };

          const output = {
            stage1_marketing_analysis_text: marketingText || "",
            stage1_marketing_analysis_json: tryParseJson(marketingText),
            stage2_result_text: stage2Text || "",
            stage2_result_json: tryParseJson(stage2Text),
            stage3_export_text: stage3Text || "",
            stage3_export_json: tryParseJson(stage3Text)
          };

          const runtime = {
            debug_config: state.debug || null,
            task_id: task_id,
            task_status: $("outTaskStatus").value.trim() || null,
            task_log: $("outTaskLog").value || ""
          };

          if(task_id){
            try{
              runtime.task_execution = await apiFetch("/task/" + encodeURIComponent(task_id));
            }catch{
              runtime.task_execution = null;
            }
          }

          const snapshot = {
            meta: {
              saved_at: savedAt.toISOString(),
              source: "ai-a-plus-backend-ui"
            },
            input: input,
            output: output,
            runtime: runtime
          };

          const stamp = savedAt.toISOString().replaceAll(":","-").replaceAll(".","-");
          downloadJson(snapshot, "a_plus_session_" + stamp + ".json");
          showMsg("msgInput", "ok", "已保存当前数据（已下载 JSON）。");
        }catch(e){
          showMsg("msgInput", "err", "保存失败：" + String(e.message || e));
        }
      }

      function fillSample(){
        $("inImageUrl").value = "https://lasen.oss-cn-shenzhen.aliyuncs.com/creation-platform/creation-platform-%E7%94%B7%E5%A3%AB%E8%93%9D%E8%89%B2%E8%A1%AC%E8%A1%AB%E7%9F%AD%E8%A2%96-1770623279453.jpg";
        $("inBrandColor").value = "";
        $("inCount").value = "4";
        $("inAspect").value = "3:4";
        $("inOutFmt").value = "jpg";
        $("inRes").value = "1k";
        $("inSelling").value = "冰感透气\\n弹力舒适\\n条纹肌理显瘦\\n通勤与休闲两用\\n不易起球";
        showMsg("msgInput","ok","已填充示例输入。");
      }

      function appendTaskLog(line){
        const el = $("outTaskLog");
        const next = (el.value ? (el.value + "\\n") : "") + line;
        el.value = next;
        el.scrollTop = el.scrollHeight;
      }

      function disconnectTaskWs(){
        if(state.taskWs){
          try{ state.taskWs.close(); }catch{}
        }
        state.taskWs = null;
      }

      function connectTaskWs(taskId){
        disconnectTaskWs();
        const proto = location.protocol === "https:" ? "wss" : "ws";
        const url = proto + "://" + location.host + "/ws/" + encodeURIComponent(taskId);
        const ws = new WebSocket(url);
        state.taskWs = ws;
        appendTaskLog("[ws] connecting " + url);
        ws.onopen = () => appendTaskLog("[ws] open");
        ws.onclose = () => appendTaskLog("[ws] close");
        ws.onerror = () => appendTaskLog("[ws] error");
        ws.onmessage = (ev) => {
          const t = new Date().toLocaleTimeString();
          let obj = null;
          try { obj = JSON.parse(ev.data); } catch { obj = { raw: String(ev.data) }; }
          if(obj && obj.status){
            $("outTaskStatus").value = obj.status;
          }
          const line = "[" + t + "] " + (typeof obj === "string" ? obj : JSON.stringify(obj));
          appendTaskLog(line);
        };
      }

      function buildTaskRequest(){
        const image_url = $("inImageUrl").value.trim();
        const selling_points_raw = $("inSelling").value.trim();
        const brand_color = $("inBrandColor").value.trim() || null;
        const count = Number($("inCount").value);
        const aspect_ratio = $("inAspect").value.trim();
        const model_url = $("inModelUrl").value.trim() || null;
        const output_format = $("inOutFmt").value;
        const resolution = $("inRes").value;
        const max_concurrency = $("ckSerialGen").checked ? 1 : null;
        return { image_url, selling_points_raw, brand_color, count, aspect_ratio, model_url, output_format, resolution, max_concurrency };
      }

      async function doTaskStart(){
        showMsg("msgTask", "", "");
        setDot("dotTask", "warn");
        $("outTaskLog").value = "";
        try{
          const req = buildTaskRequest();
          if(!req.image_url) throw new Error("image_url 不能为空");
          if(!req.selling_points_raw) throw new Error("selling_points_raw 不能为空");
          const data = await apiFetch("/generate-a-plus-task", req);
          state.taskId = data.task_id;
          $("outTaskId").value = data.task_id;
          $("outTaskStatus").value = data.status || "";
          connectTaskWs(data.task_id);
          setDot("dotTask", "good");
          showMsg("msgTask", "ok", "任务已创建：" + data.task_id);
        }catch(e){
          setDot("dotTask", "bad");
          showMsg("msgTask", "err", String(e.message || e));
        }
      }

      async function doDebug(){
        showMsg("msgInput", "", "");
        try{
          const data = await apiFetch("/debug-config");
          state.debug = data;
          setDot("dotCfg", "good");
          $("pillBase").textContent = "BASE: /   MODEL: " + (data.openai_model || "-");
          showMsg("msgInput", "ok", pretty(data));
        }catch(e){
          setDot("dotCfg", "bad");
          showMsg("msgInput", "err", String(e.message || e));
        }
      }

      async function doMarketing(){
        showMsg("msgStage1", "", "");
        setDot("dotMkt", "warn");
        try{
          const req = buildMarketingRequest();
          if(!req.image_url) throw new Error("image_url 不能为空");
          if(!req.selling_points_raw) throw new Error("selling_points_raw 不能为空");
          const data = await apiFetch("/marketing-analysis", req);
          state.marketing = data;
          $("outMarketing").value = pretty(data);
          setDot("dotMkt", "good");
          showMsg("msgStage1", "ok", "阶段1成功：营销分析已生成（可编辑）。");
        }catch(e){
          setDot("dotMkt", "bad");
          showMsg("msgStage1", "err", String(e.message || e));
        }
      }

      async function doStage2(){
        showMsg("msgStage2", "", "");
        setDot("dotS2", "warn");
        try{
          const marketingText = $("outMarketing").value.trim();
          if(!marketingText) throw new Error("marketing_analysis 不能为空（先运行阶段1或手动粘贴）");
          const parsed = tryParseJson(marketingText);
          if(!parsed) throw new Error("marketing_analysis 不是合法 JSON（请修正后再运行阶段2）");
          const flows = getSelectedFlows();
          if(!flows.length) throw new Error("至少选择一个 flow");
          const payload_by_flow = {};
          for(const f of flows){
            const p = buildStage2PayloadForFlow(marketingText, f);
            if(!p.image_url) throw new Error("image_url 不能为空");
            if(!p.aspect_ratio) throw new Error("aspect_ratio 不能为空");
            payload_by_flow[f] = p;
          }
          const data = await apiFetch("/stage2/run", { flows, payload_by_flow });
          state.stage2 = data;
          $("outStage2").value = pretty(data);
          setDot("dotS2", "good");
          showMsg("msgStage2", "ok", "阶段2成功：已生成分组与绘图 Prompt。");
        }catch(e){
          setDot("dotS2", "bad");
          showMsg("msgStage2", "err", String(e.message || e));
        }
      }

      async function doOneClick(){
        showMsg("msgInput", "", "");
        setDot("dotMkt", "warn");
        setDot("dotS2", "warn");
        try{
          const req = buildMarketingRequest();
          if(!req.image_url) throw new Error("image_url 不能为空");
          if(!req.selling_points_raw) throw new Error("selling_points_raw 不能为空");
          const data = await apiFetch("/generate-a-plus", req);
          state.marketing = data.marketing_analysis || null;
          $("outMarketing").value = state.marketing ? pretty(state.marketing) : "";
          $("outStage2").value = pretty(data);
          setDot("dotMkt", "good");
          setDot("dotS2", "good");
          showMsg("msgInput", "ok", "一键全流程成功：已输出 marketing_analysis 与 image_plan。");
        }catch(e){
          setDot("dotMkt", "bad");
          setDot("dotS2", "bad");
          showMsg("msgInput", "err", String(e.message || e));
        }
      }

      async function doGenerateOnly(){
        showMsg("msgTask", "", "");
        setDot("dotTask", "warn");
        $("outTaskLog").value = "";
        try{
          const txt = $("outStage2").value.trim();
          if(!txt) throw new Error("阶段2输出为空");
          const data = tryParseJson(txt);
          if(!data) throw new Error("阶段2输出不是合法 JSON");

          const results = (data.results || {});
          const plans = [];
          for(const k of Object.keys(results)){
            const v = results[k];
            if(v && v.groups && Array.isArray(v.groups)){
              const prompts = [];
              for(const g of v.groups){
                if(g.drawing_prompt) prompts.push(g.drawing_prompt);
              }
              if(prompts.length) plans.push(buildGenPlanForFlow(k, prompts));
            }
          }
          if(plans.length === 0) throw new Error("未找到任何 drawing_prompt");

          const req = buildTaskRequest();
          const payload = {
            plans: plans,
            image_url: req.image_url,
            aspect_ratio: req.aspect_ratio,
            model_url: req.model_url,
            output_format: req.output_format,
            resolution: req.resolution,
            max_concurrency: req.max_concurrency
          };

          if(!payload.image_url) throw new Error("image_url 不能为空");

          const resData = await apiFetch("/generate-only", payload);
          state.taskId = resData.task_id;
          $("outTaskId").value = resData.task_id;
          $("outTaskStatus").value = resData.status || "";
          connectTaskWs(resData.task_id);
          setDot("dotTask", "good");
          showMsg("msgTask", "ok", "生成任务已创建：" + resData.task_id);
        }catch(e){
          setDot("dotTask", "bad");
          showMsg("msgTask", "err", String(e.message || e));
        }
      }

      function exportStage3(){
        showMsg("msgStage3", "", "");
        setDot("dotS3", "warn");
        try{
          const txt = $("outStage2").value.trim();
          if(!txt) throw new Error("阶段2输出为空");
          const data = tryParseJson(txt);
          if(!data) throw new Error("阶段2输出不是合法 JSON");

          const results = (data.results || {});
          const payloads = [];
          for(const k of Object.keys(results)){
            const v = results[k];
            if(v && v.groups && Array.isArray(v.groups)){
              const prompts = v.groups.map(g => g.drawing_prompt).filter(Boolean);
              const gen = buildGenPlanForFlow(k, prompts);
              payloads.push({
                flow: k,
                count: v.count,
                aspect_ratio: gen.aspect_ratio,
                output_format: gen.output_format,
                resolution: gen.resolution,
                groups: v.groups.map(g => ({
                  group: g.group,
                  theme: g.theme,
                  layout_type: g.layout_type,
                  drawing_prompt: g.drawing_prompt
                }))
              });
            }
          }
          const out = {
            meta: {
              purpose: "image_generation_payload",
              source: "ai-a-plus-backend",
              image_url: $("inImageUrl").value.trim() || "",
              aspect_ratio: $("inAspect").value.trim() || "",
              brand_color: $("inBrandColor").value.trim() || ""
            },
            plans: payloads
          };
          $("outStage3").value = pretty(out);
          setDot("dotS3", "good");
          showMsg("msgStage3", "ok", "已导出绘图 Payload（占位）。");
        }catch(e){
          setDot("dotS3", "bad");
          showMsg("msgStage3", "err", String(e.message || e));
        }
      }

      async function doAPlusGenerate(){
        showMsg("msgCombo", "", "");
        setDot("dotTask", "warn");
        $("outComboLog").value = "";
        try{
          const marketingText = $("outMarketing").value.trim();
          if(!marketingText) throw new Error("阶段1输出为空，请先运行营销分析");
          
          const req = buildTaskRequest();
          if(!req.image_url) throw new Error("image_url 不能为空");
          
          const payload = {
            image_url: req.image_url,
            marketing_analysis: marketingText,
            aspect_ratio: req.aspect_ratio,
            count: req.count,
            brand_color: req.brand_color,
            model_url: req.model_url,
            output_format: req.output_format,
            resolution: req.resolution,
            max_concurrency: req.max_concurrency
          };
          
          const resData = await apiFetch("/a-plus-image-agent-generate", payload);
          state.taskId = resData.task_id;
          $("outComboTaskId").value = resData.task_id;
          $("outComboTaskStatus").value = resData.status || "";
          
          $("outComboLog").value = `任务创建成功：${resData.task_id}\n状态：${resData.status}\n营销分析已验证：${resData.marketing_analysis ? '是' : '否'}`;
          
          connectTaskWs(resData.task_id);
          setDot("dotTask", "good");
          showMsg("msgCombo", "ok", "A+图片代理组合任务已创建：" + resData.task_id);
        }catch(e){
          setDot("dotTask", "bad");
          showMsg("msgCombo", "err", String(e.message || e));
        }
      }

      async function doSecondaryGenerate(){
        showMsg("msgCombo", "", "");
        setDot("dotTask", "warn");
        $("outComboLog").value = "";
        try{
          const marketingText = $("outMarketing").value.trim();
          if(!marketingText) throw new Error("阶段1输出为空，请先运行营销分析");
          
          const req = buildTaskRequest();
          if(!req.image_url) throw new Error("image_url 不能为空");
          
          const payload = {
            image_url: req.image_url,
            marketing_analysis: marketingText,
            aspect_ratio: req.aspect_ratio,
            count: req.count,
            brand_color: req.brand_color,
            model_url: req.model_url,
            output_format: req.output_format,
            resolution: req.resolution,
            max_concurrency: req.max_concurrency
          };
          
          const resData = await apiFetch("/secondary-image-agent-generate", payload);
          state.taskId = resData.task_id;
          $("outComboTaskId").value = resData.task_id;
          $("outComboTaskStatus").value = resData.status || "";
          
          $("outComboLog").value = `任务创建成功：${resData.task_id}\n状态：${resData.status}\n营销分析已验证：${resData.marketing_analysis ? '是' : '否'}`;
          
          connectTaskWs(resData.task_id);
          setDot("dotTask", "good");
          showMsg("msgCombo", "ok", "辅助图片代理组合任务已创建：" + resData.task_id);
        }catch(e){
          setDot("dotTask", "bad");
          showMsg("msgCombo", "err", String(e.message || e));
        }
      }

      $("btnLoadSample").addEventListener("click", fillSample);
      $("btnDebug").addEventListener("click", doDebug);
      $("btnSaveSession").addEventListener("click", doSaveSession);
      $("btnMarketing").addEventListener("click", doMarketing);
      $("btnStage2").addEventListener("click", doStage2);
      $("btnOneClick").addEventListener("click", doOneClick);
      $("btnGenOnly").addEventListener("click", doGenerateOnly);
      $("btnExportS3").addEventListener("click", exportStage3);
      $("btnTaskStart").addEventListener("click", doTaskStart);
      $("btnTaskStop").addEventListener("click", () => { disconnectTaskWs(); showMsg("msgTask","ok","已断开 WebSocket"); });
      $("btnAPlusGenerate").addEventListener("click", doAPlusGenerate);
      $("btnSecondaryGenerate").addEventListener("click", doSecondaryGenerate);

      $("btnCopyMkt").addEventListener("click", () => copyText($("outMarketing").value));
      $("btnCopyS2").addEventListener("click", () => copyText($("outStage2").value));
      $("btnCopyS3").addEventListener("click", () => copyText($("outStage3").value));

      document.addEventListener("keydown", (e) => {
        if((e.ctrlKey || e.metaKey) && e.key === "Enter"){
          doMarketing();
        }
      });

      setDot("dotCfg", "");
      setDot("dotMkt", "");
      setDot("dotS2", "");
      setDot("dotS3", "");
      setDot("dotTask", "");

      doDebug();
    </script>
  </body>
</html>
"""


@app.get("/ui", response_class=HTMLResponse)
async def ui() -> HTMLResponse:
    return HTMLResponse(_TEST_UI_HTML)


@app.get("/debug-config")
async def debug_config() -> dict:
    api_key = os.getenv("OPENAI_API_KEY", "")
    base_url = os.getenv("OPENAI_BASE_URL", "")
    model = os.getenv("OPENAI_MODEL", "")
    force_json = os.getenv("OPENAI_FORCE_JSON", "")
    return {
        "openai_api_key_present": bool(api_key.strip()),
        "openai_api_key_tail": api_key.strip()[-6:] if api_key.strip() else "",
        "openai_base_url": base_url.strip(),
        "openai_model": model.strip(),
        "openai_force_json": force_json.strip(),
        "dotenv_file_present": _ENV_PATH.exists(),
        "dotenv_openai_api_key_present": bool((_env_values.get("OPENAI_API_KEY") or "").strip()),
        "dotenv_openai_base_url": str(_env_values.get("OPENAI_BASE_URL") or "").strip(),
        "dotenv_openai_model": str(_env_values.get("OPENAI_MODEL") or "").strip(),
        "dotenv_openai_force_json": str(_env_values.get("OPENAI_FORCE_JSON") or "").strip(),
    }


@app.exception_handler(RequestValidationError)
async def _handle_request_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    missing_fields: list[str] = []
    field_errors: list[dict[str, str]] = []

    for e in errors:
        loc = e.get("loc") or ()
        parts = [str(x) for x in loc if str(x) not in {"body", "query", "path", "header"}]
        field = ".".join(parts) if parts else "body"
        err_type = str(e.get("type") or "")
        msg = str(e.get("msg") or "")
        if err_type == "missing":
            missing_fields.append(field)
        field_errors.append({"field": field, "type": err_type, "message": msg})

    missing_fields = sorted(set(missing_fields))
    field_errors = sorted(field_errors, key=lambda x: (x["field"], x["type"], x["message"]))

    return JSONResponse(
        status_code=422,
        content={
            "error": "INVALID_INPUT",
            "message": "REQUEST_VALIDATION_FAILED",
            "missing_fields": missing_fields,
            "field_errors": field_errors,
        },
    )


@app.exception_handler(PromptLoadError)
async def _handle_prompt_error(_: Request, exc: PromptLoadError) -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": "PROMPT_LOAD_ERROR", "message": str(exc)})


@app.exception_handler(LLMError)
async def _handle_llm_error(_: Request, exc: LLMError) -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": "LLM_ERROR", "message": str(exc)})


@app.exception_handler(AgentOutputParseError)
async def _handle_agent_parse_error(_: Request, exc: AgentOutputParseError) -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": "AGENT_OUTPUT_PARSE_ERROR", "message": str(exc)})


@app.exception_handler(Exception)
async def _handle_unknown_error(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": "INTERNAL_ERROR", "message": str(exc)})


@app.post("/generate-a-plus", response_model=GenerateAPlusResponse)
async def generate_a_plus(req: GenerateAPlusRequest) -> GenerateAPlusResponse:
    return run_generate_a_plus(req)


@app.post("/marketing-analysis", response_model=MarketingAgentOutput)
async def marketing_analysis(req: MarketingClothingAnalysisRequest) -> MarketingAgentOutput:
    return run_marketing_clothing_analysis(req)


def _validate_marketing_analysis_text(marketing_analysis: str) -> str:
    try:
        obj = json.loads(marketing_analysis)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"marketing_analysis 不是合法 JSON: {exc}") from exc

    try:
        validated = MarketingAgentOutput.model_validate(obj)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"marketing_analysis 结构不符合约定: {exc}") from exc

    return json.dumps(validated.model_dump(mode="json"), ensure_ascii=False)


@app.post("/a-plus-image-agent", response_model=VisualPlanOutput)
async def a_plus_image_agent(req: APlusImageAgentRequest) -> VisualPlanOutput:
    canonical = _validate_marketing_analysis_text(req.marketing_analysis)
    req2 = req.model_copy(update={"marketing_analysis": canonical})
    return run_a_plus_image_agent(req2)


@app.post("/secondary-image-agent", response_model=SecondaryVisualPlanOutput)
async def secondary_image_agent(req: SecondaryImageAgentRequest) -> SecondaryVisualPlanOutput:
    canonical = _validate_marketing_analysis_text(req.marketing_analysis)
    req2 = req.model_copy(update={"marketing_analysis": canonical})
    out = run_secondary_image_agent(req2)
    return SecondaryVisualPlanOutput.model_validate(out.model_dump())


@app.post("/stage2/run", response_model=Stage2RunResponse)
async def stage2_run(req: Stage2RunRequest) -> Stage2RunResponse:
    payload_by_flow: dict[str, Stage2BaseInput] = {}
    if req.payload_by_flow:
        for k, v in req.payload_by_flow.items():
            canonical = _validate_marketing_analysis_text(v.marketing_analysis)
            payload_by_flow[str(k)] = v.model_copy(update={"marketing_analysis": canonical})
    if req.payload is not None:
        canonical = _validate_marketing_analysis_text(req.payload.marketing_analysis)
        payload_by_flow = {flow: req.payload.model_copy(update={"marketing_analysis": canonical}) for flow in req.flows}

    async def _run_one(flow: str) -> tuple[str, VisualPlanOutput | Stage2RunError]:
        payload = payload_by_flow.get(flow)
        if payload is None:
            return flow, Stage2RunError(error="MISSING_PAYLOAD", message=f"missing payload for flow: {flow}")
        try:
            if flow == "a_plus_image_agent":
                return flow, await asyncio.to_thread(
                    run_a_plus_image_agent,
                    APlusImageAgentRequest.model_validate(payload.model_dump()),
                )
            if flow == "secondary_image_agent":
                return flow, await asyncio.to_thread(
                    run_secondary_image_agent,
                    SecondaryImageAgentRequest.model_validate(payload.model_dump()),
                )
            return flow, Stage2RunError(error="UNKNOWN_FLOW", message=f"unknown flow: {flow}")
        except (PromptLoadError, LLMError, AgentOutputParseError) as exc:
            return flow, Stage2RunError(error=exc.__class__.__name__, message=str(exc))
        except Exception as exc:
            return flow, Stage2RunError(error="INTERNAL_ERROR", message=str(exc))

    pairs = await asyncio.gather(*[_run_one(flow) for flow in req.flows])
    results: dict[str, VisualPlanOutput | Stage2RunError] = {k: v for k, v in pairs}

    return Stage2RunResponse(results=results)


@app.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str) -> None:
    await ws_manager.connect(task_id, websocket)
    from services.orchestrator import TASK_POOL

    task = TASK_POOL.get(task_id)
    if task:
        await ws_manager.send_update(task_id, task.model_dump(mode="json"))
    try:
        while True:
            await asyncio.sleep(10)
    except WebSocketDisconnect:
        ws_manager.disconnect(task_id)

@app.get("/")
def root():
    return {
        "service": "AI A+ Backend",
        "status": "running"
    }


app.include_router(task_router)
