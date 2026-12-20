import "bios_calls.wl"
import "time.wl"
import "controller.wl"

const glyph PLAYER @ 'A' = [
    00111100
    01111110
    11111111
    11111111
    11111111
    11111111
    01111110
    00111100
]

const glyph font_space @ ' ' = [
    ........
    ........
    ........
    ........
    ........
    ........
    ........
    ........
]

zp f8 controls = $00
zp u8 player_x = 80
zp u8 player_y = 80
zp u8 player_last_x = 80
zp u8 player_last_y = 80

func void handle_up_pressed():
    if player_y > 0:
        player_y -= 8
    fi
endfunc

func void handle_left_pressed():
    if player_x > 0:
        player_x -= 8
    fi
endfunc

func void handle_right_pressed():
    if player_x < 152:
        player_x += 8
    fi
endfunc

func void handle_down_pressed():
    if player_y < 144:
        player_y += 8
    fi
endfunc

func void draw_player():
    display_text('A', player_x, player_y)
endfunc

func void erase_player():
    display_text(' ', player_last_x, player_last_y)
endfunc


draw_player()

while true:

    player_last_y = player_y
    player_last_x = player_x

    controls = read_controller()

    if is_up_pressed(controls):
        handle_up_pressed()
    elif is_down_pressed(controls):
        handle_down_pressed()
    fi

    if is_left_pressed(controls):
        handle_left_pressed()
    elif is_right_pressed(controls):
        handle_right_pressed()
    fi

    if ((player_x != player_last_x) || 
            (player_y != player_last_y)):
        erase_player()
        draw_player()
    fi
    wait_n_irqs(4)

endwhile