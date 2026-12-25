const API_URL = "http://127.0.0.1:5000";

let lastSequence = 0;
let totalRuns = 0;
let totalWickets = 0;
let legalBalls = 0;

let recentDeliveries = [];

const scoreElement = document.getElementById("score");
const oversElement = document.getElementById("overs");
const runRateElement = document.getElementById("runRate");
const commentaryElement = document.getElementById("commentary");
const recentBallsElement = document.getElementById("recentBalls");
const statusElement = document.getElementById("connectionStatus");


function updateScore() {

    scoreElement.textContent =
        `${totalRuns}/${totalWickets}`;

    const completedOvers = Math.floor(legalBalls / 6);
    const ballsInOver = legalBalls % 6;

    oversElement.textContent =
        `${completedOvers}.${ballsInOver}`;

    const runRate = legalBalls === 0
        ? 0
        : totalRuns / (legalBalls / 6);

    runRateElement.textContent = runRate.toFixed(2);
}


function renderRecentBalls() {

    recentBallsElement.replaceChildren();

    recentDeliveries.slice(-12).forEach(ball => {

        const circle = document.createElement("div");

        circle.className = "ball-circle";

        if (ball.is_wicket) {
            circle.classList.add("wicket");
            circle.textContent = "W";
        } else {
            if (ball.runs === 4 || ball.runs === 6) {
                circle.classList.add("boundary");
            }

            circle.textContent =
                ball.extras > 0
                    ? `${ball.runs}+`
                    : ball.runs;
        }

        recentBallsElement.appendChild(circle);
    });
}


function addCommentary(ball) {

    const item = document.createElement("div");

    item.className = "commentary-item";

    const title = document.createElement("strong");

    title.textContent =
        `Delivery ${ball.seq} | ${ball.over_number}.${ball.ball_number}`;

    const description = document.createElement("p");

    description.textContent =
        ball.commentary || "Delivery completed";

    item.append(title, description);

    commentaryElement.prepend(item);

    while (commentaryElement.children.length > 30) {
        commentaryElement.lastElementChild.remove();
    }
}


function processBall(ball) {

    // Prevent duplicate deliveries
    if (ball.seq <= lastSequence) {
        return;
    }

    lastSequence = ball.seq;

    totalRuns += Number(ball.runs || 0);
    totalRuns += Number(ball.extras || 0);

    if (ball.is_wicket) {
        totalWickets++;
    }

    if (ball.is_legal) {
        legalBalls++;
    }

    recentDeliveries.push(ball);

    updateScore();
    renderRecentBalls();
    addCommentary(ball);
}


async function loadMatch() {

    try {

        const matchResponse = await fetch(
            `${API_URL}/api/matches`
        );

        if (!matchResponse.ok) {
            throw new Error("Could not load matches");
        }

        const matchData = await matchResponse.json();

        const match = matchData.matches.find(
            item => item.id === "demo"
        );

        if (!match) {
            throw new Error("Demo match not found");
        }

        document.getElementById("matchTitle").textContent =
            `${match.team1} vs ${match.team2}`;

        document.getElementById("teamName").textContent =
            match.team1;

        document.getElementById("matchStatus").textContent =
            match.status;

        // Load all previously stored balls
        const ballsResponse = await fetch(
            `${API_URL}/api/matches/demo/balls`
        );

        if (!ballsResponse.ok) {
            throw new Error("Could not load ball history");
        }

        const ballsData = await ballsResponse.json();

        commentaryElement.replaceChildren();

        ballsData.balls.forEach(ball => {
            processBall(ball);
        });

        connectWebSocket();

    } catch (error) {

        statusElement.textContent = "API Error";

        console.error(error);

    }
}


function connectWebSocket() {

    if (typeof io === "undefined") {

        statusElement.textContent =
            "Socket.IO library unavailable";

        return;
    }

    const socket = io(API_URL, {
        query: {
            matchId: "demo",
            since: String(lastSequence)
        },
        reconnection: true,
        reconnectionAttempts: Infinity,
        reconnectionDelay: 2000
    });

    socket.on("connect", () => {

        statusElement.textContent =
            "● Connected";

    });

    socket.on("ball", ball => {

        processBall(ball);

    });

    socket.on("disconnect", () => {

        statusElement.textContent =
            "Reconnecting...";

    });

    socket.on("connect_error", error => {

        statusElement.textContent =
            "Connection error";

        console.error(error);

    });

}


loadMatch();