"""
Fuzzy Logic Traffic Controller
================================
This file implements a fuzzy logic system that decides how long traffic lights 
should stay green based on traffic conditions.

Think of it as a smart decision-maker that considers:
- How many cars are waiting (density)
- How long they've been waiting (wait_time)
- If there are emergency vehicles (priority)

Instead of fixed timing, it adapts to real-time conditions!
"""

from typing import Dict, Tuple
import numpy as np
import skfuzzy as fuzz
from skfuzzy import control as ctrl


class FuzzyTrafficController:
    """
    Main fuzzy logic controller for smart traffic signal timing.
    
    WHAT IT DOES:
    Takes traffic conditions and suggests how long the green light should stay on.
    
    INPUTS (what it looks at):
      - density: How many vehicles are waiting (0-50 cars)
      - wait_time: Average waiting time (0-180 seconds)
      - priority: Type of vehicles (0=regular, 1=bus, 2=ambulance)
    
    OUTPUT (what it decides):
      - green_time: How long green light should stay on (10-120 seconds)
    
    HOW IT WORKS:
    Uses "fuzzy logic" - similar to human thinking with "low/medium/high" 
    instead of exact numbers. For example: "If traffic is HIGH and wait 
    time is LONG, then give LONG green time"
    """

    def __init__(self):
        """
        Initialize the fuzzy logic system with rules and membership functions.
        
        STEP 1: Define input and output variables with their ranges
        """
        # INPUT 1: Traffic density (how many cars waiting)
        # Range: 0 to 50 vehicles per lane
        self.density = ctrl.Antecedent(np.arange(0, 51, 1), 'density')
        
        # INPUT 2: Wait time (how long cars have been waiting)
        # Range: 0 to 180 seconds (3 minutes max)
        self.wait_time = ctrl.Antecedent(np.arange(0, 181, 1), 'wait_time')
        
        # INPUT 3: Priority level (type of vehicle)
        # 0 = regular cars, 1 = buses, 2 = emergency vehicles
        self.priority = ctrl.Antecedent(np.arange(0, 3, 1), 'priority')
        
        # OUTPUT: Green light duration
        # Range: 10 to 120 seconds (minimum 10s, maximum 2 minutes)
        self.green_time = ctrl.Consequent(np.arange(10, 121, 1), 'green_time')

        """
        STEP 2: Define membership functions (how we describe low/medium/high)
        
        These convert exact numbers into fuzzy terms like "low", "medium", "high"
        Example: 15 cars might be 70% "low" and 30% "medium"
        """
        
        # Density membership functions: Define what "low", "medium", "high" traffic means
        # LOW: 0-20 cars (light traffic)
        self.density['low'] = fuzz.trimf(self.density.universe, [0, 0, 20])
        # MEDIUM: 10-40 cars (moderate traffic, overlaps with low and high)
        self.density['medium'] = fuzz.trimf(self.density.universe, [10, 25, 40])
        # HIGH: 30-50 cars (heavy traffic, congestion)
        self.density['high'] = fuzz.trimf(self.density.universe, [30, 50, 50])

        # Wait time membership functions: Define what "short", "medium", "long" waiting means
        # SHORT: 0-60 seconds (just arrived)
        self.wait_time['short'] = fuzz.trimf(self.wait_time.universe, [0, 0, 60])
        # MEDIUM: 40-140 seconds (been waiting a bit)
        self.wait_time['medium'] = fuzz.trimf(self.wait_time.universe, [40, 90, 140])
        # LONG: 120-180 seconds (waiting too long, need to go!)
        self.wait_time['long'] = fuzz.trimf(self.wait_time.universe, [120, 180, 180])

        # Priority membership functions: Vehicle types
        # NONE (0): Regular cars, no special priority
        self.priority['none'] = fuzz.trimf(self.priority.universe, [0, 0, 1])
        # PUBLIC (1): Buses, should get some priority
        self.priority['public'] = fuzz.trimf(self.priority.universe, [0, 1, 2])
        # EMERGENCY (2): Ambulances, fire trucks - highest priority!
        self.priority['emergency'] = fuzz.trimf(self.priority.universe, [1, 2, 2])

        # Green time membership functions: Duration categories for the output
        # SHORT: 10-40 seconds (quick green light)
        self.green_time['short'] = fuzz.trimf(self.green_time.universe, [10, 10, 40])
        # MEDIUM: 30-90 seconds (normal green light)
        self.green_time['medium'] = fuzz.trimf(self.green_time.universe, [30, 60, 90])
        # LONG: 80-120 seconds (extended green light for heavy traffic)
        self.green_time['long'] = fuzz.trimf(self.green_time.universe, [80, 120, 120])

        """
        STEP 3: Define decision rules (the brain of the system!)
        
        These are IF-THEN rules that mimic human expert reasoning:
        "IF traffic is HIGH AND wait is LONG, THEN give LONG green time"
        
        Think of these as traffic expert's knowledge written as code.
        """
        rules = []
        
        # ===== EMERGENCY VEHICLE RULES (TOP PRIORITY!) =====
        # Rule: If ambulance/fire truck is waiting, ALWAYS give long green time
        # This ensures emergency vehicles can pass quickly, potentially saving lives!
        rules.append(ctrl.Rule(self.priority['emergency'], self.green_time['long']))
        
        # ===== PUBLIC TRANSPORT RULES (BUSES) =====
        # Buses carry many people, so they get priority over regular cars
        
        # Rule: Bus + low traffic → medium green time (help bus move along)
        rules.append(ctrl.Rule(self.priority['public'] & self.density['low'], self.green_time['medium']))
        # Rule: Bus + medium traffic → medium green time
        rules.append(ctrl.Rule(self.priority['public'] & self.density['medium'], self.green_time['medium']))
        # Rule: Bus + high traffic → long green time (help clear congestion)
        rules.append(ctrl.Rule(self.priority['public'] & self.density['high'], self.green_time['long']))
        
        # ===== REGULAR TRAFFIC RULES =====
        # These handle everyday traffic without emergency vehicles or buses
        
        # --- LOW DENSITY scenarios (light traffic) ---
        # Rule: Few cars + just arrived → short green (no need to waste time)
        rules.append(ctrl.Rule(self.density['low'] & self.wait_time['short'] & self.priority['none'], self.green_time['short']))
        # Rule: Few cars + waiting a bit → still short green
        rules.append(ctrl.Rule(self.density['low'] & self.wait_time['medium'] & self.priority['none'], self.green_time['short']))
        # Rule: Few cars + waiting long → medium green (they've waited enough)
        rules.append(ctrl.Rule(self.density['low'] & self.wait_time['long'] & self.priority['none'], self.green_time['medium']))
        
        # --- MEDIUM DENSITY scenarios (normal traffic) ---
        # Rule: Some cars + just arrived → short green
        rules.append(ctrl.Rule(self.density['medium'] & self.wait_time['short'] & self.priority['none'], self.green_time['short']))
        # Rule: Some cars + waiting a bit → medium green (fair timing)
        rules.append(ctrl.Rule(self.density['medium'] & self.wait_time['medium'] & self.priority['none'], self.green_time['medium']))
        # Rule: Some cars + waiting long → long green (clear the queue)
        rules.append(ctrl.Rule(self.density['medium'] & self.wait_time['long'] & self.priority['none'], self.green_time['long']))
        
        # --- HIGH DENSITY scenarios (heavy traffic/congestion) ---
        # Rule: Many cars + just arrived → medium green (need more time to clear)
        rules.append(ctrl.Rule(self.density['high'] & self.wait_time['short'] & self.priority['none'], self.green_time['medium']))
        # Rule: Many cars + waiting a bit → medium green
        rules.append(ctrl.Rule(self.density['high'] & self.wait_time['medium'] & self.priority['none'], self.green_time['medium']))
        # Rule: Many cars + waiting long → long green (congestion relief!)
        rules.append(ctrl.Rule(self.density['high'] & self.wait_time['long'] & self.priority['none'], self.green_time['long']))

        """
        STEP 4: Build the fuzzy control system
        This combines all rules and creates the decision-making engine
        """
        self.system = ctrl.ControlSystem(rules)
        self.simulator = ctrl.ControlSystemSimulation(self.system)

    def suggest_green_time(self, density: float, wait_time: float, priority: int) -> float:
        """
        Main method: Calculate how long the green light should stay on.
        
        PARAMETERS:
        - density: Number of cars waiting (0-50)
        - wait_time: Average waiting time in seconds (0-180)
        - priority: Vehicle type (0=car, 1=bus, 2=ambulance)
        
        RETURNS:
        - Suggested green light duration in seconds (10-120)
        
        HOW IT WORKS:
        1. Takes the traffic conditions
        2. Runs them through fuzzy logic rules
        3. Returns optimal green light duration
        4. Falls back to simple calculation if fuzzy logic fails
        """
        try:
            # STEP 1: Clean the input data (prevent invalid values)
            # Clip ensures values stay within valid ranges
            density_val = float(np.clip(density, 0, 50))        # Can't be negative or > 50
            wait_time_val = float(np.clip(wait_time, 0, 180))  # Can't be negative or > 3 min
            priority_val = int(np.clip(priority, 0, 2))         # Only 0, 1, or 2 allowed
            
            # STEP 2: Feed inputs to the fuzzy logic simulator
            self.simulator.input['density'] = density_val
            self.simulator.input['wait_time'] = wait_time_val
            self.simulator.input['priority'] = priority_val

            # STEP 3: Run the fuzzy inference engine
            # This applies all the rules and calculates the output
            self.simulator.compute()
            
            # STEP 4: Get the calculated green time
            if 'green_time' in self.simulator.output:
                result = float(self.simulator.output['green_time'])
                # Double-check result is within safe bounds (10-120 seconds)
                return float(np.clip(result, 10, 120))
            else:
                # If fuzzy system didn't produce output, use backup method
                return self._fallback_green_time(density_val, wait_time_val, priority_val)
                
        except Exception as e:
            # If anything goes wrong with fuzzy logic, use simple calculation
            print(f"Warning: Fuzzy inference failed ({e}). Using fallback calculation.")
            return self._fallback_green_time(float(density), float(wait_time), int(priority))
    
    def _fallback_green_time(self, density: float, wait_time: float, priority: int) -> float:
        """
        Backup calculation method (used if fuzzy logic fails).
        
        This is a simple rule-based calculation that doesn't use fuzzy logic.
        Think of it as a "safe mode" that always works.
        
        LOGIC:
        - Start with 30 seconds base time
        - Add more time if traffic is heavy
        - Add more time if people waited long
        - Add even more time for emergency vehicles
        """
        base_time = 30.0  # Start with 30 seconds
        
        # Add time based on how many cars are waiting
        if density > 30:           # Heavy traffic (30+ cars)
            base_time += 20        # Add 20 seconds
        elif density > 15:         # Moderate traffic (15-30 cars)
            base_time += 10        # Add 10 seconds
        # If less than 15 cars, keep base time
            
        # Add time based on how long they've been waiting
        if wait_time > 90:         # Waiting over 1.5 minutes
            base_time += 15        # Add 15 seconds (they've waited enough!)
        elif wait_time > 45:       # Waiting 45-90 seconds
            base_time += 10        # Add 10 seconds
        # If less than 45 seconds, no extra time
            
        # Special handling for priority vehicles
        if priority == 2:          # Emergency vehicle (ambulance, fire truck)
            base_time += 30        # Add 30 seconds (top priority!)
        elif priority == 1:        # Public transport (bus)
            base_time += 15        # Add 15 seconds (some priority)
        # If priority == 0 (regular car), no extra time
            
        # Make sure final time is between 10 and 120 seconds
        return float(np.clip(base_time, 10, 120))

    def batch_suggest(self, inputs: Dict[str, np.ndarray]) -> np.ndarray:
        """
        Process multiple traffic lanes at once (batch processing).
        
        PARAMETERS:
        - inputs: Dictionary with arrays of density, wait_time, priority for multiple lanes
        
        RETURNS:
        - Array of suggested green times for each lane
        
        USE CASE:
        When you have 4 lanes (North, South, East, West) and need to calculate
        green times for all of them at once. More efficient than one-by-one.
        """
        densities = inputs['density']      # Array of density values for each lane
        waits = inputs['wait_time']        # Array of wait times for each lane
        priorities = inputs['priority']    # Array of priority values for each lane
        
        out = []
        # Loop through each lane and calculate green time
        for d, w, p in zip(densities, waits, priorities):
            out.append(self.suggest_green_time(float(d), float(w), int(p)))
        
        return np.array(out)  # Return as numpy array

