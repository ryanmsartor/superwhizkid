; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;           Controller library for WhizLang             ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

const u16 CONTROLLER_ADDR = $4400

f8 controller_state = $FF

;( From Kevtris:
Reading 4400h returns the controller data:
bit:
0 - up
1 - down
2 - left
3 - right
4 - A
5 - B
6 - start
7 - select
When a button is pressed, it returns LOW.
When not pressed, it returns HIGH.)

;( To utilize the controller functions, first call 
    read_controller to get the current state, then 
    pass the state to the appropriate is_*_pressed
    in order to avoid repeated hardware reads.)

func void read_controller():
    asm(
        lda CONTROLLER_ADDR
        sta controller_state
    )
endfunc

func b8 is_up_pressed():
    if controller_state[0] == 0:
        return true
    else:
        return false
    fi
endfunc

func b8 is_down_pressed():
    if controller_state[1] == 0:
        return true
    else:
        return false
    fi
endfunc

func b8 is_left_pressed():
    if controller_state[2] == 0:
        return true
    else:
        return false
    fi
endfunc

func b8 is_right_pressed():
    if controller_state[3] == 0:
        return true
    else:
        return false
    fi
endfunc

func b8 is_a_pressed():
    if controller_state[4] == 0:
        return true
    else:
        return false
    fi
endfunc

func b8 is_b_pressed():
    if controller_state[5] == 0:
        return true
    else:
        return false
    fi
endfunc

func b8 is_start_pressed():
    if controller_state[6] == 0:
        return true
    else:
        return false
    fi
endfunc

func b8 is_select_pressed():
    if controller_state[7] == 0:
        return true
    else:
        return false
    fi
endfunc

func void invalidate_controller_state():
    controller_state = $FF
endfunc