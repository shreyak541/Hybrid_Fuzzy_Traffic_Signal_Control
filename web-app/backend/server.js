/*
 * Smart Traffic Management System - Backend API Server
 * =====================================================
 * 
 * WHAT THIS FILE DOES:
 * This is the Node.js server that acts as a bridge between the web interface (React)
 * and the Python AI simulation.
 * 
 * ARCHITECTURE:
 * React Frontend (Port 3000) ←→ This Server (Port 5000) ←→ Python Simulation
 * 
 * KEY RESPONSIBILITIES:
 * 1. Provide REST API endpoints for the frontend
 * 2. Start/stop Python simulations as child processes
 * 3. Stream real-time simulation data via WebSocket (Socket.IO)
 * 4. Manage multiple concurrent simulations
 * 
 * THINK OF IT AS:
 * A translator that helps the web browser talk to the Python AI brain!
 */

// Required modules (npm packages)
const express = require('express');        // Web framework for creating API endpoints
const http = require('http');              // HTTP server
const socketIo = require('socket.io');     // Real-time bidirectional communication
const cors = require('cors');              // Allow frontend to access this API
const { spawn } = require('child_process'); // Run Python scripts as child processes
const path = require('path');              // Handle file paths
const fs = require('fs');                  // File system operations

// STEP 1: Create Express app (the web server)
const app = express();
const server = http.createServer(app);

// STEP 2: Set up Socket.IO for real-time communication
// This allows us to push simulation updates to the frontend instantly
const io = socketIo(server, {
  cors: {
    origin: "http://localhost:3000",  // Allow React app to connect
    methods: ["GET", "POST"]          // Allowed HTTP methods
  }
});

// STEP 3: Configure middleware (tools that process requests)
app.use(cors());                    // Enable Cross-Origin Resource Sharing
app.use(express.json());            // Parse JSON request bodies
app.use(express.static('public'));  // Serve static files if any

// STEP 4: Storage for active simulations
// Map stores simulation ID → simulation data (process, parameters, status)
const activeSimulations = new Map();

/*
 * ========================================
 * API ENDPOINTS (Routes)
 * ========================================
 * These are the URLs that the frontend can call to interact with the backend.
 */

// ENDPOINT 1: Health Check
// URL: GET /api/health
// PURPOSE: Check if the server is running properly
// USAGE: Frontend can ping this to verify connection
app.get('/api/health', (req, res) => {
  res.json({ status: 'OK', message: 'Smart Traffic Management API is running' });
});

// ENDPOINT 2: Get System Information
// URL: GET /api/system-info
// PURPOSE: Provide information about the system architecture
// USAGE: Frontend displays this in the "System Overview" page
app.get('/api/system-info', (req, res) => {
  res.json({
    components: [
      {
        name: 'Fuzzy Logic Controller',
        description: 'Handles uncertainty with expert rules',
        inputs: ['Traffic Density (0-50)', 'Wait Time (0-180s)', 'Priority (0-2)'],
        output: 'Green signal duration (10-120s)'
      },
      {
        name: 'Deep Q-Network Agent', 
        description: 'AI optimization with reinforcement learning',
        stateSpace: '16-dimensional',
        actionSpace: '4-dimensional adjustment factors',
        architecture: '128→64→32→4 neurons'
      },
      {
        name: 'Traffic Simulation',
        description: '4-way intersection with realistic vehicle flows',
        features: ['Stochastic arrivals', 'Multiple vehicle types', 'Real-time metrics']
      }
    ],
    objectives: [
      'Real-time adaptive signal control',
      'Uncertainty handling via fuzzy logic', 
      'AI-based optimization over time',
      'Priority vehicle support',
      'Environmental impact reduction',
      'Performance benchmarking'
    ]
  });
});

// Start traffic simulation
app.post('/api/simulation/start', async (req, res) => {
  try {
    const { controllerType, parameters } = req.body;
    const simulationId = `sim_${Date.now()}`;
    
    // Python script path
    const pythonScript = path.join(__dirname, '..', '..', 'run_simulation.py');
    
    // Start Python simulation process
    const pythonProcess = spawn('python', [pythonScript, controllerType, JSON.stringify(parameters)]);
    
    // Store simulation process
    activeSimulations.set(simulationId, {
      process: pythonProcess,
      controllerType,
      parameters,
      startTime: new Date(),
      status: 'running'
    });
    
    // Handle Python output
    pythonProcess.stdout.on('data', (data) => {
      try {
        const output = data.toString().trim();
        if (output) {
          const metrics = JSON.parse(output);
          io.emit('simulationUpdate', {
            simulationId,
            metrics,
            timestamp: new Date()
          });
        }
      } catch (e) {
        console.log('Python output:', data.toString());
      }
    });
    
    pythonProcess.stderr.on('data', (data) => {
      console.error('Python error:', data.toString());
    });
    
    pythonProcess.on('close', (code) => {
      console.log(`Simulation ${simulationId} closed with code ${code}`);
      const sim = activeSimulations.get(simulationId);
      if (sim) {
        sim.status = 'completed';
        activeSimulations.set(simulationId, sim);
      }
    });
    
    res.json({
      simulationId,
      status: 'started',
      controllerType,
      parameters
    });
    
  } catch (error) {
    console.error('Error starting simulation:', error);
    res.status(500).json({ error: 'Failed to start simulation' });
  }
});

// Stop simulation
app.post('/api/simulation/stop/:id', (req, res) => {
  const simulationId = req.params.id;
  const simulation = activeSimulations.get(simulationId);
  
  if (simulation && simulation.process) {
    simulation.process.kill();
    simulation.status = 'stopped';
    activeSimulations.set(simulationId, simulation);
    
    res.json({ status: 'stopped', simulationId });
  } else {
    res.status(404).json({ error: 'Simulation not found' });
  }
});

// Get simulation status
app.get('/api/simulation/:id/status', (req, res) => {
  const simulationId = req.params.id;
  const simulation = activeSimulations.get(simulationId);
  
  if (simulation) {
    res.json({
      simulationId,
      status: simulation.status,
      controllerType: simulation.controllerType,
      startTime: simulation.startTime,
      parameters: simulation.parameters
    });
  } else {
    res.status(404).json({ error: 'Simulation not found' });
  }
});

// Run controller comparison
app.post('/api/comparison/run', async (req, res) => {
  try {
    const { duration = 600 } = req.body;
    
    // Run comparison script
    const comparisonScript = path.join(__dirname, '..', '..', 'run_comparison.py');
    const pythonProcess = spawn('python', [comparisonScript, duration.toString()]);
    
    let results = '';
    
    pythonProcess.stdout.on('data', (data) => {
      results += data.toString();
    });
    
    pythonProcess.on('close', (code) => {
      if (code === 0) {
        try {
          const comparisonResults = JSON.parse(results);
          res.json(comparisonResults);
        } catch (e) {
          res.json({ raw: results });
        }
      } else {
        res.status(500).json({ error: 'Comparison failed' });
      }
    });
    
  } catch (error) {
    console.error('Error running comparison:', error);
    res.status(500).json({ error: 'Failed to run comparison' });
  }
});

// ENDPOINT 4: Test Fuzzy Logic Controller
// URL: POST /api/fuzzy/test
// PURPOSE: Test fuzzy controller with specific parameters (for Fuzzy Tester page)
// USAGE: Frontend sends traffic conditions, this returns suggested green time
app.post('/api/fuzzy/test', async (req, res) => {
  try {
    const { density, waitTime, priority } = req.body;
    
    // Path to the fuzzy test script
    const testScript = path.join(__dirname, '..', '..', 'test_fuzzy_controller.py');
    
    // Start Python script with parameters
    const pythonProcess = spawn('python', [testScript, density, waitTime, priority]);
    
    let result = '';
    let errorOutput = '';
    
    // Capture standard output (the green time result)
    pythonProcess.stdout.on('data', (data) => {
      result += data.toString();
    });
    
    // Capture error output for debugging
    pythonProcess.stderr.on('data', (data) => {
      errorOutput += data.toString();
    });
    
    // Handle process completion
    pythonProcess.on('close', (code) => {
      if (code === 0) {
        // Success: parse and return the green time
        const greenTime = parseFloat(result.trim());
        res.json({ 
          greenTime,
          message: 'Fuzzy logic calculation successful'
        });
      } else {
        // Error: return error details for debugging
        console.error('Fuzzy test failed:', errorOutput);
        res.status(500).json({ 
          error: 'Fuzzy test failed',
          details: errorOutput || 'Unknown error'
        });
      }
    });
    
    // Handle spawn errors (e.g., Python not found)
    pythonProcess.on('error', (err) => {
      console.error('Failed to start Python process:', err);
      res.status(500).json({ 
        error: 'Failed to start fuzzy controller',
        details: err.message
      });
    });
    
  } catch (error) {
    console.error('Fuzzy test error:', error);
    res.status(500).json({ 
      error: 'Failed to test fuzzy controller',
      details: error.message
    });
  }
});

// Get historical performance data
app.get('/api/performance/history', (req, res) => {
  // Mock historical data - in real implementation, this would come from database
  const mockData = Array.from({ length: 24 }, (_, i) => ({
    hour: i,
    avgWaitTime: Math.random() * 30 + 10,
    throughput: Math.random() * 50 + 150,
    emissions: Math.random() * 2 + 1,
    controllerType: ['Fixed-Time', 'Fuzzy Logic', 'Hybrid AI'][i % 3]
  }));
  
  res.json(mockData);
});

// Socket.IO connections
io.on('connection', (socket) => {
  console.log('Client connected:', socket.id);
  
  socket.on('joinSimulation', (simulationId) => {
    socket.join(simulationId);
    console.log(`Socket ${socket.id} joined simulation ${simulationId}`);
  });
  
  socket.on('disconnect', () => {
    console.log('Client disconnected:', socket.id);
  });
});

const PORT = process.env.PORT || 5000;

server.listen(PORT, () => {
  console.log(`🚦 Smart Traffic Management API running on port ${PORT}`);
  console.log(`📊 Dashboard will be available at http://localhost:3000`);
});

// Graceful shutdown
process.on('SIGTERM', () => {
  console.log('Shutting down server...');
  
  // Kill all active simulations
  activeSimulations.forEach((sim, id) => {
    if (sim.process && !sim.process.killed) {
      sim.process.kill();
      console.log(`Killed simulation ${id}`);
    }
  });
  
  server.close(() => {
    console.log('Server closed');
    process.exit(0);
  });
});
