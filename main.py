# 问题根因 ：DeepSeek模型提取的起点/终点参数格式不符合高德API要求，而非API密钥问题。

from fastapi import FastAPI, Body, Response
from mcp_amap import AMapTool
import requests
import json
import os
import uvicorn
from dotenv import load_dotenv
import logging

# 配置详细日志
logging.basicConfig(
    level=logging.DEBUG,  # 改为DEBUG级别
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('debug.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("DeepSeekAPI")

# 加载.env文件
load_dotenv()
app = FastAPI()

# 创建AMapTool实例（自动从环境变量读取密钥）
amap_tool = AMapTool()
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"

if not DEEPSEEK_API_KEY:
    raise ValueError("DeepSeek API密钥未设置，请配置DEEPSEEK_API_KEY环境变量")

# 强制工具调用的描述
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "query_route",
            "description": "当用户询问两地之间的驾车路线时必须调用此工具",
            "parameters": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "起点地址，例如：'北京天安门'"},
                    "destination": {"type": "string", "description": "终点地址，例如：'上海外滩'"}
                },
                "required": ["origin", "destination"]
            }
        }
    }
]

def call_deepseek_model(messages, tools=None, force_tool=False):
    """调用DeepSeek模型API"""
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "deepseek-chat",
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 1024,
        "frequency_penalty": 0.0,
        "presence_penalty": 0.0
    }
    
    if tools:
        payload["tools"] = tools
        if force_tool:
            payload["tool_choice"] = {"type": "function", "function": {"name": "query_route"}}
        else:
            payload["tool_choice"] = "auto"
    
    logger.debug("DeepSeek请求payload: %s", json.dumps(payload, ensure_ascii=False, indent=2))
    
    try:
        response = requests.post(DEEPSEEK_API_URL, headers=headers, json=payload)
        response.raise_for_status()
        result = response.json()
        logger.debug("DeepSeek原始响应: %s", json.dumps(result, ensure_ascii=False, indent=2))
        return result
    except requests.exceptions.RequestException as e:
        error_detail = f"DeepSeek API调用失败: {str(e)}"
        if e.response and e.response.text:
            error_detail += f"\nAPI响应: {e.response.text}"
        logger.error(error_detail)
        raise Exception(error_detail)



# 这些是和前端结合的异步fastapi架构代码，但是即便只有后端也可以使用 
# 将函数注册为HTTP POST接口，触发条件：当客户端POST请求 http://localhost:8000/chat 时自动执行
# 因为这段代码指定了路径是/chat，localhost : 指本地计算机，8000 : 是默认端口号
# 如果是公网ip地址就需要对应改一些代码
@app.post("/chat")
async def chat(request: dict = Body(...)):
    user_input = request.get("user_input") or request.get("message", "")
    
    if not user_input:
        return {"error": "缺少用户输入参数"}
    
    logger.info("=" * 50)
    logger.info("收到用户输入: %s", user_input)
    
    try:
        # 强化的系统提示
        system_prompt = (
            "你是一个导航助手，专门处理驾车路线查询。"
            "当用户询问路线时，必须调用query_route工具，不要回复任何其他内容。"
            "从用户输入中准确提取起点和终点信息。"
            "如果用户输入中没有明确的起点或终点，回复：'请提供明确的起点和终点'。"
            "重要：不要直接回复用户，必须使用工具调用！"
            "示例：用户说'从北京到上海'，起点=北京，终点=上海"
        )
        
        # 第一次尝试调用模型
        logger.info("第一次调用DeepSeek...")
        response = call_deepseek_model(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_input}
            ],
            tools=TOOLS,
            force_tool=True
        )
        
        message = response['choices'][0]['message']
        logger.info("模型响应角色: %s", message.get('role', 'unknown'))
        
        # 如果模型没有调用工具，尝试重新提示
        if 'tool_calls' not in message or not message['tool_calls']:
            logger.warning("模型未调用工具，准备重新提示...")
            
            # 添加更明确的提示
            response = call_deepseek_model(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_input},
                    {"role": "assistant", "content": "请提取起点和终点，然后调用query_route工具"},
                    {"role": "user", "content": "请从以下文本提取起点和终点，格式：起点=XXX，终点=XXX，然后调用query_route工具查询路线"}
                ],
                tools=TOOLS,
                force_tool=True
            )
            message = response['choices'][0]['message']
    
    except Exception as e:
        logger.error("模型调用失败: %s", str(e), exc_info=True)
        return {"error": f"模型调用失败: {str(e)}"}
    
    # 处理工具调用
    if 'tool_calls' in message and message['tool_calls']:
        tool_call = message['tool_calls'][0]
        if tool_call['function']['name'] == "query_route":
            try:
                args = json.loads(tool_call['function']['arguments'])
                logger.info("提取的工具参数: %s", json.dumps(args, ensure_ascii=False, indent=2))
                
                # 验证参数完整性
                origin = args.get("origin", "").strip()
                destination = args.get("destination", "").strip()
                
                if not origin or not destination:
                    logger.error("参数验证失败 - 起点: '%s', 终点: '%s'", origin, destination)
                    return {"error": "起点或终点信息缺失"}
                
                logger.info("调用高德API - 起点: '%s', 终点: '%s'", origin, destination)
                
                # 调用高德地图API
                result = amap_tool.query_route(origin=origin, destination=destination)
                
                logger.info("高德API返回结果: %s", json.dumps(result, ensure_ascii=False, indent=2))
                
                if result.get("status") == "error":
                    logger.error("高德API错误: %s", result.get("message", "未知错误"))
                    return {"error": f"路线查询失败: {result.get('message', '未知错误')}"}
                
                # 返回成功结果
                return Response(
                    content=json.dumps({
                        "status": "success",
                        "origin": origin,
                        "destination": destination,
                        "route": result
                    }, ensure_ascii=False, indent=2),
                    media_type="application/json; charset=utf-8"
                )
                
            except json.JSONDecodeError as e:
                logger.error("JSON解析错误: %s", str(e))
                return {"error": "参数格式错误"}
            except Exception as e:
                logger.error("路径查询异常: %s", str(e), exc_info=True)
                return {"error": f"路径查询失败: {str(e)}"}
    
    # 处理非工具响应
    content = message.get('content', '')
    logger.warning("非工具响应: %s", content)
    
    return Response(
        content=json.dumps({
            "warning": "未调用工具",
            "response": content or "无法处理您的请求"
        }, ensure_ascii=False, indent=2),
        media_type="application/json; charset=utf-8"
    )

@app.get("/debug")
async def debug_info():
    """调试信息接口"""
    return {
        "env_loaded": os.path.exists('.env'),
        "amap_key_configured": bool(os.getenv("AMAP_API_KEY")),
        "deepseek_key_configured": bool(os.getenv("DEEPSEEK_API_KEY")),
        "working_directory": os.getcwd(),
        "python_path": os.environ.get("PYTHONPATH", "未设置")
    }

if __name__ == "__main__":
    print("启动调试模式...")
    print("访问 http://localhost:8000/debug 查看配置信息")
    print("访问 http://localhost:8000/docs 查看API文档")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="debug")

# 使用方法
# $body = '{"user_input": "从北京天安门到上海外滩怎么走"}'
# $response = Invoke-RestMethod -Uri "http://localhost:8000/chat" -Method Post -ContentType "application/json; charset=utf-8" -Body $body
# $response | ConvertTo-Json -Depth 10