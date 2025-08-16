import requests
import os
from dotenv import load_dotenv

load_dotenv()

headers = {
    "Authorization": f"Bearer {os.getenv('DEEPSEEK_API_KEY')}",
    "Content-Type": "application/json"
}

response = requests.post(
    "https://api.deepseek.com/v1/chat/completions",
    headers=headers,
    json={
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": "hi"}],
        "max_tokens": 5
    }
)

print(f"状态码: {response.status_code}")
if response.status_code == 200:
    print("✅ 密钥和端点完全匹配，API工作正常")
else:
    print(f"❌ 错误详情: {response.text}")