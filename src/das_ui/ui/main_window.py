"""
Main Application Window for DAS UI System
Constitution-compliant main interface with debug mode state management
"""

import logging
import time
from typing import Dict, Any, Optional
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QMenuBar, QStatusBar, QToolBar, QDockWidget,
    QTabWidget, QLabel, QPushButton, QProgressBar
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot
from PySide6.QtGui import QAction, QIcon, QKeySequence

from .debug_window import DebugWindow
from .config_panel import ConfigPanel
from .visualizations import VisualizationsPanel
from .storage_panel import StoragePanel
from .control_panel import ControlPanel
from .alert_system import AlertSystemWidget
from ..utils.logging import get_performance_logger
from ..performance.threading import performance_context, ThreadPriority

logger = logging.getLogger(__name__)
perf_logger = get_performance_logger()


class MainWindow(QMainWindow):
    """
    Main application window for DAS UI system
    Constitutional requirement: Seamless debug mode transitions with <2s interruption
    """

    # Signals
    debug_mode_toggled = Signal(bool)
    acquisition_started = Signal(str)  # session_id
    acquisition_stopped = Signal()
    configuration_changed = Signal(dict)  # config_data

    def __init__(self):
        super().__init__()
        self.debug_window = None
        self.is_debug_mode = False
        self.debug_transition_start_time = None

        self._setup_ui()
        self._setup_menu_bar()
        self._setup_status_bar()
        self._setup_toolbar()
        self._setup_dock_widgets()
        self._setup_timers()

        logger.info("Main window initialized")

    def _setup_ui(self):
        """Setup main window UI"""
        self.setWindowTitle("Distributed Fiber Optic Sensing UI - Constitution Compliant")
        self.setGeometry(50, 50, 1920, 1080)

        # Central widget - main visualization area
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)

        # Main layout
        main_layout = QVBoxLayout()
        self.central_widget.setLayout(main_layout)

        # Tab widget for different views
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)

        # Status indicator at top
        self.status_indicator = QLabel("System Status: Ready")
        self.status_indicator.setStyleSheet(
            "QLabel { background-color: #4CAF50; color: white; padding: 5px; border-radius: 3px; }"
        )
        main_layout.addWidget(self.status_indicator)

    def _setup_menu_bar(self):
        """Setup application menu bar"""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu('&File')

        load_action = QAction('&Load Data...', self)
        load_action.setShortcut(QKeySequence('Ctrl+O'))
        load_action.triggered.connect(self._load_data)
        file_menu.addAction(load_action)

        save_action = QAction('&Save Configuration', self)
        save_action.setShortcut(QKeySequence('Ctrl+S'))
        save_action.triggered.connect(self._save_configuration)
        file_menu.addAction(save_action)

        file_menu.addSeparator()

        exit_action = QAction('E&xit', self)
        exit_action.setShortcut(QKeySequence('Ctrl+Q'))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Debug menu
        debug_menu = menubar.addMenu('&Debug')

        self.debug_action = QAction('&Signal Debug', self)
        self.debug_action.setCheckable(True)
        self.debug_action.triggered.connect(self._toggle_debug_mode)
        debug_menu.addAction(self.debug_action)

        debug_menu.addSeparator()

        self.auto_refresh_action = QAction('Auto &Refresh', self)
        self.auto_refresh_action.setCheckable(True)
        self.auto_refresh_action.setChecked(True)
        debug_menu.addAction(self.auto_refresh_action)

        # View menu
        view_menu = menubar.addMenu('&View')

        # Add dock widget toggles
        self.config_dock_action = QAction('&Hardware Configuration', self)
        self.config_dock_action.setCheckable(True)
        self.config_dock_action.setChecked(False)
        self.config_dock_action.triggered.connect(lambda: self._toggle_dock_widget('config'))
        view_menu.addAction(self.config_dock_action)

        self.storage_dock_action = QAction('&Data Storage Panel', self)
        self.storage_dock_action.setCheckable(True)
        self.storage_dock_action.setChecked(False)
        self.storage_dock_action.triggered.connect(lambda: self._toggle_dock_widget('storage'))
        view_menu.addAction(self.storage_dock_action)

        self.control_dock_action = QAction('&Acquisition Control Panel', self)
        self.control_dock_action.setCheckable(True)
        self.control_dock_action.setChecked(False)
        self.control_dock_action.triggered.connect(lambda: self._toggle_dock_widget('control'))
        view_menu.addAction(self.control_dock_action)

        self.alert_dock_action = QAction('&Alert System Panel', self)
        self.alert_dock_action.setCheckable(True)
        self.alert_dock_action.setChecked(False)
        self.alert_dock_action.triggered.connect(lambda: self._toggle_dock_widget('alert'))
        view_menu.addAction(self.alert_dock_action)

        # Help menu
        help_menu = menubar.addMenu('&Help')

        about_action = QAction('&About', self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _setup_status_bar(self):
        """Setup application status bar"""
        self.status_bar = self.statusBar()

        # Status labels
        self.mode_label = QLabel("Mode: Normal")
        self.status_bar.addPermanentWidget(self.mode_label)

        self.performance_label = QLabel("Performance: --")
        self.status_bar.addPermanentWidget(self.performance_label)

        # Progress bar for operations
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.status_bar.addPermanentWidget(self.progress_bar)

    def _setup_toolbar(self):
        """Setup main toolbar"""
        toolbar = QToolBar("Main Toolbar")
        self.addToolBar(toolbar)

        # Acquisition controls
        self.start_action = QAction('Start Acquisition', self)
        self.start_action.triggered.connect(self._start_acquisition)
        toolbar.addAction(self.start_action)

        self.stop_action = QAction('Stop Acquisition', self)
        self.stop_action.setEnabled(False)
        self.stop_action.triggered.connect(self._stop_acquisition)
        toolbar.addAction(self.stop_action)

    def _setup_dock_widgets(self):
        """Setup dockable panels"""
        # Configuration panel
        self.config_dock = QDockWidget("Hardware Configuration", self)
        self.config_panel = ConfigPanel()
        self.config_dock.setWidget(self.config_panel)
        self.addDockWidget(Qt.RightDockWidgetArea, self.config_dock)

        # Storage panel
        self.storage_dock = QDockWidget("Data Storage", self)
        self.storage_panel = StoragePanel()
        self.storage_dock.setWidget(self.storage_panel)
        self.addDockWidget(Qt.RightDockWidgetArea, self.storage_dock)

        # Control panel
        self.control_dock = QDockWidget("Acquisition Control", self)
        self.control_panel = ControlPanel()
        self.control_dock.setWidget(self.control_panel)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.control_dock)

        # Alert system
        self.alert_dock = QDockWidget("Alert System", self)
        self.alert_widget = AlertSystemWidget()
        self.alert_dock.setWidget(self.alert_widget)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.alert_dock)

        # Hide all dock widgets by default
        self.config_dock.setVisible(False)
        self.storage_dock.setVisible(False)
        self.control_dock.setVisible(False)
        self.alert_dock.setVisible(False)

        # Connect dock widget visibility changes to menu actions
        self.config_dock.visibilityChanged.connect(lambda visible: self.config_dock_action.setChecked(visible))
        self.storage_dock.visibilityChanged.connect(lambda visible: self.storage_dock_action.setChecked(visible))
        self.control_dock.visibilityChanged.connect(lambda visible: self.control_dock_action.setChecked(visible))
        self.alert_dock.visibilityChanged.connect(lambda visible: self.alert_dock_action.setChecked(visible))

    def _setup_timers(self):
        """Setup periodic timers"""
        # Status update timer
        self.status_timer = QTimer()
        self.status_timer.timeout.connect(self._update_status)
        self.status_timer.start(1000)  # Update every second

        # Performance monitoring timer
        self.performance_timer = QTimer()
        self.performance_timer.timeout.connect(self._update_performance)
        self.performance_timer.start(500)  # Update every 500ms

    @Slot()
    def _toggle_debug_mode(self):
        """Toggle debug window visibility"""
        if self.debug_action.isChecked():
            self._open_debug_window()
        else:
            self._close_debug_window()

    def _open_debug_window(self):
        """Open debug window"""
        start_time = time.time()
        self.debug_transition_start_time = start_time

        with performance_context("enter_debug_mode", ThreadPriority.HIGH):
            try:
                # Create debug window if it doesn't exist (independent window)
                if self.debug_window is None:
                    self.debug_window = DebugWindow(None)  # No parent = independent window
                    # Connect to window closed signal
                    self.debug_window.window_closed.connect(self._on_debug_window_closed)
                    # Connect to debug mode state change signal
                    self.debug_window.debug_mode_changed.connect(self._on_debug_mode_changed)

                # Show debug window
                self.debug_window.show()
                self.debug_window.raise_()
                self.debug_window.activateWindow()

                # Update UI state to show debug window is open (but not debug mode)
                self.debug_action.setChecked(True)
                self.mode_label.setText("Mode: Debug Window Open")
                self.status_indicator.setStyleSheet(
                    "QLabel { background-color: #FFC107; color: black; padding: 5px; border-radius: 3px; }"
                )

                logger.info("Debug window opened (debug mode not active)")

                # Check constitutional compliance (<2 second interruption)
                transition_time = (time.time() - start_time) * 1000
                if transition_time > 2000:
                    logger.error(f"Constitutional violation: Debug mode entry took {transition_time:.2f}ms > 2s")

                logger.info("Debug mode entered")

            except Exception as e:
                logger.error(f"Failed to open debug window: {e}")
                self._close_debug_window()  # Cleanup on failure

    def _on_debug_mode_changed(self, debug_mode_enabled):
        """Handle debug mode state change from debug window"""
        if debug_mode_enabled:
            # Debug mode enabled
            self.mode_label.setText("Mode: Debug Active")
            self.status_indicator.setStyleSheet(
                "QLabel { background-color: #FF5722; color: white; padding: 5px; border-radius: 3px; }"
            )
        else:
            # Debug mode disabled, but window is still open
            self.mode_label.setText("Mode: Debug Window Open")
            self.status_indicator.setStyleSheet(
                "QLabel { background-color: #FFC107; color: black; padding: 5px; border-radius: 3px; }"
            )

    def _on_debug_window_closed(self):
        """Handle debug window closed event"""
        # Update UI state back to normal
        self.debug_action.setChecked(False)
        self.mode_label.setText("Mode: Normal")
        self.status_indicator.setStyleSheet(
            "QLabel { background-color: #4CAF50; color: white; padding: 5px; border-radius: 3px; }"
        )

        # Clear reference to debug window
        self.debug_window = None

        logger.info("Debug window closed")

    def _close_debug_window(self):
        """Close debug window"""
        start_time = time.time()

        with performance_context("exit_debug_mode", ThreadPriority.HIGH):
            try:
                # Close and clean up debug window
                if self.debug_window:
                    # Disconnect signals to prevent double handling
                    try:
                        self.debug_window.window_closed.disconnect()
                        self.debug_window.debug_mode_changed.disconnect()
                    except:
                        pass  # Signals might already be disconnected

                    self.debug_window.close()
                    self.debug_window = None

                # Update UI state back to normal
                self.debug_action.setChecked(False)
                self.mode_label.setText("Mode: Normal")
                self.status_indicator.setStyleSheet(
                    "QLabel { background-color: #4CAF50; color: white; padding: 5px; border-radius: 3px; }"
                )

                logger.info("Debug window closed")

                # Check constitutional compliance (<2 second interruption)
                transition_time = (time.time() - start_time) * 1000
                if transition_time > 2000:
                    logger.error(f"Constitutional violation: Debug mode exit took {transition_time:.2f}ms > 2s")

                logger.info("Debug mode exited")

            except Exception as e:
                logger.error(f"Failed to exit debug mode: {e}")

    @Slot()
    def _start_acquisition(self):
        """Start data acquisition"""
        try:
            session_id = f"session_{int(time.time())}"

            # Update UI state
            self.start_action.setEnabled(False)
            self.stop_action.setEnabled(True)
            self.status_indicator.setStyleSheet(
                "QLabel { background-color: #2196F3; color: white; padding: 5px; border-radius: 3px; }"
            )

            # Emit signal
            self.acquisition_started.emit(session_id)

            logger.info(f"Acquisition started with session {session_id}")

        except Exception as e:
            logger.error(f"Failed to start acquisition: {e}")
            self._stop_acquisition()  # Reset UI state

    @Slot()
    def _stop_acquisition(self):
        """Stop data acquisition"""
        try:
            # Update UI state
            self.start_action.setEnabled(True)
            self.stop_action.setEnabled(False)
            self.status_indicator.setStyleSheet(
                "QLabel { background-color: #4CAF50; color: white; padding: 5px; border-radius: 3px; }"
            )

            # Emit signal
            self.acquisition_stopped.emit()

            logger.info("Acquisition stopped")

        except Exception as e:
            logger.error(f"Failed to stop acquisition: {e}")

    @Slot()
    def _load_data(self):
        """Load data from file"""
        # TODO: Implement file loading dialog
        logger.info("Load data requested")

    @Slot()
    def _save_configuration(self):
        """Save current configuration"""
        # TODO: Implement configuration saving
        logger.info("Save configuration requested")

    @Slot()
    def _toggle_dock_widget(self, dock_name: str):
        """Toggle dock widget visibility"""
        dock_widgets = {
            'config': (self.config_dock, self.config_dock_action),
            'storage': (self.storage_dock, self.storage_dock_action),
            'control': (self.control_dock, self.control_dock_action),
            'alert': (self.alert_dock, self.alert_dock_action)
        }

        if dock_name in dock_widgets:
            dock_widget, menu_action = dock_widgets[dock_name]
            new_visibility = not dock_widget.isVisible()
            dock_widget.setVisible(new_visibility)
            menu_action.setChecked(new_visibility)

    @Slot()
    def _show_about(self):
        """Show about dialog"""
        # TODO: Implement about dialog
        logger.info("About dialog requested")

    @Slot()
    def _update_status(self):
        """Update status display"""
        try:
            # Get system status from control panel
            if hasattr(self.control_panel, 'get_system_status'):
                status = self.control_panel.get_system_status()

                # Update status text based on system state
                if status.get('acquisition_status') == 'running':
                    status_text = "Acquiring Data"
                    color = "#2196F3"  # Blue
                elif status.get('acquisition_status') == 'error':
                    status_text = "System Error"
                    color = "#F44336"  # Red
                else:
                    status_text = "System Ready"
                    color = "#4CAF50"  # Green

                if not self.is_debug_mode:  # Don't override debug mode styling
                    self.status_indicator.setStyleSheet(
                        f"QLabel {{ background-color: {color}; color: white; padding: 5px; border-radius: 3px; }}"
                    )
                    self.status_indicator.setText(f"System Status: {status_text}")

        except Exception as e:
            logger.error(f"Failed to update status: {e}")

    @Slot()
    def _update_performance(self):
        """Update performance display"""
        try:
            # Get performance statistics
            performance_text = "Performance: OK"

            if self.debug_window and self.is_debug_mode:
                stats = self.debug_window.get_performance_stats()
                if 'waveform_rendering' in stats:
                    render_stats = stats['waveform_rendering']
                    render_time = render_stats.get('render_time_ms', 0)
                    fps = render_stats.get('fps', 0)
                    performance_text = f"Debug: {render_time:.1f}ms, {fps:.1f}fps"

            self.performance_label.setText(performance_text)

        except Exception as e:
            logger.error(f"Failed to update performance: {e}")

    def closeEvent(self, event):
        """Handle application close"""
        try:
            # Exit debug mode if active
            if self.is_debug_mode:
                self._exit_debug_mode()

            # Stop acquisition if active
            if self.stop_action.isEnabled():
                self._stop_acquisition()

            logger.info("Application closing")
            super().closeEvent(event)

        except Exception as e:
            logger.error(f"Error during application shutdown: {e}")
            super().closeEvent(event)