# 这是我们mcp中所使用的含tools的模型的训练代码，只是一个伪代码一个简单的示例

import torch
import torch.nn as nn
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
from torch.utils.data import Dataset, DataLoader
import json

# 1. 定义数据集（基于前文示例）
class ToolUseDataset(Dataset):
    def __init__(self, samples):
        self.samples = samples
        self.tokenizer = AutoTokenizer.from_pretrained("bert-base-chinese") # 中文分词器，将中文理解为计算机可以理解的格式
        
    def __len__(self):
        return len(self.samples)
    
    def __getitem__(self, idx):
        sample = self.samples[idx] # 从数据集中获取第 idx 个样本。
        
        # 构造输入文本：用户查询 + 工具描述
        input_text = f"查询：{sample['input']['user_query']}\n可用工具："
        for tool in sample['input']['available_tools']:
            input_text += f"\n- {tool['name']}：{tool['description']}" # 将用户查询和可用工具信息组合成一个完整的输入文本
        
        # 构造输出文本：工具调用指令
        if 'tool_call' in sample['output']:
            output_text = json.dumps(sample['output']['tool_call'], ensure_ascii=False) #提取输出信息的py对象并转化为json格式
        else:
            output_text = sample['output']['response']
            
        return input_text, output_text

# 2. 模型定义（基于Seq2Seq架构）
        # 输入input_texts："查询：从北京天安门到上海外滩开车怎么走？\n可用工具：\n- amap_driving：高德驾车路线规划+（其他的可用工具描述）"
        # 输出output_texts：{"tool_name": "amap_driving", "parameters": {"origin": "北京天安门", "destination": "上海外滩"}}

class ToolUseModel(nn.Module):
    def __init__(self):
        super().__init__()
        # 理解输入文本（用户查询 + 工具描述，生成更精确的表示
        self.encoder = AutoModelForSeq2SeqLM.from_pretrained("fnlp/bart-base-chinese").get_encoder()
        # 基于编码器输出生成工具调用指令
        self.decoder = AutoModelForSeq2SeqLM.from_pretrained("fnlp/bart-base-chinese").get_decoder()
        # 线性层，输出每个位置对每个 token 的预测概率，即每个位置对每个词汇的预测分数
        self.lm_head = nn.Linear(768, 21128)  # 词表大小
        
    def forward(self, input_ids, attention_mask, decoder_input_ids):
        # attention_mask : 指示哪些位置是有效 token（非填充）
        encoder_outputs = self.encoder(input_ids, attention_mask=attention_mask)
        decoder_outputs = self.decoder(decoder_input_ids, encoder_outputs=encoder_outputs)
        logits = self.lm_head(decoder_outputs.last_hidden_state)
        return logits

# 3. 训练逻辑
def train():
    # 加载示例数据
    samples = [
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
        },
        # 可添加更多样本...
    ]
    
    # 准备数据
    dataset = ToolUseDataset(samples) # 初始化的时候就提取好了数据集的输入和输出
    dataloader = DataLoader(dataset, batch_size=2, shuffle=True) # 数据加载器，打乱批次数据分成更小批次加载
    
    # 初始化模型
    model = ToolUseModel()
    optimizer = torch.optim.AdamW(model.parameters(), lr=5e-5)
    criterion = nn.CrossEntropyLoss(ignore_index=-100)
    
    # 训练循环
    for epoch in range(3):
        # 输入input_texts："查询：从北京天安门到上海外滩开车怎么走？\n可用工具：\n- amap_driving：高德驾车路线规划+（其他的可用工具描述）"
        # 输出output_texts：{"tool_name": "amap_driving", "parameters": {"origin": "北京天安门", "destination": "上海外滩"}}
        # 本质就是模型从提问和可用的工具中选择了工具+对应的描述
        for input_texts, output_texts in dataloader:
            # 编码输入
            inputs = dataset.tokenizer(
                input_texts, 
                padding=True, 
                return_tensors="pt",
                max_length=512,
                truncation=True
            )
            
            # 准备解码器输入
            decoder_inputs = dataset.tokenizer(
                output_texts,
                padding=True,
                return_tensors="pt",
                max_length=256,
                truncation=True
            )
            decoder_input_ids = decoder_inputs["input_ids"][:, :-1]  # 移位处理
            labels = decoder_inputs["input_ids"][:, 1:].clone()
            labels[labels == dataset.tokenizer.pad_token_id] = -100
            
            # 前向传播
            logits = model(
                inputs["input_ids"],
                inputs["attention_mask"],
                decoder_input_ids
            )
            
            # 计算损失
            loss = criterion(
                logits.view(-1, logits.size(-1)),
                labels.view(-1)
            )
            
            # 反向传播
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            
            print(f"Loss: {loss.item():.4f}")

# 4. 推理演示
def predict(model, query, tools):
    # 构造输入
    input_text = f"查询：{query}\n可用工具："
    for tool in tools:
        input_text += f"\n- {tool['name']}：{tool['description']}"
    
    # 生成输出
    inputs = model.tokenizer(input_text, return_tensors="pt")
    outputs = model.generate(
        inputs["input_ids"],
        max_length=256,
        num_beams=5,
        early_stopping=True
    )
    
    return model.tokenizer.decode(outputs[0], skip_special_tokens=True)

# 示例调用
if __name__ == "__main__":
    train()
    
    # 模拟训练后的推理
    test_tools = [{
        "name": "amap_driving",
        "description": "高德驾车路线规划，需提供起点和终点"
    }]
    
    # 加载训练好的模型（此处需替换为实际保存的模型）
    trained_model = ToolUseModel()  
    print(predict(
        trained_model,
        "从杭州西湖到南京夫子庙开车多久？",
        test_tools
    ))
    # 预期输出：{"tool_name": "amap_driving", "parameters": {"origin": "杭州西湖", "destination": "南京夫子庙"}}