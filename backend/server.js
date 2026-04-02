const express = require("express");

const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.json());

const scores = [];
let tournamentData = null;

// Health check
app.get("/api/health", (req, res) => {
  res.json({
    status: "ok",
    service: "air-hockey-backend"
  });
});

// Individual match scores
app.get("/api/scores", (req, res) => {
  res.json(scores);
});

app.post("/api/scores", (req, res) => {
  const { winner, playerA, playerB, scoreA, scoreB, playedAt } = req.body;

  if (!winner) {
    return res.status(400).json({ error: "winner is required" });
  }

  const entry = {
    id: Date.now().toString(),
    winner,
    playerA: playerA || "Unknown",
    playerB: playerB || "Unknown",
    scoreA: Number(scoreA) || 0,
    scoreB: Number(scoreB) || 0,
    playedAt: playedAt || new Date().toISOString()
  };

  scores.unshift(entry);
  res.status(201).json(entry);
});

// Tournament results
app.get("/api/tournament", (req, res) => {
  if (!tournamentData) {
    return res.json({ message: "No tournament data yet" });
  }
  res.json(tournamentData);
});

app.post("/api/tournament", (req, res) => {
  const { champion, standings, results, completedAt } = req.body;

  if (!champion) {
    return res.status(400).json({ error: "champion is required" });
  }

  tournamentData = {
    id: Date.now().toString(),
    champion,
    standings: standings || [],
    results: results || [],
    completedAt: completedAt || new Date().toISOString()
  };

  res.status(201).json(tournamentData);
});

app.listen(PORT, "0.0.0.0", () => {
  console.log(`Backend running on port ${PORT}`);
});
