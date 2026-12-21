; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;                     PaddleMate                        ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

import controller
import graphics
import lcd_control
import time
import text

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Graphics

const tile blank = [
    ........
    ........
    ........
    ........
    ........
    ........
    ........
    ........
]

const tile paddle_top = [
    ........
    ...33...
    ..3223..
    .322223.
    .321123.
    .321123.
    .321123.
    .321123.
]

const tile paddle_middle = [
    .321123.
    .321123.
    .321123.
    .321123.
    .321123.
    .321123.
    .321123.
    .321123.
]

const tile paddle_bottom = [
    .321123.
    .321123.
    .321123.
    .321123.
    .322223.
    ..3223..
    ...33...
    ........
]

const tile ball = [
    ...33...
    ..3223..
    .321123.
    32221123
    32222123
    .322223.
    ..3223..
    ...33...
]

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Constants and Variables

const u8 bs = blank[sel]

const arr u8 background_map = [
    0, bs, 32, $FF,   1, bs, 32, $FF,
    2, bs, 32, $FF,   3, bs, 32, $FF,
    4, bs, 32, $FF,   5, bs, 32, $FF,
    6, bs, 32, $FF,   7, bs, 32, $FF,
    8, bs, 32, $FF,   9, bs, 32, $FF,
    10, bs, 32, $FF,   11, bs, 32, $FF,
    12, bs, 32, $FF,   13, bs, 32, $FF,
    14, bs, 32, $FF,   15, bs, 32, $FF,
    16, bs, 32, $FF,   17, bs, 32, $FF,
    18, bs, 32, $FF,   19, bs, 32, $FF,
    20, bs, 32, $FF,   21, bs, 32, $FF,
    22, bs, 32, $FF,   23, bs, 32, $FF,
    24, bs, 32, $FF,
    $FE

]


const u8 SCREEN_WIDTH = 160
const u8 SCREEN_HEIGHT = 150


const u8 player_x = 16
const u8 player_base_speed = 8
u8 player_y = 16
u8 player_speed = player_base_speed
bcd24 player_score = 0001FF


const u8 opponent_x = SCREEN_WIDTH - 24
const u8 opponent_base_speed = 8
u8 opponent_y = 16
u8 opponent_speed = opponent_base_speed
bcd24 opponent_score = 0001FF


u8 ball_x = SCREEN_WIDTH / 2
u8 ball_y = SCREEN_HEIGHT / 2
const u8 ball_base_speed = 2
u8 ball_speed = ball_base_speed


f8 flags = [
    ball_moving_right = 1
    ball_moving_down = 1

    player_moving_up = 0
    player_moving_down = 0

    opponent_moving_up = 0
    opponent_moving_down = 0
]


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Drawing Functions

func draw_scores():
    display_score(player_score, 16, $D1)
    display_score(opponent_score, SCREEN_WIDTH - 32, $D1)
endfunc

func draw_paddles_and_ball():
    move_small_object(0, player_x, player_y)
    move_small_object(1, player_x, player_y + 8)
    move_small_object(2, player_x, player_y + 16)
    move_small_object(3, ball_x, ball_y)
    move_small_object(4, opponent_x, opponent_y)
    move_small_object(5, opponent_x, opponent_y + 8)
    move_small_object(6, opponent_x, opponent_y + 16)
    process_compositor_records()
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Setup

func init():

    enable_fixed_window()
    fill_fixed_window(1)
    draw_horizontal_div($DF)

    set_graphics_bank_bases(paddle_top[p0], paddle_top[p1])
    draw_background_map_from_command_stream(@background_map[0])

    init_small_object(0, paddle_top, player_x, player_y)
    init_small_object(1, paddle_middle, player_x, player_y + 8)
    init_small_object(2, paddle_bottom, player_x, player_y + 16)
    init_small_object(3, ball, ball_x, ball_y)
    init_small_object(4, paddle_top, opponent_x, opponent_y)
    init_small_object(5, paddle_middle, opponent_x, opponent_y + 8)
    init_small_object(6, paddle_bottom, opponent_x, opponent_y + 16)

    for i in 0..6:
        enable_small_object_bg_composition(i)
    endfor

    process_compositor_records()
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Player and opponent movement

func move_player_up():
    if player_y > 12:
        player_y -= player_speed
    else:
        player_y = 12
    fi
endfunc

func move_player_down():
    if player_y < SCREEN_HEIGHT - 20:
        player_y += player_speed
    else:
        player_y = SCREEN_HEIGHT - 20
    fi
endfunc

func move_opponent_up():
    if opponent_y > 12:
        opponent_y -= opponent_speed
    else:
        opponent_y = 12
    fi
endfunc

func move_opponent_down():
    if opponent_y < SCREEN_HEIGHT - 20:
        opponent_y += opponent_speed
    else:
        opponent_y = SCREEN_HEIGHT - 20
    fi
endfunc


; Up/Down to move.
; Hold B for 1/2 speed.
; Hold A for 2x speed.
; Hold A+B for 3x speed.
func control_player():

    read_controller()

    if is_a_pressed():

        if is_b_pressed():
            player_speed = player_base_speed * 3 ; A+B
        else:
            player_speed = player_base_speed * 2 ; A only
        fi

    elif is_b_pressed():
        player_speed = player_base_speed / 2     ; B only
    else:
        player_speed = player_base_speed         ; No buttons
    fi

    if is_up_pressed():
        move_player_up()
    elif is_down_pressed():
        move_player_down()
    fi

endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Ball movement and collision

func handle_collision():
    if ball_y <= 16:
        flags[ball_moving_down] = 1
    fi
    if ball_y >= SCREEN_HEIGHT - 8:
        flags[ball_moving_down] = 0
    fi

    if ball_x <= 0:
        flags[ball_moving_right] = 1
    fi
    if ball_x >= SCREEN_WIDTH -8:
        flags[ball_moving_right] = 0
    fi
endfunc


func move_ball():
    if flags[ball_moving_right]:
        ball_x += ball_speed
    else:
        ball_x -= ball_speed
    fi

    if flags[ball_moving_down]:
        ball_y += ball_speed
    else:
        ball_y -= ball_speed
    fi
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Main Game Loop

func void main():

    init()

    while true:
        control_player()
        handle_collision()
        move_ball()

        draw_scores()
        draw_paddles_and_ball()

        wait_n_irqs(5)
    endwhile
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Larnch

main()