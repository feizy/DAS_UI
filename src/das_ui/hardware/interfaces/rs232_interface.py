"""
RS232 Hardware Interface for DAS System
Simulated and real RS232 communication for laser and EDFA control
Constitution-compliant with <100ms response time
"""

import logging
import time
import threading
from typing import Dict, Any, Optional, Callable, Union
from dataclasses import dataclass
from enum import Enum
import queue

logger = logging.getLogger(__name__)

try:
    import serial
    import serial.tools.list_ports
    SERIAL_AVAILABLE = True
except ImportError:
    logger.warning("PySerial not available - using simulation mode")
    SERIAL_AVAILABLE = False


class DeviceType(Enum):
    """Types of hardware devices accessible via RS232"""
    LASER = "laser"
    EDFA = "edfa"
    FBG = "fbg"


class DeviceStatus(Enum):
    """Device connection status"""
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    ERROR = "error"
    SIMULATING = "simulating"


@dataclass
class DeviceConfig:
    """Configuration for RS232 device connection"""
    device_type: DeviceType
    port: str
    baudrate: int = 9600
    timeout: float = 1.0
    write_timeout: float = 1.0
    parity: str = 'N'
    stopbits: int = 1
    bytesize: int = 8


@dataclass
class CommandResponse:
    """Response from hardware command"""
    success: bool
    data: Any
    error_message: Optional[str] = None
    response_time_ms: float = 0.0


class SimulatedDevice:
    """Simulated hardware device for development and testing"""

    def __init__(self, device_type: DeviceType):
        self.device_type = device_type
        self.connected = False
        self.parameters = self._get_default_parameters()

    def _get_default_parameters(self) -> Dict[str, Any]:
        """Get default parameters for device type"""
        if self.device_type == DeviceType.LASER:
            return {
                'output_power': 50.0,  # mW
                'wavelength': 1550.0,  # nm
                'temperature': 25.0,    # °C
                'status': 'ok'
            }
        elif self.device_type == DeviceType.EDFA:
            return {
                'gain_forward': 15.0,   # dB
                'gain_backward': 15.0,  # dB
                'mode': 'APC',
                'pump_current': 1000.0, # mA
                'status': 'ok'
            }
        elif self.device_type == DeviceType.FBG:
            return {
                'target_temperature': 25.0,  # °C
                'current_temperature': 25.0,  # °C
                'tec_enabled': True,
                'status': 'ok'
            }
        return {}

    def connect(self) -> bool:
        """Connect to simulated device"""
        self.connected = True
        logger.info(f"Connected to simulated {self.device_type.value}")
        return True

    def disconnect(self):
        """Disconnect from simulated device"""
        self.connected = False
        logger.info(f"Disconnected from simulated {self.device_type.value}")

    def send_command(self, command: str, params: Dict[str, Any] = None) -> CommandResponse:
        """Send command to simulated device"""
        start_time = time.time()

        if not self.connected:
            return CommandResponse(False, None, "Device not connected")

        try:
            # Simulate communication delay
            time.sleep(0.01)  # 10ms simulation delay

            # Parse and execute command
            result = self._execute_command(command, params or {})

            response_time = (time.time() - start_time) * 1000  # Convert to ms

            # Check constitutional compliance (<100ms response)
            if response_time > 100:
                logger.warning(f"Constitutional violation: RS232 command took {response_time:.2f}ms > 100ms")

            return CommandResponse(True, result, None, response_time)

        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            return CommandResponse(False, None, str(e), response_time)

    def _execute_command(self, command: str, params: Dict[str, Any]) -> Any:
        """Execute command on simulated device"""
        command_lower = command.lower()

        if command_lower == 'get_status':
            return self.parameters.copy()
        elif command_lower == 'set_parameter':
            param_name = params.get('name')
            param_value = params.get('value')
            if param_name in self.parameters:
                # Validate parameter ranges
                if self._validate_parameter(param_name, param_value):
                    self.parameters[param_name] = param_value
                    return {'success': True, 'value': param_value}
                else:
                    raise ValueError(f"Invalid parameter value: {param_name}={param_value}")
            else:
                raise ValueError(f"Unknown parameter: {param_name}")
        else:
            raise ValueError(f"Unknown command: {command}")

    def _validate_parameter(self, param_name: str, value: float) -> bool:
        """Validate parameter value ranges"""
        if self.device_type == DeviceType.LASER:
            if param_name == 'output_power':
                return 0 <= value <= 100
            elif param_name == 'wavelength':
                return 1520 <= value <= 1570
            elif param_name == 'temperature':
                return 10 <= value <= 40
        elif self.device_type == DeviceType.EDFA:
            if param_name in ['gain_forward', 'gain_backward']:
                return 0 <= value <= 30
            elif param_name == 'pump_current':
                return 0 <= value <= 2000
        elif self.device_type == DeviceType.FBG:
            if param_name in ['target_temperature', 'current_temperature']:
                return 10 <= value <= 40
        return True


class RS232Interface:
    """
    RS232 Hardware Interface with simulation and real device support
    Constitutional-compliant with <100ms response time requirement
    """

    def __init__(self):
        self.devices: Dict[str, Union[serial.Serial, SimulatedDevice]] = {}
        self.device_configs: Dict[str, DeviceConfig] = {}
        self.connection_status: Dict[str, DeviceStatus] = {}
        self.command_queue = queue.Queue()
        self.response_callbacks: Dict[str, Callable] = {}
        self.worker_thread = None
        self.stop_event = threading.Event()
        self.performance_stats = {
            'commands_sent': 0,
            'total_response_time': 0.0,
            'max_response_time': 0.0,
            'timeouts': 0,
            'constitutional_violations': 0  # >100ms response time
        }
        self.lock = threading.Lock()

    def start(self):
        """Start the interface worker thread"""
        if self.worker_thread is None:
            self.stop_event.clear()
            self.worker_thread = threading.Thread(
                target=self._worker_loop,
                name="rs232_worker",
                daemon=True
            )
            self.worker_thread.start()
            logger.info("RS232 interface started")

    def stop(self):
        """Stop the interface worker thread"""
        if self.worker_thread:
            self.stop_event.set()
            self.worker_thread.join()
            self.worker_thread = None
            logger.info("RS232 interface stopped")

    def connect_device(self, device_id: str, config: DeviceConfig) -> bool:
        """Connect to a device"""
        try:
            if SERIAL_AVAILABLE and self._try_real_connection(config):
                # Real device connection successful
                logger.info(f"Connected to real {config.device_type.value} on {config.port}")
                self.connection_status[device_id] = DeviceStatus.CONNECTED
            else:
                # Use simulation mode
                logger.info(f"Using simulation mode for {config.device_type.value}")
                simulated_device = SimulatedDevice(config.device_type)
                simulated_device.connect()
                self.devices[device_id] = simulated_device
                self.connection_status[device_id] = DeviceStatus.SIMULATING

            self.device_configs[device_id] = config
            return True

        except Exception as e:
            logger.error(f"Failed to connect to device {device_id}: {e}")
            self.connection_status[device_id] = DeviceStatus.ERROR
            return False

    def _try_real_connection(self, config: DeviceConfig) -> bool:
        """Try to connect to real RS232 device"""
        if not SERIAL_AVAILABLE:
            return False

        try:
            ser = serial.Serial(
                port=config.port,
                baudrate=config.baudrate,
                timeout=config.timeout,
                write_timeout=config.write_timeout,
                parity=config.parity,
                stopbits=config.stopbits,
                bytesize=config.bytesize
            )

            # Test connection
            if ser.is_open:
                self.devices[config.port] = ser
                return True
            else:
                ser.close()
                return False

        except Exception as e:
            logger.debug(f"Real connection failed: {e}")
            return False

    def disconnect_device(self, device_id: str):
        """Disconnect from a device"""
        if device_id in self.devices:
            device = self.devices[device_id]
            if SERIAL_AVAILABLE and isinstance(device, serial.Serial):
                if device.is_open:
                    device.close()
            elif isinstance(device, SimulatedDevice):
                device.disconnect()

            del self.devices[device_id]
            del self.device_configs[device_id]
            del self.connection_status[device_id]

            logger.info(f"Disconnected from device {device_id}")

    def send_command_async(self, device_id: str, command: str, params: Dict[str, Any] = None,
                         callback: Optional[Callable] = None) -> bool:
        """Send command asynchronously"""
        if device_id not in self.devices:
            return False

        command_data = {
            'device_id': device_id,
            'command': command,
            'params': params,
            'callback': callback,
            'timestamp': time.time()
        }

        self.command_queue.put(command_data)
        return True

    def send_command_sync(self, device_id: str, command: str, params: Dict[str, Any] = None,
                         timeout: float = 1.0) -> CommandResponse:
        """Send command synchronously with timeout"""
        if device_id not in self.devices:
            return CommandResponse(False, None, "Device not connected")

        start_time = time.time()
        response_holder = {'response': None}

        def callback(response: CommandResponse):
            response_holder['response'] = response

        if not self.send_command_async(device_id, command, params, callback):
            return CommandResponse(False, None, "Failed to queue command")

        # Wait for response
        while response_holder['response'] is None:
            if time.time() - start_time > timeout:
                with self.lock:
                    self.performance_stats['timeouts'] += 1
                return CommandResponse(False, None, "Command timeout")
            time.sleep(0.001)

        return response_holder['response']

    def _worker_loop(self):
        """Worker thread for processing commands"""
        while not self.stop_event.is_set():
            try:
                # Get command from queue
                command_data = self.command_queue.get(timeout=0.1)

                # Execute command
                response = self._execute_command(command_data)

                # Call callback if provided
                if command_data.get('callback'):
                    try:
                        command_data['callback'](response)
                    except Exception as e:
                        logger.error(f"Callback error: {e}")

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Worker loop error: {e}")

    def _execute_command(self, command_data: Dict[str, Any]) -> CommandResponse:
        """Execute command on device"""
        device_id = command_data['device_id']
        command = command_data['command']
        params = command_data.get('params', {})
        timestamp = command_data['timestamp']

        try:
            device = self.devices[device_id]

            if isinstance(device, SimulatedDevice):
                response = device.send_command(command, params)
            elif SERIAL_AVAILABLE and isinstance(device, serial.Serial):
                response = self._send_real_command(device, command, params)
            else:
                response = CommandResponse(False, None, "Invalid device type")

            # Update performance statistics
            response_time = (time.time() - timestamp) * 1000  # Convert to ms
            with self.lock:
                self.performance_stats['commands_sent'] += 1
                self.performance_stats['total_response_time'] += response_time
                self.performance_stats['max_response_time'] = max(
                    self.performance_stats['max_response_time'], response_time
                )

                # Check constitutional compliance
                if response_time > 100:
                    self.performance_stats['constitutional_violations'] += 1
                    logger.error(f"Constitutional violation: RS232 command took {response_time:.2f}ms > 100ms")

            response.response_time_ms = response_time
            return response

        except Exception as e:
            logger.error(f"Command execution failed: {e}")
            return CommandResponse(False, None, str(e))

    def _send_real_command(self, ser: serial.Serial, command: str, params: Dict[str, Any]) -> CommandResponse:
        """Send command to real RS232 device"""
        try:
            # Construct command string
            if params:
                cmd_string = f"{command} {params}\n"
            else:
                cmd_string = f"{command}\n"

            # Send command
            ser.write(cmd_string.encode('utf-8'))
            ser.flush()

            # Read response
            response_line = ser.readline().decode('utf-8').strip()

            # Parse response (implementation specific)
            if response_line.startswith('OK'):
                return CommandResponse(True, response_line[3:].strip())
            elif response_line.startswith('ERROR'):
                return CommandResponse(False, None, response_line[6:].strip())
            else:
                return CommandResponse(True, response_line)

        except Exception as e:
            return CommandResponse(False, None, str(e))

    def get_device_status(self, device_id: str) -> Optional[DeviceStatus]:
        """Get device connection status"""
        return self.connection_status.get(device_id)

    def list_available_ports(self) -> list:
        """List available RS232 ports"""
        if not SERIAL_AVAILABLE:
            return []

        try:
            ports = serial.tools.list_ports.comports()
            return [
                {
                    'device': port.device,
                    'name': port.name,
                    'description': port.description
                }
                for port in ports
            ]
        except Exception as e:
            logger.error(f"Failed to list ports: {e}")
            return []

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        with self.lock:
            stats = self.performance_stats.copy()

        if stats['commands_sent'] > 0:
            stats['avg_response_time_ms'] = stats['total_response_time'] / stats['commands_sent']
        else:
            stats['avg_response_time_ms'] = 0.0

        return stats


# Global RS232 interface instance
_global_rs232_interface: Optional[RS232Interface] = None


def get_rs232_interface() -> RS232Interface:
    """Get the global RS232 interface instance"""
    global _global_rs232_interface
    if _global_rs232_interface is None:
        _global_rs232_interface = RS232Interface()
        _global_rs232_interface.start()
    return _global_rs232_interface


def shutdown_rs232_interface():
    """Shutdown the global RS232 interface"""
    global _global_rs232_interface
    if _global_rs232_interface:
        _global_rs232_interface.stop()
        _global_rs232_interface = None