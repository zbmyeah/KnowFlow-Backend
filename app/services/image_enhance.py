from pathlib import Path
from PIL import Image, ImageFilter, ImageEnhance

def enhance_images(input_path: str, output_path: str): 
    try:
        img_name = Path(input_path).name
        print(f"[图片增强] 🔄 正在处理: {img_name}")
        img = Image.open(input_path)

        # 锐化滤镜
        img = img.filter(ImageFilter.UnsharpMask(radius=1.5, percent=150, threshold=0))
        # 增加对比度
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.2)
        # 提高亮度
        brightness = ImageEnhance.Brightness(img)
        img = brightness.enhance(1.05)
       
        img.save(output_path, quality=95, format="PNG")
        print(f"[图片增强] ✅ 增强完成")
        return True
    except Exception as e:
        print(f"[图片增强] ❌ 增强失败: {Path(input_path).name} - {str(e)}")
        return False
    finally:
        img.close()