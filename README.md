# Krikbuzz Live — integrated project

This package continues the Flask + MySQL + Socket.IO project you uploaded. It preserves the existing match, ball, authentication, prediction, and simulator concepts, and adds the integrated fan chat, Ask the Match endpoint, admin-only simulation endpoint, and a single responsive frontend.

## Important security note

Your uploaded ZIP included a real `.env` file and a complete Windows `venv`. Neither is copied into this cleaned package. The old `.env` credentials should be treated as exposed: change the MySQL password and rotate `SECRET_KEY` and `JWT_SECRET_KEY`. Do not upload `.env`, JWT tokens, or passwords to chat or GitHub.

## 1. MySQL

1. Open MySQL Workbench.
2. Run `database/schema.sql` if you are creating a new database.
3. If you already have `krikbuzz_live` and the five tables, do not drop them. Check that `chats.created_at` exists and that `predictions` has the unique key on `(user_id, match_id, innings, over_number)`.
4. The app runs `db.create_all()` for missing tables; it does not migrate existing columns or constraints.

If you use a dedicated MySQL user, create/grant it in Workbench (adapt the password):

```sql
CREATE USER IF NOT EXISTS 'krikbuzz_user'@'localhost' IDENTIFIED BY 'choose-a-new-local-password';
GRANT ALL PRIVILEGES ON krikbuzz_live.* TO 'krikbuzz_user'@'localhost';
FLUSH PRIVILEGES;
```

## 2. Python environment (Windows PowerShell)

From the project root:

```powershell
py -m venv venv
.env\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` with your own MySQL username/password and new random secrets. The Gemini key is optional. Without it, the project uses a local grounded answer fallback and simple chat moderation.

## 3. Run

```powershell
cd backend
python app.py
```

Open `http://127.0.0.1:5000`. Keep the terminal running. The demo simulator emits one legal ball approximately every three seconds, with a 15-second prediction window at the start of each over. The match is simulated, not a real live sports feed.

## 4. Admin account

Sign up normally through the site. Then in MySQL Workbench promote only your own account:

```sql
USE krikbuzz_live;
UPDATE users SET role='admin' WHERE email='your-email@example.com';
```

Log out and log in again. Admin role is checked on the server. The admin simulation endpoint is `POST /api/admin/matches/demo/simulate` and requires an admin Bearer token.

## 5. API routes

- `POST /api/auth/signup` — `{name,email,password}`
- `POST /api/auth/login` — `{email,password}`
- `GET /api/matches`
- `GET /api/matches/demo`
- `GET /api/matches/demo/balls?since=0`
- `GET /api/matches/demo/prediction-window`
- `POST /api/matches/demo/predictions` — Bearer token, `{innings:1,over:OPEN_OVER,bucket:"0-5"|"6-10"|"11+"}`
- `GET /api/matches/demo/leaderboard`
- `GET /api/matches/demo/chat` — Bearer token
- `POST /api/matches/demo/chat` — Bearer token, `{text}`
- `POST /api/matches/demo/ask` — Bearer token, `{question}`
- `POST /api/admin/matches/demo/simulate` — admin Bearer token
- `GET /api/health`
- `GET /api/routes`
- Socket.IO: connect with query `matchId=demo&since=<last-seq>`; ball events replay missed deliveries in sequence. Emit `join_chat` with `{matchId:"demo"}` and listen for `chat_message`.

## 6. Prediction rules

The simulator opens a 15-second window before each over. Over numbering is zero-based in the API (first over is `0`). A prediction can be submitted once per user per over. Exact bucket = 10 points; adjacent bucket = 3 points; otherwise = 0. Points are saved when the over completes. The leaderboard is empty until at least one prediction is successfully stored.

## 7. Existing database compatibility

This package intentionally does not include or reuse your uploaded `.env`. It also does not copy your virtual environment. Keep a backup of your original project folder before replacing files. Existing MySQL tables are not dropped or reset. If your existing `chats` table has a different schema, inspect it with `DESCRIBE chats;` before running the chat endpoint.
