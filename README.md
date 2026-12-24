# Number Guess (Python)

Find the secret number from 1 to 100 in as few tries as you can. The 10 best results go on a leaderboard.

It deploys unchanged: no code to edit, no secrets to set. Players can sign in, but do not have to.

## Run on your own computer

```powershell
docker build -t number-guess .
docker run --rm -p 8080:8080 number-guess
```

Then open http://localhost:8080.

## How it works

- The server picks the number and counts the tries, so the page's code cannot be used to cheat.
- Games and the leaderboard are kept in memory: they reset when the app restarts. Games end after an hour.
- To change the range or the leaderboard size, edit the numbers at the top of `app.py`. The page is in `public/`.

## Who is signed in

The platform signs people in for you. Your app needs three things, all shown in this template:

- **A sign-in link:** `/__platform/login?return_to=/`. The platform answers it, then brings the person back.
- **A sign-out button:** a form that posts to `/__platform/logout`.
- **A check:** `signed_in_user(headers)` in `sign_in.py` returns the person's ID, or `None`.

The ID is random and belongs to your app only. You do not get a name or email address. Copy `sign_in.py` into your
own app, and never use the `X-Platform-Identity` header without it: the check is what proves the platform sent it.

On your own computer there is no platform, so the game hides the sign-in link.

`requirements.txt` is made from `requirements.in`. To update it:

```powershell
uv pip compile requirements.in --python-version 3.13 --python-platform x86_64-manylinux_2_28 --generate-hashes --no-header -o requirements.txt
```

## Routes

| Route | What it does |
| --- | --- |
| `GET /` | The game page |
| `GET /healthz` | Returns `ok` |
| `POST /api/games` | Starts a game: `{"id": "..."}` |
| `POST /api/games/<id>/guess` | `{"guess": 50}` returns `{"result": "higher", "lower" or "correct", "tries": 1}` |
| `POST /api/games/<id>/name` | `{"name": "Ada"}` after a win: adds it to the leaderboard |
| `GET /api/leaderboard` | The 10 best results |
| `GET /api/me` | Who is signed in: `{"can_sign_in": true, "player": "3f2a9c"}`, or `null` for nobody |
