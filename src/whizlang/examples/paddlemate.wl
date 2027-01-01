; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;                     PaddleMate                        ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

import audio
import collision
import controller
import default_font
import graphics
import lcd_control
import random
import text
import time

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Graphics

const tile blank = 0[tile]

const tile player_paddle_top = [
    ........
    ....33..
    ...3223.
    ..322223
    ..321123
    ..321123
    ..321123
    ..321123
]

const tile player_paddle_middle = [
    ..321123
    ..321123
    ..321123
    ..321123
    ..321123
    ..321123
    ..321123
    ..321123
]

const tile player_paddle_bottom = [
    ..321123
    ..321123
    ..321123
    ..321123
    ..322223
    ...3223.
    ....33..
    ........
]

const tile opponent_paddle_top = [
    ........
    ..33....
    .3223...
    322223..
    321123..
    321123..
    321123..
    321123..
]

const tile opponent_paddle_middle = [
    321123..
    321123..
    321123..
    321123..
    321123..
    321123..
    321123..
    321123..
]

const tile opponent_paddle_bottom = [
    321123..
    321123..
    321123..
    321123..
    322223..
    .3223...
    ..33....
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

const bmp TITLE = [ 88, 24, 
    3333333333......................................333.......333...........................
    32222222223.....................................3223.....3223...........................
    322333332223....................................32223...32223...........................
    3223....32223...................................322223.322223...........................
    3223.....3223...................................3222223222223............3..............
    3223.....3223.........3.........3...3...........3223222223223...........323.............
    3223.....3223........323.......313.323..........3223322233223...........323.............
    3223....32223........323.......313.323..........3223.323.3223...........323.............
    322233332223.........323.......313.323..........3223..3..3223.........3332333...........
    32222222223..........323.......313.323..........3223.....3223........322222223..........
    3223333333...........323.......313.323..........3223.....3223.........3332333...........
    3223.................323.......313.323..........3223.....3223...........323.............
    3223.................323.......313.323..........3223.....3223...........323.............
    3223.................323.......313.323..........3223.....3223...........323.............
    3223...3333.3....3333323...3333313.323...3333...3223.....3223...3333.3..323...3333......
    3223..31111313..32222323..31111313.323..311113..3223.....3223..31111313.323..311113.....
    3223.311331113.322332223.311331113.323.31133113.3223.....3223.311331113.323.31133113....
    3223.313..3113.323..3223.313..3113.323.31333313.3223.....3223.313..3113.323.31333313....
    3223.313...313.323...323.313...313.323.31111113.3223.....3223.313...313.323.31111113....
    3223.313...313.323...323.313...313.323.3133333..3223.....3223.313...313.323.3133333.....
    3223.313..3113.323..3223.313..3113.323.3113.313.3223.....3223.313..3113.323.3113.313....
    3223.311331113.322332223.311331113.3223.3113113.3223.....3223.311331113.3223.3113113....
    3223..31111313..32222323..31111313..3223.31113..3223.....3223..31111313..3223.31113.....
    3333...3333.3....3333.3....3333.3....33...333...3333.....3333...3333.3....33...333......
]


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Constants and Variables


; Set up the background map for use with compositor calls, which we use
; to repeatedly draw the ball without leaving trails on the screen
const u8 bs = blank[sel]
const arr u8 background_map = [
     0, bs, 32, $FF,    1, bs, 32, $FF,
     2, bs, 32, $FF,    3, bs, 32, $FF,
     4, bs, 32, $FF,    5, bs, 32, $FF,
     6, bs, 32, $FF,    7, bs, 32, $FF,
     8, bs, 32, $FF,    9, bs, 32, $FF,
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

; Screen dimensions as constants help with positioning text and graphics throughout the game
const u8 SCREEN_WIDTH = 160
const u8 SCREEN_HEIGHT = 150


; Ball and paddle dimensions as constants help with collision detection
const u8 ball_width = 6
const u8 ball_height = 6
const u8 paddle_width = 6
const u8 paddle_height = 20


; Paddle X values never change during the game, so we mark them as constants.
; Y values, speed, and scores are changed very frequently,
; so we explicitly place them in zero page for faster access during the game loop.
const u8 player_x = 8
const u8 player_base_speed = 8
zp u8 player_y = (SCREEN_HEIGHT / 2) - 8
zp u8 player_speed = player_base_speed
zp bcd24 player_score = 0000FF

const u8 opponent_x = SCREEN_WIDTH - 16
const u8 opponent_base_speed = 4
zp u8 opponent_y = (SCREEN_HEIGHT / 2) - 8
zp u8 opponent_speed = opponent_base_speed
zp bcd24 opponent_score = 0000FF


; Same idea for the ball: its position and speed are updated frequently, so we place
; them in zero page. But it always has a fixed spawn point, which we keep as constants.
const u8 ball_origin_x = SCREEN_WIDTH / 2
const u8 ball_origin_y = SCREEN_HEIGHT / 2
const u8 ball_base_speed = 2
zp u8 ball_speed_x = ball_base_speed
zp u8 ball_speed_y = ball_base_speed
zp u8 ball_x = ball_origin_x
zp u8 ball_y = ball_origin_y



; I like to use the f8 type to reduce the amount of memory used for flags. They are 8x
; more memory efficient than using the b8 type for each flag.
zp f8 movement_flags = [
    ball_moving_right = 1
    ball_moving_down = 1

    player_moving_up = 0
    player_moving_down = 0
    player_has_moved = 0

    opponent_moving_up = 0
    opponent_moving_down = 0
    opponent_has_moved = 0
]

zp f8 game_state = [
    title_screen_active = 1
    game_active = 0
    you_won = 0
    two_player_mode = 0
    you_are_player_two = 0
]

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Drawing Functions

func draw_scores():
    display_score(player_score, 8, $D1)
    display_score(opponent_score, SCREEN_WIDTH - 48, $D1)
endfunc

;(
    We use the compositor for the ball to allow smooth
    movement along the X axis, which otherwise would
    snap to the nearest 8-pixel boundary.

    However, updating an asset through the compositor
    can lead to flickering very easily. We don't need
    smooth X-axis movement for the paddles, so we update them
    using the draw_tile function instead, which updates
    much quicker and avoids flickering across frames.

    We draw a blank tile above and below the paddle to 
    clear any remnants from previous frames, without having
    to refresh the whole screen - but only if the player
    has actually moved since the last redraw.

    We draw the ball before the paddles to make sure that
    its compositor call doesn't replace the paddles with the
    background when they make contact.
)

func draw_player():
    draw_tile(player_paddle_top, player_x, player_y)
    draw_tile(player_paddle_middle, player_x, player_y + 8)
    draw_tile(player_paddle_bottom, player_x, player_y + 16)

    if movement_flags[player_has_moved]:
        draw_tile(blank, player_x, player_y - 16)
        draw_tile(blank, player_x, player_y - 8)
        draw_tile(blank, player_x, player_y + 24)
        draw_tile(blank, player_x, player_y + 32)
        movement_flags[player_has_moved] = 0
    fi
endfunc

func draw_opponent():
    draw_tile(opponent_paddle_top, opponent_x, opponent_y)
    draw_tile(opponent_paddle_middle, opponent_x, opponent_y + 8)
    draw_tile(opponent_paddle_bottom, opponent_x, opponent_y + 16)

    if movement_flags[opponent_has_moved]:
        draw_tile(blank, opponent_x, opponent_y - 16)
        draw_tile(blank, opponent_x, opponent_y - 8)
        draw_tile(blank, opponent_x, opponent_y + 24)
        draw_tile(blank, opponent_x, opponent_y + 32)
        movement_flags[opponent_has_moved] = 0
    fi
endfunc


func draw_paddles_and_ball():
    move_small_object(0, ball_x, ball_y)
    process_compositor_records()
    draw_player()
    draw_opponent()
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; In-game audio


; Pan the audio to the left or right channel depending on the collision side.
; Collision with the wall plays a noise, centered.
; Score events play a different chord depending on who scored.

func play_audio_left_collision():
    play_only_note_left(NOTE_E[3], ENV_FALL_LO, 300)
endfunc

func play_audio_right_collision():
    play_only_note_right(NOTE_C[3], ENV_FALL_LO, 300)
endfunc

func play_audio_wall_collision():
    play_complex_sound(
        %00011011,
        ENV_FALL_LO,
        250,
        0, 0, NOTE_G[2], 4
    )
endfunc

func play_audio_player_score():
    play_major_chord(NOTE_G[3], ENV_FALL_LO, 1200)
endfunc

func play_audio_opponent_score():
    play_minor_chord(NOTE_F[3], ENV_FALL_LO, 1200)
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Player and opponent movement

; We let the paddles clip the top and bottom edges of the screen a little.
; The movement flags have implications for rendering and ball trajectory.

func move_player_up():
    if player_y > 12:
        player_y -= player_speed
        movement_flags[player_has_moved] = 1
        movement_flags[player_moving_up] = 1
    else:
        player_y = 12
        movement_flags[player_moving_up] = 0
    fi
endfunc

func move_player_down():
    if player_y < SCREEN_HEIGHT - 20:
        player_y += player_speed
        movement_flags[player_has_moved] = 1
        movement_flags[player_moving_down] = 1
    else:
        player_y = SCREEN_HEIGHT - 20
        movement_flags[player_moving_down] = 0
    fi
endfunc

func move_opponent_up():
    if opponent_y > 12:
        opponent_y -= opponent_speed
        movement_flags[opponent_has_moved] = 1
        movement_flags[opponent_moving_up] = 1
    else:
        opponent_y = 12
        movement_flags[opponent_moving_up] = 0
    fi
endfunc

func move_opponent_down():
    if opponent_y < SCREEN_HEIGHT - 20:
        opponent_y += opponent_speed
        movement_flags[opponent_has_moved] = 1
        movement_flags[opponent_moving_down] = 1
    else:
        opponent_y = SCREEN_HEIGHT - 20
        movement_flags[opponent_moving_down] = 0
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
        movement_flags[player_moving_down] = 0
    elif is_down_pressed():
        move_player_down()
        movement_flags[player_moving_up] = 0
    else
        movement_flags[player_moving_up] = 0
        movement_flags[player_moving_down] = 0
    fi

endfunc

func calculate_opponent_speed():
    opponent_speed = opponent_base_speed + ball_speed_y - 1
endfunc

func automate_opponent():
    calculate_opponent_speed()
    if ball_y < opponent_y - 8:
        move_opponent_up()
    elif ball_y > opponent_y + 24:
        move_opponent_down()
    else
        movement_flags[opponent_moving_up] = 0
        movement_flags[opponent_moving_down] = 0
    fi
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Ball movement and collision

;(
    Reverse the ball's vertical direction on collision with
    top or bottom boundaries, which it snaps to never pass.

    If the ball hits the left boundary, the opponent scores
    and the ball respawns at the origin.

    If the ball hits the right boundary, the player scores
    and the ball respawns at the origin.

    The ball's speed is adjusted based on the score 
    difference, increasing if the player is ahead and 
    decreasing if the opponent is ahead.
)

func u8 get_ball_speed():
    t u8 ball_speed
    if player_score > opponent_score + 20:
        ball_speed = ball_base_speed + 4
    elif player_score > opponent_score + 15:
        ball_speed = ball_base_speed + 3
    elif player_score > opponent_score + 10:
        ball_speed = ball_base_speed + 2
    elif player_score > opponent_score + 5:
        ball_speed = ball_base_speed + 1
    elif opponent_score > player_score + 5:
        ball_speed = ball_base_speed - 1
    else:
        ball_speed = ball_base_speed
    fi
    return ball_speed
endfunc

func randomize_ball_direction():
    seed_pseudorandom_state()
    t u8 random = get_pseudorandom_byte()
    if random % 2 == 0:
        movement_flags[ball_moving_right] = 1
    else:
        movement_flags[ball_moving_right] = 0
    fi
    if random % 3 == 0:
        movement_flags[ball_moving_down] = ! movement_flags[ball_moving_down]
    fi
endfunc

func respawn_ball():
    ball_x = ball_origin_x
    ball_y = ball_origin_y
    ball_speed_x = get_ball_speed()
    ball_speed_y = get_ball_speed()
    randomize_ball_direction()
endfunc

func handle_collision():

    ; check collision with top and bottom boundaries
    if ball_y <= 16:
        ball_y = 16
        movement_flags[ball_moving_down] = 1
        play_audio_wall_collision()
    fi
    if ball_y >= SCREEN_HEIGHT - 8:
        ball_y = SCREEN_HEIGHT - 8
        movement_flags[ball_moving_down] = 0
        play_audio_wall_collision()
    fi

    ; check collision with the paddles. Don't bother checking if it's not moving toward them.
    if ! movement_flags[ball_moving_right]:
        if rectangles_overlap(ball_x+1, ball_y+1, ball_width, ball_height,
                              player_x+2, player_y+2, paddle_width, paddle_height):
            ball_x = player_x + 7
            movement_flags[ball_moving_right] = 1
            if movement_flags[player_moving_up] || movement_flags[player_moving_down]:
                ball_speed_x = get_ball_speed()
                ball_speed_y = get_ball_speed() * 2
            else
                ball_speed_x = get_ball_speed() * 2
                ball_speed_y = get_ball_speed()
            fi
            play_audio_left_collision()
        fi
    fi

    if movement_flags[ball_moving_right]:
        if rectangles_overlap(ball_x+1, ball_y+1, ball_width, ball_height,
                              opponent_x, opponent_y+2, paddle_width, paddle_height):
            ball_x = opponent_x - 7
            movement_flags[ball_moving_right] = 0
            if movement_flags[opponent_moving_up] || movement_flags[opponent_moving_down]:
                ball_speed_x = get_ball_speed()
                ball_speed_y = get_ball_speed() * 2
            else
                ball_speed_x = get_ball_speed() * 2
                ball_speed_y = get_ball_speed()
            fi
            play_audio_right_collision()
        fi
    fi

    ; check collision with left and right boundaries
    if ball_x <= 0:
        movement_flags[ball_moving_right] = 1
        opponent_score += 1
        play_audio_opponent_score()
        respawn_ball()
    fi
    if ball_x >= SCREEN_WIDTH -8:
        movement_flags[ball_moving_right] = 0
        player_score += 1
        play_audio_player_score()
        respawn_ball()
    fi

endfunc

; this handles _logical_ movement of the ball, separate from rendering.
func move_ball():
    if movement_flags[ball_moving_right]:
        ball_x += ball_speed_x
    else:
        if ball_x <= ball_speed_x:
            ball_x = 0
        else:
            ball_x -= ball_speed_x
        fi
    fi

    if movement_flags[ball_moving_down]:
        ball_y += ball_speed_y
    else:
        ball_y -= ball_speed_y
    fi
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Title Screen

const str copyright = "COPYRIGHT RY 2026"
u8 title_music_wait = 0
u8 title_music_counter = 0

; Title screen music was implemented as a simple three-channel sequence, with
; 16 notes per channel.

arr u16 title_music_channel_a = [
    NOTE_C[4], NOTE_C[4], NOTE_E[4], NOTE_C[4],
    NOTE_C[4], NOTE_C[4], NOTE_E[4], NOTE_C[4],
    NOTE_F[4], NOTE_F[4], NOTE_E[4], NOTE_C[4],
    NOTE_B[4], NOTE_D_SHARP[4], NOTE_A_SHARP[5], NOTE_C[5]
]

arr u16 title_music_channel_b = [
    NOTE_G[4], NOTE_G[4], NOTE_B[4], NOTE_E[4],
    NOTE_G[4], NOTE_G[4], NOTE_B[4], NOTE_E[4],
    NOTE_A[4], NOTE_A[4], NOTE_G[4], NOTE_G[4],
    NOTE_F_SHARP[4], NOTE_F_SHARP[4], NOTE_F[4], NOTE_F[4]

]

arr u16 title_music_channel_c = [
    NOTE_F[2], NOTE_E[2], NOTE_E[3], NOTE_G[3],
    NOTE_F[2], NOTE_E[2], NOTE_E[3], NOTE_G[3],
    NOTE_F[3], NOTE_F[3], NOTE_C[3], NOTE_C[3],
    NOTE_B[2], NOTE_B[2], NOTE_A_SHARP[2], NOTE_G_SHARP[2]
]

func run_title_music():

    if title_music_wait % 16 == 0:
        play_note_left(title_music_channel_a[title_music_counter], ENV_FALL_LO, 1300)
        play_note_right(title_music_channel_b[title_music_counter], ENV_FALL_LO, 1300)
        play_note_center(title_music_channel_c[title_music_counter], 15)
        title_music_counter += 1
    fi

    if title_music_counter >= 16:
        title_music_counter = 0
    fi

    title_music_wait += 1

endfunc


; Blink the PRESS START text on or off every 48 IRQs ~= 21.58 frames
func show_title_screen():
    t u8 blink_counter = 0
    t b8 blink_visible = 1

    while game_state[title_screen_active]: 
        run_title_music()
        draw_bitmap(TITLE, 40, 20)
        display_text(copyright, 8, SCREEN_HEIGHT - 16)

        if blink_counter % 16 == 0:
            blink_visible = ! blink_visible
        fi

        if blink_visible:
            display_text("PRESS START", 40, SCREEN_HEIGHT / 2 + 8)
        else:
            display_text("           ", 40, SCREEN_HEIGHT / 2 + 8)
        fi

        blink_counter += 1

        read_controller()
        if is_start_pressed():
            game_state[title_screen_active] = 0
        fi

        wait_n_irqs(3)
    endwhile

endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Setup

func init_window_area():
    enable_fixed_window()
    fill_fixed_window(1)
    draw_horizontal_div($DF)
endfunc

func init_compositor():
    set_graphics_bank_bases(player_paddle_top[p0], player_paddle_top[p1])
    draw_background_map_from_command_stream(@background_map[0])
    init_small_object(0, ball, ball_x, ball_y)
    enable_small_object_bg_composition(0)
    process_compositor_records()
endfunc

func init():
    game_state[game_active] = 1
    player_score = 0
    opponent_score = 0
    clear_scrollable_area()
    init_window_area()
    init_compositor()
    draw_paddles_and_ball()
endfunc



;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Scoring and Game Over

const bcd24 SCORE_LIMIT = 50

func b8 is_score_limit_reached():
    if player_score >= SCORE_LIMIT:
        game_state[you_won] = true
        return true
    elif opponent_score >= SCORE_LIMIT:
        game_state[you_won] = false
        return true
    else:
        return false
    fi
endfunc



const str win_string = "YOU WIN!"
const str lose_string = "YOU LOSE!"
const str continue_string = "PRESS START"

func show_game_over_screen():
    while game_state[game_active] == 0:
        if game_state[you_won]:
            display_text(win_string, (SCREEN_WIDTH - (win_string[len])*8) / 2, SCREEN_HEIGHT / 2 - 16)
        else:
            display_text(lose_string, (SCREEN_WIDTH - (lose_string[len])*8) / 2, SCREEN_HEIGHT / 2 - 16)
        fi
        display_text(continue_string, (SCREEN_WIDTH - (continue_string[len])*8) / 2, SCREEN_HEIGHT / 2 + 16)

        read_controller()
        if is_start_pressed():
            game_state[title_screen_active] = 1
            game_state[game_active] = 1
            invalidate_controller_state()
        fi
        wait_n_irqs(4)
    endwhile
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Main Game Loop

func void main():

    while true:

        show_title_screen()
        init()

        while game_state[game_active]:
            control_player()
            automate_opponent()
            handle_collision()
            move_ball()

            draw_scores()
            draw_paddles_and_ball()

            wait_n_irqs(5)
            game_state[game_active] = ! is_score_limit_reached()
        endwhile

        show_game_over_screen()

    endwhile

endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Larnch

main()
