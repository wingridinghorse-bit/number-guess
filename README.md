# Number Guess (Python)

Find the secret number from 1 to 100 in as few tries as you can. The 10 best results go on a leaderboard.

It deploys unchanged: no code to edit, no secrets to set, nothing to install (Python standard library only).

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

## Routes

| Route | What it does |
| --- | --- |
| `GET /` | The game page |
| `GET /healthz` | Returns `ok` |
| `POST /api/games` | Starts a game: `{"id": "..."}` |
| `POST /api/games/<id>/guess` | `{"guess": 50}` returns `{"result": "higher", "lower" or "correct", "tries": 1}` |
| `POST /api/games/<id>/name` | `{"name": "Ada"}` after a win: adds it to the leaderboard |
| `GET /api/leaderboard` | The 10 best results |
