import requests
import urllib.parse
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 从环境变量读取高德API密钥
AMAP_KEY = os.getenv("AMAP_API_KEY") or os.getenv("GAODE_API_KEY")

if not AMAP_KEY:
    raise ValueError("❌ 未找到高德API密钥，请在 .env 文件中设置 AMAP_API_KEY 或 GAODE_API_KEY")

# 地理编码 API（地址转经纬度）
def geocode(address):
    url = f"https://restapi.amap.com/v3/geocode/geo?address={urllib.parse.quote(address)}&key={AMAP_KEY}"
    resp = requests.get(url)
    data = resp.json()
    if data.get("status") == "1" and data.get("geocodes"):
        location = data["geocodes"][0]["location"]  # "经度,纬度"
        return location
    else:
        raise ValueError(f"地理编码失败: {data}")

# 路径规划 API（驾车示例）
def driving_route(origin, destination, strategy=32):
    url = f"https://restapi.amap.com/v5/direction/driving"
    params = {
        "origin": origin,  # "经度,纬度"
        "destination": destination,
        "strategy": strategy,
        "key": AMAP_KEY
    }
    resp = requests.get(url, params=params)
    data = resp.json()
    if data.get("status") == "1":
        return data
    else:
        raise ValueError(f"路径规划失败: {data}")

if __name__ == "__main__":
    start_city = input("请输入起点（城市名或详细地址）：")
    end_city = input("请输入终点（城市名或详细地址）：")

    # 1. 获取经纬度
    origin = geocode(start_city)
    destination = geocode(end_city)

    print(f"起点经纬度: {origin}")
    print(f"终点经纬度: {destination}")

    # 2. 获取路线
    route_data = driving_route(origin, destination)

    # 输出部分路线信息
    try:
        route = route_data["route"]["paths"][0]
        distance = route.get('distance', '未知')
        duration = route.get('duration')
        
        print(f"路线距离: {distance} 米")
        
        if duration:
            print(f"预计耗时: {int(duration) // 60} 分钟")
        else:
            print("预计耗时: 未提供")
            
        print(f"路线描述: {route.get('strategy', '默认策略')}")
        
        # 打印完整的路线数据用于调试
        import json
        print("完整路线数据:")
        print(json.dumps(route, ensure_ascii=False, indent=2))
        
    except KeyError as e:
        print(f"无法解析路线信息 - 缺少字段: {e}")
        print("完整响应数据:")
        import json
        print(json.dumps(route_data, ensure_ascii=False, indent=2))
    except Exception as e:
        print(f"解析路线信息时出错: {e}")
