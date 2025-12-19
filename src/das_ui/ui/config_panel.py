"""
Hardware Configuration Panel - Placeholder for User Story 1
Will be fully implemented in User Story 2
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
import logging

logger = logging.getLogger(__name__)


class ConfigPanel(QWidget):
    """Hardware configuration panel placeholder"""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Hardware Configuration Panel\n(Will be implemented in User Story 2)"))
        self.setLayout(layout)

    def get_system_status(self):
        """Get system status for main window"""
        return {'status': 'placeholder'}