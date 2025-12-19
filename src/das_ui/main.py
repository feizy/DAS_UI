"""
Distributed Fiber Optic Sensing UI - Main Application Entry Point
Constitution-compliant production-ready desktop application
"""

import sys
import logging
import time
import os
from pathlib import Path

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import required modules
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel
from PySide6.QtCore import Qt, QTimer, Signal, Slot
from PySide6.QtGui import QIcon

from das_ui.ui.main_window import MainWindow
from das_ui.utils.logging import setup_logging, log_system_info, get_performance_logger
from das_ui.performance.threading import get_thread_manager, shutdown_thread_manager
from das_ui.hardware.interfaces.rs232_interface import get_rs232_interface, shutdown_rs232_interface
from das_ui.hardware.interfaces.pcie_interface import get_pcie_interface, shutdown_pcie_interface
from das_ui.hardware.interfaces.websocket_interface import get_websocket_manager, shutdown_websocket_manager


logger = logging.getLogger(__name__)


class DASApplication:
    """Main application class for DAS UI system"""

    def __init__(self):
        self.app = None
        self.main_window = None
        self.startup_time = time.time()
        self.is_running = False

    def initialize(self) -> bool:
        """Initialize application components"""
        print("Initializing DAS UI System...")
        print("=" * 50)

        # Setup logging first
        perf_logger = setup_logging("INFO")
        logger.info("DAS UI System starting up")

        # Log system information
        log_system_info()

        # Create Qt application
        self.app = QApplication(sys.argv)
        self.app.setApplicationName("Distributed Fiber Optic Sensing UI")
        self.app.setApplicationVersion("1.0.0")
        self.app.setOrganizationName("DAS Systems")

        # Set application style for professional appearance
        self.app.setStyle('Fusion')

        # Initialize thread manager
        logger.info("Initializing thread manager...")
        thread_manager = get_thread_manager()

        # Initialize hardware interfaces
        logger.info("Initializing hardware interfaces...")
        rs232_interface = get_rs232_interface()
        pcie_interface = get_pcie_interface()

        # Initialize WebSocket manager
        logger.info("Initializing WebSocket manager...")
        websocket_manager = get_websocket_manager()

        # Create main window
        logger.info("Creating main window...")
        self.main_window = MainWindow()

        # Connect application signals
        self._connect_signals()

        # Check startup time
        startup_time = (time.time() - self.startup_time) * 1000
        logger.info(f"Application initialized in {startup_time:.2f}ms")

        # Check constitutional compliance (<3 second startup requirement)
        if startup_time > 3000:
            logger.error(f"Constitutional violation: Application startup took {startup_time:.2f}ms > 3s")
        else:
            logger.info("✅ Constitutional requirement met: Startup time < 3s")

        print("✅ DAS UI System initialized successfully!")
        return True

    def _connect_signals(self):
        """Connect application signals"""
        # Connect main window signals
        if self.main_window:
            self.main_window.acquisition_started.connect(self._on_acquisition_started)
            self.main_window.acquisition_stopped.connect(self._on_acquisition_stopped)
            self.main_window.debug_mode_toggled.connect(self._on_debug_mode_toggled)

    def _on_acquisition_started(self, session_id: str):
        """Handle acquisition started signal"""
        logger.info(f"Acquisition started: {session_id}")

    def _on_acquisition_stopped(self):
        """Handle acquisition stopped signal"""
        logger.info("Acquisition stopped")

    def _on_debug_mode_toggled(self, enabled: bool):
        """Handle debug mode toggle signal"""
        logger.info(f"Debug mode: {'Enabled' if enabled else 'Disabled'}")

    def run(self) -> int:
        """Run the application"""
        if not self.main_window:
            logger.error("Main window not initialized")
            return 1

        try:
            # Show main window
            self.main_window.show()
            self.main_window.raise_()
            self.main_window.activateWindow()

            self.is_running = True
            logger.info("DAS UI System running")

            print("\n" + "=" * 50)
            print("🚀 DAS UI System is running!")
            print("📊 Constitutional compliance monitoring active")
            print("⚡ Performance targets: <100ms latency, 60fps rendering")
            print("🔍 Signal debugging window available via Debug menu")
            print("❌ Close the window to exit")
            print("=" * 50)

            # Run Qt application loop
            return self.app.exec()

        except Exception as e:
            logger.error(f"Application runtime error: {e}", exc_info=True)
            print(f"❌ Application error: {e}")
            return 1

    def shutdown(self):
        """Shutdown application components"""
        if not self.is_running:
            return

        try:
            logger.info("Shutting down DAS UI System...")

            # Close main window
            if self.main_window:
                self.main_window.close()

            # Shutdown WebSocket manager
            shutdown_websocket_manager()

            # Shutdown hardware interfaces
            shutdown_rs232_interface()
            shutdown_pcie_interface()

            # Shutdown thread manager
            shutdown_thread_manager()

            # Get performance summary
            perf_logger = get_performance_logger()
            perf_summary = perf_logger.get_performance_summary()
            logger.info("Performance summary:")
            for key, data in perf_summary.items():
                if isinstance(data, dict):
                    logger.info(f"  {key}:")
                    for subkey, value in data.items():
                        logger.info(f"    {subkey}: {value}")
                else:
                    logger.info(f"  {key}: {data}")

            logger.info("DAS UI System shutdown complete")

        except Exception as e:
            logger.error(f"Error during shutdown: {e}")
        finally:
            self.is_running = False


def main():
    """Main entry point"""
    das_app = DASApplication()

    # Initialize application
    das_app.initialize()

    try:
        # Run application
        exit_code = das_app.run()
        return exit_code
    except KeyboardInterrupt:
        print("\n🛑 Application interrupted by user")
        return 0
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        return 1
    finally:
        # Ensure cleanup
        das_app.shutdown()


if __name__ == "__main__":
    sys.exit(main())