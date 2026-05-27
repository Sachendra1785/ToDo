import json, urllib.request, urllib.error

BASE = 'http://localhost:5000'

def get(path):
    try:
        with urllib.request.urlopen(BASE + path) as r:
            return r.read().decode()
    except urllib.error.HTTPError as e:
        return f'HTTP {e.code}: {e.read().decode()}'

def post(path, data):
    data_b = json.dumps(data).encode()
    req = urllib.request.Request(BASE + path, data=data_b, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req) as r:
            return r.read().decode()
    except urllib.error.HTTPError as e:
        return f'HTTP {e.code}: {e.read().decode()}'

if __name__ == '__main__':
    print('GET /api/health ->', get('/api/health'))
    print('GET /api/todos ->', get('/api/todos'))
    print('POST /api/todos ->', post('/api/todos', {'text': 'test from client'}))
    print('GET /api/todos ->', get('/api/todos'))
