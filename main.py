# -*- coding: utf-8 -*-
"""
TRON ISOLATION — v4
New in this version:
  • Sound engine   — procedurally generated synth sounds (no audio files needed)
                     blip on move, low thud on death, rising chord on win
  • Ghost mode     — after game ends, fading ghost cells show the moves the loser
                     could have taken from their final position (what-if analysis)
  • Mute toggle    — press M in-game to toggle sound on/off
"""

import pygame
import sys
import time
import math
import random
import numpy as np
import struct

from game import Game
from monte_carlo_agent import monte_carlo_move
from minimax_agent import get_best_move
from board import PLAYER1, PLAYER2, BLOCKED, Board
from utils import record_match, get_top_players

pygame.init()

# ══════════════════════════════════════════════════════════════════════════════
#  SOUND ENGINE  (pure numpy synthesis — no audio files needed)
# ══════════════════════════════════════════════════════════════════════════════
SAMPLE_RATE = 44100
SOUND_ON    = True   # toggled by M key in-game

def _make_sound(samples: np.ndarray) -> pygame.mixer.Sound:
    """Convert a float32 numpy array [-1,1] into a pygame Sound."""
    data = np.clip(samples, -1.0, 1.0)
    data = (data * 32767).astype(np.int16)
    # pygame mixer needs stereo
    stereo = np.column_stack([data, data])
    return pygame.mixer.Sound(buffer=stereo.tobytes())

def _envelope(n, attack=0.01, decay=0.1, sustain=0.6, release=0.3):
    """Simple ADSR envelope over n samples."""
    a = int(n * attack);  d = int(n * decay)
    s = int(n * sustain); r = n - a - d - s
    env = np.concatenate([
        np.linspace(0, 1,   max(a,1)),
        np.linspace(1, 0.7, max(d,1)),
        np.full(max(s,1),   0.7),
        np.linspace(0.7, 0, max(r,1))
    ])
    return env[:n]

def _sine(freq, duration, sr=SAMPLE_RATE):
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    return np.sin(2 * np.pi * freq * t)

def _square(freq, duration, sr=SAMPLE_RATE):
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    return np.sign(np.sin(2 * np.pi * freq * t)) * 0.3

def build_sounds():
    """Build all game sounds synthetically. Returns dict of pygame.mixer.Sound."""
    sounds = {}

    # ── Move blip (short high sine + square harmonic) ──
    dur   = 0.06
    n     = int(SAMPLE_RATE * dur)
    wave  = _sine(880, dur) * 0.5 + _square(880, dur) * 0.2
    wave *= _envelope(n, attack=0.02, decay=0.5, sustain=0.0, release=0.48)
    wave *= 0.35
    sounds["move"] = _make_sound(wave)

    # ── Death thud (low sine + noise burst) ──
    dur   = 0.45
    n     = int(SAMPLE_RATE * dur)
    t     = np.linspace(0, dur, n, endpoint=False)
    # pitch-falling sine: 220 → 60 Hz
    freq  = np.linspace(220, 60, n)
    phase = np.cumsum(2 * np.pi * freq / SAMPLE_RATE)
    wave  = np.sin(phase) * 0.6
    noise = np.random.uniform(-1, 1, n) * 0.15
    wave  = (wave + noise) * _envelope(n, attack=0.01, decay=0.15, sustain=0.2, release=0.64)
    wave *= 0.55
    sounds["death"] = _make_sound(wave)

    # ── Win chord (rising arpeggio: C4 E4 G4 C5) ──
    notes  = [261.63, 329.63, 392.00, 523.25]
    chunks = []
    for i, freq in enumerate(notes):
        dur   = 0.22
        n     = int(SAMPLE_RATE * dur)
        seg   = _sine(freq, dur) * 0.5 + _sine(freq*2, dur) * 0.15
        seg  *= _envelope(n, attack=0.05, decay=0.1, sustain=0.5, release=0.35)
        # add reverb tail on last note
        if i == len(notes)-1:
            tail_dur = 0.5
            tn   = int(SAMPLE_RATE * tail_dur)
            tail = _sine(freq, tail_dur) * 0.25
            tail *= _envelope(tn, attack=0.0, decay=0.0, sustain=0.05, release=0.95)
            seg  = np.concatenate([seg, tail])
        chunks.append(seg)
    wave  = np.concatenate(chunks) * 0.5
    sounds["win"] = _make_sound(wave)

    # ── Menu select (soft mid blip) ──
    dur   = 0.08
    n     = int(SAMPLE_RATE * dur)
    wave  = _sine(520, dur) * 0.4
    wave *= _envelope(n, attack=0.01, decay=0.4, sustain=0.0, release=0.59)
    wave *= 0.4
    sounds["select"] = _make_sound(wave)

    # ── Danger warning (low pulse, plays when player has ≤1 move left) ──
    dur   = 0.18
    n     = int(SAMPLE_RATE * dur)
    wave  = _square(110, dur) * 0.5 + _sine(110, dur) * 0.3
    wave *= _envelope(n, attack=0.02, decay=0.2, sustain=0.3, release=0.48)
    wave *= 0.45
    sounds["danger"] = _make_sound(wave)

    return sounds

# Initialise mixer & build sounds
_sounds: dict = {}
try:
    pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=512)
    _sounds = build_sounds()
    SOUND_AVAILABLE = True
except Exception:
    SOUND_AVAILABLE = False

def play_sound(name: str):
    if SOUND_ON and SOUND_AVAILABLE and name in _sounds:
        _sounds[name].play()

# ══════════════════════════════════════════════════════════════════════════════
#  LAYOUT & DISPLAY
# ══════════════════════════════════════════════════════════════════════════════
BOARD_SIZE  = 640
HUD_HEIGHT  = 80
WIDTH       = BOARD_SIZE
HEIGHT      = BOARD_SIZE + HUD_HEIGHT
ROWS = COLS = 8
CELL        = BOARD_SIZE // COLS

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("TRON ISOLATION")
clock = pygame.time.Clock()

# ── Fonts ─────────────────────────────────────────────────────────────────────
def load_font(size, bold=False):
    for name in ["Orbitron", "Consolas", "Courier New", "monospace"]:
        try: return pygame.font.SysFont(name, size, bold=bold)
        except Exception: pass
    return pygame.font.Font(None, size)

F_TINY  = load_font(15)
F_SMALL = load_font(18)
F_MED   = load_font(24, bold=True)
F_LARGE = load_font(38, bold=True)
F_TITLE = load_font(56, bold=True)

# ── Palette ───────────────────────────────────────────────────────────────────
BG        = (4,  6,  20)
GRID_LINE = (20, 40, 70)
NEON_BLUE = (0,  200, 255)
NEON_RED  = (255, 50, 100)
TB_DARK, TB_MID, TB_EDGE = (0,50,110),  (0,90,180),  (0,140,230)
TR_DARK, TR_MID, TR_EDGE = (110,10,35), (170,20,55), (230,50,90)
GHOST_BLUE = (0,  160, 255)   # ghost cell color for player 1
GHOST_RED  = (255, 80, 130)   # ghost cell color for player 2
GOLD  = (255, 210,  50)
WHITE = (230, 235, 255)
DIM   = (100, 110, 140)
HUD_BG = (8,  12,  35)

# ── Trail ownership ───────────────────────────────────────────────────────────
trail_owner: dict = {}

def reset_trail(): trail_owner.clear()
def register_trail(pos, player): trail_owner[pos] = player

# ══════════════════════════════════════════════════════════════════════════════
#  GHOST MODE
# ══════════════════════════════════════════════════════════════════════════════
# ghost_cells: list of {"pos":(r,c), "player":int, "alpha":int, "max_alpha":int}
ghost_cells: list = []
ghost_timer: int  = 0
GHOST_FADE_SPEED  = 2    # alpha decrease per frame

def compute_ghost_moves(board, loser_player):
    """
    Find ALL valid moves the loser could have made from their trapped position.
    These become ghost cells with a fading highlight.
    """
    ghost_cells.clear()
    pos = board.p1_pos if loser_player == PLAYER1 else board.p2_pos
    moves = board.get_valid_moves(pos)
    # Also show 1-step lookahead: from each ghost cell, what could they reach?
    second_level = set()
    for m in moves:
        test = board.copy()
        test.move_player(loser_player, m)
        for m2 in test.get_valid_moves(m):
            second_level.add(m2)
    # Primary ghosts — brighter
    for m in moves:
        ghost_cells.append({"pos": m, "player": loser_player,
                             "alpha": 200, "max_alpha": 200, "level": 1})
    # Secondary ghosts — dimmer
    for m in second_level:
        if m not in [g["pos"] for g in ghost_cells]:
            ghost_cells.append({"pos": m, "player": loser_player,
                                 "alpha": 100, "max_alpha": 100, "level": 2})

def update_ghosts():
    """Fade all ghost cells each frame."""
    for g in ghost_cells:
        g["alpha"] = max(0, g["alpha"] - GHOST_FADE_SPEED)
    # Remove fully faded cells
    ghost_cells[:] = [g for g in ghost_cells if g["alpha"] > 0]

def draw_ghost_overlay():
    """Draw ghost cells on top of the board (call after draw_board)."""
    for g in ghost_cells:
        r, c  = g["pos"]
        alpha = g["alpha"]
        gcol  = GHOST_BLUE if g["player"] == PLAYER1 else GHOST_RED
        rect  = pygame.Rect(c*CELL, r*CELL, CELL, CELL)
        # Filled semi-transparent surface
        s = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        gr, gg, gb = gcol
        fill_a = alpha // 2
        s.fill((gr, gg, gb, fill_a))
        screen.blit(s, rect.topleft)
        # Border ring
        if alpha > 20:
            border_a = min(alpha + 60, 255)
            pygame.draw.rect(screen, (gr, gg, gb), rect, 2)
        # Pulsing inner dot for primary ghosts
        if g["level"] == 1 and alpha > 50:
            cx = c*CELL + CELL//2
            cy = r*CELL + CELL//2
            dot_s = pygame.Surface((16,16), pygame.SRCALPHA)
            pygame.draw.circle(dot_s, (gr,gg,gb, alpha), (8,8), 7)
            screen.blit(dot_s, (cx-8, cy-8))

# ══════════════════════════════════════════════════════════════════════════════
#  PARTICLES
# ══════════════════════════════════════════════════════════════════════════════
particles = []

def spawn_particles(cx, cy, color, n=12):
    for _ in range(n):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(1.5, 4.5)
        life  = random.randint(18, 35)
        particles.append({
            "x":cx,"y":cy,
            "vx":math.cos(angle)*speed,"vy":math.sin(angle)*speed,
            "life":life,"max_life":life,"color":color,"size":random.uniform(2,5)
        })

def update_draw_particles(surface):
    alive = []
    for p in particles:
        p["x"]+=p["vx"]; p["y"]+=p["vy"]
        p["vx"]*=0.92;   p["vy"]*=0.92
        p["life"]-=1
        if p["life"]>0:
            r,g,b=p["color"]
            col=(min(r+60,255),min(g+60,255),min(b+60,255))
            sz=max(1,int(p["size"]*p["life"]/p["max_life"]))
            pygame.draw.circle(surface,col,(int(p["x"]),int(p["y"])),sz)
            alive.append(p)
    particles[:]=alive

# ══════════════════════════════════════════════════════════════════════════════
#  DRAWING HELPERS
# ══════════════════════════════════════════════════════════════════════════════
def draw_glow_circle(surface, color, center, radius, layers=4):
    r,g,b=color
    for i in range(layers,0,-1):
        size=radius+i*5
        s=pygame.Surface((size*2,size*2),pygame.SRCALPHA)
        pygame.draw.circle(s,(r,g,b,int(60*i/layers)),(size,size),size)
        surface.blit(s,(center[0]-size,center[1]-size))
    pygame.draw.circle(surface,color,center,radius)
    pygame.draw.circle(surface,(min(r+120,255),min(g+120,255),min(b+120,255)),center,radius//3)

def center_text(text, y, font=F_MED, color=WHITE):
    s=font.render(text,True,color)
    screen.blit(s,(WIDTH//2-s.get_width()//2,y))
    return s.get_height()

def draw_neon_text(text, x, y, font, color):
    r,g,b=color
    for ox,oy in [(2,2),(-2,-2),(2,-2),(-2,2),(0,3),(3,0)]:
        gs=font.render(text,True,(r//3,g//3,b//3))
        screen.blit(gs,(x-gs.get_width()//2+ox,y+oy))
    s=font.render(text,True,color)
    screen.blit(s,(x-s.get_width()//2,y))

def draw_trail_cell(r, c, player):
    rect=pygame.Rect(c*CELL,r*CELL,CELL,CELL)
    dark,mid,edge=(TB_DARK,TB_MID,TB_EDGE) if player==PLAYER1 else (TR_DARK,TR_MID,TR_EDGE)
    pygame.draw.rect(screen,dark,rect)
    pygame.draw.rect(screen,mid,rect.inflate(-10,-10))
    pygame.draw.rect(screen,edge,rect,2)
    for dx,dy in [(5,5),(CELL-5,5),(5,CELL-5),(CELL-5,CELL-5)]:
        pygame.draw.circle(screen,edge,(c*CELL+dx,r*CELL+dy),2)

def draw_board(board, custom_trail=None, show_ghosts=False):
    screen.fill(BG)
    for row in range(0,BOARD_SIZE,4):
        s=pygame.Surface((BOARD_SIZE,1),pygame.SRCALPHA)
        s.fill((255,255,255,5)); screen.blit(s,(0,row))
    trail = custom_trail if custom_trail is not None else trail_owner
    for r in range(ROWS):
        for c in range(COLS):
            val=board.grid[r][c]
            rect=pygame.Rect(c*CELL,r*CELL,CELL,CELL)
            if val==BLOCKED:
                owner=trail.get((r,c),0)
                if owner:
                    draw_trail_cell(r,c,owner)
                else:
                    pygame.draw.rect(screen,(15,25,50),rect)
                    pygame.draw.rect(screen,(30,50,80),rect.inflate(-10,-10))
                    pygame.draw.rect(screen,(40,60,100),rect,2)
            elif val==PLAYER1:
                draw_glow_circle(screen,NEON_BLUE,(c*CELL+CELL//2,r*CELL+CELL//2),CELL//3)
            elif val==PLAYER2:
                draw_glow_circle(screen,NEON_RED,(c*CELL+CELL//2,r*CELL+CELL//2),CELL//3)
            pygame.draw.rect(screen,GRID_LINE,rect,1)
    if show_ghosts:
        draw_ghost_overlay()

def draw_hud(game, p1_name, p2_name, mode):
    pygame.draw.rect(screen,HUD_BG,(0,BOARD_SIZE,WIDTH,HUD_HEIGHT))
    pygame.draw.line(screen,NEON_BLUE,(0,BOARD_SIZE),(WIDTH,BOARD_SIZE),1)
    p1s=F_MED.render(f"◈ {p1_name}",True,NEON_BLUE)
    p2s=F_MED.render(f"{p2_name} ◈",True,NEON_RED)
    screen.blit(p1s,(12,BOARD_SIZE+12))
    screen.blit(p2s,(WIDTH-p2s.get_width()-12,BOARD_SIZE+12))
    ms=F_SMALL.render(f"MOVES  {len(game.move_history)}",True,DIM)
    screen.blit(ms,(WIDTH//2-ms.get_width()//2,BOARD_SIZE+14))
    e=game.get_duration()
    ts=F_SMALL.render(f"{int(e)//60:02d}:{int(e)%60:02d}",True,GOLD)
    screen.blit(ts,(WIDTH//2-ts.get_width()//2,BOARD_SIZE+40))
    label=f"▶ {p1_name}'s turn" if game.current_player==PLAYER1 else f"▶ {p2_name}'s turn"
    col=NEON_BLUE if game.current_player==PLAYER1 else NEON_RED
    tu=F_SMALL.render(label,True,col)
    screen.blit(tu,(WIDTH//2-tu.get_width()//2,BOARD_SIZE+58))
    # Mute indicator (top-right corner of board)
    mute_label = "♪" if SOUND_ON else "✕♪"
    ms2=F_TINY.render(mute_label,True,GOLD if SOUND_ON else DIM)
    screen.blit(ms2,(WIDTH-ms2.get_width()-6,BOARD_SIZE+62))

# ══════════════════════════════════════════════════════════════════════════════
#  SCREENS
# ══════════════════════════════════════════════════════════════════════════════
def intro_screen():
    t=0
    while True:
        screen.fill(BG); t+=1
        for i in range(0,WIDTH,80):
            a=int(30+20*math.sin(t*0.03+i*0.05))
            s=pygame.Surface((1,HEIGHT),pygame.SRCALPHA); s.fill((0,150,255,a)); screen.blit(s,(i,0))
        for i in range(0,HEIGHT,80):
            a=int(30+20*math.sin(t*0.03+i*0.05))
            s=pygame.Surface((WIDTH,1),pygame.SRCALPHA); s.fill((0,150,255,a)); screen.blit(s,(0,i))
        pulse=int(180+75*math.sin(t*0.06))
        draw_neon_text("TRON",WIDTH//2,140,F_TITLE,(0,pulse,255))
        draw_neon_text("ISOLATION",WIDTH//2,210,F_TITLE,(255,50,int(100+pulse//3)))
        if (t//40)%2==0: center_text("PRESS  ENTER  TO  START",340,F_MED,DIM)
        center_text("An AI Strategy Game",400,F_SMALL,DIM)
        pygame.display.flip(); clock.tick(60)
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN and event.key==pygame.K_RETURN:
                play_sound("select"); return

def get_player_name(prompt):
    name=""; ct=0
    while True:
        screen.fill(BG); ct+=1
        center_text(prompt,220,F_MED,DIM)
        draw_neon_text(name+("|" if (ct//20)%2==0 else " "),WIDTH//2,300,F_LARGE,NEON_BLUE)
        center_text("Press ENTER to confirm",390,F_SMALL,DIM)
        pygame.display.flip(); clock.tick(60)
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_RETURN: return name.strip() if name.strip() else "Player"
                elif event.key==pygame.K_BACKSPACE: name=name[:-1]
                elif len(name)<16 and event.unicode.isprintable(): name+=event.unicode

def difficulty_menu():
    options=[("Easy",2,15),("Medium",4,30),("Hard",5,60)]; sel=1
    while True:
        screen.fill(BG)
        center_text("SELECT  DIFFICULTY",160,F_LARGE,WHITE)
        for i,(label,_,_) in enumerate(options):
            y=260+i*70
            if i==sel: draw_neon_text(f"▶  {label}  ◀",WIDTH//2,y,F_LARGE,NEON_BLUE if label!="Hard" else NEON_RED)
            else: center_text(label,y,F_MED,DIM)
        center_text("↑ ↓ to choose   ENTER to confirm",510,F_SMALL,DIM)
        pygame.display.flip(); clock.tick(60)
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_UP: play_sound("select"); sel=(sel-1)%3
                if event.key==pygame.K_DOWN: play_sound("select"); sel=(sel+1)%3
                if event.key==pygame.K_RETURN: play_sound("select"); return options[sel]

def leaderboard_screen():
    top=get_top_players(20)
    while True:
        screen.fill(BG)
        pygame.draw.rect(screen,HUD_BG,(0,0,WIDTH,70))
        pygame.draw.line(screen,NEON_BLUE,(0,70),(WIDTH,70),1)
        draw_neon_text("LEADERBOARD",WIDTH//2,15,F_LARGE,GOLD)
        if not top:
            center_text("No matches recorded yet.",300,F_MED,DIM)
        else:
            cols=[50,230,400,530]
            for h,cx,hc in zip(["#","NAME","WINS","LOSSES"],cols,[GOLD,WHITE,NEON_BLUE,NEON_RED]):
                screen.blit(F_SMALL.render(h,True,hc),(cx,90))
            pygame.draw.line(screen,DIM,(40,112),(WIDTH-40,112),1)
            y=122
            for i,(name,wins,losses) in enumerate(top,1):
                if y>HEIGHT-50: break
                rc=GOLD if i==1 else (WHITE if i<=3 else DIM)
                for txt,cx in zip([str(i),name[:17],str(wins),str(losses)],cols):
                    col=rc if cx not in (cols[2],cols[3]) else (NEON_BLUE if cx==cols[2] else NEON_RED)
                    screen.blit(F_SMALL.render(txt,True,col),(cx,y))
                if i==1: screen.blit(F_SMALL.render("★",True,GOLD),(cols[0]-22,y))
                y+=30
        center_text("ESC / ENTER — back",HEIGHT-30,F_SMALL,DIM)
        pygame.display.flip(); clock.tick(60)
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN and event.key in (pygame.K_ESCAPE,pygame.K_RETURN): return

def mode_menu():
    while True:
        screen.fill(BG)
        pygame.draw.rect(screen,(0,30,60),(0,0,4,HEIGHT))
        pygame.draw.rect(screen,(0,30,60),(WIDTH-4,0,4,HEIGHT))
        draw_neon_text("TRON",WIDTH//2,80,F_TITLE,NEON_BLUE)
        draw_neon_text("ISOLATION",WIDTH//2,145,F_TITLE,NEON_RED)
        pygame.draw.line(screen,DIM,(80,210),(WIDTH-80,210),1)
        for i,(label,col) in enumerate([
            ("1  —  Player vs AI",WHITE),("2  —  AI vs AI",WHITE),
            ("3  —  Player vs Player",WHITE),("L  —  Leaderboard",GOLD)]):
            center_text(label,240+i*60,F_MED,col)
        pygame.draw.line(screen,DIM,(80,490),(WIDTH-80,490),1)
        top=get_top_players(3)
        center_text("TOP  PLAYERS",505,F_SMALL,GOLD); ty=530
        if top:
            for i,(name,wins,losses) in enumerate(top,1):
                center_text(f"{i}. {name}   W:{wins}  L:{losses}",ty,F_SMALL,DIM); ty+=24
        else:
            center_text("No history yet",ty,F_SMALL,DIM)
        pygame.display.flip(); clock.tick(60)
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_1 or event.key==pygame.K_RETURN: play_sound("select"); return "pva"
                if event.key==pygame.K_2: play_sound("select"); return "aia"
                if event.key==pygame.K_3: play_sound("select"); return "pvp"
                if event.key==pygame.K_l: leaderboard_screen()

# ── Replay viewer ─────────────────────────────────────────────────────────────
def replay_viewer(move_history, p1_name, p2_name):
    if not move_history: return
    snapshots=[]
    board=Board(); trail_snap={}
    snapshots.append((board.copy(),dict(trail_snap)))
    for entry in move_history:
        player=entry["player"]; new_pos=tuple(entry["to"]); old_pos=tuple(entry["from"])
        trail_snap[old_pos]=player
        board.move_player(player,new_pos)
        snapshots.append((board.copy(),dict(trail_snap)))
    step=0; total=len(snapshots)-1; auto=False; auto_timer=0; AUTO_DELAY=45
    while True:
        b,tr=snapshots[step]
        draw_board(b,custom_trail=tr)
        pygame.draw.rect(screen,HUD_BG,(0,BOARD_SIZE,WIDTH,HUD_HEIGHT))
        pygame.draw.line(screen,GOLD,(0,BOARD_SIZE),(WIDTH,BOARD_SIZE),1)
        sc=F_MED.render(f"REPLAY  {step} / {total}",True,GOLD)
        screen.blit(sc,(WIDTH//2-sc.get_width()//2,BOARD_SIZE+6))
        p1s=F_SMALL.render(f"◈ {p1_name}",True,NEON_BLUE); p2s=F_SMALL.render(f"{p2_name} ◈",True,NEON_RED)
        screen.blit(p1s,(8,BOARD_SIZE+36)); screen.blit(p2s,(WIDTH-p2s.get_width()-8,BOARD_SIZE+36))
        hint="[ AUTO ]  SPACE pause   ESC exit" if auto else "A/◄ prev   SPACE auto   D/► next   ESC exit"
        hs=F_TINY.render(hint,True,DIM); screen.blit(hs,(WIDTH//2-hs.get_width()//2,BOARD_SIZE+60))
        bar_w=WIDTH-40
        pygame.draw.rect(screen,(30,40,70),(20,BOARD_SIZE+54,bar_w,5))
        pygame.draw.rect(screen,GOLD,(20,BOARD_SIZE+54,int(bar_w*step/max(total,1)),5))
        if 0<step<=total:
            entry=move_history[step-1]; pname=p1_name if entry["player"]==PLAYER1 else p2_name
            pcol=NEON_BLUE if entry["player"]==PLAYER1 else NEON_RED
            ms=F_MED.render(f"{pname}  moved",True,pcol)
            ov=pygame.Surface((ms.get_width()+24,ms.get_height()+12),pygame.SRCALPHA); ov.fill((0,0,0,170))
            screen.blit(ov,(WIDTH//2-ms.get_width()//2-12,6)); screen.blit(ms,(WIDTH//2-ms.get_width()//2,11))
        pygame.display.flip(); clock.tick(60)
        if auto:
            auto_timer+=1
            if auto_timer>=AUTO_DELAY:
                auto_timer=0
                if step<total: step+=1
                else: auto=False
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_ESCAPE: return
                if event.key in (pygame.K_RIGHT,pygame.K_d):
                    if step<total: step+=1; play_sound("move")
                if event.key in (pygame.K_LEFT,pygame.K_a):
                    if step>0: step-=1; play_sound("move")
                if event.key==pygame.K_SPACE: auto=not auto; auto_timer=0
                if event.key==pygame.K_HOME: step=0
                if event.key==pygame.K_END: step=total

# ── Ghost mode end-screen: board + ghost overlay + win panel ──────────────────
def ghost_end_screen(board, loser_player, winner_name, winner_player,
                     moves, duration, move_history, p1_name, p2_name):
    """
    Shows the final board state with ghost moves fading out over ~5 seconds,
    then transitions to the normal win_screen.
    The ghost overlay clearly labels what it's showing.
    """
    compute_ghost_moves(board, loser_player)
    loser_name = p1_name if loser_player==PLAYER1 else p2_name
    loser_col  = NEON_BLUE if loser_player==PLAYER1 else NEON_RED

    t = 0
    # Run until all ghosts have faded OR player presses a key
    while ghost_cells:
        draw_board(board, show_ghosts=True)
        update_ghosts()

        # HUD bar
        pygame.draw.rect(screen,HUD_BG,(0,BOARD_SIZE,WIDTH,HUD_HEIGHT))
        pygame.draw.line(screen,loser_col,(0,BOARD_SIZE),(WIDTH,BOARD_SIZE),1)
        label=F_MED.render(f"GHOST MODE — {loser_name}'s missed moves",True,loser_col)
        screen.blit(label,(WIDTH//2-label.get_width()//2,BOARD_SIZE+6))
        sub=F_TINY.render("Bright = immediate options   Dim = 2nd-step options   Press any key to skip",True,DIM)
        screen.blit(sub,(WIDTH//2-sub.get_width()//2,BOARD_SIZE+36))

        # Legend
        pygame.draw.circle(screen,loser_col,(20,BOARD_SIZE+62),6)
        leg=F_TINY.render("Ghost moves",True,DIM); screen.blit(leg,(32,BOARD_SIZE+56))

        # Countdown bar (based on alpha of first ghost)
        if ghost_cells:
            frac=ghost_cells[0]["alpha"]/ghost_cells[0]["max_alpha"]
            bar_w=WIDTH-40
            pygame.draw.rect(screen,(30,40,70),(20,BOARD_SIZE+54,bar_w,4))
            pygame.draw.rect(screen,loser_col,(20,BOARD_SIZE+54,int(bar_w*frac),4))

        pygame.display.flip(); clock.tick(60)
        t+=1

        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN:
                ghost_cells.clear()
                break

    # Now hand off to the normal win screen
    win_screen(winner_name, winner_player, moves, duration,
               move_history, p1_name, p2_name)

# ── Win screen ────────────────────────────────────────────────────────────────
def win_screen(winner_name, winner_player, moves, duration, move_history, p1_name, p2_name):
    col=NEON_BLUE if winner_player==PLAYER1 else NEON_RED
    t=0; particles.clear()
    for _ in range(10):
        spawn_particles(random.randint(60,WIDTH-60),random.randint(40,HEIGHT//2),col,n=20)
    top=get_top_players(5)
    while True:
        screen.fill(BG); t+=1
        if t%50==0: spawn_particles(random.randint(50,WIDTH-50),random.randint(30,HEIGHT//2),col,n=18)
        if t%80==0:
            alt=NEON_RED if winner_player==PLAYER1 else NEON_BLUE
            spawn_particles(random.randint(50,WIDTH-50),random.randint(30,HEIGHT//2),alt,n=10)
        update_draw_particles(screen)
        ov=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA); ov.fill((0,0,0,130)); screen.blit(ov,(0,0))
        pulse_c=int(180+75*math.sin(t*0.08))
        banner_col=(0,pulse_c,255) if winner_player==PLAYER1 else (255,50,pulse_c//2+50)
        draw_neon_text("WINNER",WIDTH//2,55,F_TITLE,banner_col)
        draw_neon_text(winner_name,WIDTH//2,130,F_LARGE,WHITE)
        pygame.draw.line(screen,col,(80,188),(WIDTH-80,188),1)
        sy=200
        for label,val in [("Total Moves",str(moves)),("Duration",f"{duration}s")]:
            ls=F_SMALL.render(label,True,DIM); vs=F_SMALL.render(val,True,WHITE)
            screen.blit(ls,(120,sy)); screen.blit(vs,(WIDTH-120-vs.get_width(),sy))
            pygame.draw.line(screen,(30,40,70),(120,sy+22),(WIDTH-120,sy+22),1); sy+=32
        pygame.draw.line(screen,col,(80,sy+6),(WIDTH-80,sy+6),1)
        center_text("LEADERBOARD",sy+16,F_MED,GOLD); sy+=46
        if top:
            for i,(name,wins,losses) in enumerate(top,1):
                rc=GOLD if i==1 else (WHITE if i<=3 else DIM)
                prefix="★ " if i==1 else f"{i}. "
                center_text(f"{prefix}{name:<14}  W:{wins}  L:{losses}",sy,F_SMALL,rc); sy+=26
        else:
            center_text("No history yet",sy,F_SMALL,DIM); sy+=26
        pygame.draw.line(screen,DIM,(40,HEIGHT-98),(WIDTH-40,HEIGHT-98),1)
        center_text("R — Watch Replay",HEIGHT-88,F_SMALL,NEON_BLUE)
        center_text("ENTER / M — Return to Menu",HEIGHT-62,F_SMALL,WHITE)
        center_text("Q / ESC — Quit",HEIGHT-36,F_SMALL,DIM)
        pygame.display.flip(); clock.tick(60)
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_r:
                    play_sound("select"); replay_viewer(move_history,p1_name,p2_name); top=get_top_players(5)
                elif event.key in (pygame.K_RETURN,pygame.K_m): return
                elif event.key in (pygame.K_q,pygame.K_ESCAPE): pygame.quit(); sys.exit()

def play_again_screen():
    while True:
        screen.fill(BG)
        draw_neon_text("PLAY  AGAIN?",WIDTH//2,260,F_LARGE,WHITE)
        center_text("Y  —  Yes       N  —  No",340,F_MED,DIM)
        pygame.display.flip(); clock.tick(60)
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_y: play_sound("select"); return True
                if event.key==pygame.K_n: pygame.quit(); sys.exit()

# ══════════════════════════════════════════════════════════════════════════════
#  MAIN LOOP
# ══════════════════════════════════════════════════════════════════════════════
def main():
    global SOUND_ON

    intro_screen()

    while True:
        mode=mode_menu()

        ai_depth,ai_sims,diff_label=4,30,"Medium"
        if mode in ("pva","aia"):
            diff_label,ai_depth,ai_sims=difficulty_menu()

        if mode=="aia":    p1,p2="Minimax AI","Monte Carlo"
        elif mode=="pva":  p1,p2=get_player_name("Enter Your Name"),f"AI [{diff_label}]"
        else:              p1,p2=get_player_name("Player 1 Name"),get_player_name("Player 2 Name")

        game=Game()
        reset_trail()
        ghost_cells.clear()
        particles.clear()

        # Track danger sound state so we don't spam it
        danger_played = {PLAYER1: False, PLAYER2: False}

        running=True
        while running:
            draw_board(game.board)
            draw_hud(game,p1,p2,mode)
            update_draw_particles(screen)

            if mode=="pvp":
                hint=F_SMALL.render("P1:Arrows  P2:WASD",True,DIM)
                screen.blit(hint,(WIDTH//2-hint.get_width()//2,BOARD_SIZE-22))

            # Danger sound: when current player is down to 1 move
            cp=game.current_player
            cp_pos=game.board.p1_pos if cp==PLAYER1 else game.board.p2_pos
            moves_left=len(game.board.get_valid_moves(cp_pos))
            if moves_left==1 and not danger_played[cp]:
                play_sound("danger")
                danger_played[cp]=True
            elif moves_left>1:
                danger_played[cp]=False

            winner=game.get_winner()
            if winner!=0:
                pygame.display.flip()
                wname    = p1 if winner==PLAYER1 else p2
                loser    = PLAYER2 if winner==PLAYER1 else PLAYER1
                duration = game.get_duration()
                history  = list(game.move_history)
                play_sound("death")
                pygame.time.wait(120)
                play_sound("win")
                record_match({
                    "mode":mode,"player1_name":p1,"player2_name":p2,
                    "winner_name":wname,"winner_id":winner,
                    "moves":len(history),"duration_sec":duration,"history":history
                })
                # Ghost mode first, then win screen
                ghost_end_screen(
                    game.board, loser, wname, winner,
                    len(history), duration, history, p1, p2
                )
                running=False
                continue

            pygame.display.flip()
            clock.tick(60)

            move=None
            for event in pygame.event.get():
                if event.type==pygame.QUIT: pygame.quit(); sys.exit()
                if event.type==pygame.KEYDOWN:
                    # Mute toggle
                    if event.key==pygame.K_m:
                        SOUND_ON=not SOUND_ON
                    if game.current_player==PLAYER1 or (mode=="pvp" and game.current_player==PLAYER2):
                        x,y=(game.board.p1_pos if game.current_player==PLAYER1 else game.board.p2_pos)
                        if event.key in (pygame.K_UP,   pygame.K_w): move=(x-1,y)
                        if event.key in (pygame.K_DOWN, pygame.K_s): move=(x+1,y)
                        if event.key in (pygame.K_LEFT, pygame.K_a): move=(x,y-1)
                        if event.key in (pygame.K_RIGHT,pygame.K_d): move=(x,y+1)

            if mode=="pva" and game.current_player==PLAYER2:
                pygame.time.wait(200)
                move=monte_carlo_move(game.board,simulations=ai_sims)
            elif mode=="aia":
                pygame.time.wait(200)
                move=(get_best_move(game.board,depth=ai_depth)
                      if game.current_player==PLAYER1
                      else monte_carlo_move(game.board,simulations=ai_sims))

            if move:
                cp_before=game.current_player
                old=game.board.p1_pos if cp_before==PLAYER1 else game.board.p2_pos
                if game.play_move(move):
                    register_trail(old,cp_before)
                    play_sound("move")
                    pcol=NEON_BLUE if cp_before==PLAYER1 else NEON_RED
                    mr,mc=move
                    spawn_particles(mc*CELL+CELL//2,mr*CELL+CELL//2,pcol,n=8)

        play_again_screen()

if __name__=="__main__":
    main()