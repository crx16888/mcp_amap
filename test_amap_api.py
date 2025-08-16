# 通过这个脚本查出来问题了，高德的参数不支持城市，所以我怎么改具体的城市位置都没用
# 我必须先有一个接口把城市转为经纬度，然后才能给高德函数的参数；所以对应我也要改mcp的代码
# web路径规划api开发文档：https://lbs.amap.com/api/webservice/guide/api/newroute
import os
import requests
from dotenv import load_dotenv
from mcp_amap import AMapTool

# 加载环境变量
load_dotenv()

# 获取API密钥
api_key = os.getenv("AMAP_API_KEY") or os.getenv("GAODE_API_KEY")

def validate_api_key():
    """验证API密钥有效性"""
    if not api_key:
        print("❌ 错误：未找到高德API密钥")
        print("请在 .env 文件中添加：")
        print("AMAP_API_KEY=你的高德开发者密钥")
        return False
    
    print(f"🔑 检测到API密钥：{api_key[:8]}...")
    return True

def test_with_coordinates():
    """使用坐标格式测试（最稳定）"""
    print("🎯 使用坐标格式测试...")
    
    amap = AMapTool(api_key)
    result = amap.query_route(
        origin="116.397428,39.90923",      # 天安门坐标
        destination="116.397904,39.909446",  # 附近坐标
        city="北京"
    )
    
    if result["status"] == "success":
        print("✅ 坐标测试通过！")
        print(f"📍 距离：{int(result['distance'])/1000:.2f} 公里")
        print(f"⏱️  时间：{int(result['duration'])/60:.0f} 分钟")
        return True
    else:
        print(f"❌ 坐标测试失败：{result['message']}")
        return False

def test_with_address():
    """使用地址格式测试"""
    print("🏠 使用地址格式测试...")
    
    amap = AMapTool(api_key)
    
    # result = amap.query_route(
    #     origin="天安门",      # 简化地址
    #     destination="鸟巢",   # 简化地址
    #     city="北京"          # 城市参数单独提供
    # )
    result = amap.query_route(
        origin="北京市海淀区中关村",      # 具体到区级
        destination="上海市浦东新区陆家嘴", 
        city="北京",                  # 起点城市
    )
    
    if result["status"] == "success":
        print("✅ 地址测试通过！")
        print(f"📍 距离：{int(result['distance'])/1000:.2f} 公里")
        print(f"⏱️  时间：{int(result['duration'])/60:.0f} 分钟")
        return True
    else:
        print(f"❌ 地址测试失败：{result['message']}")
        return False

def direct_api_test():
    """直接API调用测试"""
    print("🔗 直接API测试...")
    
    params = {
        "key": api_key,
        "origin": "116.397428,39.90923",
        "destination": "116.397904,39.909446",
        "extensions": "base",
        "output": "json"
    }
    
    try:
        resp = requests.get("https://restapi.amap.com/v3/direction/driving", params=params)
        data = resp.json()
        
        if data.get("status") == "1":
            print("✅ 直接API调用成功！")
            route = data["route"]["paths"][0]
            print(f"📊 总距离：{int(route['distance'])/1000:.2f}km")
            print(f"📊 总时间：{int(route['duration'])/60:.0f}分钟")
            return True
        else:
            print(f"❌ API错误：{data.get('info', '未知错误')}")
            return False
    except Exception as e:
        print(f"❌ 网络错误：{e}")
        return False

def comprehensive_test():
    """综合测试"""
    print("🧪 开始高德地图API综合测试\n")
    
    if not validate_api_key():
        return
    
    tests = [
        ("直接API测试", direct_api_test),
        ("坐标测试", test_with_coordinates),
        ("地址测试", test_with_address)
    ]
    
    passed = 0
    for test_name, test_func in tests:
        print(f"\n{'='*50}")
        print(f"{test_name}")
        print('='*50)
        
        if test_func():
            passed += 1
    
    print(f"\n{'='*50}")
    print("📊 测试结果汇总")
    print('='*50)
    print(f"✅ 通过：{passed}/{len(tests)} 项测试")
    
    if passed == len(tests):
        print("🎉 所有测试通过！API配置完全正确")
    elif passed > 0:
        print("⚠️  部分测试通过，API可用但参数需优化")
    else:
        print("❌ 测试全部失败，请检查API密钥和网络设置")

if __name__ == "__main__":
    comprehensive_test()