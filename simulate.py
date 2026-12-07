"""バランス確認用シミュレーション

ゲーム本体(monster_battle.py)の関数をそのまま使い、CPU同士を総当たりで対戦させる。

使い方:
    python simulate.py            # 1組2000戦
    python simulate.py 6000       # 戦数を指定
    python simulate.py 2000 3     # 背後の空きマス数(BACK_SPACE)を変えて試す
"""

import contextlib
import io
import random
import sys

import monster_battle as mb

SEED_BASE = 10**6


def fight(name_a, name_b, seed, a_strategy=None):
    """1戦して (Aが勝ったか, ターン数, Bの攻撃が当たった回数) を返す。

    Aは左側(プレイヤーの位置)、Bは右側に置く。
    a_strategy を渡すと、A側はCPUのAIの代わりにその関数で行動を選ぶ。
    """
    rng = random.Random(seed)
    a, b = mb.Monster(name_a, "A"), mb.Monster(name_b, "B")
    mb.place_fighters(a, b)
    turns, b_hits = 0, 0
    with contextlib.redirect_stdout(io.StringIO()):
        while a.is_alive() and b.is_alive():
            turns += 1
            if a_strategy:
                a_action = a_strategy(a, b)
            else:
                a_action = mb.cpu_choose_action(a, b, rng)
            b_action = mb.cpu_choose_action(b, a, rng)
            hp_before = a.hp
            mb.play_turn(a, b, a_action, b_action, rng)
            b_hits += a.hp < hp_before
    return a.is_alive(), turns, b_hits


def kite_strategy(me, opponent):
    """射程の長さを活かして「届く距離で攻撃、張り付かれたら下がる」を繰り返す戦法。"""
    d = mb.distance(me, opponent)
    if d == 1 and opponent.reach < me.reach and mb.retreat_steps(me, opponent) > 0:
        return "retreat"
    if d > me.reach:
        return "approach"
    return "special" if me.can_use_special() else "attack"


def round_robin(games):
    names = list(mb.MONSTERS)
    win = {}
    for a in names:
        for b in names:
            results = [fight(a, b, SEED_BASE + s) for s in range(games)]
            win[(a, b)] = sum(r[0] for r in results) / games * 100
    overall = {a: sum(win[(a, b)] for b in names if b != a) / (len(names) - 1) for a in names}
    return names, win, overall


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    if len(sys.argv) > 2:
        mb.BACK_SPACE = int(sys.argv[2])
        mb.FIELD_SIZE = mb.BACK_SPACE * 2 + mb.START_DISTANCE + 1
    names, win, overall = round_robin(games)

    print(f"CPU同士の総当たり(1組{games}戦・背後の空き{mb.BACK_SPACE}マス)  行のキャラから見た勝率")
    print(" " * 8 + "".join(f"{n[:3]:>6}" for n in names) + "    総合")
    for a in names:
        row = "".join(f"{'-' if a == b else f'{win[(a, b)]:.0f}':>6}" for b in names)
        print(f"{a[:3]:<6}{row}{overall[a]:7.1f}%")

    print("\n射程の長いキャラが「攻撃→張り付かれたら下がる」を繰り返した場合(対CPU)")
    for a in names:
        for b in names:
            if mb.MONSTERS[a]["range"] == "大" and mb.MONSTERS[b]["range"] == "小":
                rs = [fight(a, b, SEED_BASE + s, kite_strategy) for s in range(games)]
                rate = sum(r[0] for r in rs) / games * 100
                hits = sum(r[2] for r in rs) / games
                print(f"  {a} vs {b}: 勝率 {rate:.0f}%  相手の攻撃が当たった回数 平均{hits:.1f}")


if __name__ == "__main__":
    main()
