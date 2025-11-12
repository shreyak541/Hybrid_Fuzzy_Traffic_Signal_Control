"""
Test Fuzzy Controller Script
=============================
This script is called by the backend server to test the fuzzy logic controller
with specific input parameters from the Fuzzy Tester page.

Usage: python test_fuzzy_controller.py <density> <wait_time> <priority>
Example: python test_fuzzy_controller.py 25 60 0
"""

import sys
import os

# Add the project root to the Python path so we can import our modules
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from src.fuzzy_logic.controller import FuzzyTrafficController


def main():
    """
    Main function that:
    1. Reads command line arguments (density, wait_time, priority)
    2. Creates a fuzzy controller
    3. Calculates the suggested green time
    4. Prints the result (which the backend will capture)
    """
    
    # Check if we have the right number of arguments
    if len(sys.argv) != 4:
        print("Error: Expected 3 arguments (density, wait_time, priority)", file=sys.stderr)
        sys.exit(1)
    
    try:
        # Parse command line arguments
        density = float(sys.argv[1])      # Traffic density (0-50 vehicles)
        wait_time = float(sys.argv[2])    # Average wait time (0-180 seconds)
        priority = int(sys.argv[3])       # Priority level (0=none, 1=public, 2=emergency)
        
        # Validate inputs are in reasonable ranges
        if not (0 <= density <= 50):
            print(f"Error: Density must be between 0 and 50, got {density}", file=sys.stderr)
            sys.exit(1)
            
        if not (0 <= wait_time <= 180):
            print(f"Error: Wait time must be between 0 and 180, got {wait_time}", file=sys.stderr)
            sys.exit(1)
            
        if not (0 <= priority <= 2):
            print(f"Error: Priority must be 0, 1, or 2, got {priority}", file=sys.stderr)
            sys.exit(1)
        
        # Create the fuzzy controller
        controller = FuzzyTrafficController()
        
        # Calculate the suggested green time
        green_time = controller.suggest_green_time(density, wait_time, priority)
        
        # Print only the result (backend expects just a number)
        print(green_time)
        
        # Exit successfully
        sys.exit(0)
        
    except ValueError as e:
        print(f"Error: Invalid argument format - {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: Failed to calculate green time - {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
