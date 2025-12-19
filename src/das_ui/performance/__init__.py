"""
Performance optimization package for DAS UI System
Contains OpenGL renderer, memory pools, and C++ extensions for high-performance visualization
"""

from .opengl_renderer import (
    WaterfallRenderer, RenderConfig,
    ColormapType, ColormapGenerator, create_waterfall_renderer
)

__all__ = [
    'WaterfallRenderer',
    'RenderConfig',
    'ColormapType',
    'ColormapGenerator',
    'create_waterfall_renderer'
]