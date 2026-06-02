# -*- coding: utf-8 -*-
"""
Created on Sun Mar  8 20:12:00 2026

@author: HP
"""

import random
from board import PLAYER1,PLAYER2


def random_playout(board,player):

    current = player

    while True:

        if current == PLAYER1:
            pos = board.p1_pos
        else:
            pos = board.p2_pos


        moves = board.get_valid_moves(pos)

        if not moves:

            if current == PLAYER1:
                return PLAYER2
            else:
                return PLAYER1


        move = random.choice(moves)

        board.move_player(current,move)

        if current == PLAYER1:
            current = PLAYER2
        else:
            current = PLAYER1



def monte_carlo_move(board,simulations=30):

    moves = board.get_valid_moves(board.p2_pos)

    best_move = None
    best_score = -1

    for move in moves:

        wins = 0

        for i in range(simulations):

            new_board = board.copy()
            new_board.move_player(PLAYER2,move)

            winner = random_playout(new_board,PLAYER1)

            if winner == PLAYER2:
                wins += 1


        if wins > best_score:

            best_score = wins
            best_move = move

    return best_move