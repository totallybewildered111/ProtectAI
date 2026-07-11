import os
import sys
import shutil

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QFrame,
    QScrollArea,
    QMessageBox,
    QFileDialog,
    QSizePolicy,
)


SOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(SOURCE_DIR, "outputs")


class ImageThumbnail(QFrame):
    def __init__(self, file_path):
        super().__init__()
        self.file_path = file_path
        self.filename = os.path.basename(file_path)
        self.file_size = os.path.getsize(file_path)
        self.modified_time = os.path.getmtime(file_path)

        self.setObjectName("thumbnail")
        self.setFixedSize(180, 200)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        pixmap = QPixmap(file_path)
        if pixmap.isNull():
            self.image_label = QLabel("图片加载失败")
            self.image_label.setAlignment(Qt.AlignCenter)
            self.image_label.setObjectName("thumbnailPlaceholder")
        else:
            self.image_label = QLabel()
            scaled = pixmap.scaled(160, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.image_label.setPixmap(scaled)
            self.image_label.setAlignment(Qt.AlignCenter)

        self.image_label.setFixedSize(164, 124)
        self.image_label.setObjectName("thumbnailImage")

        name_label = QLabel(self.filename)
        name_label.setObjectName("thumbnailName")
        name_label.setWordWrap(True)
        name_label.setAlignment(Qt.AlignCenter)
        name_label.setMaximumHeight(40)

        layout.addWidget(self.image_label)
        layout.addWidget(name_label)


class OutputManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ProtectAI - 输出图片管理")
        self.setWindowIcon(QIcon())
        self.resize(900, 650)
        self.setMinimumSize(700, 500)

        self.selected_item = None

        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(16)

        header = self._build_header()
        toolbar = self._build_toolbar()
        content = self._build_content()

        main_layout.addLayout(header)
        main_layout.addLayout(toolbar)
        main_layout.addWidget(content, 1)

        self._apply_style()
        self.refresh_list()

    def _build_header(self):
        layout = QHBoxLayout()

        title = QLabel("输出图片管理")
        title.setObjectName("appTitle")

        self.count_label = QLabel("0 张图片")
        self.count_label.setObjectName("countLabel")

        layout.addWidget(title)
        layout.addStretch(1)
        layout.addWidget(self.count_label)

        return layout

    def _build_toolbar(self):
        layout = QHBoxLayout()
        layout.setSpacing(8)

        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.setObjectName("secondaryButton")
        self.refresh_btn.clicked.connect(self.refresh_list)

        self.view_btn = QPushButton("查看")
        self.view_btn.setObjectName("primaryButton")
        self.view_btn.setEnabled(False)
        self.view_btn.clicked.connect(self.view_image)

        self.open_btn = QPushButton("打开文件夹")
        self.open_btn.setObjectName("secondaryButton")
        self.open_btn.clicked.connect(self.open_folder)

        self.copy_btn = QPushButton("复制到...")
        self.copy_btn.setObjectName("secondaryButton")
        self.copy_btn.setEnabled(False)
        self.copy_btn.clicked.connect(self.copy_image)

        self.delete_btn = QPushButton("删除")
        self.delete_btn.setObjectName("dangerButton")
        self.delete_btn.setEnabled(False)
        self.delete_btn.clicked.connect(self.delete_image)

        self.clear_btn = QPushButton("清空全部")
        self.clear_btn.setObjectName("dangerButton")
        self.clear_btn.setEnabled(False)
        self.clear_btn.clicked.connect(self.clear_all)

        layout.addWidget(self.refresh_btn)
        layout.addStretch(1)
        layout.addWidget(self.view_btn)
        layout.addWidget(self.open_btn)
        layout.addWidget(self.copy_btn)
        layout.addWidget(self.delete_btn)
        layout.addWidget(self.clear_btn)

        return layout

    def _build_content(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("scrollArea")

        container = QWidget()
        self.grid_layout = QGridLayout(container)
        self.grid_layout.setContentsMargins(8, 8, 8, 8)
        self.grid_layout.setSpacing(12)

        scroll.setWidget(container)
        return scroll

    def _apply_style(self):
        style = """
            QMainWindow {
                background-color: #f5f7fa;
            }
            QLabel#appTitle {
                font-size: 22px;
                font-weight: 600;
                color: #1a1a2e;
            }
            QLabel#countLabel {
                font-size: 14px;
                color: #666;
                padding: 6px 12px;
                background-color: #e8ecf0;
                border-radius: 16px;
            }
            QPushButton#primaryButton {
                background-color: #4a9eff;
                color: white;
                border: none;
                padding: 8px 20px;
                border-radius: 8px;
                font-size: 14px;
                font-weight: 500;
            }
            QPushButton#primaryButton:hover {
                background-color: #3587e8;
            }
            QPushButton#primaryButton:disabled {
                background-color: #a8c8e8;
                color: #d0d0d0;
            }
            QPushButton#secondaryButton {
                background-color: #ffffff;
                color: #4a5568;
                border: 1px solid #d1d5db;
                padding: 8px 20px;
                border-radius: 8px;
                font-size: 14px;
            }
            QPushButton#secondaryButton:hover {
                background-color: #f3f4f6;
            }
            QPushButton#dangerButton {
                background-color: #ffffff;
                color: #e53e3e;
                border: 1px solid #feb2b2;
                padding: 8px 20px;
                border-radius: 8px;
                font-size: 14px;
            }
            QPushButton#dangerButton:hover {
                background-color: #fff5f5;
            }
            QScrollArea#scrollArea {
                background-color: transparent;
                border: 1px solid #e5e7eb;
                border-radius: 12px;
            }
            QFrame#thumbnail {
                background-color: #ffffff;
                border: 2px solid #e5e7eb;
                border-radius: 10px;
                cursor: pointer;
            }
            QFrame#thumbnail:hover {
                border-color: #4a9eff;
                background-color: #f8fbff;
            }
            QFrame#thumbnail:selected, QFrame#thumbnail.selected {
                border-color: #4a9eff;
                background-color: #e8f1ff;
            }
            QLabel#thumbnailName {
                font-size: 11px;
                color: #666;
            }
        """
        self.setStyleSheet(style)

    def refresh_list(self):
        for i in reversed(range(self.grid_layout.count())):
            item = self.grid_layout.itemAt(i)
            if item:
                widget = item.widget()
                if widget:
                    widget.deleteLater()

        if not os.path.exists(OUTPUT_DIR):
            self.count_label.setText("0 张图片")
            self._update_button_state(False)
            return

        files = sorted(
            [f for f in os.listdir(OUTPUT_DIR) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))],
            key=lambda x: os.path.getmtime(os.path.join(OUTPUT_DIR, x)),
            reverse=True,
        )

        self.count_label.setText(f"{len(files)} 张图片")
        self._update_button_state(len(files) > 0)

        row = 0
        col = 0
        max_cols = 4

        for filename in files:
            filepath = os.path.join(OUTPUT_DIR, filename)
            thumb = ImageThumbnail(filepath)
            thumb.mousePressEvent = lambda e, t=thumb: self._select_thumbnail(t)
            self.grid_layout.addWidget(thumb, row, col)

            col += 1
            if col >= max_cols:
                col = 0
                row += 1

        self.selected_item = None

    def _select_thumbnail(self, thumbnail):
        for i in range(self.grid_layout.count()):
            item = self.grid_layout.itemAt(i)
            if item:
                widget = item.widget()
                if widget:
                    widget.setProperty("selected", False)
                    widget.setStyleSheet(widget.styleSheet())

        thumbnail.setProperty("selected", True)
        thumbnail.style().unpolish(thumbnail)
        thumbnail.style().polish(thumbnail)

        self.selected_item = thumbnail
        self.view_btn.setEnabled(True)
        self.copy_btn.setEnabled(True)
        self.delete_btn.setEnabled(True)

    def _update_button_state(self, has_files):
        self.clear_btn.setEnabled(has_files)
        if not self.selected_item:
            self.view_btn.setEnabled(False)
            self.copy_btn.setEnabled(False)
            self.delete_btn.setEnabled(False)

    def view_image(self):
        if not self.selected_item:
            return

        filepath = self.selected_item.file_path
        pixmap = QPixmap(filepath)
        if pixmap.isNull():
            QMessageBox.warning(self, "错误", "无法加载图片")
            return

        viewer = QMainWindow()
        viewer.setWindowTitle(f"查看 - {self.selected_item.filename}")
        viewer.resize(800, 600)

        label = QLabel()
        label.setPixmap(pixmap.scaled(
            viewer.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
        ))
        label.setAlignment(Qt.AlignCenter)

        scroll = QScrollArea()
        scroll.setWidget(label)
        scroll.setWidgetResizable(True)

        viewer.setCentralWidget(scroll)
        viewer.show()

    def open_folder(self):
        if not os.path.exists(OUTPUT_DIR):
            os.makedirs(OUTPUT_DIR)
        os.startfile(OUTPUT_DIR)

    def copy_image(self):
        if not self.selected_item:
            return

        target_dir = QFileDialog.getExistingDirectory(self, "选择目标文件夹")
        if not target_dir:
            return

        try:
            shutil.copy2(self.selected_item.file_path, target_dir)
            QMessageBox.information(self, "成功", "图片已复制")
        except Exception as e:
            QMessageBox.warning(self, "错误", f"复制失败: {str(e)}")

    def delete_image(self):
        if not self.selected_item:
            return

        filename = self.selected_item.filename
        reply = QMessageBox.question(
            self, "确认删除", f"确定要删除 '{filename}' 吗？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                os.remove(self.selected_item.file_path)
                self.refresh_list()
                QMessageBox.information(self, "成功", "图片已删除")
            except Exception as e:
                QMessageBox.warning(self, "错误", f"删除失败: {str(e)}")

    def clear_all(self):
        if not os.path.exists(OUTPUT_DIR):
            return

        files = [f for f in os.listdir(OUTPUT_DIR) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
        if not files:
            return

        reply = QMessageBox.question(
            self, "确认清空", f"确定要删除全部 {len(files)} 张图片吗？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            for filename in files:
                try:
                    os.remove(os.path.join(OUTPUT_DIR, filename))
                except:
                    pass
            self.refresh_list()
            QMessageBox.information(self, "成功", "已清空全部图片")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = OutputManager()
    window.show()
    sys.exit(app.exec())
