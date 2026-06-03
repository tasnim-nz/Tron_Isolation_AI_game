# Tron Isolation AI

A strategic Tron-style grid game powered by Minimax and Monte Carlo AI.

## Overview

Tron Isolation AI is an 8×8 grid-based strategy game where each move leaves behind a trail that permanently blocks future paths. The goal is to trap your opponent while keeping enough mobility to survive.

The project supports Player vs Player, Player vs AI, and AI vs AI modes. It also includes a replay system, ghost-mode visualization, procedural sound effects, a persistent leaderboard, and modern neon-style rendering. Everything works offline.

## Features

- Multiple game modes
  - Player vs Player
  - Player vs AI
  - AI vs AI
- Minimax AI with Alpha-Beta pruning for strategic decision-making
- Monte Carlo simulation AI for probabilistic move selection
- Flood-fill heuristic for territory and mobility evaluation
- Custom procedural sound engine with no external audio files
- Ghost mode that highlights missed moves after a match
- Replay system driven by move history
- JSON-based persistence for matches and leaderboard stats
- Particle effects and a polished arcade-style UI
- Offline gameplay with no network dependency

## Screenshots / Demo

Replace these placeholders with real screenshots when you are ready to publish on GitHub.

- Main Menu  
  ![Main Menu](https://via.placeholder.com/800x400?text=Tron+Isolation+AI+Main+Menu)

- Gameplay  
  ![Gameplay](https://via.placeholder.com/800x400?text=Tron+Isolation+AI+Gameplay)

- Leaderboard  
  ![Leaderboard](https://via.placeholder.com/800x400?text=Tron+Isolation+AI+Leaderboard)

- Replay / Ghost Mode  
  ![Replay and Ghost Mode](https://via.placeholder.com/800x400?text=Tron+Isolation+AI+Replay+%26+Ghost+Mode)

## Installation Guide

### 1. Install Python
Install Python 3.10 or newer.

### 2. Open the project folder
Navigate to the project directory:

```bash
cd "F:\Downloads\Tron Isolation (2)\Tron Isolation"
```

### 3. Install dependencies
Install the required packages:

```bash
pip install pygame numpy
```

### 4. Run the game

```bash
python main.py
```

## Usage Instructions

After launching the game:

1. Press **Enter** on the intro screen to continue.
2. Choose a mode from the main menu.
3. Select a difficulty when prompted for AI modes.
4. Enter player names if required.
5. Play until one player is trapped.

## Controls

### Menus
- Enter: confirm or continue
- L: open the leaderboard
- Esc: go back or quit on some screens

### In Game
- Player 1: Arrow keys
- Player 2: WASD in Player vs Player mode
- M: toggle sound on or off
- R: open replay after a match
- Enter or M: return to the menu from the win screen
- Q or Esc: quit from the win screen

## Game Modes Explanation

### Player vs Player
Two human players share the keyboard. Each turn must be a valid adjacent move. Trails remain on the board and gradually reduce available space.

### Player vs AI
You play against the computer. This mode is useful for testing strategy, learning board control, and observing AI behavior.

### AI vs AI
Two AI agents play against each other automatically. This mode is ideal for watching the Minimax and Monte Carlo agents compete.

## AI Algorithms Explained

### Minimax with Alpha-Beta Pruning
Minimax explores future move sequences to find the best possible outcome assuming both players play optimally. Alpha-Beta pruning cuts off branches that cannot improve the result, which makes the search faster.

In simple terms: the AI looks ahead, evaluates the board, and avoids obviously bad moves.

### Monte Carlo Simulation
Monte Carlo AI tries candidate moves and simulates many random playouts from each one. The move that wins most often is chosen.

In simple terms: it tests moves many times and picks the one that performs best on average.

### Flood-Fill Heuristic
The flood-fill heuristic estimates how much territory each player can still reach. This helps the AI compare board control, mobility, and long-term positioning.

In simple terms: it counts who has more room to move before getting trapped.

## Project Structure

- [main.py](main.py)
  Main game loop, menus, rendering, sound handling, replay viewer, ghost mode, and win screen.
- [game.py](game.py)
  Game state manager that tracks the board, current player, move history, and winner logic.
- [board.py](board.py)
  Board representation, move validation, movement rules, and game-over detection.
- [minimax_agent.py](minimax_agent.py)
  Minimax implementation with alpha-beta pruning and territory-based evaluation.
- [monte_carlo_agent.py](monte_carlo_agent.py)
  Monte Carlo agent that uses random playouts to choose strong moves.
- [utils.py](utils.py)
  Match persistence, leaderboard generation, and JSON read/write helpers.

## Technologies Used

- Python
- Pygame
- NumPy
- JSON for persistence

## Data Persistence

The game stores its data in [tron_stats.json](tron_stats.json).

This file is used to track:
- Match history
- Player win/loss totals
- Leaderboard data derived from stored scores

The leaderboard is generated from the `scores` data in [utils.py](utils.py). When a match ends, the game calls `record_match()`, which appends the match summary and updates player statistics. The `get_top_players()` function then sorts players by performance and returns the top entries for display.

If you want to reset the game history, clear `tron_stats.json` and the game will start fresh.

## Tips for Players

- Control the center of the board when possible.
- Avoid boxing yourself in with your own trail.
- In PvAI, make moves that reduce the AI’s future space.
- In AI vs AI mode, watch how territory pressure changes after each move.

## Future Improvements / Roadmap

- Add configurable board sizes
- Add more AI personalities and difficulty options
- Add online multiplayer support
- Add a tournament or bracket mode
- Add statistics dashboards for AI comparison
- Add custom visual themes
- Add save and load support for custom sessions

## Contributing Guidelines

Contributions are welcome.

If you want to contribute:
- Keep changes focused and easy to review
- Preserve the existing gameplay style and controls
- Test AI behavior after changing board or evaluation logic
- Update this README if you change controls, file structure, or features

Good contribution areas include:
- AI improvements
- UI polish
- Replay enhancements
- Bug fixes
- Documentation

## License

Choose a license that fits your intended use. If you have not added one yet, consider:
- MIT License
- Apache License 2.0
- GNU GPL v3

