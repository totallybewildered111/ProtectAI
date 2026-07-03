
# 导入 FastAPI 相关模块和文件操作库
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import FileResponse              # 用于返回文件响应
from fastapi.templating import Jinja2Templates          # 用于模板渲染

import shutil   # 用于文件操作（如复制文件内容）
import os       # 用于操作系统相关功能（如创建目录）
from uuid import uuid4

# 导入自定义的图片保护处理函数
from app.image_processor import protect_image
from app.core.watermark import embed_watermark, extract_watermark
from app.core.quality import evaluate as evaluate_quality

# 创建 FastAPI 应用实例，并添加元信息
app = FastAPI(
    title="ProtectAI 对抗性水印系统",
    description="AI训练防护图像处理接口",
    version="1.0.0"
)

# 配置 Jinja2 模板目录
templates = Jinja2Templates(directory="app/templates")

# 定义上传和输出文件夹路径
UPLOAD_DIR = "uploads"
OUTPUT_DIR = "outputs"

# 确保上传和输出目录存在，不存在则自动创建
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 首页路由，渲染前端页面
@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        name="index.html",
        request=request
    )

# 图片防护处理路由，接收图片并返回处理结果
@app.post("/protect")
async def protect(file: UploadFile = File(...), strength: str = Form("standard")):
    """
    接收上传的图片文件，调用图片保护处理函数，返回处理后的图片文件。
    参数：
        file: 前端上传的图片文件（通过 multipart/form-data 方式上传）
    返回：
        处理后的图片文件响应
    """
    if strength not in {"light", "standard", "strong"}:
        raise HTTPException(status_code=400, detail="不支持的保护强度")

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="请上传图片文件")

    original_name = os.path.basename(file.filename or "image.png")
    _, extension = os.path.splitext(original_name)
    extension = extension.lower() if extension else ".png"
    safe_name = f"{uuid4().hex}{extension}"

    # 构造上传文件的保存路径
    input_path = os.path.join(UPLOAD_DIR, safe_name)

    # 将上传的文件内容保存到本地 uploads 目录
    with open(input_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # 调用图片保护处理函数，返回处理后图片的路径及质量指标
    try:
        result = protect_image(input_path, strength=strength)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # 以文件响应的方式将处理后的图片返回给前端，并通过响应头附带 PSNR/SSIM
    quality = result["quality"]
    return FileResponse(
        result["output_path"],
        filename=f"protected_{original_name}",
        headers={
            "X-PSNR": str(quality["psnr"]),
            "X-SSIM": str(quality["ssim"]),
        },
    )


@app.post("/watermark/embed")
async def watermark_embed(file: UploadFile = File(...), strength: str = Form("standard"),
                          copyright_text: str = Form("ProtectAI Copyright | Do Not Train"),
                          user_id: str = Form("protectai-demo")):
    """
    增强版 DCT 水印嵌入接口。
    使用多系数对 + 重复编码 + CRC16, 支持后续提取验证。
    返回 JSON: 包含输出路径、质量指标(PSNR/SSIM)、水印信息。
    """
    if strength not in {"light", "standard", "strong"}:
        raise HTTPException(status_code=400, detail="不支持的保护强度")

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="请上传图片文件")

    original_name = os.path.basename(file.filename or "image.png")
    _, extension = os.path.splitext(original_name)
    extension = extension.lower() if extension else ".png"
    safe_name = f"{uuid4().hex}{extension}"
    input_path = os.path.join(UPLOAD_DIR, safe_name)

    with open(input_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    import cv2
    image = cv2.imread(input_path, cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="无法读取图片，请确认文件格式")

    watermarked = embed_watermark(image, copyright_text=copyright_text,
                                  user_id=user_id, strength=strength)
    quality = evaluate_quality(image, watermarked)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_name = f"watermarked_{strength}_{safe_name}"
    output_path = os.path.join(OUTPUT_DIR, output_name)
    cv2.imwrite(output_path, watermarked)

    return {
        "message": "水印嵌入成功",
        "output_path": output_path,
        "quality": quality,
        "strength": strength,
    }


@app.post("/watermark/extract")
async def watermark_extract(file: UploadFile = File(...)):
    """
    增强版 DCT 水印提取接口。
    上传图片, 返回水印信息 (版权hash、用户hash、置信度等)。
    """
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="请上传图片文件")

    safe_name = f"{uuid4().hex}.png"
    input_path = os.path.join(UPLOAD_DIR, safe_name)
    with open(input_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    import cv2
    image = cv2.imread(input_path, cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="无法读取图片，请确认文件格式")

    result = extract_watermark(image)

    return {
        "found": result["found"],
        "confidence": result["confidence"],
        "version": result.get("version"),
        "timestamp": result.get("timestamp"),
        "copyright_hash": result.get("copyright_hash"),
        "user_hash": result.get("user_hash"),
        "payload_hex": result.get("payload_hex"),
    }
