"""
PCIe Hardware Interface for DAS FPGA Control
High-performance interface for data acquisition and FPGA configuration
Constitution-compliant with <100ms latency and real-time data streaming
"""

import logging
import time
import threading
import numpy as np
from typing import Dict, Any, Optional, Callable, Tuple, Union
from dataclasses import dataclass
from enum import Enum
import queue
from ctypes import *

logger = logging.getLogger(__name__)

try:
    # Try to import required libraries for PCIe access
    import mmap
    import os
    PCI_AVAILABLE = True
except ImportError:
    logger.warning("PCIe libraries not available - using simulation mode")
    PCI_AVAILABLE = False


class AcquisitionMode(Enum):
    """Data acquisition modes"""
    IDLE = "idle"
    RUNNING = "running"
    DEBUG = "debug"
    SINGLE_FRAME = "single_frame"


class FIFOType(Enum):
    """FIFO buffer types"""
    FIFO1 = "fifo1"  # Full raw data stream
    FIFO2 = "fifo2"  # Time-domain processed data
    FIFO3 = "fifo3"  # Frequency-domain data


@dataclass
class FPGAConfiguration:
    """FPGA configuration parameters"""
    pulse_width: int = 100          # Pulse width in clock cycles
    pulse_period: int = 1000       # Pulse period in clock cycles
    acquisition_start: int = 0     # Acquisition window start point
    acquisition_length: int = 10000 # Acquisition window length
    sampling_ratio: float = 1.0    # Time sampling ratio
    spatial_interval: int = 1      # Spatial sampling interval
    differential_mode: str = "reference"  # 'reference' or 'adjacent'


@dataclass
class AcquisitionSession:
    """Data acquisition session information"""
    session_id: str
    start_time: float
    mode: AcquisitionMode
    config: FPGAConfiguration
    is_active: bool = True


@dataclass
class FIFOStatus:
    """FIFO buffer status"""
    fifo_type: FIFOType
    utilization: float  # Buffer utilization percentage
    data_rate: float    # Data rate in MB/s
    overflow_count: int
    underflow_count: int


class SimulatedPCIeDevice:
    """Simulated PCIe FPGA device for development and testing"""

    def __init__(self):
        self.connected = False
        self.config = FPGAConfiguration()
        self.acquisition_mode = AcquisitionMode.IDLE
        self.session_id = None
        self.data_buffer = np.zeros((10000,), dtype=np.float32)
        self.fifo_buffers = {
            FIFOType.FIFO1: {'buffer': [], 'overflow': 0, 'underflow': 0},
            FIFOType.FIFO2: {'buffer': [], 'overflow': 0, 'underflow': 0},
            FIFOType.FIFO3: {'buffer': [], 'overflow': 0, 'underflow': 0},
        }
        self.performance_stats = {
            'samples_processed': 0,
            'total_processing_time': 0.0,
            'max_processing_time': 0.0
        }

    def connect(self) -> bool:
        """Connect to simulated PCIe device"""
        self.connected = True
        logger.info("Connected to simulated PCIe FPGA device")
        return True

    def disconnect(self):
        """Disconnect from simulated PCIe device"""
        self.connected = False
        self.acquisition_mode = AcquisitionMode.IDLE
        logger.info("Disconnected from simulated PCIe FPGA device")

    def configure_fpga(self, config: FPGAConfiguration) -> bool:
        """Configure FPGA parameters"""
        start_time = time.time()

        if not self.connected:
            return False

        self.config = config
        # Simulate configuration delay
        time.sleep(0.005)  # 5ms simulation delay

        processing_time = (time.time() - start_time) * 1000
        self.performance_stats['total_processing_time'] += processing_time
        self.performance_stats['max_processing_time'] = max(
            self.performance_stats['max_processing_time'], processing_time
        )

        return True

    def start_acquisition(self, session_id: str, mode: AcquisitionMode = AcquisitionMode.RUNNING) -> bool:
        """Start data acquisition"""
        if not self.connected:
            return False

        self.session_id = session_id
        self.acquisition_mode = mode

        # Clear FIFO buffers
        for fifo_type in FIFOType:
            self.fifo_buffers[fifo_type]['buffer'].clear()

        logger.info(f"Started acquisition in {mode.value} mode")
        return True

    def stop_acquisition(self) -> bool:
        """Stop data acquisition"""
        if not self.connected:
            return False

        self.acquisition_mode = AcquisitionMode.IDLE
        self.session_id = None
        logger.info("Stopped acquisition")
        return True

    def read_fifo(self, fifo_type: FIFOType, num_samples: int = None) -> np.ndarray:
        """Read data from specified FIFO buffer"""
        start_time = time.time()

        if not self.connected or self.acquisition_mode == AcquisitionMode.IDLE:
            return np.array([])

        # Generate simulated data
        if num_samples is None:
            num_samples = self.config.acquisition_length

        if fifo_type == FIFOType.FIFO1:
            # Raw data stream
            data = self._generate_raw_data(num_samples)
        elif fifo_type == FIFOType.FIFO2:
            # Time-domain processed data
            data = self._generate_time_domain_data(num_samples)
        elif fifo_type == FIFOType.FIFO3:
            # Frequency-domain data
            data = self._generate_frequency_domain_data(num_samples)
        else:
            data = np.array([])

        # Simulate processing delay
        time.sleep(0.001)  # 1ms simulation delay

        processing_time = (time.time() - start_time) * 1000

        # Update performance statistics
        self.performance_stats['samples_processed'] += len(data)
        self.performance_stats['total_processing_time'] += processing_time
        self.performance_stats['max_processing_time'] = max(
            self.performance_stats['max_processing_time'], processing_time
        )

        # Check constitutional compliance (<100ms latency)
        if processing_time > 100:
            logger.warning(f"Constitutional violation: PCIe FIFO read took {processing_time:.2f}ms > 100ms")

        return data

    def _generate_raw_data(self, num_samples: int) -> np.ndarray:
        """Generate simulated raw data"""
        # Simulate Rayleigh backscatter signal
        t = np.linspace(0, 1, num_samples)
        signal = np.random.randn(num_samples) * 0.1
        signal += np.sin(2 * np.pi * 50 * t) * 0.5  # 50 Hz component
        signal += np.sin(2 * np.pi * 120 * t) * 0.3  # 120 Hz component
        return signal.astype(np.float32)

    def _generate_time_domain_data(self, num_samples: int) -> np.ndarray:
        """Generate simulated time-domain processed data"""
        raw_data = self._generate_raw_data(num_samples)
        # Apply some processing
        return np.convolve(raw_data, np.ones(10)/10, mode='same')[:num_samples]

    def _generate_frequency_domain_data(self, num_samples: int) -> np.ndarray:
        """Generate simulated frequency-domain data"""
        raw_data = self._generate_raw_data(num_samples)
        # Compute FFT
        fft_data = np.fft.fft(raw_data)
        return np.abs(fft_data[:num_samples//2]).astype(np.float32)

    def get_fifo_status(self, fifo_type: FIFOType) -> FIFOStatus:
        """Get status of specified FIFO buffer"""
        buffer_info = self.fifo_buffers[fifo_type]
        utilization = len(buffer_info['buffer']) / 10000.0  # Simulate 10k sample buffer

        return FIFOStatus(
            fifo_type=fifo_type,
            utilization=min(utilization * 100, 100.0),
            data_rate=10.0,  # MB/s simulation
            overflow_count=buffer_info['overflow'],
            underflow_count=buffer_info['underflow']
        )


class PCIeInterface:
    """
    PCIe Hardware Interface for FPGA communication and data acquisition
    Constitutional-compliant with <100ms latency requirement
    """

    def __init__(self):
        self.device: Optional[Union[SimulatedPCIeDevice, Any]] = None
        self.current_session: Optional[AcquisitionSession] = None
        self.data_callbacks: Dict[FIFOType, list] = {
            fifo_type: [] for fifo_type in FIFOType
        }
        self.worker_thread = None
        self.stop_event = threading.Event()
        self.command_queue = queue.Queue()
        self.performance_stats = {
            'commands_executed': 0,
            'total_command_time': 0.0,
            'max_command_time': 0.0,
            'data_samples_processed': 0,
            'constitutional_violations': 0  # >100ms processing time
        }
        self.lock = threading.Lock()

    def connect(self) -> bool:
        """Connect to PCIe FPGA device"""
        try:
            if PCI_AVAILABLE and self._try_real_connection():
                logger.info("Connected to real PCIe FPGA device")
            else:
                # Use simulation mode
                logger.info("Using simulation mode for PCIe FPGA device")
                self.device = SimulatedPCIeDevice()
                self.device.connect()

            # Start worker thread
            self._start_worker()
            return True

        except Exception as e:
            logger.error(f"Failed to connect to PCIe device: {e}")
            return False

    def _try_real_connection(self) -> bool:
        """Try to connect to real PCIe device"""
        # This would typically involve:
        # 1. Detecting PCIe devices
        # 2. Memory mapping FPGA registers
        # 3. Verifying device communication
        # For now, always use simulation
        return False

    def disconnect(self):
        """Disconnect from PCIe device"""
        self._stop_worker()

        if self.device:
            self.device.disconnect()
            self.device = None

        logger.info("PCIe interface disconnected")

    def configure_fpga(self, config: FPGAConfiguration, callback: Optional[Callable] = None) -> bool:
        """Configure FPGA parameters"""
        if not self.device:
            return False

        command_data = {
            'type': 'configure',
            'config': config,
            'callback': callback,
            'timestamp': time.time()
        }

        self.command_queue.put(command_data)
        return True

    def start_acquisition(self, session_id: str, mode: AcquisitionMode = AcquisitionMode.RUNNING,
                         callback: Optional[Callable] = None) -> bool:
        """Start data acquisition"""
        if not self.device:
            return False

        command_data = {
            'type': 'start_acquisition',
            'session_id': session_id,
            'mode': mode,
            'callback': callback,
            'timestamp': time.time()
        }

        self.command_queue.put(command_data)
        return True

    def stop_acquisition(self, callback: Optional[Callable] = None) -> bool:
        """Stop data acquisition"""
        if not self.device:
            return False

        command_data = {
            'type': 'stop_acquisition',
            'callback': callback,
            'timestamp': time.time()
        }

        self.command_queue.put(command_data)
        return True

    def register_data_callback(self, fifo_type: FIFOType, callback: Callable[[np.ndarray], None]):
        """Register callback for data from specific FIFO"""
        self.data_callbacks[fifo_type].append(callback)

    def unregister_data_callback(self, fifo_type: FIFOType, callback: Callable):
        """Unregister data callback"""
        if callback in self.data_callbacks[fifo_type]:
            self.data_callbacks[fifo_type].remove(callback)

    def read_fifo_sync(self, fifo_type: FIFOType, num_samples: int = None) -> np.ndarray:
        """Synchronous FIFO read"""
        if not self.device:
            return np.array([])

        return self.device.read_fifo(fifo_type, num_samples)

    def get_fifo_status(self, fifo_type: FIFOType) -> Optional[FIFOStatus]:
        """Get FIFO buffer status"""
        if not self.device:
            return None

        return self.device.get_fifo_status(fifo_type)

    def get_system_status(self) -> Dict[str, Any]:
        """Get overall system status"""
        status = {
            'connected': self.device is not None,
            'acquisition_mode': None,
            'session_id': None,
            'fifo_status': {}
        }

        if self.device:
            if hasattr(self.device, 'acquisition_mode'):
                status['acquisition_mode'] = self.device.acquisition_mode.value
            if hasattr(self.device, 'session_id'):
                status['session_id'] = self.device.session_id

            for fifo_type in FIFOType:
                status['fifo_status'][fifo_type.value] = self.get_fifo_status(fifo_type)

        return status

    def _start_worker(self):
        """Start the worker thread"""
        if self.worker_thread is None:
            self.stop_event.clear()
            self.worker_thread = threading.Thread(
                target=self._worker_loop,
                name="pcie_worker",
                daemon=True
            )
            self.worker_thread.start()

    def _stop_worker(self):
        """Stop the worker thread"""
        if self.worker_thread:
            self.stop_event.set()
            self.worker_thread.join()
            self.worker_thread = None

    def _worker_loop(self):
        """Worker thread for processing commands and data streaming"""
        while not self.stop_event.is_set():
            try:
                # Process commands
                try:
                    command_data = self.command_queue.get_nowait()
                    self._process_command(command_data)
                except queue.Empty:
                    pass

                # Stream data if acquisition is active
                if self.device and hasattr(self.device, 'acquisition_mode'):
                    if self.device.acquisition_mode != AcquisitionMode.IDLE:
                        self._stream_data()

                time.sleep(0.001)  # 1ms loop interval

            except Exception as e:
                logger.error(f"Worker loop error: {e}")

    def _process_command(self, command_data: Dict[str, Any]):
        """Process a command"""
        start_time = time.time()
        command_type = command_data['type']
        callback = command_data.get('callback')
        result = None
        error = None

        try:
            if command_type == 'configure':
                result = self.device.configure_fpga(command_data['config'])
            elif command_type == 'start_acquisition':
                result = self.device.start_acquisition(
                    command_data['session_id'],
                    command_data['mode']
                )
            elif command_type == 'stop_acquisition':
                result = self.device.stop_acquisition()
            else:
                error = f"Unknown command type: {command_type}"

        except Exception as e:
            error = str(e)
            logger.error(f"Command execution failed: {error}")

        # Update performance statistics
        command_time = (time.time() - start_time) * 1000
        with self.lock:
            self.performance_stats['commands_executed'] += 1
            self.performance_stats['total_command_time'] += command_time
            self.performance_stats['max_command_time'] = max(
                self.performance_stats['max_command_time'], command_time
            )

            # Check constitutional compliance
            if command_time > 100:
                self.performance_stats['constitutional_violations'] += 1
                logger.error(f"Constitutional violation: PCIe command took {command_time:.2f}ms > 100ms")

        # Call callback if provided
        if callback:
            try:
                callback(result, error)
            except Exception as e:
                logger.error(f"Callback error: {e}")

    def _stream_data(self):
        """Stream data from active FIFOs"""
        for fifo_type in FIFOType:
            if self.data_callbacks[fifo_type]:
                try:
                    data = self.device.read_fifo(fifo_type, 1000)  # Read 1000 samples
                    if len(data) > 0:
                        for callback in self.data_callbacks[fifo_type]:
                            callback(data)

                        with self.lock:
                            self.performance_stats['data_samples_processed'] += len(data)

                except Exception as e:
                    logger.error(f"Data streaming error for {fifo_type.value}: {e}")

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        with self.lock:
            stats = self.performance_stats.copy()

        if stats['commands_executed'] > 0:
            stats['avg_command_time_ms'] = stats['total_command_time'] / stats['commands_executed']
        else:
            stats['avg_command_time_ms'] = 0.0

        return stats


# Global PCIe interface instance
_global_pcie_interface: Optional[PCIeInterface] = None


def get_pcie_interface() -> PCIeInterface:
    """Get the global PCIe interface instance"""
    global _global_pcie_interface
    if _global_pcie_interface is None:
        _global_pcie_interface = PCIeInterface()
        _global_pcie_interface.connect()
    return _global_pcie_interface


def shutdown_pcie_interface():
    """Shutdown the global PCIe interface"""
    global _global_pcie_interface
    if _global_pcie_interface:
        _global_pcie_interface.disconnect()
        _global_pcie_interface = None