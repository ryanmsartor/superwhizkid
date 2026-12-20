; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later
; Compare AY noise periods and sweeps.
import "bios_calls.wl"
import "time.wl"
import "audio.wl"

u8 noise_step = 0

func void sound_on():
    asm(
        lda #$08
        sta CHANNEL_A_ENV_VOL_ADDR
        sta CHANNEL_B_ENV_VOL_ADDR
    )
endfunc

func void sound_off():
    asm(
        lda #$00
        sta CHANNEL_A_ENV_VOL_ADDR
        sta CHANNEL_B_ENV_VOL_ADDR
    )
endfunc

func void fixed_noise(u8 period):
    sound_off()
    set_noise_period(period)
    wait_n_irqs(30)
    sound_on()
    wait_n_irqs(200)
endfunc

asm(
    lda #$27
    sta MIXER_ADDR
    lda #$00
    sta CHANNEL_A_ENV_VOL_ADDR
    sta CHANNEL_B_ENV_VOL_ADDR
    sta CHANNEL_C_ENV_VOL_ADDR
)
display_text("AY NOISE DEMO", 0, 0)
display_text("ONE VALUE AT A TIME", 0, 16)

while true:
    sound_off()
    display_text("PERIOD 01          ", 0, 40)
    fixed_noise(1)
    sound_off()
    display_text("PERIOD 04          ", 0, 40)
    fixed_noise(4)
    sound_off()
    display_text("PERIOD 08          ", 0, 40)
    fixed_noise(8)
    sound_off()
    display_text("PERIOD 16          ", 0, 40)
    fixed_noise(16)
    sound_off()
    display_text("PERIOD 31          ", 0, 40)
    fixed_noise(31)
    sound_off()
    display_text("SWEEP 01 TO 31     ", 0, 40)
    set_noise_period(1)
    wait_n_irqs(30)
    sound_on()
    noise_step = 1
    while noise_step <= 31:
        set_noise_period(noise_step)
        wait_n_irqs(10)
        noise_step += 1
    done
    sound_off()
    display_text("SWEEP 31 TO 01     ", 0, 40)
    set_noise_period(31)
    wait_n_irqs(30)
    sound_on()
    noise_step = 31
    while noise_step > 0:
        set_noise_period(noise_step)
        wait_n_irqs(10)
        noise_step -= 1
    done
    sound_off()
    display_text("REPEATING          ", 0, 40)
    wait_n_irqs(90)
done
