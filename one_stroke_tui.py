#!/usr/bin/env python3
"""一筆書き TUI 版 (web-sandbox/dist/one-stroke の移植)

ランダムウォークで作った道を、スタート(@@)から全マス([])を通ってゴール(ex)まで一筆で辿る。

操作:
  h/j/k/l, 矢印キー : 移動
  u                 : 1 手戻す
  r                 : 最初からやり直す
  n                 : 新しい問題
  q / Esc / Ctrl+C  : 終了
"""
import curses
import os
import random

COLS = 20
ROWS = 10

OFF, UNDRAWN, DRAWN, CURRENT, GOAL = 0, 1, 2, 3, 9

CELL = {CURRENT: "@@", DRAWN: "..", UNDRAWN: "[]", GOAL: "ex"}

MOVES = {
    ord("h"): (-1, 0), curses.KEY_LEFT: (-1, 0),
    ord("l"): (1, 0), curses.KEY_RIGHT: (1, 0),
    ord("j"): (0, 1), curses.KEY_DOWN: (0, 1),
    ord("k"): (0, -1), curses.KEY_UP: (0, -1),
}


class OneStroke:
    def __init__(self):
        self.new_puzzle()

    def new_puzzle(self):
        self.board = [[OFF] * COLS for _ in range(ROWS)]
        self.start = (random.randrange(COLS), random.randrange(ROWS))
        x, y = self.start
        self.board[y][x] = CURRENT
        # 行けるマスがなくなるまでランダムウォークし、止まった所をゴールにする
        while True:
            dirs = [
                (dx, dy) for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1))
                if 0 <= x + dx < COLS and 0 <= y + dy < ROWS
                and self.board[y + dy][x + dx] == OFF
            ]
            if not dirs:
                break
            dx, dy = random.choice(dirs)
            x, y = x + dx, y + dy
            self.board[y][x] = UNDRAWN
        self.board[y][x] = GOAL
        self.goal = (x, y)
        self.restart()

    def restart(self):
        for y, row in enumerate(self.board):
            for x, v in enumerate(row):
                if v in (CURRENT, DRAWN):
                    row[x] = UNDRAWN
        self.undrawns = {
            (x, y) for y, row in enumerate(self.board)
            for x, v in enumerate(row) if v == UNDRAWN
        }
        self.current = self.start
        self.history = []
        self._set(self.current, CURRENT)
        self.undrawns.discard(self.current)

    def _set(self, pos, val):
        self.board[pos[1]][pos[0]] = val

    def is_goal(self, pos):
        return not self.undrawns and pos == self.goal

    def move(self, dx, dy):
        """移動できたら True。ゴールに着いたかは cleared で判定する。"""
        nxt = (self.current[0] + dx, self.current[1] + dy)
        if nxt not in self.undrawns and not self.is_goal(nxt):
            return False
        self._set(self.current, DRAWN)
        self.history.append(self.current)
        self.current = nxt
        self.undrawns.discard(nxt)
        self._set(nxt, CURRENT)
        return True

    @property
    def cleared(self):
        return self.current == self.goal

    def undo(self):
        # ブラウザ版は履歴が空のときにスタート地点を未通過扱いにしてしまうので、何もしない
        if not self.history:
            return
        self._set(self.current, UNDRAWN)
        self.undrawns.add(self.current)
        self.current = self.history.pop()
        self._set(self.current, CURRENT)

    @property
    def total(self):
        return sum(v in (UNDRAWN, DRAWN, CURRENT) for row in self.board for v in row)


def draw(scr, g, message=None):
    scr.erase()
    h, w = scr.getmaxyx()
    bw, bh = COLS * 2 + 2, ROWS + 2  # 枠込みの盤面サイズ
    if h < bh + 3 or w < bw:
        scr.addnstr(0, 0, f"端末が小さすぎます ({bw}x{bh + 3} 以上必要)", w - 1)
        scr.refresh()
        return

    ox, oy = (w - bw) // 2, max(0, (h - bh - 3) // 2)

    def put(y, x, text, attr=0):
        try:
            scr.addstr(y, x, text, attr)
        except curses.error:
            pass  # 右下隅への書き込みは例外になるので無視

    done = g.total - len(g.undrawns)
    put(oy, ox, f"一筆書き  {done}/{g.total} マス", curses.A_BOLD)

    by = oy + 1
    put(by, ox, "┌" + "─" * (COLS * 2) + "┐")
    for y, row in enumerate(g.board):
        put(by + 1 + y, ox, "│")
        put(by + 1 + y, ox + bw - 1, "│")
        for x, v in enumerate(row):
            if v != OFF:
                attr = curses.color_pair(v)
                if v in (CURRENT, GOAL):
                    attr |= curses.A_BOLD
                put(by + 1 + y, ox + 1 + x * 2, CELL[v], attr)
    put(by + bh - 1, ox, "└" + "─" * (COLS * 2) + "┘")

    help_ = "hjkl/矢印:移動  u:戻す  r:やり直し  n:新しい問題  q:終了"
    put(by + bh, ox, help_[: max(0, w - ox - 1)], curses.A_DIM)

    if message:
        text = f"  {message}  "
        put(by + bh // 2, ox + (bw - len(text)) // 2, text, curses.A_REVERSE | curses.A_BOLD)
    scr.refresh()


def main(scr):
    curses.curs_set(0)
    curses.use_default_colors()
    curses.init_pair(CURRENT, curses.COLOR_YELLOW, -1)
    curses.init_pair(DRAWN, curses.COLOR_BLUE, -1)
    curses.init_pair(UNDRAWN, -1, -1)
    curses.init_pair(GOAL, curses.COLOR_RED, -1)
    scr.keypad(True)

    g = OneStroke()
    while True:
        draw(scr, g)
        try:
            k = scr.getch()
        except KeyboardInterrupt:
            return
        if k in (ord("q"), 27, 3):
            return
        if k in MOVES:
            if g.move(*MOVES[k]) and g.cleared:
                draw(scr, g, "Goal!  何かキーを押すと次の問題")
                while scr.getch() == curses.KEY_RESIZE:
                    draw(scr, g, "Goal!  何かキーを押すと次の問題")
                g.new_puzzle()
        elif k == ord("u"):
            g.undo()
        elif k == ord("r"):
            g.restart()
        elif k == ord("n"):
            g.new_puzzle()


if __name__ == "__main__":
    os.environ.setdefault("ESCDELAY", "25")  # Esc の反応を速くする
    curses.wrapper(main)
