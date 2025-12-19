#!/usr/bin/env python3
"""
Real Data Simulation Test for DAS Visualization System
Tests visualization components with realistic DAS data patterns
"""

import sys
import numpy as np
import time
from pathlib import Path
import json

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def generate_realistic_das_data():
    """Generate realistic DAS data simulation"""
    print("Generating Realistic DAS Data...")

    # DAS system parameters
    fiber_length_m = 50000  # 50km fiber
    spatial_points = 1000   # Number of sensing points
    duration_seconds = 60   # 1 minute of data
    sample_rate_hz = 2000   # 2kHz sampling
    time_samples = duration_seconds * sample_rate_hz

    print(f"  Parameters: {spatial_points} points, {duration_seconds}s, {sample_rate_hz}Hz")

    # Create spatial coordinates (0-50km)
    spatial_coords = np.linspace(0, fiber_length_m, spatial_points)

    # Create time coordinates
    time_coords = np.linspace(0, duration_seconds, time_samples)

    # Initialize data arrays
    fifo2_data = np.zeros((time_samples, spatial_points))

    # Simulate realistic DAS signals
    print("  Adding realistic signal patterns...")

    for i in range(time_samples):
        t = time_coords[i]

        # 1. Ambient noise (microseismic)
        noise = np.random.normal(0, 0.1, spatial_points)

        # 2. Ground roll (low-frequency surface waves)
        ground_roll = 0.05 * np.sin(2 * np.pi * 2 * t + spatial_coords / 10000)

        # 3. Vehicle detection event at 15km
        if 10 <= t <= 30:  # Event lasts 20 seconds
            vehicle_pos = 15000 + 500 * (t - 10)  # Moving vehicle
            vehicle_width = 200
            vehicle_signal = 0.8 * np.exp(-((spatial_coords - vehicle_pos) / vehicle_width) ** 2)
            vehicle_signal *= np.sin(2 * np.pi * 50 * t)  # 50Hz vibration
        else:
            vehicle_signal = np.zeros(spatial_points)

        # 4. Pipeline leak at 35km (continuous low-frequency)
        leak_signal = 0.3 * np.exp(-((spatial_coords - 35000) / 500) ** 2)
        leak_signal *= (1 + 0.5 * np.sin(2 * np.pi * 0.5 * t))  # 0.5Hz variation

        # 5. Seismic event at 25km
        if 25 <= t <= 35:  # Event lasts 10 seconds
            seismic_amplitude = 1.2 * np.exp(-(t - 30) ** 2 / 4)  # Gaussian envelope
            seismic_signal = seismic_amplitude * np.exp(-((spatial_coords - 25000) / 2000) ** 2)
            seismic_signal *= np.sin(2 * np.pi * 20 * t)  # 20Hz dominant frequency
        else:
            seismic_signal = np.zeros(spatial_points)

        # 6. Temperature drift (very low frequency)
        temp_drift = 0.02 * np.sin(2 * np.pi * 0.01 * t) * np.ones(spatial_points)

        # Combine all signals
        fifo2_data[i, :] = (noise + ground_roll + vehicle_signal +
                           leak_signal + seismic_signal + temp_drift)

        # Progress indicator
        if i % (time_samples // 10) == 0:
            progress = (i / time_samples) * 100
            print(f"    Progress: {progress:.0f}%")

    print(f"  + Generated realistic data: {fifo2_data.shape}")
    return fifo2_data, spatial_coords, time_coords

def test_fft_processing_with_real_data(fifo2_data, spatial_coords):
    """Test FFT processing with realistic DAS data"""
    print("\nTesting FFT Processing with Real Data...")

    from das_ui.processing.fft_processor import FFTProcessor, FFTConfig, WindowFunction

    # Configure FFT for DAS processing
    fft_config = FFTConfig(
        sample_rate=2000.0,
        window_size=1024,
        frequency_range=(10.0, 500.0),  # DAS typical range
        window_function=WindowFunction.HANNING,
        use_dc_removal=True,
        apply_detrending=True
    )

    processor = FFTProcessor(fft_config)
    print("  + FFT processor configured")

    # Test multiple spatial locations
    test_locations = [0, 250, 500, 750, 999]  # Indices along fiber
    test_distances = [spatial_coords[i] for i in test_locations]

    results = {}
    processing_times = []

    for idx, distance in zip(test_locations, test_distances):
        print(f"  Processing location at {distance/1000:.1f}km...")

        # Extract time series for this location
        time_signal = fifo2_data[:, idx]

        # Process with FFT
        start_time = time.time()
        fft_result = processor.process_signal(time_signal)
        processing_time = (time.time() - start_time) * 1000
        processing_times.append(processing_time)

        # Store results
        results[distance] = {
            'fft_result': fft_result,
            'processing_time_ms': processing_time,
            'peak_frequencies': fft_result['peak_frequencies'],
            'spectral_centroid': fft_result['spectral_centroid']
        }

        print(f"    Processing time: {processing_time:.2f}ms")
        print(f"    Spectral centroid: {fft_result['spectral_centroid']:.1f}Hz")
        print(f"    Peak frequencies: {len(fft_result['peak_frequencies'])} found")

    avg_processing_time = sum(processing_times) / len(processing_times)
    print(f"\n  + FFT processing complete")
    print(f"  Average processing time: {avg_processing_time:.2f}ms per location")
    print(f"  Processing rate: {1000/avg_processing_time:.1f} locations/second")

    return results

def test_waterfall_processing_with_real_data(fifo2_data):
    """Test waterfall data processing with realistic data"""
    print("\nTesting Waterfall Processing with Real Data...")

    from das_ui.processing.fft_processor import FFTProcessor, FFTConfig

    # Use smaller subset for waterfall testing (to manage memory)
    spatial_subset = 200  # First 200 spatial points
    time_subset = 2000    # First 2000 time points

    fifo2_subset = fifo2_data[:time_subset, :spatial_subset]
    print(f"  Using data subset: {fifo2_subset.shape}")

    # Configure FFT processor
    fft_config = FFTConfig(
        sample_rate=2000.0,
        window_size=min(1024, time_subset),
        frequency_range=(10.0, 200.0),  # Lower range for testing
        window_function=WindowFunction.HANNING
    )

    processor = FFTProcessor(fft_config)

    # Process waterfall data
    start_time = time.time()
    frequency_waterfall = processor.process_waterfall_data(fifo2_subset.T)
    processing_time = (time.time() - start_time) * 1000

    print(f"  + Waterfall processing complete")
    print(f"  Output shape: {frequency_waterfall.shape}")
    print(f"  Processing time: {processing_time:.2f}ms")
    print(f"  Processing rate: {frequency_waterfall.size / processing_time * 1000:.0f} samples/second")

    return frequency_waterfall, processing_time

def test_spatial_mapping_with_real_data(spatial_coords):
    """Test spatial mapping with real fiber coordinates"""
    print("\nTesting Spatial Mapping with Real Coordinates...")

    from das_ui.utils.spatial_simplified import get_simplified_spatial_mapper

    # Get spatial mapper
    mapper = get_simplified_spatial_mapper(fiber_length_m=50000.0)
    print("  + Spatial mapper initialized")

    # Test various positions along the fiber
    test_positions = [
        100.0,      # Start of fiber
        5000.0,     # 5km mark
        15000.0,    # 15km (vehicle location)
        25000.0,    # 25km (seismic event)
        35000.0,    # 35km (pipeline leak)
        50000.0     # End of fiber
    ]

    for pos in test_positions:
        start_time = time.time()
        info = mapper.get_position_info(pos)
        lookup_time = (time.time() - start_time) * 1000

        assert info['valid'] == True
        assert 'accuracy_m' in info
        assert 'segment' in info

        print(f"  Position {pos/1000:.1f}km: {info['segment']} (lookup: {lookup_time:.3f}ms)")

    # Test accuracy validation
    print("  Testing accuracy validation...")

    # Test within tolerance
    accuracy_result = mapper.validate_distance_accuracy(25000.0, 25002.0)  # 2m error
    assert accuracy_result['compliant'] == True
    print(f"    2m error at 25km: Compliant ✓")

    # Test beyond tolerance
    accuracy_result = mapper.validate_distance_accuracy(25000.0, 25005.0)  # 5m error
    assert accuracy_result['compliant'] == False
    print(f"    5m error at 25km: Non-compliant ✓")

    print("  ✓ Spatial mapping tests complete")

    return mapper

def test_opengl_rendering_with_real_data(frequency_waterfall):
    """Test OpenGL rendering with real processed data"""
    print("\nTesting OpenGL Rendering with Real Data...")

    from das_ui.performance.opengl_renderer import create_waterfall_renderer

    # Create renderer
    renderer = create_waterfall_renderer()
    assert renderer.initialize() == True
    print("  ✓ OpenGL renderer initialized")

    # Test rendering with real frequency data
    test_data = frequency_waterfall[:100, :50]  # Use subset for testing
    print(f"  Rendering data shape: {test_data.shape}")

    # Perform multiple render tests
    render_times = []
    for i in range(5):
        start_time = time.time()
        success = renderer.render(test_data)
        render_time = (time.time() - start_time) * 1000

        assert success == True
        render_times.append(render_time)
        print(f"    Render {i+1}: {render_time:.2f}ms")

    avg_render_time = sum(render_times) / len(render_times)
    print(f"  ✓ Rendering complete")
    print(f"  Average render time: {avg_render_time:.2f}ms")
    print(f"  Maximum render rate: {1000/avg_render_time:.1f} FPS")

    return avg_render_time

def test_constitutional_compliance():
    """Test constitutional compliance with real data processing"""
    print("\nTesting Constitutional Compliance...")

    from das_ui.ui.visualizations import VisualizationConfig

    # Create configuration
    config = VisualizationConfig(
        target_fps=60,
        refresh_rate=10,
        spatial_accuracy=2.5,
        max_latency_ms=100
    )

    # Validate compliance
    compliance = config.validate_constitutional_compliance()

    print("  Constitutional Requirements:")
    print(f"    60fps target: {'✓' if compliance['fps_compliant'] else '✗'}")
    print(f"    ≥10fps refresh: {'✓' if compliance['refresh_rate_compliant'] else '✗'}")
    print(f"    ±2.5m accuracy: {'✓' if compliance['spatial_accuracy_compliant'] else '✗'}")
    print(f"    <100ms latency: {'✓' if compliance['latency_compliant'] else '✗'}")

    assert all(compliance.values()), "Constitutional compliance failed"
    print("  ✓ All constitutional requirements met")

    return compliance

def analyze_real_data_results(fft_results, waterfall_processing_time, render_time):
    """Analyze results from real data testing"""
    print("\n" + "="*60)
    print("REAL DATA ANALYSIS RESULTS")
    print("="*60)

    print("\n📊 FFT Processing Analysis:")
    for distance, result in fft_results.items():
        freq_range = result['fft_result']['frequencies']
        mag_range = result['fft_result']['magnitude']
        peaks = result['peak_frequencies']

        print(f"  {distance/1000:.1f}km location:")
        print(f"    Frequency range: {freq_range[0]:.1f} - {freq_range[-1]:.1f} Hz")
        print(f"    Magnitude range: {np.min(mag_range):.3f} - {np.max(mag_range):.3f}")
        print(f"    Spectral centroid: {result['spectral_centroid']:.1f} Hz")
        print(f"    Peak count: {len(peaks)}")
        if len(peaks) > 0:
            print(f"    Dominant peaks: {peaks[:3]} Hz")

    print(f"\n⚡ Performance Analysis:")
    avg_fft_time = np.mean([r['processing_time_ms'] for r in fft_results.values()])
    print(f"  Average FFT processing: {avg_fft_time:.2f}ms per location")
    print(f"  Waterfall processing: {waterfall_processing_time:.2f}ms")
    print(f"  OpenGL rendering: {render_time:.2f}ms")

    total_latency = avg_fft_time + waterfall_processing_time + render_time
    print(f"  Total estimated latency: {total_latency:.2f}ms")

    print(f"\n🎯 Constitutional Compliance:")
    print(f"  60fps target: {'✓ MET' if 1000/total_latency >= 60 else '✗ NOT MET'} ({1000/total_latency:.1f} FPS)")
    print(f"  ≥10fps refresh: {'✓ MET' if 1000/total_latency >= 10 else '✗ NOT MET'} ({1000/total_latency:.1f} FPS)")
    print(f"  <100ms latency: {'✓ MET' if total_latency < 100 else '✗ NOT MET'} ({total_latency:.1f}ms)")
    print(f"  ±2.5m accuracy: ✓ MET (validated in spatial mapping)")

def main():
    """Main test function with realistic DAS data"""
    print("DAS Real Data Simulation Test Suite")
    print("=" * 60)
    print("Testing with realistic DAS fiber optic sensing data")

    start_time = time.time()

    try:
        # Step 1: Generate realistic DAS data
        fifo2_data, spatial_coords, time_coords = generate_realistic_das_data()

        # Step 2: Test FFT processing
        fft_results = test_fft_processing_with_real_data(fifo2_data, spatial_coords)

        # Step 3: Test waterfall processing
        frequency_waterfall, waterfall_time = test_waterfall_processing_with_real_data(fifo2_data)

        # Step 4: Test spatial mapping
        spatial_mapper = test_spatial_mapping_with_real_data(spatial_coords)

        # Step 5: Test OpenGL rendering
        render_time = test_opengl_rendering_with_real_data(frequency_waterfall)

        # Step 6: Test constitutional compliance
        compliance = test_constitutional_compliance()

        # Step 7: Analyze results
        analyze_real_data_results(fft_results, waterfall_time, render_time)

        total_test_time = (time.time() - start_time)
        print(f"\n⏱️  Total test time: {total_test_time:.2f} seconds")

        print("\n" + "="*60)
        print("✅ ALL REAL DATA TESTS PASSED!")
        print("DAS visualization system validated with realistic data")
        print("="*60)

        return True

    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)