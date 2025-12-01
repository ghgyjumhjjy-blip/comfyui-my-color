import torch
import numpy as np
from PIL import Image
import colorsys

class ImageColorPalette:
    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "image": ("IMAGE",), 
            },
        }

    # --- 输出定义 ---
    # 我们输出三组颜色：
    # 1. Vibrant (最鲜艳 - 适合边框)
    # 2. Dominant (面积最大 - 适合背景)
    # 3. Darkest (最深色 - 适合文字或轮廓)
    RETURN_TYPES = (
        "IMAGE", "STRING", "INT", "INT", "INT",  # Vibrant Group
        "IMAGE", "STRING", "INT", "INT", "INT",  # Dominant Group
        "IMAGE", "STRING", "INT", "INT", "INT",  # Darkest Group
    )
    
    RETURN_NAMES = (
        "Vibrant_Preview", "Vibrant_Hex", "Vibrant_R", "Vibrant_G", "Vibrant_B",
        "Dominant_Preview", "Dominant_Hex", "Dominant_R", "Dominant_G", "Dominant_B",
        "Dark_Preview", "Dark_Hex", "Dark_R", "Dark_G", "Dark_B"
    )

    FUNCTION = "get_colors"
    CATEGORY = "MyCustomNodes/Color"

    def create_solid_image(self, r, g, b, width=256, height=256):
        color_tensor = torch.tensor([r/255.0, g/255.0, b/255.0], dtype=torch.float32)
        color_tensor = color_tensor.view(1, 1, 1, 3)
        image_tensor = color_tensor.repeat(1, height, width, 1)
        return image_tensor

    def get_colors(self, image):
        # 1. 图像预处理
        img_tensor = image[0] 
        i = 255. * img_tensor.cpu().numpy()
        img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
        img = img.resize((150, 150), resample=Image.BILINEAR)

        # 2. 提取前 16 种主要颜色
        # 我们提取多一点，然后在结果中筛选最好的
        q_img = img.quantize(colors=16, method=2) 
        palette = q_img.getpalette()
        color_counts = q_img.getcolors(maxcolors=17)
        
        if not color_counts:
            # 极少数情况下的兜底
            return self.make_fallback()

        # 解析出所有颜色数据
        # 格式: {'count': 数量, 'r': r, 'g': g, 'b': b, 'h': 色相, 's': 饱和度, 'v': 亮度}
        parsed_colors = []
        for count, index in color_counts:
            r = palette[index * 3]
            g = palette[index * 3 + 1]
            b = palette[index * 3 + 2]
            # 转换为 HSV 用于评估
            h, s, v = colorsys.rgb_to_hsv(r/255.0, g/255.0, b/255.0)
            parsed_colors.append({
                'count': count,
                'r': r, 'g': g, 'b': b,
                'hex': f"#{r:02x}{g:02x}{b:02x}",
                'h': h, 's': s, 'v': v
            })

        # --- 策略 A: Dominant (按面积排序) ---
        # 直接按 count 倒序，取第一个
        parsed_colors.sort(key=lambda x: x['count'], reverse=True)
        dominant = parsed_colors[0]

        # --- 策略 B: Vibrant (按饱和度排序，但要兼顾一点点面积) ---
        # 过滤掉极小面积的噪点 (比如占比小于总像素 1% 的)
        total_pixels = sum(c['count'] for c in parsed_colors)
        valid_colors = [c for c in parsed_colors if (c['count'] / total_pixels) > 0.01]
        
        if not valid_colors: valid_colors = parsed_colors

        # 评分公式：饱和度 * 2.0 + 亮度 * 0.5
        # 我们不希望选到纯黑或纯白作为鲜艳色，所以加权饱和度
        valid_colors.sort(key=lambda x: (x['s'] * 2.0 + x['v'] * 0.5), reverse=True)
        vibrant = valid_colors[0]

        # --- 策略 C: Darkest (最深色) ---
        # 按亮度 v 排序 (从小到大)
        valid_colors.sort(key=lambda x: x['v'])
        darkest = valid_colors[0]

        # 生成 Tensor 图片
        vib_img = self.create_solid_image(vibrant['r'], vibrant['g'], vibrant['b'])
        dom_img = self.create_solid_image(dominant['r'], dominant['g'], dominant['b'])
        drk_img = self.create_solid_image(darkest['r'], darkest['g'], darkest['b'])

        return (
            vib_img, vibrant['hex'], vibrant['r'], vibrant['g'], vibrant['b'],
            dom_img, dominant['hex'], dominant['r'], dominant['g'], dominant['b'],
            drk_img, darkest['hex'], darkest['r'], darkest['g'], darkest['b']
        )

    def make_fallback(self):
        # 错误处理：返回全黑
        black = self.create_solid_image(0,0,0)
        return (black, "#000000", 0, 0, 0) * 3

NODE_CLASS_MAPPINGS = {
    "ImageColorPalette": ImageColorPalette
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ImageColorPalette": "🔍 Smart Color Picker (Vibrant/Dominant)"
}