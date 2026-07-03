import os
import shutil
import sys
from uuid import uuid4

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.image_processor import protect_image


SOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else SOURCE_DIR
UPLOAD_DIR = os.path.join(APP_DIR, "uploads")
OUTPUT_DIR = os.path.join(APP_DIR, "outputs")
PREVIEW_HEIGHT = 420


def resource_path(relative_path):
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(SOURCE_DIR, relative_path)

STRENGTH_LABELS = {
    "light": "轻度",
    "standard": "标准",
    "strong": "强保护",
}

SCORE_PROFILES = {
    "light": {
        "score": "58 / 100",
        "visible": "较低",
        "dct": "较低",
        "compression": "中",
        "visual": "很低",
    },
    "standard": {
        "score": "72 / 100",
        "visible": "中",
        "dct": "中",
        "compression": "较高",
        "visual": "低",
    },
    "strong": {
        "score": "86 / 100",
        "visible": "高",
        "dct": "较高",
        "compression": "高",
        "visual": "中",
    },
}


class ProtectionWorker(QThread):
    finished = Signal(str)
    failed = Signal(str)

    def __init__(self, input_path, strength, output_dir):
        super().__init__()
        self.input_path = input_path
        self.strength = strength
        self.output_dir = output_dir

    def run(self):
        try:
            output_path = protect_image(self.input_path, strength=self.strength, output_dir=self.output_dir)
            self.finished.emit(os.path.abspath(output_path))
        except Exception as exc:
            self.failed.emit(str(exc))


class ImagePreview(QFrame):
    def __init__(self, title, empty_text):
        super().__init__()
        self.image_path = None
        self.title = QLabel(title)
        self.title.setObjectName("previewTitle")
        self.image = QLabel(empty_text)
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setObjectName("previewImage")
        self.image.setFixedHeight(PREVIEW_HEIGHT)
        self.image.setMinimumWidth(260)
        self.image.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.image.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        layout.addWidget(self.title)
        layout.addWidget(self.image, 1)

    def set_image(self, path):
        self.image_path = path
        pixmap = QPixmap(path)
        if pixmap.isNull():
            self.image.clear()
            self.image.setText("图片预览失败")
            return
        self.image.setText("")
        self.image.setPixmap(self._scaled_pixmap(pixmap))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.image_path:
            pixmap = QPixmap(self.image_path)
            if not pixmap.isNull():
                self.image.setPixmap(self._scaled_pixmap(pixmap))

    def _scaled_pixmap(self, pixmap):
        target = self.image.contentsRect().size()
        return pixmap.scaled(target, Qt.KeepAspectRatio, Qt.SmoothTransformation)


class ScoreCard(QFrame):
    def __init__(self):
        super().__init__()
        self.score = QLabel("72 / 100")
        self.score.setObjectName("scoreValue")
        self.visible = QLabel("中")
        self.dct = QLabel("中")
        self.compression = QLabel("较高")
        self.visual = QLabel("低")

        header = QHBoxLayout()
        title = QLabel("保护强度评分")
        title.setObjectName("sectionTitle")
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.score)

        grid = QGridLayout()
        grid.setSpacing(10)
        grid.addWidget(self._metric("可见保护", self.visible), 0, 0)
        grid.addWidget(self._metric("频域水印", self.dct), 0, 1)
        grid.addWidget(self._metric("压缩后保留", self.compression), 1, 0)
        grid.addWidget(self._metric("观感影响", self.visual), 1, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)
        layout.addLayout(header)
        layout.addLayout(grid)

    def update_strength(self, strength):
        profile = SCORE_PROFILES[strength]
        self.score.setText(profile["score"])
        self.visible.setText(profile["visible"])
        self.dct.setText(profile["dct"])
        self.compression.setText(profile["compression"])
        self.visual.setText(profile["visual"])

    def _metric(self, title, value_label):
        box = QFrame()
        box.setObjectName("metricBox")
        title_label = QLabel(title)
        title_label.setObjectName("metricTitle")
        value_label.setObjectName("metricValue")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.addWidget(title_label)
        layout.addWidget(value_label)
        return box


class ProtectAIDesktop(QMainWindow):
    def __init__(self):
        super().__init__()
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        os.makedirs(OUTPUT_DIR, exist_ok=True)

        self.source_path = None
        self.upload_path = None
        self.output_path = None
        self.worker = None

        self.setWindowTitle("ProtectAI 桌面版")
        self.setWindowIcon(QIcon(resource_path(os.path.join("assets", "ProtectAI.icon.png"))))
        self.resize(1220, 760)
        self.setMinimumSize(980, 680)

        root = QWidget()
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setContentsMargins(24, 22, 24, 24)
        main.setSpacing(18)

        main.addLayout(self._build_header())
        main.addWidget(self._build_body(), 1)
        self._apply_style()
        self._update_score()

    def _build_header(self):
        layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("ProtectAI")
        title.setObjectName("appTitle")
        subtitle = QLabel("面向创作者的 AI 图片发布前防护工具 · Qt 桌面演示版")
        subtitle.setObjectName("subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        badge = QLabel("TRAE AI 创造力大赛 Demo")
        badge.setObjectName("badge")

        layout.addLayout(title_box, 1)
        layout.addWidget(badge)
        return layout

    def _build_body(self):
        body = QSplitter(Qt.Horizontal)
        body.setChildrenCollapsible(False)

        left = QFrame()
        left.setObjectName("panel")
        left.setMinimumWidth(340)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(18, 18, 18, 18)
        left_layout.setSpacing(14)

        section = QLabel("上传与防护")
        section.setObjectName("sectionTitle")
        self.file_label = QLabel("请选择一张 JPG、PNG 或 WebP 图片")
        self.file_label.setObjectName("hint")
        select_btn = QPushButton("选择图片")
        select_btn.clicked.connect(self.select_image)

        strength_title = QLabel("保护强度")
        strength_title.setObjectName("fieldTitle")
        self.light_radio = QRadioButton("轻度：低透明版权层，轻量纹理扰动")
        self.standard_radio = QRadioButton("标准：重复水印，平衡观感和保护效果")
        self.strong_radio = QRadioButton("强保护：增强扰动，边缘版权提示条")
        self.standard_radio.setChecked(True)
        for radio in (self.light_radio, self.standard_radio, self.strong_radio):
            radio.toggled.connect(self._update_score)

        self.generate_btn = QPushButton("生成保护图")
        self.generate_btn.setObjectName("primaryButton")
        self.generate_btn.setEnabled(False)
        self.generate_btn.clicked.connect(self.generate_protected_image)

        self.save_btn = QPushButton("下载 / 保存保护图")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self.save_output)

        self.status = QLabel("等待上传图片")
        self.status.setObjectName("status")
        self.score_card = ScoreCard()

        tests = self._build_test_panel()
        notice = QLabel("风险声明：本工具不承诺绝对阻止 AI 训练或盗用，只用于提高未经授权使用成本。")
        notice.setWordWrap(True)
        notice.setObjectName("notice")

        left_layout.addWidget(section)
        left_layout.addWidget(self.file_label)
        left_layout.addWidget(select_btn)
        left_layout.addSpacing(6)
        left_layout.addWidget(strength_title)
        left_layout.addWidget(self.light_radio)
        left_layout.addWidget(self.standard_radio)
        left_layout.addWidget(self.strong_radio)
        left_layout.addWidget(self.generate_btn)
        left_layout.addWidget(self.save_btn)
        left_layout.addWidget(self.status)
        left_layout.addWidget(self.score_card)
        left_layout.addWidget(tests)
        left_layout.addWidget(notice)
        left_layout.addStretch(1)

        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.NoFrame)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_scroll.setWidget(left)
        left_scroll.setMinimumWidth(360)
        left_scroll.setMaximumWidth(440)

        right_panel = QWidget()
        right = QVBoxLayout(right_panel)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(16)
        compare = QHBoxLayout()
        compare.setSpacing(16)
        self.original_preview = ImagePreview("原图预览", "上传后显示原图")
        self.protected_preview = ImagePreview("保护版图片", "生成后显示保护图")
        compare.addWidget(self.original_preview, 1)
        compare.addWidget(self.protected_preview, 1)

        info = QFrame()
        info.setObjectName("panel")
        info_layout = QVBoxLayout(info)
        info_layout.setContentsMargins(18, 16, 18, 16)
        info_title = QLabel("保护层说明")
        info_title.setObjectName("sectionTitle")
        info_text = QLabel(
            "可见版权层：角落水印、斜向重复水印、强保护边缘提示条\n"
            "内容自适应扰动层：基于边缘和局部纹理增强扰动，平坦区域减弱\n"
            "DCT 频域隐形水印层：在亮度通道中频系数嵌入版权 hash bit\n"
            "压缩适配层：模拟 JPEG 质量 85，提高社交平台发布后的稳定性"
        )
        info_text.setWordWrap(True)
        info_text.setObjectName("bodyText")
        info_layout.addWidget(info_title)
        info_layout.addWidget(info_text)

        right.addLayout(compare, 1)
        right.addWidget(info)

        body.addWidget(left_scroll)
        body.addWidget(right_panel)
        body.setSizes([390, 790])
        return body

    def _build_test_panel(self):
        box = QFrame()
        box.setObjectName("testPanel")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        title = QLabel("鲁棒性测试说明")
        title.setObjectName("fieldTitle")
        self.test_text = QLabel("JPEG 压缩测试：模拟社交平台二次编码，压缩适配层可提高水印稳定性。")
        self.test_text.setWordWrap(True)
        self.test_text.setObjectName("hint")
        buttons = QGridLayout()
        tests = [
            ("JPEG 压缩", "JPEG 压缩测试：模拟社交平台二次编码，压缩适配层可提高水印稳定性。"),
            ("缩放", "缩放测试：模拟缩略图生成，重复水印和中频水印仍有一定保留。"),
            ("高斯模糊", "高斯模糊测试：细粒度扰动会下降，低频/中频混合扰动仍能保留部分提示。"),
            ("裁剪", "裁剪测试：重复水印用于提高局部截图或裁剪后的版权提示保留概率。"),
            ("截图模拟", "截图模拟测试：可见水印通常保留，频域水印会衰减但仍提供辅助保护。"),
        ]
        for index, (label, text) in enumerate(tests):
            btn = QPushButton(label)
            btn.clicked.connect(lambda checked=False, value=text: self.test_text.setText(value))
            buttons.addWidget(btn, index // 2, index % 2)
        layout.addWidget(title)
        layout.addLayout(buttons)
        layout.addWidget(self.test_text)
        return box

    def select_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择图片",
            "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All Files (*)",
        )
        if not path:
            return

        self.source_path = path
        self.output_path = None
        self.save_btn.setEnabled(False)
        self.file_label.setText(os.path.basename(path))
        self.original_preview.set_image(path)
        self.protected_preview.image.clear()
        self.protected_preview.image.setText("生成后显示保护图")
        self.protected_preview.image_path = None
        self.generate_btn.setEnabled(True)
        self.status.setText("图片已加载，可生成保护版")

    def generate_protected_image(self):
        if not self.source_path:
            QMessageBox.warning(self, "提示", "请先选择图片。")
            return

        ext = os.path.splitext(self.source_path)[1] or ".png"
        self.upload_path = os.path.join(UPLOAD_DIR, f"{uuid4().hex}{ext}")
        shutil.copy2(self.source_path, self.upload_path)

        self.generate_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.status.setText("正在生成多层保护图...")
        self.worker = ProtectionWorker(self.upload_path, self._current_strength(), OUTPUT_DIR)
        self.worker.finished.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def save_output(self):
        if not self.output_path:
            return

        source_stem = os.path.splitext(os.path.basename(self.source_path))[0]
        default_name = f"ProtectAI_{STRENGTH_LABELS[self._current_strength()]}_{source_stem}.png"
        path, _ = QFileDialog.getSaveFileName(self, "保存保护图", default_name, "PNG Image (*.png);;JPEG Image (*.jpg *.jpeg)")
        if not path:
            return
        shutil.copy2(self.output_path, path)
        self.status.setText(f"已保存：{path}")

    def _on_finished(self, output_path):
        self.output_path = output_path
        self.protected_preview.set_image(output_path)
        self.generate_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self.status.setText("保护图已生成，可保存到本地")

    def _on_failed(self, message):
        self.generate_btn.setEnabled(True)
        self.status.setText("生成失败")
        QMessageBox.critical(self, "生成失败", message)

    def _current_strength(self):
        if self.light_radio.isChecked():
            return "light"
        if self.strong_radio.isChecked():
            return "strong"
        return "standard"

    def _update_score(self):
        if hasattr(self, "score_card"):
            self.score_card.update_strength(self._current_strength())

    def _apply_style(self):
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background: #f4f8fc;
                color: #142033;
                font-family: "Microsoft YaHei", Arial;
                font-size: 14px;
            }
            #appTitle {
                font-size: 46px;
                font-weight: 800;
                color: #0d253f;
            }
            #subtitle, #hint, #bodyText {
                color: #61728a;
                line-height: 1.6;
            }
            #badge {
                color: #027b73;
                border: 1px solid #b9e7e1;
                border-radius: 16px;
                padding: 8px 14px;
                background: #e9fbf8;
            }
            #panel, ImagePreview, ScoreCard, #testPanel {
                background: #ffffff;
                border: 1px solid #dce7f3;
                border-radius: 8px;
            }
            QScrollArea {
                border: 0;
                background: transparent;
            }
            QSplitter::handle {
                background: #e6eef7;
                width: 6px;
                border-radius: 3px;
            }
            #sectionTitle {
                font-size: 18px;
                font-weight: 700;
                color: #162b45;
            }
            #fieldTitle, #previewTitle {
                color: #162b45;
                font-weight: 700;
            }
            #previewImage {
                min-height: 420px;
                max-height: 420px;
                border: 1px solid #dce7f3;
                border-radius: 8px;
                background: #f7fbff;
                color: #61728a;
            }
            QPushButton {
                border: 1px solid #c8d9ea;
                border-radius: 8px;
                padding: 10px 12px;
                color: #17324d;
                background: #ffffff;
            }
            QPushButton:hover {
                border-color: #2fb8e8;
                background: #eefaff;
            }
            QPushButton:disabled {
                color: #a9b8c9;
                background: #eef3f8;
            }
            #primaryButton {
                color: #ffffff;
                font-weight: 800;
                border: 0;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1597e5, stop:1 #15b894);
            }
            QRadioButton {
                spacing: 8px;
                color: #354961;
            }
            #status {
                color: #027b73;
            }
            #notice {
                color: #8a5a00;
                border: 1px solid #f2d48a;
                border-radius: 8px;
                padding: 10px;
                background: #fff8e8;
            }
            #scoreValue {
                color: #07946f;
                font-size: 26px;
                font-weight: 800;
            }
            #metricBox {
                border: 1px solid #dce7f3;
                border-radius: 8px;
                background: #f7fbff;
            }
            #metricTitle {
                color: #61728a;
                font-size: 12px;
            }
            #metricValue {
                color: #162b45;
                font-size: 16px;
                font-weight: 700;
            }
            """
        )


def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(resource_path(os.path.join("assets", "ProtectAI.icon.png"))))
    window = ProtectAIDesktop()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
