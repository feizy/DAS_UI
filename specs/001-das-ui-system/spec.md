# Feature Specification: 分布式光纤传感系统UI软件

**Feature Branch**: `001-das-ui-system`
**Created**: 2025-12-17
**Status**: Draft
**Input**: User description: "软件需求在 软件需求.md这个文档里"
**Scope**: Research prototype using Python for concept validation and algorithm development

## User Scenarios & Testing *(mandatory)*

### User Story 1 - 系统信号调试窗口 (Priority: P1)

System operators need to access a signal debug window for system deployment, optical path alignment, parameter calibration, and troubleshooting. The debug window must display oscilloscope-style Rayleigh backscatter signals and allow real-time parameter adjustment without interrupting system operation.

**Why this priority**: Critical for system deployment and troubleshooting. This is the foundation capability that enables system setup and maintenance.

**Independent Test**: Can be fully tested using simulated hardware interfaces and verifying that single-frame acquisition mode displays 10,000-point waveforms with real-time parameter adjustment.

**Acceptance Scenarios**:

1. **Given** system is in normal operation, **When** user clicks "Signal Debug" button, **Then** system switches to single-frame acquisition mode and displays oscilloscope-style waveform window
2. **Given** debug mode is active, **When** user adjusts EDFA gain parameter, **Then** next pulse trigger reflects the parameter change in the displayed waveform
3. **Given** debug mode is active, **When** user clicks "Exit Debug", **Then** system resumes FIFO streaming mode without interrupting laser or EDFA operation

---

### User Story 2 - 硬件参数配置面板 (Priority: P1)

System operators need to configure all hardware components through a unified interface including laser parameters, EDFA settings, FBG temperature control, and FPGA acquisition parameters.

**Why this priority**: Essential for system setup and optimization. Without proper hardware configuration, the system cannot function effectively.

**Independent Test**: Can be fully tested using simulated hardware interfaces (RS232 for laser/EDFA, PCIe API for FPGA) and verifying parameter transmission.

**Acceptance Scenarios**:

1. **Given** hardware configuration panel is open, **When** user sets laser output power, **Then** RS232 command is sent and power value is updated in the interface
2. **Given** FPGA acquisition settings are displayed, **When** user modifies pulse width, **Then** parameter is updated via PCIe API interface
3. **Given** FBG temperature control is active, **When** user sets target temperature, **Then** temperature reading updates in the interface

---

### User Story 3 - 实时数据可视化 (Priority: P1)

System operators need to monitor real-time data streams through time-domain waterfall plots and frequency-domain visualizations. The interface must display time-domain data (FIFO2) as waterfall plots with spatial position on x-axis and time on y-axis, and frequency-domain data (FIFO3) as single-point spectrum plots and frequency waterfall plots with real-time updates supporting ≥10fps dynamic refresh rate.

**Why this priority**: Core monitoring capability providing immediate situational awareness for DAS system operation and event detection. Frequency domain visualization enables identification of vibration signatures, frequency analysis, and pattern recognition critical for security monitoring and infrastructure health assessment.

**Independent Test**: Can be fully tested using simulated FIFO2 (time-domain) and FIFO3 (frequency-domain) data streams and verifying visualizations render with proper mapping, frequency range selection, color scaling, and performance requirements.

**Acceptance Scenarios**:

1. **Given** data acquisition is active, **When** FIFO2 time-domain data is received, **Then** waterfall plot displays spatial position on x-axis (0-50000m) and time on y-axis with color-coded amplitude for real-time monitoring
2. **Given** frequency analysis is enabled, **When** user selects a specific distance point, **Then** single-point spectrum plot displays frequency response curve with frequency range 10-1000Hz and amplitude on y-axis
3. **Given** frequency analysis is enabled, **When** data acquisition is active, **Then** frequency waterfall plot displays frequency evolution over time and space with frequency range selection (10-1000Hz) and ≥10fps refresh rate
4. **Given** frequency range controls are displayed, **When** user adjusts frequency range (10-1000Hz), **Then** all frequency domain visualizations update to show selected frequency components in real-time
5. **Given** frequency amplitude controls are displayed, **When** user adjusts color scaling or dynamic range, **Then** frequency domain plots update color mapping to optimize visibility of different amplitude ranges
6. **Given** visualization is displayed, **When** user interacts with frequency domain plots, **Then** system supports zoom, pan, frequency coordinate reading, and peak frequency identification functions

---

### User Story 4 - 数据存储管理 (Priority: P2)

System administrators need to configure data storage parameters, manage disk space, and export acquired data in different formats (.bin, .mat, HDF5) for analysis and archival purposes.

**Why this priority**: Important for long-term data retention and post-event analysis of DAS system measurements.

**Independent Test**: Can be fully tested using simulated file system operations and verifying correct file creation and format conversion.

**Acceptance Scenarios**:

1. **Given** storage is configured, **When** acquisition starts, **Then** FIFO1 data is automatically saved with timestamp naming (DAS_YYYYMMDD_HHMMSS.dat)
2. **Given** data files exist, **When** user selects export format, **Then** system converts to selected format (.mat, HDF5)
3. **Given** disk space is monitored, **When** space drops below threshold, **Then** system displays warning indicator

---

### User Story 5 - 采集与数据流控制 (Priority: P2)

System operators need to start/stop data acquisition, control FIFO behavior, and monitor system performance metrics including sampling rate, pulse frequency, data throughput, and FIFO utilization.

**Why this priority**: Provides system control and performance visibility necessary for operational management of DAS data acquisition.

**Independent Test**: Can be fully tested using simulated hardware responses and verifying control commands and status monitoring.

**Acceptance Scenarios**:

1. **Given** system is idle, **When** user clicks "Start Acquisition", **Then** X0 pulse output and ADC data acquisition begin simultaneously
2. **Given** acquisition is running, **When** user monitors status panel, **Then** real-time metrics show sampling rate, pulse frequency, and data throughput
3. **Given** FIFO buffer fills, **When** buffer approaches capacity, **Then** status indicators change color and warnings display

---

### User Story 6 - 响应式报警系统 (Priority: P1) 🚨

System operators need real-time alert monitoring for anomaly detection and immediate notification of abnormal events requiring attention.

**Why this priority**: Critical for system safety and operational awareness. The constitution explicitly requires responsive alert system with 500ms generation time.

**Independent Test**: Can be fully tested using simulated threshold violations and verifying alert generation within 500ms.

**Acceptance Scenarios**:

1. **Given** system is monitoring data streams, **When** signal amplitude exceeds threshold, **Then** alert is generated within 500ms with location and severity information
2. **Given** multiple alert conditions exist, **When** alerts are triggered, **Then** system prioritizes and displays them according to severity levels
3. **Given** alert is active, **When** user acknowledges alert, **Then** system logs acknowledgment and continues monitoring

---

### Edge Cases

- What happens when hardware communication fails during parameter adjustment?
- How does system handle data buffer overflow during high-frequency acquisition?
- What happens when debug mode is entered during critical event detection?
- How does system respond to invalid parameter ranges in hardware configuration?
- What happens when disk space is completely exhausted during acquisition?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST provide oscilloscope-style real-time waveform display of 10,000-point Rayleigh backscatter signals
- **FR-002**: System MUST support single-frame acquisition mode for signal debugging without interrupting laser or EDFA operation
- **FR-003**: Users MUST be able to adjust EDFA gain, laser power, and FPGA parameters in real-time with immediate effect
- **FR-004**: System MUST provide unified configuration interface for all hardware components (laser, EDFA, FBG, FPGA)
- **FR-005**: System MUST display real-time waterfall plots with spatial position on x-axis and time on y-axis
- **FR-006**: System MUST support frequency domain visualization with user-selectable frequency ranges (10-1000Hz)
- **FR-012**: System MUST maintain 60fps refresh rate for frequency domain visualizations # ← CONSTITUTION-COMPLIANT
- **FR-018**: System MUST provide single-point frequency spectrum analysis for fixed spatial locations with FFT-based frequency response curves
- **FR-019**: System MUST display frequency waterfall plots showing frequency evolution over time and space with three-dimensional representation (frequency x time x space)
- **FR-020**: System MUST support real-time FFT processing of time-domain data to generate frequency domain information for FIFO3 data stream
- **FR-021**: System MUST provide frequency range selection controls with adjustable low and high frequency boundaries (default 10-1000Hz)
- **FR-022**: System MUST support dynamic color scaling and amplitude range adjustment for frequency domain visualizations
- **FR-023**: System MUST maintain ≥10fps refresh rate for frequency waterfall plots to ensure real-time frequency evolution monitoring
- **FR-024**: System MUST display peak frequency identification and magnitude measurement capabilities in frequency domain plots
- **FR-025**: System MUST support coordinate reading functions showing specific frequency values and amplitudes in frequency domain visualizations
- **FR-007**: System MUST save acquired data automatically with timestamp-based naming in multiple formats (.bin, .mat, HDF5)
- **FR-008**: System MUST provide start/stop control for data acquisition with synchronized pulse output and ADC sampling
- **FR-009**: System MUST monitor and display real-time performance metrics (sampling rate, data throughput, FIFO utilization)
- **FR-010**: System MUST provide non-modal debug window that allows simultaneous operation of main interface features
- **FR-011**: System MUST support interactive visualization controls (zoom, pan, coordinate reading, image export)
- **FR-012**: System MUST maintain 60fps refresh rate for frequency domain visualizations # ← CONSTITUTION-COMPLIANT
- **FR-013**: System MUST provide disk space monitoring and warning capabilities
- **FR-014**: System MUST support both manual and automatic refresh modes for waveform display (1-10 fps)
- **FR-015**: System MUST provide emergency FIFO buffer clear functionality
- **FR-016**: System MUST support both RS232 and PCIe communication protocols for different hardware components
- **FR-017**: System MUST maintain hardware operation state across debug mode transitions
- **FR-018**: System MUST provide color-coded status indicators for system health monitoring
- **FR-019**: System MUST generate alerts within 500ms of threshold violation detection
- **FR-020**: System MUST support multiple alert types with priority-based escalation
- **FR-021**: System MUST provide alert information with precise location (+/-2.5m) and timestamp
- **FR-022**: System MUST maintain alert history with acknowledgment tracking and audit trails

### Key Entities

- **Signal Waveform**: Raw Rayleigh backscatter data with 10,000 sampling points representing voltage amplitude vs. distance
- **Hardware Configuration**: Parameter sets for laser (power, wavelength, temperature), EDFA (gain, mode, pump current), FBG (temperature, TEC state), and FPGA (pulse parameters, acquisition window)
- **Acquisition Data**: Time-domain data streams (FIFO1, FIFO2, FIFO3) with associated metadata and timestamps
- **Frequency Domain Data**: FFT-processed frequency spectrum information with frequency bins, magnitude values, phase data, and peak frequency analysis
- **Single-Point Spectrum**: Frequency response curve for fixed spatial location showing amplitude vs. frequency relationship
- **Frequency Waterfall**: Three-dimensional visualization data showing frequency evolution over time and spatial dimensions
- **Visualization State**: Current display parameters including zoom level, pan position, frequency range, and color mapping
- **Storage Configuration**: File path, format preferences, naming conventions, and disk space allocation
- **System Status**: Real-time metrics including sampling rates, data throughput, FIFO utilization, and hardware health indicators
- **Alert Event**: Anomaly detection data with timestamp, location (±2.5m accuracy), severity level, type, and acknowledgment status
- **Alert Configuration**: Threshold settings, monitoring parameters, and escalation rules for different alert types

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: System operators can enter debug mode and view live signal waveforms within 3 seconds of button click
- **SC-002**: Parameter adjustments (EDFA gain, laser power) are reflected in signal display within 1 second of change
- **SC-003**: Real-time waterfall plots maintain smooth animation at ≥10fps during normal operation
- **SC-004**: Users can identify and locate signal events within ±5m accuracy using visualization tools
- **SC-005**: System stores 24 hours of continuous data without data loss or interruption
- **SC-006**: System provides clear status indicators that enable operators to assess system health at a glance
- **SC-007**: Users can configure all hardware parameters without requiring technical documentation
- **SC-008**: System maintains operation during debug mode transitions with <2 second interruption
- **SC-009**: 95% of users can complete basic system setup within 30 minutes of first use
- **SC-010**: System handles 10,000-point data processing with <100ms latency from acquisition to display
- **SC-011**: Alert generation occurs within 500ms of threshold violation detection
- **SC-012**: System provides clear alert prioritization with visual and audible indicators
- **SC-013**: Alert location accuracy is within ±2.5m of actual event position