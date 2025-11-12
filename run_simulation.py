#!/usr/bin/env python3
"""
Traffic Simulation Runner - Bridge Between Python AI and Web Interface
=======================================================================

WHAT THIS FILE DOES:
This is the main entry point that runs traffic simulations and sends data to the web app.

HOW IT WORKS:
1. Node.js backend calls this Python script with parameters
2. This script creates a traffic intersection simulation
3. Runs the simulation with chosen controller (fixed-time/fuzzy/AI)
4. Outputs JSON data every step so the web app can display it in real-time
5. Web interface shows live 3D visualization based on this data

COMMAND LINE USAGE:
  python run_simulation.py <controller_type> <parameters_json>

EXAMPLE:
  python run_simulation.py hybrid-ai '{"lanes_per_direction":2,"arrival_rate":5.0,"duration":60}'

CONTROLLER TYPES:
  - fixed-time: Traditional timer-based signals (like most traffic lights today)
  - fuzzy: Smart fuzzy logic controller (adapts to traffic)
  - hybrid-ai: Fuzzy logic + AI learning (most advanced)
"""

import sys
import os
import json
import time
import signal
import threading

# Add src folder to Python's search path so we can import our modules
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

# Import our traffic simulation components
from simulation.environment import TrafficIntersection
from ai_agent.hybrid_controller import HybridFuzzyAIController, FixedTimeController


class WebSimulationRunner:
    """
    Main class that runs the traffic simulation and outputs JSON for web interface.
    
    RESPONSIBILITIES:
    - Set up the intersection based on parameters
    - Choose and configure the right controller
    - Run simulation loop
    - Calculate realistic metrics
    - Output JSON data to stdout (Node.js reads this)
    """
    def __init__(self, controller_type, parameters):
        """
        Initialize the simulation runner.
        
        PARAMETERS:
        - controller_type: Which controller to use ("fixed-time", "fuzzy", or "hybrid-ai")
        - parameters: Dictionary with simulation settings (traffic rate, probabilities, etc.)
        
        SETUP PROCESS:
        1. Create the virtual intersection
        2. Create the chosen controller
        3. Prepare for running
        """
        self.controller_type = controller_type
        self.parameters = parameters
        self.running = True  # Flag to control simulation loop
        
        # STEP 1: Create the traffic intersection
        # This is our virtual crossroad where cars will arrive and wait
        self.intersection = TrafficIntersection(
            num_lanes_per_direction=parameters.get('lanes_per_direction', 2),  # Usually 2 lanes per direction
            base_arrival_rate=parameters.get('arrival_rate', 0.4),  # How many cars arrive per second
            emergency_prob=parameters.get('emergency_prob', 0.02),  # 2% chance of ambulance
            public_transport_prob=parameters.get('public_transport_prob', 0.05)  # 5% chance of bus
        )
        
        # STEP 2: Create the traffic controller based on type
        # Think of this as choosing which "brain" controls the traffic lights
        
        if controller_type == 'fixed-time':
            # Traditional timer-based system (like most real traffic lights)
            # Changes signals every X seconds regardless of traffic
            self.controller = FixedTimeController(
                cycle_time=parameters.get('cycle_time', 120)  # Full cycle duration
            )
        elif controller_type == 'fuzzy':
            # Fuzzy logic only (smart, but doesn't learn)
            # Adapts to traffic but uses fixed rules
            self.controller = HybridFuzzyAIController(enable_ai=False)
        elif controller_type == 'hybrid-ai':
            # Fuzzy logic + AI learning (smartest option!)
            # Adapts to traffic AND learns from experience
            self.controller = HybridFuzzyAIController(enable_ai=True)
        else:
            # Invalid controller type provided
            raise ValueError(f"Unknown controller type: {controller_type}")
    
    def run_simulation(self, duration=300):
        """Run simulation and emit real-time data"""
        start_time = time.time()
        step_count = 0
        
        # Setup signal handler for graceful shutdown
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)
        
        while self.running and (time.time() - start_time) < duration:
            try:
                # Get current state
                lane_states = self.intersection.get_lane_states()
                signal_timing = self.controller.get_signal_timing(lane_states, training=False)
                
                # Step simulation
                step_metrics = self.intersection.step(signal_timing, 1.0)
                
                # Prepare output data with realistic calculations
                performance = self.intersection.get_performance_metrics()
                
                # Calculate realistic efficiency with proper scaling
                # Theoretical max: intersection capacity * 60 seconds * number of active lanes
                total_lanes = 8
                theoretical_max = self.intersection.intersection_capacity * 60 * (total_lanes / 4)  # vehicles per minute
                actual_throughput = performance.get('throughput_vehicles_per_min', 0)
                
                # Scale efficiency based on queue length (congestion reduces efficiency)
                total_queued = step_metrics['total_queued']
                congestion_factor = 1.0 - min(0.4, total_queued / 200.0)  # 40% reduction at high congestion
                
                raw_efficiency = (actual_throughput / theoretical_max * 100) if theoretical_max > 0 else 0.0
                # Real-world factors: signal delays, human behavior, congestion
                efficiency = min(78.0, max(15.0, raw_efficiency * 0.65 * congestion_factor))  # Cap at 78%, floor at 15%
                
                output_data = {
                    'step': step_count,
                    'time': time.time() - start_time,
                    'controller_type': self.controller_type,
                    'metrics': {
                        'avg_wait_time': min(180.0, max(0.0, step_metrics['avg_wait_time'])),  # Cap at 180s
                        'total_queued': step_metrics['total_queued'],
                        'vehicles_processed': step_metrics['vehicles_processed'],
                        'emissions_rate': step_metrics['emissions_rate'],
                        'efficiency': round(efficiency, 2)  # Add realistic efficiency
                    },
                    'lane_states': {
                        'densities': lane_states['density'].tolist(),
                        'wait_times': lane_states['wait_time'].tolist(),
                        'priorities': lane_states['priority'].tolist()
                    },
                    'signal_timing': signal_timing,
                    'performance': self.intersection.get_performance_metrics()
                }
                
                # Output JSON (Node.js will parse this)
                print(json.dumps(output_data), flush=True)
                
                # Update controller if it supports learning
                if hasattr(self.controller, 'update_performance'):
                    self.controller.update_performance(step_metrics)
                
                step_count += 1
                time.sleep(0.1)  # Control update rate
                
            except KeyboardInterrupt:
                break
            except Exception as e:
                error_data = {
                    'error': str(e),
                    'step': step_count,
                    'time': time.time() - start_time
                }
                print(json.dumps(error_data), flush=True)
                break
        
        # Final summary
        final_metrics = self.intersection.get_performance_metrics()
        summary_data = {
            'summary': True,
            'total_steps': step_count,
            'duration': time.time() - start_time,
            'final_metrics': final_metrics,
            'controller_type': self.controller_type
        }
        print(json.dumps(summary_data), flush=True)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        self.running = False


def main():
    if len(sys.argv) < 3:
        print(json.dumps({'error': 'Usage: python run_simulation.py <controller_type> <parameters_json>'}))
        sys.exit(1)
    
    try:
        controller_type = sys.argv[1]
        parameters = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
        duration = parameters.get('duration', 300)
        
        runner = WebSimulationRunner(controller_type, parameters)
        runner.run_simulation(duration)
        
    except Exception as e:
        error_output = {
            'error': f'Simulation failed: {str(e)}',
            'controller_type': sys.argv[1] if len(sys.argv) > 1 else 'unknown'
        }
        print(json.dumps(error_output), flush=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
