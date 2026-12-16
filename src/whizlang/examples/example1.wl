; Example WhizLang source file

const u8 max_health = 100

d player = [
    s name = "Player1"
    u8 score = 0
    u8 x_pos = 0
    u8 y_pos = 0
    u8 cur_health
] ; this comment should get ignored by the lexer
;(this comment should also be ignored by the lexer)

;( and so
    should
    this
    one ) player[x_pos] += 50 ; but the code should not be ignored.

f main():
    player[cur_health] = max_health
    while player[cur_health] > 0:
        player[score] += 10
        player[cur_health] -= 1
    done
endf

main()
