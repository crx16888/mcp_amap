# mcp参考学习仓库
本仓库实现了用户输入查询从a地点到b地点怎么走，ai调用高德地图路径规划api给出指引。

以下教程务必详见我的仓库地址（一定要对着代码看）：[仓库](https://github.com/crx16888/mcp_amap),使用方法如下：

bash
```python  
1. #配置api key
2. python main.py #启动后端服务器
3. #发送指令到后端服务器，命令行输入：
$body = '{"user_input": "从北京天安门到上海外滩怎么走"}'
$response = Invoke-RestMethod -Uri "http://localhost:8000/chat" -Method Post -ContentType "application/json; charset=utf-8" -Body $body
$response | ConvertTo-Json -Depth 10
```

## 未来规划
1. 本仓库未来的规划是：mcp可以通过adb打开高德地图，然后帮我去查询这两个路线信息，能够直接打开手机和APP结合在一起。以及本仓库的所有内容会作为学习文档和视频教程公开。
2. 关于飞书的规划是：飞书上面应该是我输入一大串这样的一个文字，一部分被提取关键词为我想要的函数，另一部分被提取为我的内容。那么这样的话就是执行函数或这部分内容。再写到分书里面，或者在创建文档等等，就会是一个比较复杂的一个工作，最多也就只能完成一个小的一个函数。 
3. 关于抖音黑客松：可能是输入博主名，爬虫打开抖音，然后可以关注某个博主。  

## 参考学习资料
[10分钟科普 【10分钟讲清楚 Prompt, Agent, MCP 是什么](https://www.bilibili.com/video/BV1aeLqzUE6L/?share_source=copy_web&vd_source=1717a2b8baae523e9b5c9eb85a896dd3)


## 各种提示词
- user prompt，用户发送的信息（gpt聊天框） 

- system prompt，AI嵌入的人设，相当于每一次发送user prompt，AI会自动加入system prompt 

- 通常gpt等很少可以在网站上直接修改system prompt（少量可以），大部分都是开发者去设定 

- 但无论是什么提示词，归根到底还是AI去回答问题，它没有办法帮你做事。
 
## 本质上程序如何去帮你执行、”做事“
- 例如我们现在希望用代码去完成12306买票的功能，本质上是我们写了一段爬虫代码，通过html语句xxx

- 例如我们现在希望获取杭州到南京的路程信息，我们使用代码程序调用高德地图api的接口，

## 让我们去模拟一遍整个mcp架构下任务工作的流程
1. 前端：发送用户问题（自然语言）→ 通过通信协议传递给后端  
2. 后端1：后端定义有一个tools类，类里面有多个函数，每个函数对应一个工具/功能，即代表可以完成一个任务（如高德打车、美团点外卖等）。在tools类里不会具体的去写这个函数，而是对其进行描述，让人知道里面的每个函数是在干什么。  
bash
```python
# 工具描述（OpenAI格式）
TOOLS = [
    {
        "name": "query_route",
        "description": "查询两地之间的驾车路径信息",
        "parameters": {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": "起点地址或坐标，如'北京西站'或'116.32,39.9'"},
                "destination": {"type": "string", "description": "终点地址或坐标"},
                "city": {"type": "string", "description": "城市名（可选）"}
            },
            "required": ["origin", "destination"]
        }
    }
]
```  
3. 后端2：后端会单独有一个文件，用于具体地写函数的代码，用于被调用执行功能。  
bash
```python   
    def query_route(
        self, 
        origin: str, 
        destination: str,
        city: str = None
    ) -> Dict[str, Union[str, float]]:
        """
        查询驾车路径信息
        :param origin: 起点（地址或坐标，如"北京西站"或"116.32,39.9"）
        :param destination: 终点（格式同起点）
        :param city: 城市名（可选，提高地址解析精度）
        :return: 结构化路径信息
        """
        base_url = "https://restapi.amap.com/v3/direction/driving"
        params = {
            "key": self.api_key,
            "origin": origin,
            "destination": destination,
            "extensions": "base",
            "output": "json",
            "city": city or ""
        }
```

4. 2和3统称为mcp。每次当前端的问题进来，模型会尝试理解这是什么（根据用户输入的关键词和上下文），如果它认为这和我们tools里面定义的东西有关（description 和 parameters），那么它会返回一个与该函数有关的变量。if变量.name=函数名，则调用对应的函数。  
bash
```python  
    # 调用大模型生成工具调用指令
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": user_input}],
        tools=TOOLS,
        tool_choice="auto"
    )
    message = response.choices[0].message 

    # 处理工具调用
    if hasattr(message, "tool_calls"):
        tool_call = message.tool_calls[0]
        if tool_call.function.name == "query_route":
            args = json.loads(tool_call.function.arguments)
            result = amap_tool.query_route(**args)
            return {"result": result}
```

5. 至此，整个过程完毕。总结：用户通过前端输入进来，大模型根据用户的输入和我们已经注册好的tools变量判断应该使用哪个mcp工具（大模型会输出一个函数名结果给变量，if变量名=xx则执行xx函数）。如果你仍然没有理解，我个人认为是tools这里没有理解，可以再去问gpt。  

## 为什么模型可以根据tools完成这个功能（例如限制回复的格式）——tools本身和模型的训练
这在训练阶段体现为输入大量“自然语言问题→工具调用指令返回格式”的配对数据，例如： 
- 人工构建的数据集
bash
```json
{
  "input": {
    "user_query": "从北京天安门到上海外滩开车怎么走？",
    "available_tools": [
      {
        "name": "amap_driving",
        "description": "高德驾车路线规划，需提供起点和终点",
        "parameters": {
          "origin": "string（起点名称/坐标）",
          "destination": "string（终点名称/坐标）"
        }
      }
    ]
  },
  "output": {
    "tool_call": {
      "tool_name": "amap_driving",
      "parameters": {
        "origin": "北京天安门",
        "destination": "上海外滩"
      }
    }
  }
}
``` 
- 代码提取后构建的数据集 
bash
```json
输入input_texts："查询：从北京天安门到上海外滩开车怎么走？\n可用工具：\n- amap_driving：高德驾车路线规划+（其他的可用工具描述）"
输出output_texts：{"tool_name": "amap_driving", "parameters": {"origin": "北京天安门", "destination": "上海外滩"}}
```

- 在推理阶段，还会有一些隐藏的提示词，例如： 
输出格式约束：API强制模型生成符合格式的JSON。当API收到tools参数时，会在后台生成一个隐藏的系统提示：你必须严格按以下JSON格式响应，且只能使用以下工具...


## 最后，让我们再次理解mcp是什么
mcp指代的是让模型可以调用这些已经注册过的后端tools生成回答，并执行对应函数的整个标准化过程。  

mcp既不是tools，也不是tools里面具体执行的函数，而是指带一整个流程。如果没有mcp，每个工具都会有自己的调用逻辑，格式不统一 我觉得核心还是在tools的注册，以及把所有函数都放在一个类里面了。

相当于有一个前端发送指令到后端，后端写了一个tools类，作为大模型的参数会限制大模型回复前端问题输出的格式 我们再用if判断语句，如果大模型输出a，再执行a所对应的后端执行函数。



















- 模型内部的注意力机制
关键词聚焦：
模型通过自注意力机制识别用户输入中的关键词（如“计算”“股价”），并与工具描述的 description 关联。

参数生成：
根据 properties 和 required 字段动态生成参数（如检测到“AAPL”→填充 symbol）。







