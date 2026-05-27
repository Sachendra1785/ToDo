# ETEPro Minimal Implementation

This workspace contains a minimal runnable implementation derived from `ete.py`'s specification.

What was created:
- `server.js` - Express backend with simple `/api/todos` endpoints and static file serving from `/frontend`.
- `frontend/index.html` + `frontend/app.js` - minimal UI that talks to the backend.
- `package.json` - lists dependencies and start scripts.
- `.env.example` - example environment variables.

Run locally:

1. Install Node.js (16+ recommended).

2. Install dependencies:

```powershell
npm install
```

3. (Optional) If you have MongoDB, create `.env` from `.env.example` and set `MONGODB_URI`. If you don't have MongoDB, the server will use a persistent SQLite database by default (file: `data.sqlite`) or an in-memory store if SQLite cannot be initialized.

To explicitly configure SQLite, set `SQLITE_DB` in `.env` (e.g. `SQLITE_DB=./data.sqlite`).

4. Start the server:

```powershell
npm start
```

5. Open `http://localhost:5000` in your browser to view the app.

API endpoints:
- `GET /api/health` - health check
- `GET /api/todos` - list todos
- `POST /api/todos` - create todo { text }
- `DELETE /api/todos/:id` - delete todo

Email notifications
- You can enable email notifications for created/deleted todos by setting SMTP credentials in your environment or a `.env` file using the variables shown in `.env.example`.
- The server will send emails to `EMAIL_TO` when a todo is created or deleted.
- For Gmail, create an App Password and set `EMAIL_HOST=smtp.gmail.com`, `EMAIL_PORT=465`, `EMAIL_USE_SSL=true`, `EMAIL_USER` and `EMAIL_PASS`.
- The server does not transmit credentials anywhere — they remain on your machine.

Notes:
- If you want auto-reload during development, run `npm install --save-dev nodemon` and use `npm run dev`.
- After editing `.env`, install dependencies and run `npm start`. SQLite file will be created automatically.
- This is a minimal starting point; I can flesh out full auth, Mongoose models, sockets, and a React SPA next if you want.
