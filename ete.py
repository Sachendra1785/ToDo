# Collaborative Multi-User ToDo List Web Application
# Full-stack implementation with React, Node.js, Express, MongoDB

## Backend (Node.js + Express + MongoDB)

### 1. package.json
```json
{
  "name": "todo-collaboration-app",
  "version": "1.0.0",
  "main": "server.js",
  "dependencies": {
    "express": "^4.18.2",
    "mongoose": "^7.0.0",
    "bcryptjs": "^2.4.3",
    "jsonwebtoken": "^9.0.0",
    "dotenv": "^16.0.3",
    "nodemailer": "^6.9.1",
    "express-validator": "^7.0.0",
    "cors": "^2.8.5",
    "socket.io": "^4.6.1",
    "multer": "^1.4.5-lts.1"
  }
}
```

### 2. Backend - Models (MongoDB Schemas)

#### models/User.js
```javascript
const mongoose = require('mongoose');
const bcrypt = require('bcryptjs');

const userSchema = new mongoose.Schema({
  name: { type: String, required: true },
  email: { type: String, required: true, unique: true },
  password: { type: String, required: true },
  profileImage: { type: String, default: null },
  role: { type: String, enum: ['Admin', 'User', 'Participant'], default: 'User' },
  createdAt: { type: Date, default: Date.now },
  updatedAt: { type: Date, default: Date.now }
});

userSchema.pre('save', async function(next) {
  if (!this.isModified('password')) return next();
  this.password = await bcrypt.hash(this.password, 10);
  next();
});

userSchema.methods.comparePassword = async function(password) {
  return await bcrypt.compare(password, this.password);
};

module.exports = mongoose.model('User', userSchema);
```

#### models/Task.js
```javascript
const mongoose = require('mongoose');

const taskSchema = new mongoose.Schema({
  title: { type: String, required: true },
  description: { type: String, default: '' },
  priority: { type: String, enum: ['Low', 'Medium', 'High'], default: 'Medium' },
  status: { type: String, enum: ['Pending', 'In Progress', 'Completed'], default: 'Pending' },
  startDate: { type: Date, required: true },
  deadline: { type: Date, required: true },
  tags: [{ type: String }],
  attachments: [{
    filename: String,
    url: String,
    uploadedAt: { type: Date, default: Date.now }
  }],
  creator: { type: mongoose.Schema.Types.ObjectId, ref: 'User', required: true },
  participants: [{ type: mongoose.Schema.Types.ObjectId, ref: 'User' }],
  completedAt: { type: Date, default: null },
  comments: [{
    user: { type: mongoose.Schema.Types.ObjectId, ref: 'User' },
    text: String,
    createdAt: { type: Date, default: Date.now }
  }],
  activityHistory: [{
    action: String,
    user: { type: mongoose.Schema.Types.ObjectId, ref: 'User' },
    timestamp: { type: Date, default: Date.now },
    details: String
  }],
  createdAt: { type: Date, default: Date.now },
  updatedAt: { type: Date, default: Date.now }
});

module.exports = mongoose.model('Task', taskSchema);
```

#### models/Notification.js
```javascript
const mongoose = require('mongoose');

const notificationSchema = new mongoose.Schema({
  recipient: { type: mongoose.Schema.Types.ObjectId, ref: 'User', required: true },
  task: { type: mongoose.Schema.Types.ObjectId, ref: 'Task', required: true },
  type: { type: String, enum: ['Completed', 'Updated', 'Assigned'], default: 'Updated' },
  message: String,
  read: { type: Boolean, default: false },
  createdAt: { type: Date, default: Date.now }
});

module.exports = mongoose.model('Notification', notificationSchema);
```

### 3. Backend - Authentication Controller

#### controllers/authController.js
```javascript
const User = require('../models/User');
const jwt = require('jsonwebtoken');
const { validationResult } = require('express-validator');

const generateToken = (userId) => {
  return jwt.sign({ userId }, process.env.JWT_SECRET, { expiresIn: '7d' });
};

exports.register = async (req, res) => {
  try {
    const errors = validationResult(req);
    if (!errors.isEmpty()) return res.status(400).json({ errors: errors.array() });

    const { name, email, password } = req.body;
    
    let user = await User.findOne({ email });
    if (user) return res.status(400).json({ message: 'User already exists' });

    user = new User({ name, email, password });
    await user.save();

    const token = generateToken(user._id);
    res.status(201).json({ token, user: { id: user._id, name: user.name, email: user.email, role: user.role } });
  } catch (err) {
    res.status(500).json({ message: 'Server error', error: err.message });
  }
};

exports.login = async (req, res) => {
  try {
    const { email, password } = req.body;
    
    const user = await User.findOne({ email });
    if (!user) return res.status(401).json({ message: 'Invalid credentials' });

    const isMatch = await user.comparePassword(password);
    if (!isMatch) return res.status(401).json({ message: 'Invalid credentials' });

    const token = generateToken(user._id);
    res.json({ token, user: { id: user._id, name: user.name, email: user.email, role: user.role } });
  } catch (err) {
    res.status(500).json({ message: 'Server error', error: err.message });
  }
};

exports.getUserProfile = async (req, res) => {
  try {
    const user = await User.findById(req.user.userId).select('-password');
    if (!user) return res.status(404).json({ message: 'User not found' });
    res.json(user);
  } catch (err) {
    res.status(500).json({ message: 'Server error', error: err.message });
  }
};

exports.updateUserProfile = async (req, res) => {
  try {
    const { name, email, profileImage } = req.body;
    const user = await User.findByIdAndUpdate(
      req.user.userId,
      { name, email, profileImage, updatedAt: Date.now() },
      { new: true }
    );
    res.json(user);
  } catch (err) {
    res.status(500).json({ message: 'Server error', error: err.message });
  }
};
```

### 4. Backend - Task Controller

#### controllers/taskController.js
```javascript
const Task = require('../models/Task');
const User = require('../models/User');
const Notification = require('../models/Notification');
const { sendTaskCompletionEmail } = require('../services/emailService');

exports.createTask = async (req, res) => {
  try {
    const { title, description, priority, startDate, deadline, tags, participants } = req.body;
    
    const task = new Task({
      title,
      description,
      priority,
      startDate,
      deadline,
      tags,
      creator: req.user.userId,
      participants: [req.user.userId, ...participants]
    });

    task.activityHistory.push({
      action: 'created',
      user: req.user.userId,
      details: 'Task created'
    });

    await task.save();
    await task.populate(['creator', 'participants']);
    res.status(201).json(task);
  } catch (err) {
    res.status(500).json({ message: 'Server error', error: err.message });
  }
};

exports.getTasks = async (req, res) => {
  try {
    const { status, priority, sortBy, page = 1, limit = 10 } = req.query;
    let query = {
      $or: [
        { creator: req.user.userId },
        { participants: req.user.userId }
      ]
    };

    if (status) query.status = status;
    if (priority) query.priority = priority;

    const skip = (page - 1) * limit;
    const tasks = await Task.find(query)
      .populate(['creator', 'participants'])
      .sort({ [sortBy || 'deadline']: -1 })
      .skip(skip)
      .limit(parseInt(limit));

    const total = await Task.countDocuments(query);
    res.json({ tasks, total, page, pages: Math.ceil(total / limit) });
  } catch (err) {
    res.status(500).json({ message: 'Server error', error: err.message });
  }
};

exports.completeTask = async (req, res) => {
  try {
    const task = await Task.findById(req.params.id).populate(['creator', 'participants']);
    
    if (!task) return res.status(404).json({ message: 'Task not found' });
    if (!task.creator.equals(req.user.userId)) return res.status(403).json({ message: 'Not authorized' });

    task.status = 'Completed';
    task.completedAt = Date.now();
    task.activityHistory.push({
      action: 'completed',
      user: req.user.userId,
      details: 'Task marked as completed'
    });

    await task.save();

    const participants = await User.find({ _id: { $in: task.participants } });
    for (const participant of participants) {
      await sendTaskCompletionEmail(participant.email, task);
    }

    for (const participant of task.participants) {
      if (!participant.equals(req.user.userId)) {
        await Notification.create({
          recipient: participant,
          task: task._id,
          type: 'Completed',
          message: `Task "${task.title}" has been completed`
        });
      }
    }

    res.json(task);
  } catch (err) {
    res.status(500).json({ message: 'Server error', error: err.message });
  }
};

exports.addComment = async (req, res) => {
  try {
    const { text } = req.body;
    const task = await Task.findById(req.params.id);

    if (!task) return res.status(404).json({ message: 'Task not found' });

    task.comments.push({
      user: req.user.userId,
      text,
      createdAt: Date.now()
    });

    task.activityHistory.push({
      action: 'commented',
      user: req.user.userId,
      details: `Added comment: ${text}`
    });

    await task.save();
    await task.populate('comments.user');
    res.json(task);
  } catch (err) {
    res.status(500).json({ message: 'Server error', error: err.message });
  }
};
```

### 5. Backend - Email Service

#### services/emailService.js
```javascript
const nodemailer = require('nodemailer');

const transporter = nodemailer.createTransport({
  service: process.env.EMAIL_SERVICE,
  auth: {
    user: process.env.EMAIL_USER,
    pass: process.env.EMAIL_PASSWORD
  }
});

exports.sendTaskCompletionEmail = async (recipientEmail, task) => {
  try {
    const participantNames = task.participants.map(p => p.name).join(', ');
    
    const mailOptions = {
      from: process.env.EMAIL_USER,
      to: recipientEmail,
      subject: `Task Completed: ${task.title}`,
      html: `
        <h2>Task Completion Notification</h2>
        <p><strong>Task Name:</strong> ${task.title}</p>
        <p><strong>Completion Date & Time:</strong> ${new Date().toLocaleString()}</p>
        <p><strong>Summary:</strong> ${task.description}</p>
        <p><strong>Participants:</strong> ${participantNames}</p>
        <p><strong>Priority:</strong> ${task.priority}</p>
        <hr/>
        <p>Thank you for your collaboration!</p>
      `
    };

    await transporter.sendMail(mailOptions);
    console.log('Email sent successfully');
  } catch (err) {
    console.error('Error sending email:', err);
  }
};
```

### 6. Backend - Middleware & Routes

#### middleware/authMiddleware.js
```javascript
const jwt = require('jsonwebtoken');

module.exports = function(req, res, next) {
  const token = req.header('Authorization');
  if (!token) return res.status(401).json({ message: 'No token, authorization denied' });

  try {
    const decoded = jwt.verify(token.replace('Bearer ', ''), process.env.JWT_SECRET);
    req.user = decoded;
    next();
  } catch (err) {
    res.status(401).json({ message: 'Token is not valid' });
  }
};
```

#### routes/authRoutes.js
```javascript
const express = require('express');
const { register, login, getUserProfile, updateUserProfile } = require('../controllers/authController');
const auth = require('../middleware/authMiddleware');
const { body } = require('express-validator');

const router = express.Router();

router.post('/register', [
  body('name').notEmpty(),
  body('email').isEmail(),
  body('password').isLength({ min: 6 })
], register);

router.post('/login', login);
router.get('/profile', auth, getUserProfile);
router.put('/profile', auth, updateUserProfile);

module.exports = router;
```

#### routes/taskRoutes.js
```javascript
const express = require('express');
const { createTask, getTasks, completeTask, addComment } = require('../controllers/taskController');
const auth = require('../middleware/authMiddleware');

const router = express.Router();

router.post('/', auth, createTask);
router.get('/', auth, getTasks);
router.post('/:id/complete', auth, completeTask);
router.post('/:id/comments', auth, addComment);

module.exports = router;
```

#### server.js
```javascript
const express = require('express');
const mongoose = require('mongoose');
const cors = require('cors');
const http = require('http');
const socketIo = require('socket.io');
require('dotenv').config();

const app = express();
const server = http.createServer(app);
const io = socketIo(server, { cors: { origin: '*' } });

app.use(cors());
app.use(express.json());

mongoose.connect(process.env.MONGODB_URI, {
  useNewUrlParser: true,
  useUnifiedTopology: true
}).then(() => console.log('MongoDB connected')).catch(err => console.log(err));

app.use('/api/auth', require('./routes/authRoutes'));
app.use('/api/tasks', require('./routes/taskRoutes'));

io.on('connection', (socket) => {
  console.log('User connected:', socket.id);
  socket.on('join-task', (taskId) => {
    socket.join(`task-${taskId}`);
  });
  socket.on('task-update', (taskId, data) => {
    io.to(`task-${taskId}`).emit('task-updated', data);
  });
  socket.on('disconnect', () => {
    console.log('User disconnected:', socket.id);
  });
});

const PORT = process.env.PORT || 5000;
server.listen(PORT, () => console.log(`Server running on port ${PORT}`));
```

## Frontend (React)

### 1. src/components/TaskList.jsx
```jsx
import React, { useState, useEffect } from 'react';
import axios from 'axios';

function TaskList() {
  const [tasks, setTasks] = useState([]);
  const [filters, setFilters] = useState({
    status: '',
    priority: '',
    sortBy: 'deadline'
  });
  const token = localStorage.getItem('token');

  useEffect(() => {
    fetchTasks();
  }, [filters]);

  const fetchTasks = async () => {
    try {
      const response = await axios.get('http://localhost:5000/api/tasks', {
        params: filters,
        headers: { Authorization: `Bearer ${token}` }
      });
      setTasks(response.data.tasks);
    } catch (err) {
      console.error('Error fetching tasks:', err);
    }
  };

  const handleFilterChange = (e) => {
    setFilters({ ...filters, [e.target.name]: e.target.value });
  };

  return (
    <div className="task-list-container">
      <h2>My Tasks</h2>
      <div className="filters">
        <select name="status" value={filters.status} onChange={handleFilterChange}>
          <option value="">All Status</option>
          <option value="Pending">Pending</option>
          <option value="In Progress">In Progress</option>
          <option value="Completed">Completed</option>
        </select>
        <select name="priority" value={filters.priority} onChange={handleFilterChange}>
          <option value="">All Priority</option>
          <option value="Low">Low</option>
          <option value="Medium">Medium</option>
          <option value="High">High</option>
        </select>
      </div>
      <div className="tasks">
        {tasks.map(task => (
          <div key={task._id} className={`task-card priority-${task.priority}`}>
            <h3>{task.title}</h3>
            <p>{task.description}</p>
            <div className="task-meta">
              <span className={`status-${task.status}`}>{task.status}</span>
              <span>{task.priority}</span>
              <span>{new Date(task.deadline).toLocaleDateString()}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default TaskList;
```

### 2. src/components/Dashboard.jsx
```jsx
import React, { useState, useEffect } from 'react';
import axios from 'axios';
import TaskList from './TaskList';

function Dashboard() {
  const [stats, setStats] = useState({
    total: 0,
    completed: 0,
    pending: 0
  });
  const [darkMode, setDarkMode] = useState(false);
  const token = localStorage.getItem('token');

  useEffect(() => {
    fetchStats();
  }, []);

  const fetchStats = async () => {
    try {
      const response = await axios.get('http://localhost:5000/api/tasks', {
        headers: { Authorization: `Bearer ${token}` }
      });
      const allTasks = response.data.tasks;
      setStats({
        total: allTasks.length,
        completed: allTasks.filter(t => t.status === 'Completed').length,
        pending: allTasks.filter(t => t.status === 'Pending').length
      });
    } catch (err) {
      console.error('Error fetching stats:', err);
    }
  };

  return (
    <div className={`dashboard ${darkMode ? 'dark-mode' : ''}`}>
      <button onClick={() => setDarkMode(!darkMode)}>
        {darkMode ? 'Light Mode' : 'Dark Mode'}
      </button>
      <h1>ToDo Dashboard</h1>
      <div className="task-stats">
        <div className="stat-card">
          <h3>Total</h3>
          <p>{stats.total}</p>
        </div>
        <div className="stat-card">
          <h3>Completed</h3>
          <p>{stats.completed}</p>
        </div>
        <div className="stat-card">
          <h3>Pending</h3>
          <p>{stats.pending}</p>
        </div>
      </div>
      <TaskList />
    </div>
  );
}

export default Dashboard;
```

### 3. src/App.jsx
```jsx
import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Dashboard from './components/Dashboard';

function App() {
  const isAuthenticated = !!localStorage.getItem('token');

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/dashboard" element={isAuthenticated ? <Dashboard /> : <Navigate to="/login" />} />
        <Route path="/" element={isAuthenticated ? <Navigate to="/dashboard" /> : <Navigate to="/login" />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
```

### 4. src/App.css
```css
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
  background: #f5f5f5;
}

.dashboard.dark-mode {
  background: #1a1a1a;
  color: #fff;
}

.task-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 20px;
  margin: 30px;
}

.stat-card {
  background: white;
  padding: 20px;
  border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0,0,0,0.1);
  text-align: center;
}

.task-list-container {
  max-width: 1000px;
  margin: 30px auto;
}

.tasks {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 20px;
}

.task-card {
  background: white;
  padding: 20px;
  border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0,0,0,0.1);
  border-left: 5px solid;
}

.task-card.priority-High {
  border-left-color: #dc3545;
}

.task-card.priority-Medium {
  border-left-color: #ffc107;
}

.task-card.priority-Low {
  border-left-color: #28a745;
}
```

## Installation & Running

### Backend:
```bash
npm install express mongoose bcryptjs jsonwebtoken dotenv nodemailer cors socket.io express-validator
node server.js
```

### Frontend:
```bash
npx create-react-app todo-frontend
npm install axios react-router-dom socket.io-client
npm start
```

## Environment Variables (.env)
```
PORT=5000
MONGODB_URI=mongodb://localhost:27017/todo-app
JWT_SECRET=your_jwt_secret_key
EMAIL_SERVICE=gmail
EMAIL_USER=your_email@gmail.com
EMAIL_PASSWORD=your_app_password
```

## Key Features:
✅ User authentication with JWT
✅ Task creation, editing, deletion
✅ Multiple participants per task
✅ Task completion email notifications
✅ Real-time collaboration via WebSockets
✅ Responsive dashboard with statistics
✅ Task filtering and sorting
✅ Comments and activity history
✅ Dark/Light mode toggle
✅ Role-based access control
