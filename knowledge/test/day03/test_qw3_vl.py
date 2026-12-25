from openai import OpenAI
import os
import base64
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url="https://ws-30p47fp5c6b7wsc8.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
)

image_path = r"C:\Users\28735\Desktop\84890729.jpg"

with open(image_path, "rb") as f:
    image_base64 = base64.b64encode(f.read()).decode("utf-8")

image_url = f"data:image/jpeg;base64,{image_base64}"

reasoning_content = ""
answer_content = ""
is_answering = False
enable_thinking = False

completion = client.chat.completions.create(
    model="qwen3-vl-plus",
    messages=[
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": image_url
                    }
                },
                {
                    "type": "text",
                    "text": "这张图片的人物是谁？"
                }
            ]
        }
    ],
    stream=True,
    extra_body={
        "enable_thinking": True,
        "thinking_budget": 81920
    }
)

if enable_thinking:
    print("\n" + "=" * 20 + "思考过程" + "=" * 20 + "\n")

for chunk in completion:
    if not chunk.choices:
        print("\nUsage:")
        print(chunk.usage)
    else:
        delta = chunk.choices[0].delta

        if hasattr(delta, "reasoning_content") and delta.reasoning_content is not None:
            print(delta.reasoning_content, end="", flush=True)
            reasoning_content += delta.reasoning_content
        else:
            if delta.content != "" and is_answering is False:
                print("\n" + "=" * 20 + "完整回复" + "=" * 20 + "\n")
                is_answering = True

            print(delta.content, end="", flush=True)
            answer_content += delta.content
