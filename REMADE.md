# AI A+ 图智能创作后端服务（MVP）

## 安装

```bash
cd a_plus_ai_backend
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 配置

在 `a_plus_ai_backend/` 目录下复制环境变量文件：

```bash
copy .env.example .env
```

编辑 `.env`，填写你的 Key（以及可选的兼容接口 Base URL）：

- `OPENAI_API_KEY` 必填
- `OPENAI_MODEL` 可选（默认 `gpt-4o-mini`）
- `OPENAI_BASE_URL` 可选（OpenAI 兼容接口时使用）
- `OPENAI_FORCE_JSON` 可选（默认 `1`，尝试在调用层强制 JSON 输出；兼容接口不支持会自动降级）

## 启动

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## API 测试（curl）

```bash
curl -X POST "http://127.0.0.1:8000/generate-a-plus" ^
  -H "Content-Type: application/json" ^
  -d "{\"image_url\":\"https://example.com/product.jpg\",\"selling_points_raw\":\"防风 保暖 工装风\",\"brand_color\":\"#1F2937\",\"count\":4}"
```

返回示例结构：

```json
{
  "marketing_analysis": {
    "product_name": "...",
    "target_audience": "...",
    "core_selling_points": [{"title": "...", "description": "..."}],
    "basic_profile": {"material": "...", "glossiness": "...", "silhouette": "..."},
    "craft_details": {"cut_structure": "...", "stitching": "...", "hardware": "...", "special_design": "..."},
    "functionality": {"breathability": "...", "elasticity": "...", "durability": "...", "seasonal_fit": "..."},
    "styling": {
      "best_scenes": "...",
      "style_keywords": "...",
      "outfit_suggestions": {"bottoms": "...", "shoes_accessories": "..."}
    }
  },
  "image_plan": [
    {
      "index": 1,
      "title": "...",
      "purpose": "...",
      "composition": "...",
      "copywriting": "...",
      "color_palette": ["#1F2937"],
      "notes": []
    }
  ]
}
```
