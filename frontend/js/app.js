const API = "";

let token = localStorage.getItem("krikbuzz_token") || "";

let currentUser = JSON.parse(
    localStorage.getItem("krikbuzz_user") || "null"
);

let currentMatchId = null;
let lastSequence = 0;
let runs = 0;
let wickets = 0;
let legalBalls = 0;

let deliveries = [];
let socket = null;
let predictionTimer = null;
let activeMatchTimer = null;

const $ = id => document.getElementById(id);

const authPanel = $("authPanel");
const appPanel = $("appPanel");


// ---------------- API ----------------

function authHeaders() {
    return {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {})
    };
}

async function api(path, options = {}) {
    const response = await fetch(`${API}/api${path}`, {
        ...options,
        headers: {
            ...authHeaders(),
            ...(options.headers || {})
        }
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(
            data.message || data.msg || data.error ||
            `Request failed (${response.status})`
        );
    }

    return data;
}

function showMessage(id, message) {
    const element = $(id);
    if (element) element.textContent = message || "";
}


// ---------------- AUTH ----------------

function isAdmin() {
    return String(currentUser?.role || "").toLowerCase() === "admin";
}

function setLoggedIn() {
    authPanel.classList.add("hidden");
    appPanel.classList.remove("hidden");

    $("logoutBtn").classList.remove("hidden");
    $("userLabel").textContent = currentUser?.name || "Fan";

    const adminPanel = $("adminPanel");

    if (adminPanel) {
        adminPanel.classList.toggle("hidden", !isAdmin());
    }

    console.log("Logged-in user:", currentUser);
    console.log("Admin access:", isAdmin());
}

function setLoggedOut() {
    token = "";
    currentUser = null;

    localStorage.removeItem("krikbuzz_token");
    localStorage.removeItem("krikbuzz_user");

    if (socket) {
        socket.disconnect();
        socket = null;
    }

    clearTimeout(predictionTimer);
    clearInterval(activeMatchTimer);

    currentMatchId = null;

    authPanel.classList.remove("hidden");
    appPanel.classList.add("hidden");

    $("logoutBtn").classList.add("hidden");
    $("userLabel").textContent = "Guest";

    const adminPanel = $("adminPanel");

    if (adminPanel) {
        adminPanel.classList.add("hidden");
    }
}

async function authenticate(url, payload) {
    try {
        const data = await api(url, {
            method: "POST",
            body: JSON.stringify(payload)
        });

        token = data.token;
        currentUser = data.user;

        localStorage.setItem("krikbuzz_token", token);
        localStorage.setItem(
            "krikbuzz_user",
            JSON.stringify(currentUser)
        );

        showMessage("authMessage", data.message);

        setLoggedIn();
        await startDashboard();

    } catch (error) {
        showMessage("authMessage", error.message);
    }
}

$("loginForm").addEventListener("submit", event => {
    event.preventDefault();

    authenticate("/auth/login", {
        email: $("loginEmail").value,
        password: $("loginPassword").value
    });
});

$("signupForm").addEventListener("submit", event => {
    event.preventDefault();

    authenticate("/auth/signup", {
        name: $("signupName").value,
        email: $("signupEmail").value,
        password: $("signupPassword").value
    });
});

document.querySelectorAll(".tab").forEach(button => {
    button.addEventListener("click", () => {
        document.querySelectorAll(".tab").forEach(tab => {
            tab.classList.toggle("active", tab === button);
        });

        $("loginForm").classList.toggle(
            "hidden",
            button.dataset.tab !== "login"
        );

        $("signupForm").classList.toggle(
            "hidden",
            button.dataset.tab !== "signup"
        );

        showMessage("authMessage", "");
    });
});

$("logoutBtn").addEventListener("click", setLoggedOut);


// ---------------- ADMIN: CREATE NEW MATCH ----------------

const newMatchForm = $("newMatchForm");

if (newMatchForm) {
    newMatchForm.addEventListener("submit", async event => {
        event.preventDefault();

        if (!token || !isAdmin()) {
            showMessage(
                "adminMatchMessage",
                "Admin access is required."
            );
            return;
        }

        const team1 = $("newTeam1").value.trim();
        const team2 = $("newTeam2").value.trim();

        if (!team1 || !team2) {
            showMessage(
                "adminMatchMessage",
                "Please enter both team names."
            );
            return;
        }

        if (team1.toLowerCase() === team2.toLowerCase()) {
            showMessage(
                "adminMatchMessage",
                "Please enter two different teams."
            );
            return;
        }

        const submitButton = newMatchForm.querySelector(
            'button[type="submit"]'
        );

        submitButton.disabled = true;
        submitButton.textContent = "Starting match...";

        try {
            const data = await api("/admin/matches", {
                method: "POST",
                body: JSON.stringify({ team1, team2 })
            });

            showMessage(
                "adminMatchMessage",
                data.message || "New match created successfully!"
            );

            newMatchForm.reset();

            await loadMatch();

        } catch (error) {
            showMessage("adminMatchMessage", error.message);
            console.error("Create match error:", error);

        } finally {
            submitButton.disabled = false;
            submitButton.textContent = "Start New Match";
        }
    });
}


// ---------------- SCOREBOARD ----------------

function updateScore() {
    $("score").textContent = `${runs}/${wickets}`;

    $("overs").textContent =
        `${Math.floor(legalBalls / 6)}.${legalBalls % 6}`;

    const runRate = legalBalls
        ? runs / (legalBalls / 6)
        : 0;

    $("runRate").textContent = runRate.toFixed(2);
}

function renderRecent() {
    const element = $("recentBalls");
    element.replaceChildren();

    deliveries.slice(-6).forEach(ball => {
        const item = document.createElement("span");

        item.className = "ball-circle";

        if (ball.is_wicket) {
            item.classList.add("wicket");
            item.textContent = "W";
        } else {
            if ([4, 6].includes(Number(ball.runs))) {
                item.classList.add("boundary");
            }

            item.textContent = ball.extras
                ? `${ball.runs}+`
                : ball.runs;
        }

        element.append(item);
    });
}

function processBall(ball) {
    if (!ball || Number(ball.seq) <= lastSequence) return;

    if (ball.match_id && ball.match_id !== currentMatchId) return;

    lastSequence = Number(ball.seq);

    runs += Number(ball.runs || 0);
    runs += Number(ball.extras || 0);

    if (ball.is_wicket) wickets++;
    if (ball.is_legal) legalBalls++;

    deliveries.push(ball);

    updateScore();
    renderRecent();

    const item = document.createElement("div");
    item.className = "commentary-item";

    const title = document.createElement("strong");
    title.textContent =
        `${ball.over_number}.${ball.ball_number} · Delivery ${ball.seq}`;

    const description = document.createElement("p");
    description.textContent =
        ball.commentary || "Delivery completed";

    item.append(title, description);

    $("commentary").prepend(item);

    while ($("commentary").children.length > 40) {
        $("commentary").lastElementChild.remove();
    }

    if (ball.ball_number === 6) {
        loadLeaderboard();
        loadPredictionWindow();
    }
}


// ---------------- MATCH STATUS ----------------

function updateMatchStatus(match) {
    const status = String(match.status || "").toLowerCase();

    const displayStatus =
        status === "live" ? "LIVE" :
        status === "completed" ? "COMPLETED" :
        status.toUpperCase();

    $("matchTitle").textContent =
        `${match.team1} vs ${match.team2}`;

    $("teamName").textContent = match.team1;

    $("matchStatus").textContent = displayStatus;
    $("liveTagText").textContent = displayStatus;

    $("liveTag").classList.toggle(
        "completed",
        status === "completed"
    );

    $("liveTag").classList.toggle(
        "live",
        status === "live"
    );
}


// ---------------- RESET MATCH DISPLAY ----------------

function resetMatchDisplay() {
    lastSequence = 0;
    runs = 0;
    wickets = 0;
    legalBalls = 0;

    deliveries = [];

    updateScore();

    $("recentBalls").replaceChildren();
    $("commentary").replaceChildren();
    $("leaderboard").replaceChildren();
    $("chatMessages").replaceChildren();

    $("predictionState").textContent = "Loading...";
    $("predictionHelp").textContent = "Loading prediction window...";

    $("askAnswer").textContent = "";
    $("askQuestion").value = "";

    showMessage("predictionMessage", "");
    showMessage("chatMessage", "");
}


// ---------------- LOAD ACTIVE MATCH ----------------

async function loadMatch() {
    const data = await api("/matches/active");
    const match = data.match;

    if (!match) {
        throw new Error("No matches available.");
    }

    if (currentMatchId !== match.id) {
        currentMatchId = match.id;

        resetMatchDisplay();

        if (socket) {
            socket.disconnect();
            socket = null;
        }

        clearTimeout(predictionTimer);

        updateMatchStatus(match);

        const history = await api(
            `/matches/${currentMatchId}/balls?since=0`
        );

        (history.balls || []).forEach(processBall);

        connectSocket();

        await Promise.all([
            loadLeaderboard(),
            loadPredictionWindow(),
            loadChat()
        ]);

        console.log("Switched to match:", currentMatchId);

    } else {
        updateMatchStatus(match);
    }
}


// ---------------- AUTOMATIC MATCH CHECK ----------------

async function checkActiveMatch() {
    if (!token || !currentMatchId) return;

    try {
        const data = await api("/matches/active");
        const match = data.match;

        if (!match) return;

        if (match.id !== currentMatchId) {
            await loadMatch();
        } else {
            updateMatchStatus(match);
        }

    } catch (error) {
        console.error("Active match check:", error);
    }
}


// ---------------- WEBSOCKET ----------------

function connectSocket() {
    if (typeof io === "undefined") {
        $("connectionStatus").textContent =
            "Socket library unavailable";
        return;
    }

    if (!currentMatchId) return;

    socket = io({
        query: {
            matchId: currentMatchId,
            since: String(lastSequence)
        },
        reconnection: true,
        reconnectionAttempts: Infinity,
        reconnectionDelay: 2000
    });

    socket.on("connect", () => {
        $("connectionStatus").textContent = "● Connected";

        socket.emit("join_chat", {
            matchId: currentMatchId
        });
    });

    socket.on("disconnect", () => {
        $("connectionStatus").textContent = "Reconnecting";
    });

    socket.on("connect_error", () => {
        $("connectionStatus").textContent = "Connection error";
    });

    socket.on("ball", processBall);

    socket.on("chat_message", message => {
        addChatMessage(message);
    });
}


// ---------------- LEADERBOARD ----------------

async function loadLeaderboard() {
    if (!currentMatchId) return;

    try {
        const data = await api(
            `/matches/${currentMatchId}/leaderboard`
        );

        const list = $("leaderboard");
        list.replaceChildren();

        if (!data.leaderboard || data.leaderboard.length === 0) {
            const item = document.createElement("li");
            item.className = "muted";
            item.textContent = "No predictions yet.";
            list.append(item);
            return;
        }

        data.leaderboard.forEach((row, index) => {
            const item = document.createElement("li");
            item.textContent = `${index + 1}. ${row.name}`;

            const points = document.createElement("span");
            points.textContent = `${row.points} pts`;

            item.append(points);
            list.append(item);
        });

    } catch (error) {
        showMessage("predictionMessage", error.message);
    }
}

$("refreshLeaderboard").addEventListener(
    "click",
    loadLeaderboard
);


// ---------------- PREDICTION WINDOW ----------------

async function loadPredictionWindow() {
    if (!currentMatchId) return;

    try {
        const data = await api(
            `/matches/${currentMatchId}/prediction-window`
        );

        const buttons = [
            ...document.querySelectorAll("#predictionButtons button")
        ];

        buttons.forEach(button => {
            button.disabled = !data.open;
        });

        $("predictionState").textContent = data.open
            ? `Open · Over ${data.over}`
            : "Closed";

        $("predictionHelp").textContent = data.open
            ? `Choose a run bucket for over ${data.over}. You can submit once.`
            : "Waiting for the next prediction window...";

    } catch (error) {
        $("predictionState").textContent = "Unavailable";
        console.error("Prediction window error:", error);

    } finally {
        clearTimeout(predictionTimer);

        if (token && currentMatchId) {
            predictionTimer = setTimeout(
                loadPredictionWindow,
                1000
            );
        }
    }
}


// ---------------- SUBMIT PREDICTION ----------------

document.querySelectorAll(
    "#predictionButtons button"
).forEach(button => {
    button.addEventListener("click", async () => {
        if (!currentMatchId) return;

        try {
            const matchId = currentMatchId;

            const windowData = await api(
                `/matches/${matchId}/prediction-window`
            );

            if (!windowData.open) {
                throw new Error("Prediction window has closed.");
            }

            if (matchId !== currentMatchId) return;

            const result = await api(
                `/matches/${matchId}/predictions`,
                {
                    method: "POST",
                    body: JSON.stringify({
                        innings: 1,
                        over: windowData.over,
                        bucket: button.dataset.bucket
                    })
                }
            );

            showMessage("predictionMessage", result.message);

            document.querySelectorAll(
                "#predictionButtons button"
            ).forEach(b => b.disabled = true);

            await loadLeaderboard();

        } catch (error) {
            showMessage("predictionMessage", error.message);
        }
    });
});


// ---------------- ASK THE MATCH ----------------

$("askForm").addEventListener("submit", async event => {
    event.preventDefault();

    if (!currentMatchId) return;

    $("askAnswer").textContent = "Thinking...";

    try {
        const matchId = currentMatchId;

        const data = await api(
            `/matches/${matchId}/ask`,
            {
                method: "POST",
                body: JSON.stringify({
                    question: $("askQuestion").value
                })
            }
        );

        if (matchId === currentMatchId) {
            $("askAnswer").textContent = data.answer;
        }

    } catch (error) {
        $("askAnswer").textContent = error.message;
    }
});


// ---------------- FAN CHAT ----------------

function addChatMessage(message) {
    if (!message) return;

    const item = document.createElement("div");
    item.className = "chat-item";

    const name = document.createElement("b");
    name.textContent = message.name || "Fan";

    const text = document.createElement("span");
    text.textContent = message.text || "";

    item.append(name, text);

    $("chatMessages").append(item);

    $("chatMessages").scrollTop =
        $("chatMessages").scrollHeight;
}

async function loadChat() {
    if (!currentMatchId) return;

    try {
        const data = await api(
            `/matches/${currentMatchId}/chat`
        );

        $("chatMessages").replaceChildren();

        (data.messages || []).forEach(addChatMessage);

    } catch (error) {
        showMessage("chatMessage", error.message);
    }
}

$("chatForm").addEventListener("submit", async event => {
    event.preventDefault();

    if (!currentMatchId) return;

    const input = $("chatText");
    const text = input.value.trim();

    if (!text) return;

    try {
        const matchId = currentMatchId;

        await api(
            `/matches/${matchId}/chat`,
            {
                method: "POST",
                body: JSON.stringify({ text })
            }
        );

        input.value = "";
        showMessage("chatMessage", "");

    } catch (error) {
        showMessage("chatMessage", error.message);
    }
});


// ---------------- START DASHBOARD ----------------

async function startDashboard() {
    setLoggedIn();

    try {
        await loadMatch();

        clearInterval(activeMatchTimer);

        activeMatchTimer = setInterval(
            checkActiveMatch,
            5000
        );

    } catch (error) {
        $("matchStatus").textContent = error.message;
        console.error(error);
    }
}


// ---------------- AUTO LOGIN ----------------

if (token && currentUser) {
    setLoggedIn();
    startDashboard();
}
