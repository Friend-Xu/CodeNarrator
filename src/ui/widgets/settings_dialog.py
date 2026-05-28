"""设置弹窗 — API 配置 + 主题."""

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QComboBox, QGroupBox, QTabWidget, QWidget, QMessageBox,
)

from src.config import load_config, save_config


class SettingsDialog(QDialog):
    """设置弹窗：API 配置 + 外观."""

    theme_changed = Signal(str)

    def __init__(self, parent=None, current_theme="dark"):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setMinimumSize(480, 400)
        self._current_theme = current_theme

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        tabs = QTabWidget()
        tabs.addTab(self._build_api_tab(), "API 配置")
        tabs.addTab(self._build_theme_tab(), "外观")
        layout.addWidget(tabs)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignRight)

        self._load_config()

    def _build_api_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        api_group = QGroupBox("LLM 配置")
        api_layout = QVBoxLayout(api_group)

        prov_row = QHBoxLayout()
        prov_row.addWidget(QLabel("服务商:"))
        self._llm_provider = QComboBox()
        self._llm_provider.addItems(["anthropic", "agent_sdk", "ollama"])
        self._llm_provider.currentTextChanged.connect(self._on_provider_changed)
        prov_row.addWidget(self._llm_provider)
        prov_row.addStretch()
        api_layout.addLayout(prov_row)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("API 密钥:"))
        self._api_key = QLineEdit()
        self._api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._api_key.setPlaceholderText("sk-ant-xxx（可通过环境变量设置）")
        key_row.addWidget(self._api_key)
        api_layout.addLayout(key_row)

        model_row = QHBoxLayout()
        model_row.addWidget(QLabel("模型:"))
        self._model = QLineEdit()
        self._model.setPlaceholderText("claude-sonnet-4-6")
        model_row.addWidget(self._model)
        api_layout.addLayout(model_row)

        url_row = QHBoxLayout()
        url_row.addWidget(QLabel("代理地址:"))
        self._base_url = QLineEdit()
        self._base_url.setPlaceholderText("http://127.0.0.1:16889")
        url_row.addWidget(self._base_url)
        api_layout.addLayout(url_row)

        layout.addWidget(api_group)

        save_btn = QPushButton("保存配置")
        save_btn.setMinimumHeight(36)
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #c4a35a;
                color: #0d0d12;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #d4b36a; }
        """)
        save_btn.clicked.connect(self._save_api_config)
        layout.addWidget(save_btn)

        layout.addStretch()
        return tab

    def _build_theme_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        group = QGroupBox("界面主题")
        g_layout = QVBoxLayout(group)

        row = QHBoxLayout()
        row.addWidget(QLabel("主题:"))
        self._theme_combo = QComboBox()
        self._theme_combo.addItems(["dark", "light"])
        self._theme_combo.setCurrentText(self._current_theme)
        self._theme_combo.currentTextChanged.connect(
            lambda t: self.theme_changed.emit(t)
        )
        row.addWidget(self._theme_combo)
        row.addStretch()
        g_layout.addLayout(row)

        layout.addWidget(group)

        save_btn = QPushButton("保存外观")
        save_btn.setMinimumHeight(36)
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #c4a35a;
                color: #0d0d12;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #d4b36a; }
        """)
        save_btn.clicked.connect(self._save_theme_config)
        layout.addWidget(save_btn)

        layout.addStretch()
        return tab

    def _load_config(self):
        cfg = load_config()
        if cfg.get("llm_provider"):
            self._llm_provider.setCurrentText(cfg["llm_provider"])
        if cfg.get("api_key"):
            self._api_key.setText(cfg["api_key"])
        if cfg.get("model"):
            self._model.setText(cfg["model"])
        if cfg.get("agent_sdk_base_url"):
            self._base_url.setText(cfg["agent_sdk_base_url"])
        if cfg.get("ui_theme"):
            self._theme_combo.setCurrentText(cfg["ui_theme"])

    def _save_api_config(self):
        cfg = load_config()
        cfg["llm_provider"] = self._llm_provider.currentText()
        if self._api_key.text():
            cfg["api_key"] = self._api_key.text()
        if self._model.text():
            cfg["model"] = self._model.text()
        if self._base_url.text():
            cfg["agent_sdk_base_url"] = self._base_url.text()
        save_config(cfg)
        QMessageBox.information(self, "已保存", "API 配置已保存，下次启动生效")

    def _save_theme_config(self):
        cfg = load_config()
        cfg["ui_theme"] = self._theme_combo.currentText()
        save_config(cfg)
        QMessageBox.information(self, "已保存", "主题配置已保存")
        self.theme_changed.emit(self._theme_combo.currentText())

    def _on_provider_changed(self, provider: str):
        self._api_key.setEnabled(provider != "ollama")
        self._model.setPlaceholderText(
            "qwen2.5:7b" if provider == "ollama" else "claude-sonnet-4-6"
        )
        self._base_url.setEnabled(provider == "agent_sdk")
