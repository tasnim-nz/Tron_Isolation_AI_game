# -*- coding: utf-8 -*-
"""
Created on Sun Mar  8 20:10:53 2026

@author: HP
"""

from board import PLAYER1,PLAYER2


def evaluate(board):

    p1_moves = len(board.get_valid_moves(board.p1_pos))
    p2_moves = len(board.get_valid_moves(board.p2_pos))

    return p1_moves - p2_moves



def minimax(board,depth,maximizing):

    winner = board.is_game_over()

    if winner == PLAYER1:
        return 100

    if winner == PLAYER2:
        return -100

    if depth == 0:
        return evaluate(board)



    if maximizing:

        best = -999

        moves = board.get_valid_moves(board.p1_pos)

        for move in moves:

            new_board = board.copy()
            new_board.move_player(PLAYER1,move)

            score = minimax(new_board,depth-1,False)

            best = max(best,score)

        return best


    else:

        best = 999

        moves = board.get_valid_moves(board.p2_pos)

        for move in moves:

            new_board = board.copy()
            new_board.move_player(PLAYER2,move)

            score = minimax(new_board,depth-1,True)

            best = min(best,score)

        return best



def get_best_move(board,depth=3):

    best_score = -999
    best_move = None

    moves = board.get_valid_moves(board.p1_pos)

    for move in moves:

        new_board = board.copy()
        new_board.move_player(PLAYER1,move)

        score = minimax(new_board,depth-1,False)

        if score > best_score:

            best_score = score
            best_move = move

    return best_move