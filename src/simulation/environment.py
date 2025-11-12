"""
Traffic Intersection Simulation Environment
============================================
This file simulates a real 4-way traffic intersection (like a crossroad in your city).

WHAT IT DOES:
- Creates a virtual intersection with cars arriving and waiting
- Tracks North, South, East, West directions with multiple lanes
- Simulates realistic traffic behavior (cars arrive, wait, and pass through)
- Handles different vehicle types: regular cars, buses, ambulances

THINK OF IT AS:
A virtual traffic intersection you can test without affecting real traffic!
Like a video game of traffic, but for research and AI training.
"""

import numpy as np
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class VehicleType(Enum):
    """
    Types of vehicles in the simulation.
    
    Different vehicles have different priorities:
    - REGULAR (0): Normal cars, trucks - lowest priority
    - PUBLIC_TRANSPORT (1): Buses, carrying many people - medium priority
    - EMERGENCY (2): Ambulances, fire trucks - HIGHEST priority (life-saving!)
    """
    REGULAR = 0           # 🚗 Regular cars
    PUBLIC_TRANSPORT = 1  # 🚌 Buses
    EMERGENCY = 2         # 🚑 Ambulances, fire trucks


@dataclass
class Vehicle:
    """
    Represents a single vehicle in the simulation.
    
    DATACLASS: Python automatically creates __init__, __repr__, etc.
    Think of this as a "vehicle card" with all its info.
    
    ATTRIBUTES:
    - id: Unique number for this vehicle (like a license plate number)
    - type: What kind of vehicle (car/bus/ambulance)
    - arrival_time: When did it arrive at the intersection? (in seconds)
    - lane: Which lane is it in? (0-7 for 4 directions × 2 lanes each)
    - wait_time: How long has it been waiting? (updated every step)
    - has_passed: Did it already go through? (True/False)
    """
    id: int                    # Unique identifier
    type: VehicleType          # Type of vehicle
    arrival_time: float        # When it arrived (simulation time)
    lane: int                  # Which lane it's in
    wait_time: float = 0.0     # How long it's been waiting
    has_passed: bool = False   # Whether it went through the intersection


class TrafficIntersection:
    """
    Main simulation of a 4-way traffic intersection.
    
    IMAGINE A CROSSROAD:
         North ↑
              |
    West ← ┼ → East
              |
         South ↓
    
    Each direction has multiple lanes (typically 2: straight and turn lanes).
    Cars arrive randomly, wait at red lights, and pass through on green lights.
    
    WHAT IT TRACKS:
    - Vehicles waiting in each lane (queues)
    - Current traffic light state (which direction is green)
    - Statistics (how many cars served, total waiting time, emissions)
    - Special vehicles (emergency vehicles, buses)
    """
    
    def __init__(self, 
                 num_lanes_per_direction: int = 2,
                 intersection_capacity: int = 4,
                 base_arrival_rate: float = 5.0,
                 emergency_prob: float = 0.01,
                 public_transport_prob: float = 0.05):
        """
        Args:
            num_lanes_per_direction: lanes per direction (N,S,E,W)
            intersection_capacity: max vehicles that can pass per second PER LANE (realistic: 3-5 vehicles per lane per cycle)
            base_arrival_rate: average vehicles per second per lane
            emergency_prob: probability of emergency vehicle
            public_transport_prob: probability of public transport
        """
        self.num_lanes = num_lanes_per_direction
        self.intersection_capacity = intersection_capacity
        self.base_arrival_rate = base_arrival_rate
        self.emergency_prob = emergency_prob
        self.public_transport_prob = public_transport_prob
        
        # Simulation state
        self.current_time = 0.0
        self.vehicle_id_counter = 0
        
        # 4 directions × num_lanes each
        self.total_lanes = 4 * self.num_lanes
        self.queues: List[List[Vehicle]] = [[] for _ in range(self.total_lanes)]
        
        # Traffic signal state (which directions are currently green)
        self.current_green_directions = [0, 2]  # Start with North-South green
        self.signal_change_time = 0.0
        
        # Statistics
        self.total_vehicles_served = 0
        self.total_wait_time = 0.0
        self.emissions_kg_co2 = 0.0
        
        # Priority vehicle tracking for realistic metrics
        self.emergency_vehicles_served = []
        self.public_transport_served = []
        
        # Initialize with realistic traffic load (3-8 vehicles per lane)
        self._initialize_traffic()
        
    def _initialize_traffic(self):
        """Add initial vehicles to create realistic traffic conditions."""
        for lane_idx in range(self.total_lanes):
            # Each lane starts with 8-15 vehicles (heavy urban traffic congestion)
            initial_vehicles = np.random.randint(8, 16)
            for i in range(initial_vehicles):
                # Stagger arrival times to simulate existing queue
                arrival_offset = -np.random.uniform(5.0, 45.0)  # Arrived 5-45s ago
                
                # Determine vehicle type
                rand = np.random.random()
                if rand < self.emergency_prob:
                    v_type = VehicleType.EMERGENCY
                elif rand < self.emergency_prob + self.public_transport_prob:
                    v_type = VehicleType.PUBLIC_TRANSPORT
                else:
                    v_type = VehicleType.REGULAR
                
                vehicle = Vehicle(
                    id=self.vehicle_id_counter,
                    type=v_type,
                    arrival_time=arrival_offset,
                    lane=lane_idx,
                    wait_time=-arrival_offset  # Already been waiting
                )
                self.vehicle_id_counter += 1
                self.queues[lane_idx].append(vehicle)
        
    def step(self, green_duration: Dict[int, float], time_step: float = 1.0):
        """
        Advance simulation by one time step.
        
        Args:
            green_duration: Dict mapping direction (0,1,2,3) to green time
            time_step: simulation time increment
        """
        self.current_time += time_step
        
        # Generate new vehicle arrivals
        self._generate_arrivals(time_step)
        
        # Update wait times for queued vehicles
        self._update_wait_times(time_step)
        
        # Process vehicles through intersection based on signal
        vehicles_processed = self._process_green_signals(green_duration, time_step)
        
        # Calculate emissions (idle vehicles produce more CO2)
        self._calculate_emissions(time_step)
        
        return {
            'vehicles_processed': vehicles_processed,
            'total_queued': sum(len(queue) for queue in self.queues),
            'avg_wait_time': self._get_average_wait_time(),
            'emissions_rate': self.emissions_kg_co2
        }
    
    def get_lane_states(self) -> Dict[str, np.ndarray]:
        """
        Get current state for each lane (density, avg wait time, priority).
        
        Returns dict with arrays of shape (total_lanes,)
        """
        densities = []
        wait_times = []
        priorities = []
        
        for lane_idx in range(self.total_lanes):
            queue = self.queues[lane_idx]
            
            # Density: number of vehicles in queue
            density = len(queue)
            
            # Average wait time
            if queue:
                avg_wait = np.mean([v.wait_time for v in queue])
            else:
                avg_wait = 0.0
                
            # Priority: max priority vehicle in queue
            priority = 0
            if queue:
                max_priority = max(v.type.value for v in queue)
                priority = max_priority
                
            densities.append(density)
            wait_times.append(avg_wait)
            priorities.append(priority)
            
        return {
            'density': np.array(densities),
            'wait_time': np.array(wait_times),
            'priority': np.array(priorities)
        }
    
    def _generate_arrivals(self, time_step: float):
        """Generate new vehicle arrivals for each lane."""
        for lane_idx in range(self.total_lanes):
            # Poisson arrivals
            num_arrivals = np.random.poisson(self.base_arrival_rate * time_step)
            
            for _ in range(num_arrivals):
                # Determine vehicle type
                rand = np.random.random()
                if rand < self.emergency_prob:
                    v_type = VehicleType.EMERGENCY
                elif rand < self.emergency_prob + self.public_transport_prob:
                    v_type = VehicleType.PUBLIC_TRANSPORT
                else:
                    v_type = VehicleType.REGULAR
                    
                vehicle = Vehicle(
                    id=self.vehicle_id_counter,
                    type=v_type,
                    arrival_time=self.current_time,
                    lane=lane_idx,
                    wait_time=0.0
                )
                
                self.queues[lane_idx].append(vehicle)
                self.vehicle_id_counter += 1
    
    def _update_wait_times(self, time_step: float):
        """Update wait times for all queued vehicles."""
        for queue in self.queues:
            for vehicle in queue:
                if not vehicle.has_passed:
                    vehicle.wait_time += time_step
    
    def _process_green_signals(self, green_duration: Dict[int, float], time_step: float) -> int:
        """
        Process vehicles through intersection during green signals.
        REALISTIC TRAFFIC FLOW: Multiple vehicles can move simultaneously from the same direction.
        
        Args:
            green_duration: Dict mapping direction to green time
            time_step: current time step
            
        Returns:
            number of vehicles processed
        """
        vehicles_processed = 0
        
        # Process all directions with green signals
        for direction, green_time in green_duration.items():
            if green_time <= 0:
                continue
                
            # Get lanes for this direction
            start_lane = direction * self.num_lanes
            end_lane = start_lane + self.num_lanes
            
            # REALISTIC FLOW: Each lane can process multiple vehicles during green time
            # Real intersections allow 1-2 vehicles per lane every 2-3 seconds
            # At time_step=1.0, we process about 1-2 vehicles per lane per second
            vehicles_per_lane_per_step = self.intersection_capacity * time_step / 2.0
            
            # Process EACH lane independently (parallel flow!)
            for lane_idx in range(start_lane, end_lane):
                queue = self.queues[lane_idx]
                
                if not queue:
                    continue
                
                # Calculate how many vehicles can pass from this lane
                # Use probabilistic flow for fractional vehicles
                base_vehicles = int(vehicles_per_lane_per_step)
                fractional_part = vehicles_per_lane_per_step - base_vehicles
                if np.random.random() < fractional_part:
                    base_vehicles += 1
                
                vehicles_to_process = min(len(queue), base_vehicles)
                
                if vehicles_to_process > 0:
                    # Sort by priority (emergency vehicles go first)
                    queue.sort(key=lambda v: (-v.type.value, v.arrival_time))
                    
                    # Process multiple vehicles from this lane
                    for i in range(vehicles_to_process):
                        vehicle = queue.pop(0)
                        vehicle.has_passed = True
                        
                        # Track priority vehicles for metrics
                        if vehicle.type == VehicleType.EMERGENCY:
                            self.emergency_vehicles_served.append(vehicle.wait_time)
                        elif vehicle.type == VehicleType.PUBLIC_TRANSPORT:
                            self.public_transport_served.append(vehicle.wait_time)
                        
                        # Update statistics
                        self.total_vehicles_served += 1
                        self.total_wait_time += vehicle.wait_time
                        vehicles_processed += 1
                        
        return vehicles_processed
    
    def _calculate_emissions(self, time_step: float):
        """Calculate CO2 emissions from idling vehicles."""
        # Rough estimate: 0.3 kg CO2 per hour of idling per vehicle
        total_idling_vehicles = sum(len(queue) for queue in self.queues)
        emissions_per_hour = 0.3  # kg CO2
        emissions_this_step = (emissions_per_hour / 3600.0) * time_step * total_idling_vehicles
        self.emissions_kg_co2 += emissions_this_step
    
    def _get_average_wait_time(self) -> float:
        """Calculate current average wait time across all queued vehicles."""
        all_vehicles = [v for queue in self.queues for v in queue]
        if not all_vehicles:
            return 0.0
        return np.mean([v.wait_time for v in all_vehicles])
    
    def reset(self):
        """Reset simulation to initial state with realistic traffic."""
        self.current_time = 0.0
        self.vehicle_id_counter = 0
        self.queues = [[] for _ in range(self.total_lanes)]
        self.current_green_directions = [0, 2]
        self.total_vehicles_served = 0
        self.total_wait_time = 0.0
        self.emissions_kg_co2 = 0.0
        self.emergency_vehicles_served = []
        self.public_transport_served = []
        # Re-initialize with realistic traffic load
        self._initialize_traffic()
    
    def get_performance_metrics(self) -> Dict[str, float]:
        """Get overall performance metrics with real priority vehicle data."""
        avg_wait = self.total_wait_time / max(self.total_vehicles_served, 1)
        
        # Calculate real emergency response time
        emergency_avg = sum(self.emergency_vehicles_served) / len(self.emergency_vehicles_served) if self.emergency_vehicles_served else 0.0
        pt_avg = sum(self.public_transport_served) / len(self.public_transport_served) if self.public_transport_served else 0.0
        
        return {
            'average_wait_time': avg_wait,
            'total_vehicles_served': self.total_vehicles_served,
            'current_queue_length': sum(len(queue) for queue in self.queues),
            'co2_emissions_kg': self.emissions_kg_co2,
            'throughput_vehicles_per_min': self.total_vehicles_served / max(self.current_time / 60.0, 1.0),
            'emergency_response_time': emergency_avg,
            'public_transport_delay': pt_avg
        }
