; Example WhizLang source file

const u8 max_health = 100

str player_name = "Player1"
u8 player_score = 0
u8 player_x_pos = 0
u8 player_y_pos = 0
u8 player_cur_health ; this comment should get ignored by the lexer
;(this comment should also be ignored by the lexer)

;( and so
    should
    this
    one ) player_x_pos += 50 ; but the code should not be ignored.

f main():
    player_cur_health = max_health
    while player_cur_health > 0:
        player_score += 10
        player_cur_health -= 1
    done
endf

main()
