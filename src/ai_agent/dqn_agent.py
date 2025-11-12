"""
Deep Q-Network (DQN) AI Agent for Traffic Optimization
========================================================
This file contains the AI "brain" that learns to optimize traffic signals.

WHAT IS DQN?
- Deep Q-Network is a type of artificial intelligence that learns from experience
- Like a student learning from mistakes, it tries different strategies and remembers what works
- Over time, it gets better at making traffic flow smoothly

HOW IT WORKS:
1. OBSERVES traffic conditions (how many cars, how long waiting, etc.)
2. DECIDES how to adjust traffic light timing
3. RECEIVES feedback (reward) on whether that decision helped or hurt
4. LEARNS from this feedback to make better decisions next time

THINK OF IT AS:
A traffic expert that starts as a beginner and improves with practice!
"""

import numpy as np
import tensorflow as tf
from tensorflow import keras
from typing import Tuple, List, Dict, Optional
from collections import deque  # Efficient queue for storing memories
import random


class DQNAgent:
    """
    AI Agent that learns optimal traffic signal timing through experience.
    
    WHAT IT DOES:
    Takes fuzzy logic suggestions and fine-tunes them using AI to make traffic flow better.
    
    INPUTS (what it looks at):
    - Lane densities: How many cars in each direction
    - Wait times: How long cars have been waiting
    - Priorities: Emergency vehicles present?
    - Fuzzy outputs: What fuzzy logic suggests
    
    OUTPUTS (what it decides):
    - Adjustment factors: How to tweak the timing (-1 to +1, meaning -50% to +50%)
    
    LEARNING PROCESS:
    - Explores: Tries random adjustments (when starting, to learn)
    - Exploits: Uses learned knowledge (when experienced)
    - Remembers: Stores past experiences to learn from them
    - Improves: Gets better over time by analyzing what worked
    """
    
    def __init__(self,
                 state_size: int,
                 action_size: int = 4,  # 4 directions
                 learning_rate: float = 0.001,
                 gamma: float = 0.95,
                 epsilon: float = 1.0,
                 epsilon_min: float = 0.01,
                 epsilon_decay: float = 0.995,
                 memory_size: int = 10000,
                 batch_size: int = 32):
        """
        Initialize the AI agent with learning parameters.
        
        PARAMETERS EXPLAINED (in plain English):
        
        - state_size: How many numbers describe the traffic situation (e.g., 16)
        
        - action_size: How many directions to control (4 = North, South, East, West)
        
        - learning_rate: How fast the AI learns (0.001 = slow and steady)
          * Too high = learns fast but forgets, too low = learns slowly
        
        - gamma: How much the AI cares about future rewards (0.95 = cares a lot)
          * 0 = only cares about immediate results, 1 = plans far ahead
        
        - epsilon: Exploration rate - how often it tries random things (1.0 = always explore)
          * Starts at 100% random (explore everything)
          * Gradually reduces to use learned knowledge
        
        - epsilon_min: Minimum exploration (0.01 = always explore 1% to avoid getting stuck)
        
        - epsilon_decay: How fast to reduce exploration (0.995 = slowly)
        
        - memory_size: How many past experiences to remember (10,000 experiences)
          * Like a photo album of past traffic situations
        
        - batch_size: How many memories to learn from at once (32)
          * Learning in batches is more efficient
        """
        # Store all the parameters
        self.state_size = state_size
        self.action_size = action_size
        self.learning_rate = learning_rate
        self.gamma = gamma              # Discount factor for future rewards
        self.epsilon = epsilon           # Exploration rate (starts high)
        self.epsilon_min = epsilon_min   # Minimum exploration (never stop exploring completely)
        self.epsilon_decay = epsilon_decay  # How fast to reduce exploration
        self.batch_size = batch_size     # Training batch size
        
        # MEMORY: Store past experiences (like a diary of traffic situations)
        # This is called "experience replay" - learning from past experiences
        # deque = double-ended queue, automatically removes old memories when full
        self.memory = deque(maxlen=memory_size)
        
        # NEURAL NETWORKS: The AI's "brain"
        # We use TWO networks for stable learning:
        
        # 1. Q-Network: The main brain that makes decisions and learns
        self.q_network = self._build_model()
        
        # 2. Target Network: A stable copy used for calculating learning targets
        #    This prevents the AI from "chasing its own tail" during learning
        self.target_network = self._build_model()
        
        # Copy weights from q_network to target_network initially
        self.update_target_network()
        
    def _build_model(self) -> keras.Model:
        """
        Build the neural network (the AI's brain architecture).
        
        ARCHITECTURE EXPLAINED:
        Think of this as layers of decision-making neurons, like layers in human brain:
        
        INPUT LAYER: Receives traffic data (state_size numbers)
            ↓
        LAYER 1: 128 neurons - Process basic patterns
            ↓ (Dropout 20% - prevents overfitting, like testing without cheat sheet)
        LAYER 2: 64 neurons - Combine patterns into insights
            ↓ (Dropout 20%)
        LAYER 3: 32 neurons - Refine insights  
            ↓
        OUTPUT LAYER: 4 neurons - Final decision for each direction
            → Each outputs a number between -1 and +1 (adjustment factor)
        
        ACTIVATION FUNCTIONS:
        - ReLU (hidden layers): Simple, efficient, works well for hidden patterns
        - Tanh (output layer): Squashes output to -1 to +1 range (perfect for adjustments)
        """
        model = keras.Sequential([
            # Layer 1: First hidden layer with 128 neurons
            # Takes traffic data and finds basic patterns
            keras.layers.Dense(128, input_dim=self.state_size, activation='relu'),
            
            # Dropout: Randomly ignore 20% of neurons during training
            # This prevents "memorization" and encourages real learning
            keras.layers.Dropout(0.2),
            
            # Layer 2: Second hidden layer with 64 neurons
            # Combines basic patterns into more complex insights
            keras.layers.Dense(64, activation='relu'),
            keras.layers.Dropout(0.2),
            
            # Layer 3: Third hidden layer with 32 neurons
            # Refines the insights for final decision
            keras.layers.Dense(32, activation='relu'),
            
            # OUTPUT LAYER: Produces adjustment factors for each direction
            # Uses 'tanh' to ensure output is between -1 and +1
            # -1 = reduce time by 50%, 0 = no change, +1 = increase time by 50%
            keras.layers.Dense(self.action_size, activation='tanh')
        ])
        
        # COMPILE: Set up how the model learns
        # Optimizer: Adam (adaptive learning rate, works well in practice)
        # Loss: MSE (mean squared error, measures how wrong predictions are)
        model.compile(
            optimizer=keras.optimizers.Adam(learning_rate=self.learning_rate),
            loss='mse'
        )
        
        return model
    
    def remember(self, state: np.ndarray, action: int, reward: float, 
                 next_state: np.ndarray, done: bool):
        """
        Store an experience in memory for later learning.
        
        ANALOGY: Like writing in a diary
        - What was the situation? (state)
        - What did I do? (action)
        - Did it work well? (reward)
        - What happened next? (next_state)
        - Was this the end? (done)
        
        The AI learns by reviewing these "diary entries" later.
        """
        self.memory.append((state, action, reward, next_state, done))
    
    def act(self, state: np.ndarray, training: bool = True) -> np.ndarray:
        """
        Decide what adjustment to make based on current traffic state.
        
        PARAMETERS:
        - state: Current traffic conditions (numpy array)
        - training: If True, sometimes explores randomly. If False, always uses learned knowledge.
        
        RETURNS:
        - adjustment_factors: Array with 4 numbers (one per direction)
          Each number is between -1 and +1
          Example: [0.5, -0.3, 0.0, 0.8] means:
            * North: increase time by 25% (0.5 × 50%)
            * South: decrease time by 15% (-0.3 × 50%)
            * East: no change (0.0)
            * West: increase time by 40% (0.8 × 50%)
        
        STRATEGY: Epsilon-Greedy
        - "Epsilon" (exploration) chance: Try something random (to discover new strategies)
        - Rest of the time: Use learned knowledge (exploit what we know works)
        - Over time, exploration decreases as AI gets smarter
        """
        if training and np.random.random() <= self.epsilon:
            # EXPLORE: Try random adjustments (important for learning)
            # Like trying a new route to work - might find something better!
            return np.random.uniform(-1, 1, self.action_size)
        
        # EXPLOIT: Use the AI's learned knowledge to make the best decision
        # Prepare state for neural network (needs 2D shape)
        state_batch = np.expand_dims(state, axis=0)
        # Ask the neural network what to do
        q_values = self.q_network.predict(state_batch, verbose=0)
        return q_values[0]  # Return the adjustment factors
    
    def replay(self):
        """Train the model on a batch of experiences."""
        if len(self.memory) < self.batch_size:
            return
            
        # Sample random minibatch
        batch = random.sample(self.memory, self.batch_size)
        
        states = np.array([e[0] for e in batch])
        actions = np.array([e[1] for e in batch])
        rewards = np.array([e[2] for e in batch])
        next_states = np.array([e[3] for e in batch])
        dones = np.array([e[4] for e in batch])
        
        # Predict Q-values for current states
        current_q_values = self.q_network.predict(states, verbose=0)
        
        # Predict Q-values for next states using target network
        next_q_values = self.target_network.predict(next_states, verbose=0)
        
        # Calculate target Q-values using Bellman equation
        for i in range(self.batch_size):
            if dones[i]:
                target = rewards[i]
            else:
                target = rewards[i] + self.gamma * np.max(next_q_values[i])
            
            # For continuous actions, we update all action values proportionally
            # This is a simplified approach - more sophisticated methods exist
            current_q_values[i] = target * actions[i]
        
        # Train the network
        self.q_network.fit(states, current_q_values, epochs=1, verbose=0)
        
        # Decay exploration rate
        if self.epsilon > self.epsilon_min:
            self.epsilon *= self.epsilon_decay
    
    def update_target_network(self):
        """Update target network with current Q-network weights."""
        self.target_network.set_weights(self.q_network.get_weights())
    
    def save_model(self, filepath: str):
        """Save the trained model."""
        self.q_network.save(filepath)
    
    def load_model(self, filepath: str):
        """Load a pre-trained model."""
        self.q_network = keras.models.load_model(filepath)
        self.target_network = keras.models.load_model(filepath)


class TrafficState:
    """Helper class to manage state representation for RL agent."""
    
    @staticmethod
    def create_state(lane_states: Dict[str, np.ndarray], 
                    fuzzy_outputs: np.ndarray,
                    prev_actions: Optional[np.ndarray] = None) -> np.ndarray:
        """
        Create state vector from traffic data and fuzzy outputs.
        
        Args:
            lane_states: Dict with 'density', 'wait_time', 'priority' arrays
            fuzzy_outputs: Fuzzy controller green time suggestions per direction
            prev_actions: Previous RL adjustments (optional)
            
        Returns:
            State vector for RL agent
        """
        # Aggregate lane states by direction (4 directions, multiple lanes each)
        num_directions = 4
        num_lanes_per_direction = len(lane_states['density']) // num_directions
        
        direction_densities = []
        direction_wait_times = []
        direction_priorities = []
        
        for dir_idx in range(num_directions):
            start_lane = dir_idx * num_lanes_per_direction
            end_lane = start_lane + num_lanes_per_direction
            
            # Aggregate metrics for this direction
            dir_density = np.mean(lane_states['density'][start_lane:end_lane])
            dir_wait = np.mean(lane_states['wait_time'][start_lane:end_lane])
            dir_priority = np.max(lane_states['priority'][start_lane:end_lane])
            
            direction_densities.append(dir_density)
            direction_wait_times.append(dir_wait)
            direction_priorities.append(dir_priority)
        
        # Combine into state vector
        state_components = [
            np.array(direction_densities),      # 4 values
            np.array(direction_wait_times),     # 4 values  
            np.array(direction_priorities),     # 4 values
            fuzzy_outputs                       # 4 values
        ]
        
        if prev_actions is not None:
            state_components.append(prev_actions)  # 4 values
            
        return np.concatenate(state_components)
    
    @staticmethod
    def calculate_reward(prev_metrics: Dict[str, float], 
                        current_metrics: Dict[str, float],
                        emergency_handled: bool = False) -> float:
        """
        Calculate reward based on traffic performance improvement.
        
        Args:
            prev_metrics: Previous step performance metrics
            current_metrics: Current step performance metrics
            emergency_handled: Whether emergency vehicles were processed
            
        Returns:
            Reward value (higher is better)
        """
        # Weight factors for different objectives
        wait_weight = -1.0      # Negative because we want to minimize wait time
        throughput_weight = 0.5  # Positive because we want to maximize throughput
        emission_weight = -0.3   # Negative because we want to minimize emissions
        emergency_bonus = 10.0   # Bonus for handling emergency vehicles
        
        # Calculate changes in metrics
        wait_change = current_metrics['avg_wait_time'] - prev_metrics.get('avg_wait_time', 0)
        throughput_change = current_metrics['vehicles_processed'] - prev_metrics.get('vehicles_processed', 0)
        emission_change = current_metrics['emissions_rate'] - prev_metrics.get('emissions_rate', 0)
        
        # Calculate reward
        reward = (wait_weight * wait_change + 
                 throughput_weight * throughput_change + 
                 emission_weight * emission_change)
        
        # Add emergency handling bonus
        if emergency_handled:
            reward += emergency_bonus
            
        # Add penalty for excessive queue buildup
        queue_penalty = -0.1 * max(0, current_metrics.get('total_queued', 0) - 20)
        reward += queue_penalty
        
        return float(reward)
