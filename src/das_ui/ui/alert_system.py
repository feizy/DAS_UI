"""
Alert System Widget - Placeholder for User Story 1
Will be fully implemented in User Story 6
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
import logging

logger = logging.getLogger(__name__)


class AlertSystemWidget(QWidget):
    """Alert system widget placeholder"""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Alert System\n(Will be implemented in User Story 6)"))
        self.setLayout(layout)