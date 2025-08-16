# 此前mcp代码中的query_route函数是有问题的，
# 它应该拿到起点和终点名后先转换为经纬度，再用高德路径规划的接口规划路线。（因为高德只允许经纬度参数）

# mcp_amap.py
import requests
import os
from typing import Dict, Union
from dotenv import load_dotenv

class AMapTool:
    def __init__(self, api_key: str = None):

        # 加载环境变量
        load_dotenv()
        
        # 支持多种方式获取API密钥
        self.api_key = api_key or os.getenv("AMAP_API_KEY") or os.getenv("GAODE_API_KEY")
        
        if not self.api_key:
            raise ValueError("❌ 未找到高德API密钥，请在 .env 文件中设置 AMAP_API_KEY 或 GAODE_API_KEY")

    def geocode_address(self, address: str) -> Dict[str, str]:
        """
        地址转坐标
        :param address: 待解析的地址（城市+地点名）
        :return: 经纬度坐标
        """
        base_url = "https://restapi.amap.com/v3/geocode/geo"
        params = {
            "key": self.api_key,
            "address": address,
            "output": "json"
        }

        try:
            resp = requests.get(base_url, params=params, timeout=10)
            data = resp.json()

            if data.get("status") == "1" and data.get("geocodes"):
                location = data["geocodes"][0]["location"]
                lng, lat = location.split(",")
                return {
                    "status": "success",
                    "longitude": lng,
                    "latitude": lat,
                    "formatted_address": data["geocodes"][0].get("formatted_address", address)
                }
            else:
                return {
                    "status": "error",
                    "message": data.get("info", "地址解析失败")
                }

        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }

    def query_route(
        self,
        origin: str,
        destination: str
    ) -> Dict[str, Union[str, float]]:
        """
        查询驾车路径信息
        :param origin: 起点地址（字符串）
        :param destination: 终点地址（字符串）
        :return: 结构化路径信息
        """
        base_url = "https://restapi.amap.com/v3/direction/driving"

        # 1. 地址转坐标
        geo_origin = self.geocode_address(origin)
        if geo_origin["status"] != "success":
            return {
                "status": "error",
                "message": f"起点地址解析失败: {geo_origin.get('message', '')}"
            }

        geo_destination = self.geocode_address(destination)
        if geo_destination["status"] != "success":
            return {
                "status": "error",
                "message": f"终点地址解析失败: {geo_destination.get('message', '')}"
            }

        origin_coord = f"{geo_origin['longitude']},{geo_origin['latitude']}"
        destination_coord = f"{geo_destination['longitude']},{geo_destination['latitude']}"

        # 2. 调用路径规划 API
        params = {
            "key": self.api_key,
            "origin": origin_coord,
            "destination": destination_coord,
            "extensions": "base",
            "output": "json",
            "strategy": 32  # 高德默认推荐策略
        }

        try:
            resp = requests.get(base_url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()

            if data.get("status") != "1":
                error_info = data.get('info', '未知错误')
                return {
                    "status": "error",
                    "message": error_info,
                    "debug_params": {
                        "origin": origin_coord,
                        "destination": destination_coord
                    }
                }

            # 3. 解析路径信息
            route = data["route"]["paths"][0]
            return {
                "status": "success",
                "distance": float(route["distance"]),
                "duration": float(route["duration"]),
                "steps": [step["instruction"] for step in route["steps"]][:5],  # 前5步导航
                "summary": route.get("strategy", "常规路线")
            }

        except requests.exceptions.RequestException as e:
            return {
                "status": "error",
                "message": f"网络请求失败: {str(e)}"
            }
        except (KeyError, IndexError) as e:
            return {
                "status": "error",
                "message": f"API响应格式异常: {str(e)}"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": f"未知错误: {str(e)}"
            }


if __name__ == "__main__":
    amap = AMapTool()
    result = amap.query_route("上海交通大学闵行校区", "上海外滩") # 距离是全的，但只会显示部分路径规划信息
    print(result)
