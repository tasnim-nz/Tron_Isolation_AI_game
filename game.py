# -*- coding: utf-8 -*-
"""
Created on Sun Mar  8 20:09:18 2026

@author: HP
"""

import time

from board import Board,PLAYER1,PLAYER2

class Game:

    def __init__(self):

        self.board = Board()
        self.current_player = PLAYER1
        self.move_history = []
        self.start_time = time.time()


    def switch_player(self):

        if self.current_player == PLAYER1:
            self.current_player = PLAYER2
        else:
            self.current_player = PLAYER1


    def play_move(self,move):
        if self.current_player == PLAYER1:
            pos = self.board.p1_pos
        else:
            pos = self.board.p2_pos

        valid_moves = self.board.get_valid_moves(pos)
        if move not in valid_moves:
            return False

        old_pos = pos

        self.board.move_player(self.current_player,move)

        self.move_history.append({
            "player": self.current_player,
            "from": [old_pos[0], old_pos[1]],
            "to": [move[0], move[1]],
            "timestamp": time.time()
        })

        self.switch_player()
        return True


    def get_winner(self):

        return self.board.is_game_over()

    def reset_game(self):
        """Reset the game state to start a new match."""
        self.board = Board()
        self.current_player = PLAYER1
        self.move_history = []
        self.start_time = time.time()