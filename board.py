# -*- coding: utf-8 -*-
"""
Created on Sun Mar  8 20:08:51 2026

@author: HP
"""

import numpy as np
import copy

EMPTY = 0
PLAYER1 = 1
PLAYER2 = 2
BLOCKED = -1


class Board:

    def __init__(self):

        self.grid = np.zeros((8,8), dtype=int)

        self.p1_pos = (7,0)
        self.p2_pos = (0,7)

        self.grid[self.p1_pos] = PLAYER1
        self.grid[self.p2_pos] = PLAYER2


    def get_valid_moves(self,pos):

        x,y = pos

        directions = [
            (x+1,y),
            (x-1,y),
            (x,y+1),
            (x,y-1)
        ]

        valid = []

        for r,c in directions:

            if 0 <= r < 8 and 0 <= c < 8:

                if self.grid[r][c] == EMPTY:
                    valid.append((r,c))

        return valid


    def move_player(self,player,new_pos):

        if player == PLAYER1:

            old = self.p1_pos
            self.grid[old] = BLOCKED

            self.p1_pos = new_pos
            self.grid[new_pos] = PLAYER1

        else:

            old = self.p2_pos
            self.grid[old] = BLOCKED

            self.p2_pos = new_pos
            self.grid[new_pos] = PLAYER2


    def is_game_over(self):

        if len(self.get_valid_moves(self.p1_pos)) == 0:
            return PLAYER2

        if len(self.get_valid_moves(self.p2_pos)) == 0:
            return PLAYER1

        return 0


    def copy(self):

        new_board = Board()

        new_board.grid = copy.deepcopy(self.grid)
        new_board.p1_pos = self.p1_pos
        new_board.p2_pos = self.p2_pos

        return new_board