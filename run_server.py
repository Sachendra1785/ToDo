#!/usr/bin/env python
"""
Lightweight Python server that serves static frontend and provides
API endpoints at /api/health and /api/todos using SQLite for persistence.

Run: python run_server.py
"""
import json
import os
import sqlite3
import smtplib
import ssl
from email.message import EmailMessage
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
from datetime import datetime

HERE = os.path.dirname(__file__)
FRONTEND_DIR = os.path.join(HERE, 'frontend')
DB_PATH = os.environ.get('SQLITE_DB', os.path.join(HERE, 'data.sqlite'))

# Simple .env loader (key=value lines)
def load_local_env(path=None):
    p = path or os.path.join(HERE, '.env')
    if not os.path.exists(p):
        return
    try:
        with open(p, 'r', encoding='utf-8') as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith('#'):
                    continue
                if '=' not in s:
                    continue
                k, v = s.split('=', 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and v and k not in os.environ:
                    os.environ[k] = v
    except Exception:
        pass

load_local_env()

def init_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    cur = conn.cursor()
    cur.execute('''
    CREATE TABLE IF NOT EXISTS todos (
        id TEXT PRIMARY KEY,
        text TEXT NOT NULL,
        completed INTEGER DEFAULT 0,
        createdAt TEXT
    )
    ''')
    conn.commit()
    return conn

DB = init_db()


def send_email(subject: str, body: str):
    host = os.environ.get('EMAIL_HOST')
    port = int(os.environ.get('EMAIL_PORT', '0') or 0)
    user = os.environ.get('EMAIL_USER')
    password = os.environ.get('EMAIL_PASS')
    sender = os.environ.get('EMAIL_FROM') or user
    receiver = os.environ.get('EMAIL_TO')
    use_ssl = os.environ.get('EMAIL_USE_SSL', 'false').lower() in ('1', 'true', 'yes')

    if not host or not user or not password or not receiver:
        # Email not configured
        return False

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = sender
    msg['To'] = receiver
    msg.set_content(body)

    try:
        if use_ssl and port:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, context=context) as server:
                server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port or 587) as server:
                server.starttls(context=ssl.create_default_context())
                server.login(user, password)
                server.send_message(msg)
        return True
    except Exception as e:
        print('Failed to send email:', e)
        return False

class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        # Serve API paths from handler; static files from FRONTEND_DIR
        if path.startswith('/api/'):
            # not a real file
            return super().translate_path('/')
        # map root to frontend/index.html
        full_path = os.path.join(FRONTEND_DIR, path.lstrip('/'))
        if os.path.isdir(full_path):
            full_path = os.path.join(full_path, 'index.html')
        if os.path.exists(full_path):
            return full_path
        # fallback to index.html
        return os.path.join(FRONTEND_DIR, 'index.html')

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == '/api/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'status': 'ok'}).encode())
            return
        if parsed.path == '/api/todos':
            cur = DB.cursor()
            cur.execute('SELECT id, text, completed, createdAt FROM todos ORDER BY createdAt DESC')
            rows = cur.fetchall()
            items = []
            for r in rows:
                items.append({'id': r[0], 'text': r[1], 'completed': bool(r[2]), 'createdAt': r[3]})
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(items).encode())
            return
        # static files
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == '/api/todos':
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length).decode() if length else ''
            try:
                data = json.loads(body)
                text = data.get('text')
                if not text:
                    raise ValueError('text required')
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error': str(e)}).encode())
                return
            idv = str(int(datetime.utcnow().timestamp() * 1000))
            createdAt = datetime.utcnow().isoformat()
            cur = DB.cursor()
            cur.execute('INSERT INTO todos(id, text, completed, createdAt) VALUES(?,?,?,?)', (idv, text, 0, createdAt))
            DB.commit()
            # send notification if configured
            try:
                send_email(f'New todo created: {text}', f'A new todo was created:\n\n{text}\n\nID: {idv}\nCreatedAt: {createdAt}')
            except Exception:
                pass
            self.send_response(201)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'id': idv, 'text': text, 'completed': False, 'createdAt': createdAt}).encode())
            return
        # unhandled
        self.send_response(404)
        self.end_headers()

    def do_PUT(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith('/api/todos/'):
            tid = parsed.path.split('/')[-1]
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length).decode() if length else ''
            try:
                data = json.loads(body)
                if 'completed' not in data:
                    raise ValueError('completed field required')
                completed = bool(data.get('completed'))
            except Exception as e:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error': str(e)}).encode())
                return
            cur = DB.cursor()
            cur.execute('UPDATE todos SET completed = ? WHERE id = ?', (1 if completed else 0, tid))
            DB.commit()
            cur.execute('SELECT id, text, completed, createdAt FROM todos WHERE id = ?', (tid,))
            row = cur.fetchone()
            if not row:
                self.send_response(404)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error': 'not found'}).encode())
                return
            item = {'id': row[0], 'text': row[1], 'completed': bool(row[2]), 'createdAt': row[3]}
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(item).encode())
            try:
                status_text = 'completed' if item['completed'] else 'marked incomplete'
                send_email(
                    f'Todo {status_text}: {item["text"]}',
                    f'The todo "{item["text"]}" was {status_text}.'
                )
            except Exception:
                pass
            return
        self.send_response(404)
        self.end_headers()

    def do_DELETE(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith('/api/todos/'):
            tid = parsed.path.split('/')[-1]
            cur = DB.cursor()
            cur.execute('DELETE FROM todos WHERE id = ?', (tid,))
            DB.commit()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'deleted': True}).encode())
            # notify delete
            try:
                send_email(f'Todo deleted: {tid}', f'The todo with ID {tid} was deleted.')
            except Exception:
                pass
            return
        self.send_response(404)
        self.end_headers()


def run(port=5000):
    os.chdir(FRONTEND_DIR)
    server = HTTPServer(('0.0.0.0', port), Handler)
    print(f'Serving on http://localhost:{port} (frontend from {FRONTEND_DIR})')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('Shutting down')
        server.server_close()


if __name__ == '__main__':
    run(int(os.environ.get('PORT', 5000)))
