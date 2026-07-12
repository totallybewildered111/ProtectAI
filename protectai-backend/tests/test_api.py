"""
ProtectAI API 接口测试

使用 FastAPI TestClient 测试所有核心接口:
  - GET /                      主页
  - POST /protect              图片保护
  - POST /watermark/embed      水印嵌入
  - POST /watermark/extract    水印提取
  - GET  /admin                管理页面(鉴权)
  - GET  /admin/api/files      管理API(鉴权)

运行方式:
  cd g:\\ProtectAI\\protectai-backend
  .\\venv\\Scripts\\python.exe -m pytest tests/test_api.py -v
"""

import io
import os
import sys
import tempfile

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app, ADMIN_TOKEN, OUTPUT_DIR, UPLOAD_DIR


client = TestClient(app)


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

def _make_test_image(width=400, height=300, fmt="png"):
    """生成一张测试图片, 返回 (filename, bytes)"""
    img = np.zeros((height, width, 3), dtype=np.uint8)
    cv2.rectangle(img, (50, 50), (350, 250), (100, 150, 200), -1)
    cv2.circle(img, (200, 150), 80, (200, 100, 50), -1)
    ext = ".png" if fmt == "png" else ".jpg"
    ok, buf = cv2.imencode(ext, img)
    assert ok
    return f"test{ext}", buf.tobytes()


def _upload_file(filename: str, data: bytes, field: str = "file"):
    """构造 multipart 文件上传参数"""
    if filename.lower().endswith((".jpg", ".jpeg")):
        mime = "image/jpeg"
    elif filename.lower().endswith(".png"):
        mime = "image/png"
    elif filename.lower().endswith(".webp"):
        mime = "image/webp"
    else:
        mime = "application/octet-stream"
    return (field, (filename, io.BytesIO(data), mime))


# ---------------------------------------------------------------------------
# 主页测试
# ---------------------------------------------------------------------------

class TestHomePage:
    def test_home_returns_200(self):
        resp = client.get("/")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]

    def test_home_contains_title(self):
        resp = client.get("/")
        assert "ProtectAI" in resp.text


# ---------------------------------------------------------------------------
# /protect 接口测试
# ---------------------------------------------------------------------------

class TestProtect:
    def test_protect_png_ok(self):
        fname, data = _make_test_image(fmt="png")
        resp = client.post(
            "/protect",
            files=[_upload_file(fname, data)],
            data={"strength": "standard"},
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/png"
        assert "X-PSNR" in resp.headers
        assert "X-SSIM" in resp.headers
        psnr = float(resp.headers["X-PSNR"])
        ssim = float(resp.headers["X-SSIM"])
        assert psnr > 0
        assert 0 < ssim <= 1.01
        assert len(resp.content) > 1000

    def test_protect_jpg_ok(self):
        fname, data = _make_test_image(fmt="jpg")
        resp = client.post(
            "/protect",
            files=[_upload_file(fname, data)],
            data={"strength": "light"},
        )
        assert resp.status_code == 200
        assert "X-PSNR" in resp.headers

    def test_protect_all_strengths(self):
        for strength in ["light", "standard", "strong"]:
            fname, data = _make_test_image()
            resp = client.post(
                "/protect",
                files=[_upload_file(fname, data)],
                data={"strength": strength},
            )
            assert resp.status_code == 200, f"strength={strength} failed"

    def test_protect_default_strength(self):
        fname, data = _make_test_image()
        resp = client.post("/protect", files=[_upload_file(fname, data)])
        assert resp.status_code == 200

    def test_protect_invalid_strength(self):
        fname, data = _make_test_image()
        resp = client.post(
            "/protect",
            files=[_upload_file(fname, data)],
            data={"strength": "ultra"},
        )
        assert resp.status_code == 400

    def test_protect_no_file(self):
        resp = client.post("/protect")
        assert resp.status_code == 422

    def test_protect_non_image_file(self):
        resp = client.post(
            "/protect",
            files=[_upload_file("test.txt", b"not an image")],
        )
        assert resp.status_code in (400, 500)

    def test_protect_oversized_image_auto_scale(self):
        fname, data = _make_test_image(width=5000, height=4000, fmt="jpg")
        resp = client.post(
            "/protect",
            files=[_upload_file(fname, data)],
            data={"strength": "light"},
        )
        assert resp.status_code == 200
        assert "X-PSNR" in resp.headers


# ---------------------------------------------------------------------------
# /watermark/embed 接口测试
# ---------------------------------------------------------------------------

class TestWatermarkEmbed:
    def test_embed_ok(self):
        fname, data = _make_test_image()
        resp = client.post(
            "/watermark/embed",
            files=[_upload_file(fname, data)],
            data={"strength": "standard", "copyright_text": "TEST_COPY", "user_id": "user123"},
        )
        assert resp.status_code == 200
        result = resp.json()
        assert "quality" in result
        assert "output_path" in result
        assert result["strength"] == "standard"

    def test_embed_default_params(self):
        fname, data = _make_test_image()
        resp = client.post(
            "/watermark/embed",
            files=[_upload_file(fname, data)],
        )
        assert resp.status_code == 200
        result = resp.json()
        assert "quality" in result

    def test_embed_no_file(self):
        resp = client.post("/watermark/embed")
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# /watermark/extract 接口测试
# ---------------------------------------------------------------------------

class TestWatermarkExtract:
    def test_extract_from_watermarked(self):
        fname, data = _make_test_image()
        embed_resp = client.post(
            "/watermark/embed",
            files=[_upload_file(fname, data)],
            data={"strength": "strong", "copyright_text": "MYMARK", "user_id": "uid001"},
        )
        assert embed_resp.status_code == 200
        embed_result = embed_resp.json()
        assert "output_path" in embed_result
        wm_path = embed_result["output_path"]
        assert os.path.exists(wm_path)

        with open(wm_path, "rb") as f:
            wm_data = f.read()

        extract_resp = client.post(
            "/watermark/extract",
            files=[_upload_file("wm.png", wm_data)],
        )
        assert extract_resp.status_code == 200
        result = extract_resp.json()
        assert "found" in result
        assert "confidence" in result
        assert isinstance(result["confidence"], (int, float))
        assert 0 <= result["confidence"] <= 1

    def test_extract_no_file(self):
        resp = client.post("/watermark/extract")
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# /admin 鉴权测试
# ---------------------------------------------------------------------------

class TestAdminAuth:
    def test_admin_without_token_403(self):
        resp = client.get("/admin")
        assert resp.status_code == 403

    def test_admin_with_wrong_token_403(self):
        resp = client.get("/admin?token=wrongtoken")
        assert resp.status_code == 403

    def test_admin_with_correct_token_200(self):
        resp = client.get(f"/admin?token={ADMIN_TOKEN}")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]


# ---------------------------------------------------------------------------
# /admin/api/* 鉴权测试
# ---------------------------------------------------------------------------

class TestAdminApi:
    def test_files_no_token_403(self):
        resp = client.get("/admin/api/files")
        assert resp.status_code == 403

    def test_files_with_token_200(self):
        resp = client.get(f"/admin/api/files?token={ADMIN_TOKEN}")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_files_with_header_token_200(self):
        resp = client.get("/admin/api/files", headers={"X-Admin-Token": ADMIN_TOKEN})
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_delete_no_token_403(self):
        resp = client.delete("/admin/api/delete/nonexistent.png")
        assert resp.status_code == 403

    def test_thumb_no_token_403(self):
        resp = client.get("/admin/api/thumb/nonexistent.png")
        assert resp.status_code == 403

    def test_file_no_token_403(self):
        resp = client.get("/admin/api/file/nonexistent.png")
        assert resp.status_code == 403

    def test_clear_no_token_403(self):
        resp = client.delete("/admin/api/clear")
        assert resp.status_code == 403
