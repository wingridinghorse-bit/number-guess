// The server holds the secret number; this page only sends guesses.
const $ = (id) => document.getElementById(id);
let gameId = null;

async function api(method, path, body) {
  const r = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || "Something went wrong.");
  return data;
}

function hint(text, kind = "") {
  $("hint").textContent = text;
  $("hint").className = kind;
}

function showLeaderboard(rows) {
  $("leaderboard").replaceChildren(
    ...rows.map((row) => {
      const li = document.createElement("li");
      li.textContent = `${row.name}: ${row.tries} ${row.tries === 1 ? "try" : "tries"}`;
      return li;
    }),
  );
}

async function newGame() {
  gameId = (await api("POST", "/api/games")).id;
  $("tries").textContent = "0";
  $("guess-form").hidden = false;
  $("name-form").hidden = true;
  $("again").hidden = true;
  hint("");
  $("guess").value = "";
  $("guess").focus();
}

$("guess-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const r = await api("POST", `/api/games/${gameId}/guess`, { guess: Number($("guess").value) });
    $("tries").textContent = r.tries;
    if (r.result === "correct") {
      hint(`Correct! You found it in ${r.tries} ${r.tries === 1 ? "try" : "tries"}.`, "correct");
      $("guess-form").hidden = true;
      $("name-form").hidden = false;
      $("again").hidden = false;
      $("name").focus();
    } else {
      hint(r.result === "higher" ? "Higher ↑" : "Lower ↓");
      $("guess").select();
    }
  } catch (err) {
    hint(err.message, "error");
  }
});

$("name-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    showLeaderboard(await api("POST", `/api/games/${gameId}/name`, { name: $("name").value }));
    $("name-form").hidden = true;
  } catch (err) {
    hint(err.message, "error");
  }
});

async function showAccount() {
  const me = await api("GET", "/api/me");
  $("account").hidden = !me.can_sign_in;
  $("sign-in").hidden = me.player !== null;
  $("sign-out").hidden = me.player === null;
  $("player").textContent = me.player ?? "";
}

$("again").addEventListener("click", newGame);

api("GET", "/api/leaderboard").then(showLeaderboard).catch(() => {});
showAccount().catch(() => {});
newGame().catch((err) => hint(err.message, "error"));
