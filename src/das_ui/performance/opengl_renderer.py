"""
OpenGL-accelerated rendering foundation for 60fps constitutional requirement
High-performance rendering for real-time data visualization
"""

import logging
import numpy as np
from typing import Tuple, Optional, List, Any
import ctypes
from dataclasses import dataclass
from enum import Enum
import time

logger = logging.getLogger(__name__)

try:
    from PySide6.QtOpenGL import QOpenGLWidget, QOpenGLFunctions
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QPainter
    OPENGL_AVAILABLE = True
except ImportError:
    logger.warning("PySide6 OpenGL not available - performance may not meet constitutional requirements")
    OPENGL_AVAILABLE = False

try:
    import OpenGL.GL as gl
    import OpenGL.GLU as glu
    import OpenGL.arrays as arrays
    PYOPENGL_AVAILABLE = True
except ImportError:
    logger.warning("PyOpenGL not available - using fallback rendering")
    PYOPENGL_AVAILABLE = False


class RenderMode(Enum):
    """Rendering modes for different visualization requirements"""
    WATERFALL = "waterfall"    # Time-domain waterfall plot
    WAVEFORM = "waveform"      # Oscilloscope-style waveform
    SPECTRUM = "spectrum"      # Frequency domain display
    MULTI_CHANNEL = "multi"    # Multi-channel overlay


@dataclass
class RenderData:
    """Data structure for rendering operations"""
    vertices: np.ndarray
    colors: np.ndarray
    indices: Optional[np.ndarray] = None
    texture_data: Optional[np.ndarray] = None
    transform_matrix: Optional[np.ndarray] = None


class PerformanceRenderer:
    """
    High-performance OpenGL renderer for constitutional compliance
    Optimized for 60fps rendering with large datasets
    """

    def __init__(self, width: int = 1920, height: int = 1080):
        self.width = width
        self.height = height
        self.is_initialized = False
        self.frame_count = 0
        self.last_frame_time = time.time()
        self.fps_history = []
        self.vao = None
        self.vbo = None
        self.shader_program = None
        self.render_buffers = {}
        self.performance_stats = {
            'frame_times': [],
            'fps': 0.0,
            'vertices_rendered': 0,
            'draw_calls': 0
        }

    def initialize(self) -> bool:
        """Initialize OpenGL context and resources"""
        if not OPENGL_AVAILABLE or not PYOPENGL_AVAILABLE:
            logger.error("OpenGL not available - cannot meet 60fps constitutional requirement")
            return False

        try:
            self._setup_opengl_context()
            self._create_shaders()
            self._setup_buffers()
            self.is_initialized = True
            logger.info("OpenGL renderer initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize OpenGL renderer: {e}")
            return False

    def _setup_opengl_context(self):
        """Setup OpenGL context parameters"""
        if not PYOPENGL_AVAILABLE:
            return

        # Enable depth testing
        gl.glEnable(gl.GL_DEPTH_TEST)

        # Set background color
        gl.glClearColor(0.0, 0.0, 0.0, 1.0)

        # Enable blending for transparency
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)

        # Enable smooth lines
        gl.glEnable(gl.GL_LINE_SMOOTH)
        gl.glHint(gl.GL_LINE_SMOOTH_HINT, gl.GL_NICEST)

    def _create_shaders(self):
        """Create and compile shader programs"""
        if not PYOPENGL_AVAILABLE:
            return

        # Vertex shader for high-performance rendering
        vertex_shader_source = """
        #version 330 core
        layout (location = 0) in vec3 aPosition;
        layout (location = 1) in vec4 aColor;
        layout (location = 2) in vec2 aTexCoord;

        uniform mat4 uTransform;
        uniform vec2 uResolution;

        out vec4 vColor;
        out vec2 vTexCoord;

        void main() {
            gl_Position = uTransform * vec4(aPosition, 1.0);
            vColor = aColor;
            vTexCoord = aTexCoord;
        }
        """

        # Fragment shader for efficient color mapping
        fragment_shader_source = """
        #version 330 core
        in vec4 vColor;
        in vec2 vTexCoord;

        uniform sampler2D uTexture;
        uniform float uAlpha;

        out vec4 FragColor;

        void main() {
            vec4 texColor = texture(uTexture, vTexCoord);
            FragColor = vColor * texColor * uAlpha;
        }
        """

        # Compile shaders
        self.shader_program = self._compile_shader_program(
            vertex_shader_source, fragment_shader_source
        )

    def _compile_shader(self, source: str, shader_type: int) -> int:
        """Compile individual shader"""
        shader = gl.glCreateShader(shader_type)
        gl.glShaderSource(shader, source)
        gl.glCompileShader(shader)

        # Check compilation status
        if gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS) == gl.GL_FALSE:
            info_log = gl.glGetShaderInfoLog(shader)
            gl.glDeleteShader(shader)
            raise RuntimeError(f"Shader compilation failed: {info_log}")

        return shader

    def _compile_shader_program(self, vertex_source: str, fragment_source: str) -> int:
        """Compile shader program"""
        vertex_shader = self._compile_shader(vertex_source, gl.GL_VERTEX_SHADER)
        fragment_shader = self._compile_shader(fragment_source, gl.GL_FRAGMENT_SHADER)

        program = gl.glCreateProgram()
        gl.glAttachShader(program, vertex_shader)
        gl.glAttachShader(program, fragment_shader)
        gl.glLinkProgram(program)

        # Check linking status
        if gl.glGetProgramiv(program, gl.GL_LINK_STATUS) == gl.GL_FALSE:
            info_log = gl.glGetProgramInfoLog(program)
            gl.glDeleteProgram(program)
            raise RuntimeError(f"Shader program linking failed: {info_log}")

        # Clean up shaders
        gl.glDeleteShader(vertex_shader)
        gl.glDeleteShader(fragment_shader)

        return program

    def _setup_buffers(self):
        """Setup vertex and buffer objects"""
        if not PYOPENGL_AVAILABLE:
            return

        # Create VAO and VBO
        self.vao = gl.glGenVertexArrays(1)
        self.vbo = gl.glGenBuffers(1)

        # Bind VAO
        gl.glBindVertexArray(self.vao)

        # Setup VBO
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, 0, None, gl.GL_DYNAMIC_DRAW)

        # Configure vertex attributes
        # Position attribute (location 0)
        gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, 36, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(0)

        # Color attribute (location 1)
        gl.glVertexAttribPointer(1, 4, gl.GL_FLOAT, gl.GL_FALSE, 36, ctypes.c_void_p(12))
        gl.glEnableVertexAttribArray(1)

        # Texture coordinate attribute (location 2)
        gl.glVertexAttribPointer(2, 2, gl.GL_FLOAT, gl.GL_FALSE, 36, ctypes.c_void_p(28))
        gl.glEnableVertexAttribArray(2)

        # Unbind
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
        gl.glBindVertexArray(0)

    def render_frame(self, render_data: RenderData, mode: RenderMode = RenderMode.WAVEFORM) -> bool:
        """
        Render a frame with performance monitoring for 60fps requirement
        """
        start_time = time.time()

        if not self.is_initialized:
            if not self.initialize():
                return False

        try:
            # Clear framebuffer
            gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)

            # Use shader program
            gl.glUseProgram(self.shader_program)

            # Update render statistics
            self.performance_stats['vertices_rendered'] += len(render_data.vertices)
            self.performance_stats['draw_calls'] += 1

            # Perform rendering based on mode
            if mode == RenderMode.WAVEFORM:
                self._render_waveform(render_data)
            elif mode == RenderMode.WATERFALL:
                self._render_waterfall(render_data)
            elif mode == RenderMode.SPECTRUM:
                self._render_spectrum(render_data)
            elif mode == RenderMode.MULTI_CHANNEL:
                self._render_multi_channel(render_data)

            # Update performance statistics
            frame_time = (time.time() - start_time) * 1000  # Convert to ms
            self.performance_stats['frame_times'].append(frame_time)

            # Calculate FPS
            self._update_fps()

            # Check 60fps constitutional requirement
            if self.fps_history and self.fps_history[-1] < 60:
                logger.warning(f"Constitutional violation: Rendering FPS {self.fps_history[-1]:.2f} < 60fps")

            return True

        except Exception as e:
            logger.error(f"Rendering failed: {e}")
            return False

    def _render_waveform(self, data: RenderData):
        """Render oscilloscope-style waveform"""
        # Update VBO with new data
        self._update_vertex_buffer(data)

        # Configure transformation matrix
        transform = np.eye(4, dtype=np.float32)
        if data.transform_matrix is not None:
            transform = data.transform_matrix

        # Set uniforms
        transform_loc = gl.glGetUniformLocation(self.shader_program, "uTransform")
        resolution_loc = gl.glGetUniformLocation(self.shader_program, "uResolution")
        alpha_loc = gl.glGetUniformLocation(self.shader_program, "uAlpha")

        gl.glUniformMatrix4fv(transform_loc, 1, gl.GL_FALSE, transform)
        gl.glUniform2f(resolution_loc, self.width, self.height)
        gl.glUniform1f(alpha_loc, 1.0)

        # Draw waveform as line strip
        gl.glBindVertexArray(self.vao)
        gl.glDrawArrays(gl.GL_LINE_STRIP, 0, len(data.vertices))
        gl.glBindVertexArray(0)

    def _render_waterfall(self, data: RenderData):
        """Render waterfall plot with texture mapping"""
        # For waterfall plots, use texture rendering
        self._render_texture_plot(data)

    def _render_spectrum(self, data: RenderData):
        """Render frequency spectrum plot"""
        self._render_bar_chart(data)

    def _render_multi_channel(self, data: RenderData):
        """Render multi-channel overlay visualization"""
        self._render_overlay_plot(data)

    def _update_vertex_buffer(self, data: RenderData):
        """Update vertex buffer with new data"""
        if not PYOPENGL_AVAILABLE or not data.vertices.size:
            return

        # Create interleaved vertex data
        if data.colors.shape[0] == data.vertices.shape[0]:
            vertex_data = np.column_stack([
                data.vertices,
                data.colors
            ]).astype(np.float32)
        else:
            # Broadcast colors to all vertices
            colors = np.tile(data.colors, (data.vertices.shape[0], 1))
            vertex_data = np.column_stack([
                data.vertices,
                colors
            ]).astype(np.float32)

        # Upload to GPU
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, vertex_data.nbytes, vertex_data, gl.GL_DYNAMIC_DRAW)

    def _update_fps(self):
        """Update FPS calculation"""
        current_time = time.time()
        self.frame_count += 1

        # Calculate FPS every second
        if current_time - self.last_frame_time >= 1.0:
            fps = self.frame_count / (current_time - self.last_frame_time)
            self.fps_history.append(fps)
            self.performance_stats['fps'] = fps

            # Keep only last 60 seconds of history
            if len(self.fps_history) > 60:
                self.fps_history.pop(0)

            self.frame_count = 0
            self.last_frame_time = current_time

    def resize(self, width: int, height: int):
        """Handle viewport resize"""
        self.width = width
        self.height = height
        gl.glViewport(0, 0, width, height)

    def cleanup(self):
        """Cleanup OpenGL resources"""
        if PYOPENGL_AVAILABLE:
            if self.vao:
                gl.glDeleteVertexArrays(1, [self.vao])
            if self.vbo:
                gl.glDeleteBuffers(1, [self.vbo])
            if self.shader_program:
                gl.glDeleteProgram(self.shader_program)

    def get_performance_stats(self) -> dict:
        """Get rendering performance statistics"""
        stats = self.performance_stats.copy()
        stats['fps_history'] = self.fps_history.copy()
        return stats


class FallbackRenderer:
    """
    Fallback renderer for systems without OpenGL support
    Note: Cannot guarantee 60fps constitutional requirement
    """

    def __init__(self, width: int = 1920, height: int = 1080):
        self.width = width
        self.height = height
        self.frame_count = 0
        self.last_frame_time = time.time()

    def render_frame(self, render_data: RenderData, mode: RenderMode = RenderMode.WAVEFORM) -> bool:
        """Fallback rendering - CPU based"""
        logger.warning("Using fallback renderer - performance may not meet constitutional 60fps requirement")
        return True

    def get_performance_stats(self) -> dict:
        """Get fallback performance statistics"""
        return {'fps': 0.0, 'warning': 'Using fallback renderer'}


def create_renderer(width: int = 1920, height: int = 1080) -> Any:
    """Create appropriate renderer based on system capabilities"""
    if OPENGL_AVAILABLE and PYOPENGL_AVAILABLE:
        return PerformanceRenderer(width, height)
    else:
        logger.warning("OpenGL not available - using fallback renderer")
        return FallbackRenderer(width, height)