# AI A+ Backend API 文档

## 🚀 基础信息
- **Base URL**: `http://localhost:8000`
- **Content-Type**: `application/json`
- **编码**: UTF-8

## 📋 接口概览

| 接口 | 方法 | 路径 | 描述 |
|------|------|------|------|
| 1 | GET | `/` | 健康检查 |
| 2 | GET | `/ui` | 前端测试界面 |
| 3 | GET | `/debug-config` | 调试配置信息 |
| 4 | POST | `/generate-a-plus` | 生成A+营销方案 |
| 5 | POST | `/marketing-analysis` | 营销分析 |
| 6 | POST | `/a-plus-image-agent` | A+图片代理 |
| 7 | POST | `/secondary-image-agent` | 二级图片代理 |
| 8 | POST | `/stage2/run` | 运行第二阶段 |
| 9 | GET | `/ws/{task_id}` | WebSocket连接 |

---

## 🔍 详细接口文档

### 1. 健康检查
**GET** `/`

#### 请求参数
无

#### 成功响应 (200)
```json
{
  "service": "AI A+ Backend",
  "status": "running"
}
```

#### 失败响应
无

---

### 2. 前端测试界面
**GET** `/ui`

#### 请求参数
无

#### 成功响应 (200)
返回HTML页面

#### 失败响应
无

---

### 3. 调试配置信息
**GET** `/debug-config`

#### 请求参数
无

#### 成功响应 (200)
```json
{
  "env": {
    "LLM_API_KEY": "***",
    "LLM_BASE_URL": "https://api.openai.com/v1",
    "LLM_MODEL": "gpt-4o",
    "KIE_API_KEY": "***",
    "KIE_BASE_URL": "https://kie.example.com",
    "IMAGE_GEN_MAX_CONCURRENCY": "3"
  }
}
```

---

### 4. 生成A+营销方案
**POST** `/generate-a-plus`

#### 请求参数
```json
{
  "image_url": "https://example.com/product.jpg",
  "selling_points_raw": "产品卖点描述",
  "count": 6,
  "brand_color": "#FF6B35"
}
```

#### 参数说明
| 参数 | 类型 | 必需 | 描述 |
|------|------|------|------|
| image_url | string | 是 | 产品图片URL |
| selling_points_raw | string | 是 | 产品卖点描述 |
| count | integer | 否 | 生成图片数量 (1-12, 默认6) |
| brand_color | string | 否 | 品牌颜色 (默认白色) |

#### 成功响应 (200)
```json
{
  "marketing_analysis": {
    "product_name": "产品名称",
    "target_audience": "目标受众描述",
    "core_selling_points": [
      {
        "title": "卖点标题",
        "description": "卖点描述"
      }
    ],
    "basic_profile": {
      "material": "材质描述",
      "glossiness": "光泽感描述",
      "silhouette": "版型描述"
    },
    "craft_details": {
      "cut_structure": "剪裁结构",
      "stitching": "走线工艺",
      "hardware": "五金配件",
      "special_design": "特殊设计"
    },
    "functionality": {
      "breathability": "透气性",
      "elasticity": "弹性",
      "durability": "耐用性",
      "seasonal_fit": "季节适配"
    },
    "styling": {
      "best_scenes": "最佳场景1",
      "style_keywords": "风格关键词1",
      "outfit_suggestions": {
        "bottoms": "下装建议",
        "shoes_accessories": "鞋履配饰建议"
      }
    }
  },
  "image_plan": [
    {
      "index": 1,
      "title": "图片标题",
      "purpose": "图片用途",
      "composition": "构图描述",
      "copywriting": "文案内容",
      "color_palette": ["#FF6B35", "#FFFFFF"],
      "notes": ["注意事项1", "注意事项2"]
    }
  ]
}
```

#### 失败响应
```json
{
  "error": "LLM_ERROR",
  "message": "LLM 调用失败: 具体错误信息"
}
```

```json
{
  "error": "IMAGE_GENERATION_ERROR",
  "message": "图片生成失败: 具体错误信息"
}
```

---

### 5. 营销分析
**POST** `/marketing-analysis`

#### 请求参数
```json
{
  "image_url": "https://example.com/product.jpg",
  "selling_points_raw": "产品卖点描述"
}
```

#### 参数说明
| 参数 | 类型 | 必需 | 描述 |
|------|------|------|------|
| image_url | string | 是 | 产品图片URL |
| selling_points_raw | string | 是 | 产品卖点描述 |

#### 成功响应 (200)
```json
{
  "product_name": "产品名称",
  "target_audience": "目标受众描述",
  "core_selling_points": [
    {
      "title": "卖点标题",
      "description": "卖点描述"
    }
  ],
  "basic_profile": {
    "material": "材质描述",
    "glossiness": "光泽感描述",
    "silhouette": "版型描述"
  },
  "craft_details": {
    "cut_structure": "剪裁结构",
    "stitching": "走线工艺",
    "hardware": "五金配件",
    "special_design": "特殊设计"
  },
  "functionality": {
    "breathability": "透气性",
    "elasticity": "弹性",
    "durability": "耐用性",
    "seasonal_fit": "季节适配"
  },
  "styling": {
    "best_scenes": "最佳场景1",
    "style_keywords": "风格关键词1",
    "outfit_suggestions": {
      "bottoms": "下装建议",
      "shoes_accessories": "鞋履配饰建议"
    }
  }
}
```

#### 失败响应
```json
{
  "error": "LLM_ERROR",
  "message": "LLM 调用失败: 具体错误信息"
}
```

---

### 6. A+图片代理
**POST** `/a-plus-image-agent`

#### 请求参数
```json
{
  "image_url": "https://example.com/product.jpg",
  "brand_color": "#FF6B35",
  "count": 6,
  "marketing_analysis": {
    // 完整的营销分析结果
  },
  "marketing_summary": "营销总结文本"
}
```

#### 参数说明
| 参数 | 类型 | 必需 | 描述 |
|------|------|------|------|
| image_url | string | 是 | 产品图片URL |
| brand_color | string | 否 | 品牌颜色 (默认白色) |
| count | integer | 否 | 生成图片数量 (1-12, 默认6) |
| marketing_analysis | object | 是 | 营销分析结果 |
| marketing_summary | string | 是 | 营销总结 (1-4000字符) |

#### 成功响应 (200)
```json
{
  "drafts": [
    {
      "index": 1,
      "title": "图片标题",
      "scene_description": "场景描述",
      "key_elements": ["元素1", "元素2"],
      "text_overlay": "文字覆盖",
      "color_palette": ["#FF6B35", "#FFFFFF"],
      "negative_constraints": ["不要元素1", "不要元素2"]
    }
  ]
}
```

---

### 7. 二级图片代理
**POST** `/secondary-image-agent`

#### 请求参数
```json
{
  "brand_color": "#FF6B35",
  "count": 6,
  "marketing_analysis": {
    // 完整的营销分析结果
  },
  "marketing_summary": "营销总结文本",
  "drafts": [
    {
      // 图片草稿信息
    }
  ]
}
```

#### 成功响应 (200)
```json
{
  "image_plan": [
    {
      "index": 1,
      "title": "图片标题",
      "purpose": "图片用途",
      "composition": "构图描述",
      "copywriting": "文案内容",
      "color_palette": ["#FF6B35", "#FFFFFF"],
      "notes": ["注意事项1", "注意事项2"]
    }
  ]
}
```

---

### 8. 运行第二阶段
**POST** `/stage2/run`

#### 请求参数
```json
{
  "user_id": "user123",
  "flows": ["flow1", "flow2"],
  "payload": {
    // 基础输入参数
  },
  "payload_by_flow": {
    "flow1": {
      // flow1专用参数
    }
  }
}
```

#### 参数说明
| 参数 | 类型 | 必需 | 描述 |
|------|------|------|------|
| user_id | string | 是 | 用户ID (1-200字符) |
| flows | array | 是 | 流程列表 |
| payload | object | 否 | 基础输入参数 |
| payload_by_flow | object | 否 | 按流程的输入参数 |

#### 成功响应 (200)
```json
{
  "results": {
    "flow1": {
      "user_id": "user123",
      "count": 6,
      "brand_color": "#FF6B35",
      "groups": [
        {
          "group_id": "group1",
          "title": "组图标题",
          "images": [
            {
              "image_url": "https://example.com/image1.jpg",
              "prompt": "生成提示",
              "style": "风格描述"
            }
          ]
        }
      ]
    },
    "flow2": {
      "error": "STAGE2_ERROR",
      "message": "第二阶段处理失败"
    }
  }
}
```

---

### 9. WebSocket连接
**GET** `/ws/{task_id}`

#### 请求参数
- `task_id`: 任务ID (路径参数)

#### 成功响应
WebSocket连接建立，接收实时状态更新

#### 消息格式
```json
{
  "task_id": "task123",
  "status": "RUNNING",
  "progress": 50,
  "message": "正在处理中..."
}
```

---

## ⚠️ 通用错误码

### 400 Bad Request
```json
{
  "error": "VALIDATION_ERROR",
  "message": "请求参数验证失败: 具体错误信息"
}
```

### 422 Unprocessable Entity
```json
{
  "error": "UNPROCESSABLE_ENTITY",
  "message": "请求体格式错误: 具体错误信息"
}
```

### 500 Internal Server Error
```json
{
  "error": "INTERNAL_ERROR",
  "message": "服务器内部错误: 具体错误信息"
}
```

### 503 Service Unavailable
```json
{
  "error": "SERVICE_UNAVAILABLE",
  "message": "LLM服务不可用"
}
```

---

## 📞 技术支持
- **服务器地址**: http://localhost:8000
- **文档版本**: v1.0.0
- **更新时间**: 2025年3月