# Quick Start Guide: 分布式光纤传感系统UI软件

**Version**: 1.0.0
**Date**: 2025-12-17
**Purpose**: Quick setup and basic usage guide for the DAS UI research prototype

## Prerequisites

### System Requirements

- **Operating System**: Windows 10+ or Linux (Ubuntu 20.04+)
- **Python**: 3.11 or higher
- **Memory**: Minimum 4GB RAM, 8GB recommended
- **Storage**: 2GB free disk space for application and sample data
- **Display**: 1920x1080 resolution or higher recommended

### Required Dependencies

The application uses the following key libraries:

```bash
# Install core dependencies
pip install PySide6==6.7.0
pip install pyqtgraph==0.13.7
pip install numpy==1.26.0
pip install scipy==1.13.0
pip install h5py==3.11.0
pip install pyserial==3.5
pip install matplotlib==3.8.0
```

## Installation

### 1. Clone Repository

```bash
git clone <repository-url>
cd das_ui
```

### 2. Create Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run Application

```bash
python src/das_ui/main.py
```

## Basic Usage

### First Launch

When you first launch the application, you'll see the main window with five core modules:

1. **System Debug Window** (6.1) - Signal debugging and waveform display
2. **Hardware Configuration Panel** (6.2) - Hardware parameter setup
3. **Acquisition Control** (6.3) - Data acquisition management
4. **Storage Management** (6.4) - Data storage and export
5. **Real-time Visualization** (6.5) - Live data visualization

### Loading Sample Data

1. **Start the Application**: Launch `main.py`
2. **Load Sample Data**:
   - Click `File > Load Sample Data`
   - Navigate to `tests/fixtures/sample_data.bin`
   - Click `Open`

3. **View Waveform**:
   - The signal will appear in the debug window
   - Use mouse wheel to zoom in/out
   - Click and drag to pan around the waveform

### Configuring Hardware Parameters

1. **Open Configuration Panel**:
   - Click `Hardware > Configuration`
   - Select component to configure (Laser, EDFA, FBG, FPGA)

2. **Adjust Parameters**:
   - **Laser**: Set output power (0-100mW), wavelength (1520-1570nm)
   - **EDFA**: Configure forward/backward gain (0-30dB)
   - **FBG**: Set target temperature and enable TEC control
   - **FPGA**: Set pulse width, acquisition window, sampling parameters

3. **Apply Changes**:
   - Click `Apply` to save configuration
   - Parameters take effect on next acquisition cycle

### Starting Data Acquisition

1. **Configure Storage**:
   - Click `Storage > Settings`
   - Select storage directory
   - Choose file format (.bin, .mat, HDF5)
   - Set automatic export options

2. **Start Acquisition**:
   - Click `Acquisition > Start`
   - System begins collecting data
   - Real-time visualizations update automatically

3. **Monitor Status**:
   - Watch status panel for system health
   - Monitor sampling rate and data throughput
   - Check FIFO buffer utilization

### Using Real-time Visualization

1. **Waterfall Plot**:
   - Shows time-domain data as color-coded intensity map
   - X-axis: Distance along fiber
   - Y-axis: Time progression
   - Color: Signal amplitude

2. **Frequency Analysis**:
   - Click `Analysis > Frequency Domain`
   - Select frequency range (10-1000 Hz)
   - View FFT spectrum and frequency waterfall

3. **Interactive Controls**:
   - Right-click plots for context menu
   - Use toolbar for zoom, pan, measurement tools
   - Export plots as PNG/SVG images

### Using Debug Mode

1. **Enter Debug Mode**:
   - Click `Debug > Signal Debug`
   - System switches to single-frame acquisition
   - Main data stream pauses

2. **Manual Trigger**:
   - Click `Next Pulse` for single frame capture
   - Adjust parameters and see immediate effects
   - Use auto-refresh (1-10 fps) if needed

3. **Exit Debug Mode**:
   - Click `Debug > Exit Debug`
   - System resumes normal operation
   - Hardware maintains running state

### Data Export and Analysis

1. **Export Data**:
   - Click `File > Export Data`
   - Choose format (.bin, .mat, HDF5, CSV)
   - Select data range and parameters
   - Click `Export`

2. **Export Plots**:
   - Right-click on any plot
   - Select `Export Image`
   - Choose PNG, SVG, or PDF format
   - Set resolution and size

3. **Load Historical Data**:
   - Click `File > Load Data`
   - Select stored data file
   - Visualizations update with historical data

## Sample Workflows

### Workflow 1: Basic Signal Analysis

1. Launch application
2. Load sample data (`tests/fixtures/sample_data.bin`)
3. View waveform in debug window
4. Apply signal processing filters
5. Export analysis results

### Workflow 2: Hardware Configuration

1. Open hardware configuration panel
2. Set laser power to 50mW
3. Configure EDFA gain to 15dB
4. Enable FBG temperature control
5. Apply and test configuration

### Workflow 3: Real-time Monitoring

1. Configure storage settings
2. Start data acquisition
3. Monitor waterfall plots
4. Adjust visualization parameters
5. Export interesting events

## Troubleshooting

### Common Issues

**Application won't start**:
- Check Python version (3.11+)
- Verify all dependencies installed
- Run `pip install --upgrade PySide6`

**No data displayed**:
- Check sample data file exists
- Verify file permissions
- Restart application

**Hardware connection errors**:
- This is normal in simulation mode
- Hardware simulators provide mock responses
- Check console for simulation messages

**Performance issues**:
- Reduce data update frequency
- Close unnecessary applications
- Check system memory usage

### Getting Help

- **Documentation**: See `docs/` directory for detailed guides
- **Examples**: Check `examples/` directory for sample scripts
- **Issues**: Report problems via GitHub issues
- **Logs**: Application logs stored in `logs/` directory

### Keyboard Shortcuts

- `Ctrl+O`: Open data file
- `Ctrl+S`: Save current configuration
- `Ctrl+Q`: Quit application
- `F5`: Refresh all visualizations
- `Space`: Start/Stop acquisition
- `D`: Toggle debug mode
- `H`: Show help dialog

## Configuration Files

### Application Settings

Configuration stored in `config/settings.json`:

```json
{
  "window": {
    "width": 1920,
    "height": 1080,
    "maximized": false
  },
  "hardware": {
    "simulation_mode": true,
    "rs232_port": "COM3",
    "pcie_device": 0
  },
  "data": {
    "default_format": "hdf5",
    "auto_export": true,
    "compression": true
  },
  "visualization": {
    "default_colormap": "viridis",
    "refresh_rate": 10,
    "auto_scale": true
  }
}
```

### Hardware Parameters

Hardware configurations stored in `config/hardware/`:

- `laser.json` - Laser parameter defaults
- `edfa.json` - EDFA configuration
- `fbg.json` - Temperature control settings
- `fpga.json` - Acquisition parameters

## Next Steps

After completing this quick start:

1. **Explore Advanced Features**: Try different signal processing algorithms
2. **Custom Configuration**: Create custom hardware configurations
3. **Data Analysis**: Use built-in analysis tools
4. **Scripting**: Automate tasks using Python API
5. **Extension**: Develop custom visualization plugins

For detailed information, see the full documentation in the `docs/` directory.