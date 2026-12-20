; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

import "bios_calls.wl"
import "time.wl"

zp u8 hello_x_pos
zp u8 hello_y_pos

while true:
    display_text("Hello", hello_x_pos, hello_y_pos)
    wait_n_irqs(5)
    display_text("     ", hello_x_pos, hello_y_pos)
    if hello_x_pos >= 160:
        hello_x_pos = 0
    else:
        hello_x_pos += 4
    fi
    if hello_y_pos >= 150:
        hello_y_pos = 0
    else:
        hello_y_pos += 1
    fi
done