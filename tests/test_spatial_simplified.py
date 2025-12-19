"""
Test Simplified Spatial Mapping for DAS UI System
Distance-only accuracy testing without complex coordinate transformations
Constitutional compliance testing for ±2.5m distance accuracy requirement
"""

import sys
from pathlib import Path

# Add src to Python path for direct test execution
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
import time
import numpy as np
from unittest.mock import Mock, patch

from das_ui.utils.spatial_simplified import (
    FiberPosition, FiberSegment, SimplifiedSpatialMapper,
    get_simplified_spatial_mapper, validate_distance_position,
    get_distance_position_info, shutdown_simplified_spatial_mapper
)


class TestFiberPosition:
    """Test fiber position functionality"""

    def test_fiber_position_creation(self):
        """Test fiber position creation"""
        position = FiberPosition(distance=100.5, confidence=0.95)

        assert position.distance == 100.5
        assert position.confidence == 0.95

    def test_fiber_position_validation(self):
        """Test fiber position validation"""
        # Valid position
        position = FiberPosition(distance=50.0)
        assert position.distance == 50.0
        assert position.confidence == 1.0

        # Invalid distance
        with pytest.raises(ValueError):
            FiberPosition(distance=-10.0)

        # Invalid confidence
        with pytest.raises(ValueError):
            FiberPosition(distance=50.0, confidence=1.5)


class TestFiberSegment:
    """Test fiber segment functionality"""

    def test_segment_creation(self):
        """Test fiber segment creation"""
        segment = FiberSegment(start_distance=0, end_distance=1000, description="Test segment")

        assert segment.start_distance == 0
        assert segment.end_distance == 1000
        assert segment.description == "Test segment"
        assert segment.length == 1000
        assert segment.accuracy_m == 2.5

    def test_segment_contains_distance(self):
        """Test distance containment check"""
        segment = FiberSegment(500, 1500)

        assert segment.contains_distance(500) is True
        assert segment.contains_distance(1000) is True
        assert segment.contains_distance(1499) is True
        assert segment.contains_distance(1500) is True
        assert segment.contains_distance(499) is False
        assert segment.contains_distance(1501) is False

    def test_segment_relative_position(self):
        """Test relative position calculation"""
        segment = FiberSegment(1000, 2000)

        # Start of segment
        assert segment.get_relative_position(1000) == 0.0
        # End of segment
        assert segment.get_relative_position(2000) == 1.0
        # Middle of segment
        assert segment.get_relative_position(1500) == 0.5
        # 25% through segment
        assert segment.get_relative_position(1250) == 0.25

    def test_segment_relative_position_invalid(self):
        """Test relative position with invalid distance"""
        segment = FiberSegment(1000, 2000)

        with pytest.raises(ValueError):
            segment.get_relative_position(999)  # Before segment
        with pytest.raises(ValueError):
            segment.get_relative_position(2001)  # After segment


class TestSimplifiedSpatialMapper:
    """Test simplified spatial mapper functionality"""

    @pytest.fixture
    def spatial_mapper(self):
        """Create spatial mapper for testing"""
        return SimplifiedSpatialMapper(fiber_length_m=5000, accuracy_target_m=2.5)

    def test_mapper_initialization(self, spatial_mapper):
        """Test mapper initialization"""
        assert spatial_mapper.fiber_length_m == 5000
        assert spatial_mapper.accuracy_target_m == 2.5
        assert len(spatial_mapper.segments) == 1
        assert spatial_mapper.segments[0].start_distance == 0
        assert spatial_mapper.segments[0].end_distance == 5000

    def test_add_segment(self, spatial_mapper):
        """Test adding fiber segments"""
        spatial_mapper.add_segment(1000, 2000, "Middle section", 1.5)
        spatial_mapper.add_segment(3000, 4000, "End section", 3.0)

        assert len(spatial_mapper.segments) == 3
        assert spatial_mapper.segments[0].description == "Main fiber"
        assert spatial_mapper.segments[1].description == "Middle section"
        assert spatial_mapper.segments[2].description == "End section"

        # Verify segments are sorted by start distance
        assert spatial_mapper.segments[0].start_distance == 0
        assert spatial_mapper.segments[1].start_distance == 1000
        assert spatial_mapper.segments[2].start_distance == 3000

    def test_find_segment(self, spatial_mapper):
        """Test finding segments for distances"""
        spatial_mapper.add_segment(1000, 2000, "Middle segment")

        # In main segment
        segment = spatial_mapper.find_segment(500)
        assert segment.description == "Main fiber"

        # In middle segment
        segment = spatial_mapper.find_segment(1500)
        assert segment.description == "Middle segment"

        # Out of range
        segment = spatial_mapper.find_segment(6000)
        assert segment is None

    def test_validate_distance_accuracy_compliant(self, spatial_mapper):
        """Test distance validation within accuracy requirements"""
        # Within 2.5m accuracy
        result = spatial_mapper.validate_distance_accuracy(1000.0, 1002.0)

        assert result['error_m'] == 2.0
        assert result['threshold_m'] == 2.5
        assert result['compliant'] is True
        assert result['violation'] is False
        assert result['segment'] == "Main fiber"

    def test_validate_distance_accuracy_violation(self, spatial_mapper):
        """Test distance validation outside accuracy requirements"""
        # Outside 2.5m accuracy
        result = spatial_mapper.validate_distance_accuracy(1000.0, 1005.0)

        assert result['error_m'] == 5.0
        assert result['threshold_m'] == 2.5
        assert result['compliant'] is False
        assert result['violation'] is True

    def test_get_position_info_valid(self, spatial_mapper):
        """Test getting position info for valid distance"""
        spatial_mapper.add_segment(1000, 2000, "Test segment", 1.0)

        info = spatial_mapper.get_position_info(1500.0)

        assert info['valid'] is True
        assert info['distance'] == 1500.0
        assert info['segment'] == "Test segment"
        assert info['segment_start'] == 1000
        assert info['segment_end'] == 2000
        assert info['relative_position'] == 0.5
        assert info['accuracy_m'] == 1.0

    def test_get_position_info_out_of_range(self, spatial_mapper):
        """Test getting position info for out-of-range distance"""
        info = spatial_mapper.get_position_info(6000.0)

        assert info['valid'] is False
        assert info['distance'] == 6000.0
        assert 'error' in info

    def test_get_position_info_performance(self, spatial_mapper):
        """Test position lookup performance"""
        # Add multiple segments to make it more realistic
        for i in range(10):
            spatial_mapper.add_segment(
                i * 500, (i + 1) * 500,
                f"Segment {i}", 2.5
            )

        # Test performance with multiple lookups
        start_time = time.time()
        for distance in range(0, 5000, 100):
            info = spatial_mapper.get_position_info(distance)
            assert info['valid'] is True

        total_time = (time.time() - start_time) * 1000
        avg_time = total_time / 50  # 50 lookups

        # Should be very fast (<1ms per lookup)
        assert avg_time < 1.0

    def test_constitutional_accuracy_compliance(self, spatial_mapper):
        """Test constitutional accuracy compliance monitoring"""
        # Test compliant distances
        for i in range(10):
            result = spatial_mapper.validate_distance_accuracy(
                i * 100, i * 100 + 1.0  # 1m error, within 2.5m
            )
            assert result['compliant'] is True

        # Test violation
        result = spatial_mapper.validate_distance_accuracy(
            1000, 1005  # 5m error, exceeds 2.5m
        )
        assert result['compliant'] is False

        # Check metrics
        assert spatial_mapper.metrics['accuracy_violations'] == 1

    def test_performance_metrics(self, spatial_mapper):
        """Test performance metrics collection"""
        # Perform several operations
        for i in range(5):
            spatial_mapper.get_position_info(i * 1000)

        stats = spatial_mapper.get_performance_stats()

        assert stats['transformations_performed'] == 5
        assert stats['average_processing_time_us'] > 0
        assert stats['total_processing_time_us'] > 0
        assert stats['constitutional_compliance']['target_accuracy_m'] == 2.5
        assert stats['constitutional_compliance']['target_processing_time_us'] == 50

    def test_get_fiber_overview(self, spatial_mapper):
        """Test fiber configuration overview"""
        spatial_mapper.add_segment(1000, 2000, "Middle", 1.0)
        spatial_mapper.add_segment(2000, 3000, "End", 3.0)

        overview = spatial_mapper.get_fiber_overview()

        assert overview['total_length_m'] == 5000
        assert overview['accuracy_target_m'] == 2.5
        assert overview['segment_count'] == 3

        segments = overview['segments']
        assert len(segments) == 3
        assert segments[0]['description'] == "Main fiber"
        assert segments[1]['description'] == "Middle"
        assert segments[2]['description'] == "End"


class TestGlobalFunctions:
    """Test global convenience functions"""

    def test_get_simplified_spatial_mapper_singleton(self):
        """Test global mapper singleton behavior"""
        shutdown_simplified_spatial_mapper()  # Clear existing

        mapper1 = get_simplified_spatial_mapper()
        mapper2 = get_simplified_spatial_mapper()

        # Should return the same instance
        assert mapper1 is mapper2

        # Test with custom parameters
        mapper3 = get_simplified_spatial_mapper(fiber_length_m=10000, accuracy_target_m=1.0)
        assert mapper3.fiber_length_m == 5000  # Uses existing instance

        shutdown_simplified_spatial_mapper()

    def test_validate_distance_position_function(self):
        """Test convenience validation function"""
        result = validate_distance_position(100.0, 102.0)
        assert result is True  # 2m error < 2.5m

        result = validate_distance_position(100.0, 105.0)
        assert result is False  # 5m error > 2.5m

        shutdown_simplified_spatial_mapper()

    def test_get_distance_position_info_function(self):
        """Test convenience position info function"""
        info = get_distance_position_info(2500.0)

        assert info['valid'] is True
        assert info['distance'] == 2500.0
        assert info['segment'] == "Main fiber"

        shutdown_simplified_spatial_mapper()


class TestIntegration:
    """Integration tests for simplified spatial mapping"""

    def test_end_to_end_workflow(self):
        """Test complete spatial mapping workflow"""
        # Create mapper with specific segments
        mapper = SimplifiedSpatialMapper(fiber_length_m=10000, accuracy_target_m=1.0)
        mapper.add_segment(0, 2000, "Start section", 0.5)
        mapper.add_segment(2000, 5000, "Middle section", 1.0)
        mapper.add_segment(5000, 10000, "End section", 2.0)

        # Test positions throughout fiber
        test_positions = [500, 1500, 3000, 7500]
        for distance in test_positions:
            info = mapper.get_position_info(distance)
            assert info['valid'] is True

        # Test accuracy validation
        compliant_distances = [
            (1000, 1000.4),  # 0.4m error < 0.5m threshold
            (3000, 3000.8),  # 0.8m error < 1.0m threshold
            (8000, 8001.5)  # 1.5m error < 2.0m threshold
        ]

        for measured, expected in compliant_distances:
            result = mapper.validate_distance_accuracy(measured, expected)
            assert result['compliant'] is True

        # Check final statistics
        stats = mapper.get_performance_stats()
        assert stats['accuracy_violations'] == 0
        assert stats['constitutional_compliance']['accuracy_compliant'] is True

    def test_high_performance_accuracy_validation(self):
        """Test high-performance accuracy validation"""
        mapper = SimplifiedSpatialMapper(fiber_length_m=50000)

        # Large batch of accuracy validations
        test_count = 1000
        compliant_count = 0
        violation_count = 0

        start_time = time.time()

        for i in range(test_count):
            # 90% compliant, 10% violations
            if i % 10 == 0:
                # Intentional violation
                result = mapper.validate_distance_accuracy(i * 10, i * 10 + 5)
                if not result['compliant']:
                    violation_count += 1
            else:
                # Compliant measurement
                result = mapper.validate_distance_accuracy(i * 10, i * 10 + 1)
                if result['compliant']:
                    compliant_count += 1

        total_time = (time.time() - start_time) * 1000
        avg_time = total_time / test_count

        # Performance checks
        assert avg_time < 0.1  # <0.1ms per validation
        assert compliant_count >= 890  # At least 89% compliant
        assert violation_count >= 90   # At least 9% violations

        stats = mapper.get_performance_stats()
        assert stats['transformations_performed'] == test_count
        assert stats['accuracy_violations'] >= 90


if __name__ == "__main__":
    pytest.main([__file__])