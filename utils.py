# -*- coding: utf-8 -*-
"""
Persistence helpers for match history and high scores.
"""

import json
import os


DATA_FILE = os.path.join(os.path.dirname(__file__), "tron_stats.json")


def _default_data():
	return {
		"matches": [],
		"scores": {}
	}


def load_stats():
	if not os.path.exists(DATA_FILE):
		return _default_data()

	try:
		with open(DATA_FILE, "r", encoding="utf-8") as f:
			data = json.load(f)
	except (OSError, json.JSONDecodeError):
		return _default_data()

	if "matches" not in data or not isinstance(data["matches"], list):
		data["matches"] = []
	if "scores" not in data or not isinstance(data["scores"], dict):
		data["scores"] = {}

	return data


def save_stats(data):
	with open(DATA_FILE, "w", encoding="utf-8") as f:
		json.dump(data, f, indent=2)


def record_match(match_summary):
	data = load_stats()
	data["matches"].append(match_summary)

	p1 = match_summary.get("player1_name", "Player 1")
	p2 = match_summary.get("player2_name", "Player 2")
	winner = match_summary.get("winner_name", "")

	if p1 not in data["scores"]:
		data["scores"][p1] = {"wins": 0, "losses": 0}
	if p2 not in data["scores"]:
		data["scores"][p2] = {"wins": 0, "losses": 0}

	if winner == p1:
		data["scores"][p1]["wins"] += 1
		data["scores"][p2]["losses"] += 1
	elif winner == p2:
		data["scores"][p2]["wins"] += 1
		data["scores"][p1]["losses"] += 1

	save_stats(data)


def get_top_players(limit=10):
	data = load_stats()
	scores = data.get("scores", {})

	ranked = []
	for name, stats in scores.items():
		wins = int(stats.get("wins", 0))
		losses = int(stats.get("losses", 0))
		ranked.append((name, wins, losses))

	ranked.sort(key=lambda item: (-item[1], item[2], item[0].lower()))
	return ranked[:limit]

