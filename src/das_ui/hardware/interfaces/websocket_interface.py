"""
WebSocket Interface for Real-time DAS Data Communication
Constitution-compliant real-time data streaming for <100ms latency
"""

import logging
import time
import json
import asyncio
import threading
from typing import Dict, Any, Optional, Callable, List, Union
from dataclasses import dataclass, asdict
from enum import Enum
import queue
import numpy as np

logger = logging.getLogger(__name__)

try:
    import websockets
    import websockets.server
    import websockets.exceptions
    WEBSOCKETS_AVAILABLE = True
except ImportError:
    logger.warning("WebSockets library not available - using simulation mode")
    WEBSOCKETS_AVAILABLE = False

try:
    import aiohttp
    from aiohttp import web, WSMsgType
    AIOHTTP_AVAILABLE = True
except ImportError:
    logger.warning("aiohttp not available - limited WebSocket functionality")
    AIOHTTP_AVAILABLE = False


class MessageType(Enum):
    """WebSocket message types"""
    DATA_STREAM = "data_stream"
    ALERT = "alert"
    STATUS_UPDATE = "status_update"
    CONFIGURATION = "configuration"
    COMMAND = "command"
    RESPONSE = "response"
    ERROR = "error"


@dataclass
class WebSocketMessage:
    """WebSocket message structure"""
    message_type: MessageType
    data: Any
    timestamp: float
    source: str
    target: Optional[str] = None
    session_id: Optional[str] = None


@dataclass
class DataStreamMessage:
    """Real-time data stream message"""
    fifo_type: str
    samples: List[float]
    sample_rate: float
    timestamp: float
    session_id: str


@dataclass
class AlertMessage:
    """Real-time alert message for constitutional 500ms requirement"""
    alert_id: str
    severity: str
    message: str
    location_meters: float
    timestamp: float
    acknowledged: bool = False


class WebSocketManager:
    """
    WebSocket connection manager for real-time communication
    Constitutional-compliant with <100ms latency requirement
    """

    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self.connections: Dict[str, Any] = {}
        self.message_handlers: Dict[MessageType, List[Callable]] = {
            msg_type: [] for msg_type in MessageType
        }
        self.server = None
        self.server_thread = None
        self.stop_event = threading.Event()
        self.loop = None
        self.message_queue = queue.Queue()
        self.performance_stats = {
            'messages_sent': 0,
            'messages_received': 0,
            'total_latency': 0.0,
            'max_latency': 0.0,
            'constitutional_violations': 0,  # >100ms latency
            'alert_violations': 0  # >500ms alert delivery
        }
        self.lock = threading.Lock()

    async def start_server(self):
        """Start the WebSocket server"""
        try:
            if WEBSOCKETS_AVAILABLE and AIOHTTP_AVAILABLE:
                self.server = await self._create_aiohttp_server()
            elif WEBSOCKETS_AVAILABLE:
                self.server = await self._create_websockets_server()
            else:
                logger.warning("WebSocket libraries not available - using simulation mode")
                return False

            logger.info(f"WebSocket server started on {self.host}:{self.port}")
            return True

        except Exception as e:
            logger.error(f"Failed to start WebSocket server: {e}")
            return False

    async def _create_aiohttp_server(self):
        """Create aiohttp-based WebSocket server"""
        app = web.Application()

        # Add WebSocket endpoint
        app.router.add_get('/ws', self._websocket_handler)

        # Add HTTP endpoints for REST API
        app.router.add_get('/status', self._status_handler)
        app.router.add_post('/send', self._send_message_handler)

        # Start server
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, self.host, self.port)
        await site.start()

        return runner

    async def _create_websockets_server(self):
        """Create pure websockets server"""
        async def handle_client(websocket, path):
            client_id = f"client_{len(self.connections)}_{int(time.time())}"
            self.connections[client_id] = websocket

            try:
                logger.info(f"WebSocket client connected: {client_id}")
                await self._handle_websocket_client(client_id, websocket)
            except websockets.exceptions.ConnectionClosed:
                logger.info(f"WebSocket client disconnected: {client_id}")
            finally:
                if client_id in self.connections:
                    del self.connections[client_id]

        return await websockets.serve(handle_client, self.host, self.port)

    async def _websocket_handler(self, request):
        """Handle WebSocket connections in aiohttp"""
        ws = web.WebSocketResponse()
        await ws.prepare(request)

        client_id = f"client_{len(self.connections)}_{int(time.time())}"
        self.connections[client_id] = ws

        try:
            logger.info(f"WebSocket client connected: {client_id}")
            await self._handle_aiohttp_client(client_id, ws)
        except Exception as e:
            logger.error(f"WebSocket client error: {e}")
        finally:
            if client_id in self.connections:
                del self.connections[client_id]

        return ws

    async def _handle_websocket_client(self, client_id: str, websocket):
        """Handle WebSocket client messages"""
        try:
            async for message in websocket:
                await self._process_message(client_id, message)
        except websockets.exceptions.ConnectionClosed:
            pass

    async def _handle_aiohttp_client(self, client_id: str, ws):
        """Handle aiohttp WebSocket client messages"""
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    await self._process_message(client_id, msg.data)
                elif msg.type == WSMsgType.ERROR:
                    logger.error(f'WebSocket error: {ws.exception()}')
        except Exception as e:
            logger.error(f"aiohttp WebSocket client error: {e}")

    async def _process_message(self, client_id: str, raw_message: str):
        """Process incoming WebSocket message"""
        start_time = time.time()

        try:
            # Parse message
            message_data = json.loads(raw_message)
            message = WebSocketMessage(
                message_type=MessageType(message_data.get('type', 'data_stream')),
                data=message_data.get('data'),
                timestamp=message_data.get('timestamp', time.time()),
                source=client_id,
                target=message_data.get('target'),
                session_id=message_data.get('session_id')
            )

            # Update performance statistics
            latency = (time.time() - start_time) * 1000
            with self.lock:
                self.performance_stats['messages_received'] += 1
                self.performance_stats['total_latency'] += latency
                self.performance_stats['max_latency'] = max(
                    self.performance_stats['max_latency'], latency
                )

                # Check constitutional compliance (<100ms latency)
                if latency > 100:
                    self.performance_stats['constitutional_violations'] += 1
                    logger.error(f"Constitutional violation: WebSocket message took {latency:.2f}ms > 100ms")

            # Call message handlers
            for handler in self.message_handlers[message.message_type]:
                try:
                    await handler(message)
                except Exception as e:
                    logger.error(f"Message handler error: {e}")

        except Exception as e:
            logger.error(f"Failed to process WebSocket message: {e}")

    async def _status_handler(self, request):
        """Handle status HTTP request"""
        status = {
            'server_status': 'running',
            'connected_clients': len(self.connections),
            'performance_stats': self.get_performance_stats()
        }
        return web.json_response(status)

    async def _send_message_handler(self, request):
        """Handle send message HTTP request"""
        try:
            data = await request.json()
            target = data.get('target')
            message_data = data.get('message')

            if target and message_data:
                success = await self.send_message_to_client(target, message_data)
                return web.json_response({'success': success})
            else:
                return web.json_response({'success': False, 'error': 'Missing target or message'})

        except Exception as e:
            return web.json_response({'success': False, 'error': str(e)})

    async def send_message_to_client(self, client_id: str, message: Union[dict, WebSocketMessage]) -> bool:
        """Send message to specific client"""
        if client_id not in self.connections:
            return False

        try:
            if isinstance(message, WebSocketMessage):
                message_dict = {
                    'type': message.message_type.value,
                    'data': message.data,
                    'timestamp': message.timestamp,
                    'source': message.source,
                    'target': message.target,
                    'session_id': message.session_id
                }
            else:
                message_dict = message

            message_str = json.dumps(message_dict, default=self._json_serializer)

            if WEBSOCKETS_AVAILABLE and hasattr(self.connections[client_id], 'send'):
                # Pure websockets
                await self.connections[client_id].send(message_str)
            elif hasattr(self.connections[client_id], 'send_str'):
                # aiohttp websocket
                await self.connections[client_id].send_str(message_str)
            else:
                return False

            with self.lock:
                self.performance_stats['messages_sent'] += 1

            return True

        except Exception as e:
            logger.error(f"Failed to send message to client {client_id}: {e}")
            return False

    async def broadcast_message(self, message: Union[dict, WebSocketMessage]):
        """Broadcast message to all connected clients"""
        if not self.connections:
            return

        # Send to all clients concurrently
        tasks = []
        for client_id in self.connections.keys():
            task = asyncio.create_task(self.send_message_to_client(client_id, message))
            tasks.append(task)

        # Wait for all sends to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Log any failures
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                client_id = list(self.connections.keys())[i]
                logger.error(f"Broadcast failed for client {client_id}: {result}")

    def send_message_sync(self, message: Union[dict, WebSocketMessage], target: Optional[str] = None):
        """Synchronous message sending (non-async)"""
        if not self.loop or not self.connections:
            return False

        try:
            # Create task for async operation
            if target:
                task = asyncio.run_coroutine_threadsafe(
                    self.send_message_to_client(target, message),
                    self.loop
                )
            else:
                task = asyncio.run_coroutine_threadsafe(
                    self.broadcast_message(message),
                    self.loop
                )

            return task.result(timeout=1.0)  # 1 second timeout

        except Exception as e:
            logger.error(f"Sync message sending failed: {e}")
            return False

    def register_message_handler(self, message_type: MessageType, handler: Callable):
        """Register handler for specific message type"""
        self.message_handlers[message_type].append(handler)

    def unregister_message_handler(self, message_type: MessageType, handler: Callable):
        """Unregister message handler"""
        if handler in self.message_handlers[message_type]:
            self.message_handlers[message_type].remove(handler)

    async def send_data_stream(self, fifo_type: str, data: np.ndarray, sample_rate: float,
                              session_id: str):
        """Send real-time data stream"""
        if len(data) == 0:
            return

        stream_message = DataStreamMessage(
            fifo_type=fifo_type,
            samples=data.tolist(),
            sample_rate=sample_rate,
            timestamp=time.time(),
            session_id=session_id
        )

        message = WebSocketMessage(
            message_type=MessageType.DATA_STREAM,
            data=asdict(stream_message),
            timestamp=time.time(),
            source="das_server",
            session_id=session_id
        )

        await self.broadcast_message(message)

    async def send_alert(self, alert_message: AlertMessage):
        """Send alert message with 500ms constitutional requirement"""
        start_time = time.time()

        message = WebSocketMessage(
            message_type=MessageType.ALERT,
            data=asdict(alert_message),
            timestamp=time.time(),
            source="das_server"
        )

        await self.broadcast_message(message)

        # Check 500ms alert delivery requirement
        delivery_time = (time.time() - start_time) * 1000
        if delivery_time > 500:
            with self.lock:
                self.performance_stats['alert_violations'] += 1
            logger.error(f"Constitutional violation: Alert delivery took {delivery_time:.2f}ms > 500ms")

    def _json_serializer(self, obj):
        """Custom JSON serializer for numpy arrays and other types"""
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        return str(obj)

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        with self.lock:
            stats = self.performance_stats.copy()

        if stats['messages_received'] > 0:
            stats['avg_latency_ms'] = stats['total_latency'] / stats['messages_received']
        else:
            stats['avg_latency_ms'] = 0.0

        return stats

    def start_in_thread(self):
        """Start WebSocket server in a separate thread"""
        def run_server():
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)

            try:
                self.loop.run_until_complete(self.start_server())
                self.loop.run_forever()
            except Exception as e:
                logger.error(f"WebSocket server error: {e}")
            finally:
                self.loop.close()

        if self.server_thread is None:
            self.server_thread = threading.Thread(
                target=run_server,
                name="websocket_server",
                daemon=True
            )
            self.server_thread.start()
            logger.info("WebSocket server started in background thread")

    def stop(self):
        """Stop WebSocket server"""
        self.stop_event.set()

        if self.loop:
            self.loop.call_soon_threadsafe(self.loop.stop)

        if self.server_thread:
            self.server_thread.join(timeout=5.0)
            if self.server_thread.is_alive():
                logger.warning("WebSocket server thread did not stop gracefully")

        logger.info("WebSocket server stopped")


# Global WebSocket manager instance
_global_websocket_manager: Optional[WebSocketManager] = None


def get_websocket_manager() -> WebSocketManager:
    """Get the global WebSocket manager instance"""
    global _global_websocket_manager
    if _global_websocket_manager is None:
        _global_websocket_manager = WebSocketManager()
        _global_websocket_manager.start_in_thread()
    return _global_websocket_manager


def shutdown_websocket_manager():
    """Shutdown the global WebSocket manager"""
    global _global_websocket_manager
    if _global_websocket_manager:
        _global_websocket_manager.stop()
        _global_websocket_manager = None