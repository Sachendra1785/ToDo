const express = require('express');
const cors = require('cors');
const path = require('path');
const dotenv = require('dotenv');
dotenv.config();

const app = express();
app.use(cors());
app.use(express.json());

const PORT = process.env.PORT || 5000;

// Database selection: prefer MongoDB if MONGODB_URI set, otherwise use SQLite (persistent) or fallback to in-memory.
let useMongo = false;
let useSqlite = false;
let Todo = null;
const mongoose = require('mongoose');

// Mongoose schema (if MongoDB used)
const todoSchema = new mongoose.Schema({
  text: { type: String, required: true },
  completed: { type: Boolean, default: false },
  createdAt: { type: Date, default: Date.now }
});

// Try MongoDB first if provided
if (process.env.MONGODB_URI) {
  mongoose
    .connect(process.env.MONGODB_URI, { useNewUrlParser: true, useUnifiedTopology: true })
    .then(() => {
      useMongo = true;
      Todo = mongoose.model('Todo', todoSchema);
      console.log('Connected to MongoDB');
    })
    .catch((err) => {
      console.error('MongoDB connection error:', err.message);
    });
}

// If MongoDB not used, initialize SQLite as a persistent fallback
const sqlite3 = require('sqlite3').verbose();
const fs = require('fs');
const DB_PATH = process.env.SQLITE_DB || path.join(__dirname, 'data.sqlite');
let sqliteDb = null;
if (!process.env.MONGODB_URI) {
  try {
    // ensure directory exists
    const dir = path.dirname(DB_PATH);
    if (!fs.existsSync(dir)) {
      try { fs.mkdirSync(dir, { recursive: true }); } catch (e) { /* ignore */ }
    }
    sqliteDb = new sqlite3.Database(DB_PATH, (err) => {
      if (err) {
        console.error('SQLite error:', err.message);
      } else {
        useSqlite = true;
        sqliteDb.run(`CREATE TABLE IF NOT EXISTS todos (
          id TEXT PRIMARY KEY,
          text TEXT NOT NULL,
          completed INTEGER DEFAULT 0,
          createdAt TEXT
        )`);
        console.log('Using SQLite DB at', DB_PATH);
      }
    });
  } catch (err) {
    console.error('Failed to initialize SQLite DB:', err.message);
  }
}

// in-memory store if no DB available
const memoryTodos = [];

app.get('/api/health', (req, res) => {
  res.json({ status: 'ok' });
});

app.get('/api/todos', async (req, res) => {
  try {
    if (useMongo && Todo) {
      const items = await Todo.find().sort({ createdAt: -1 }).lean();
      return res.json(items);
    }
    if (useSqlite && sqliteDb) {
      const rows = await new Promise((resolve, reject) => {
        sqliteDb.all('SELECT * FROM todos ORDER BY createdAt DESC', [], (err, rows) => {
          if (err) return reject(err);
          resolve(rows);
        });
      });
      // convert completed from integer to boolean
      return res.json(rows.map(r => ({ ...r, completed: !!r.completed })));
    }
    res.json(memoryTodos);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.post('/api/todos', async (req, res) => {
  try {
    const { text } = req.body;
    if (!text) return res.status(400).json({ error: 'text is required' });
    if (useMongo && Todo) {
      const t = await Todo.create({ text });
      return res.status(201).json(t);
    }
    if (useSqlite && sqliteDb) {
      const id = Date.now().toString();
      const createdAt = new Date().toISOString();
      await new Promise((resolve, reject) => {
        sqliteDb.run('INSERT INTO todos(id, text, completed, createdAt) VALUES(?,?,?,?)', [id, text, 0, createdAt], function(err) {
          if (err) return reject(err);
          resolve();
        });
      });
      return res.status(201).json({ id, text, completed: false, createdAt });
    }
    const newTodo = { id: Date.now().toString(), text, completed: false, createdAt: new Date() };
    memoryTodos.unshift(newTodo);
    res.status(201).json(newTodo);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.delete('/api/todos/:id', async (req, res) => {
  try {
    const { id } = req.params;
    if (useMongo && Todo) {
      await Todo.findByIdAndDelete(id);
      return res.json({ deleted: true });
    }
    if (useSqlite && sqliteDb) {
      await new Promise((resolve, reject) => {
        sqliteDb.run('DELETE FROM todos WHERE id = ?', [id], function(err) {
          if (err) return reject(err);
          resolve(this.changes);
        });
      });
      return res.json({ deleted: true });
    }
    const idx = memoryTodos.findIndex((t) => t.id === id || t._id === id);
    if (idx === -1) return res.status(404).json({ error: 'not found' });
    memoryTodos.splice(idx, 1);
    res.json({ deleted: true });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// Serve frontend static files
const frontendPath = path.join(__dirname, 'frontend');
app.use(express.static(frontendPath));

app.get('*', (req, res) => {
  // for any non-api route, serve index.html
  if (req.path.startsWith('/api/')) return res.status(404).json({ error: 'API route not found' });
  res.sendFile(path.join(frontendPath, 'index.html'));
});

app.listen(PORT, () => {
  console.log(`Server listening on http://localhost:${PORT}`);
});
