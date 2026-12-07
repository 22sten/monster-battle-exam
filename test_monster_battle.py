"""monster_battle.py の自動テスト

実行方法:
    python -m unittest -v
"""

import contextlib
import io
import random
import unittest

import monster_battle as mb


class FixedRng:
    """乱数を固定するテスト用の代用品。uniform は常に1.0、random は指定値を返す。"""

    def __init__(self, value=0.5):
        self.value = value

    def uniform(self, a, b):
        return 1.0

    def random(self):
        return self.value

    def choice(self, seq):
        return seq[0]


NO_CRIT = FixedRng(0.5)   # 0.5 >= クリティカル率なのでクリティカルなし
CRIT = FixedRng(0.0)      # 0.0 < クリティカル率なのでクリティカル


def quiet(func, *args, **kwargs):
    """画面出力を捨てて関数を呼ぶ。出力した文字列も返す。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = func(*args, **kwargs)
    return result, buf.getvalue()


def setup_pair(name_p, name_c, distance=None, p_pos=None):
    """プレイヤーとCPUを並べる。distance/p_pos を指定すると位置を変える。"""
    p, c = mb.Monster(name_p, "あなた"), mb.Monster(name_c, "CPU")
    mb.place_fighters(p, c)
    if p_pos is not None:
        p.pos = p_pos
    if distance is not None:
        c.pos = p.pos + distance
    return p, c


class TestDamage(unittest.TestCase):
    def test_basic_damage(self):
        talon, ahri = setup_pair("タロン", "アーリ")
        # 33 - 14/2 = 26
        self.assertEqual(mb.calc_damage(talon, ahri, "attack", NO_CRIT), (26, False))

    def test_defend_halves_damage(self):
        talon, ahri = setup_pair("タロン", "アーリ")
        ahri.defending = True
        self.assertEqual(mb.calc_damage(talon, ahri, "attack", NO_CRIT)[0], 13)

    def test_critical_uses_each_multiplier(self):
        talon, ahri = setup_pair("タロン", "アーリ")
        self.assertEqual(mb.calc_damage(talon, ahri, "attack", CRIT), (39, True))   # 26 × 1.5
        yasuo = mb.Monster("ヤスオ", "あなた")
        # (26 - 7) × 2.5 = 47.5 → 48
        self.assertEqual(mb.calc_damage(yasuo, ahri, "attack", CRIT)[0], round(19 * 2.5))

    def test_special_uses_each_multiplier(self):
        ahri, gp = setup_pair("アーリ", "ガングプランク")
        # (21 - 6/2) × 1.3 = 23.4 → 23
        self.assertEqual(mb.calc_damage(ahri, gp, "special", NO_CRIT)[0], 23)

    def test_minimum_damage_is_one(self):
        talon, ahri = setup_pair("タロン", "アーリ")
        ahri.df = 1000
        self.assertEqual(mb.calc_damage(talon, ahri, "attack", NO_CRIT)[0], 1)


class TestOrderAndField(unittest.TestCase):
    def test_faster_acts_first(self):
        talon, kassadin = setup_pair("タロン", "カサンテ")
        self.assertEqual(mb.turn_order(kassadin, talon, NO_CRIT), (talon, kassadin))

    def test_same_speed_uses_random(self):
        ahri, xin = setup_pair("アーリ", "シン・ジャオ")
        self.assertEqual(mb.turn_order(ahri, xin, FixedRng(0.1)), (ahri, xin))
        self.assertEqual(mb.turn_order(ahri, xin, FixedRng(0.9)), (xin, ahri))

    def test_start_position(self):
        p, c = setup_pair("アーリ", "タロン")
        self.assertEqual(mb.distance(p, c), mb.START_DISTANCE)
        self.assertEqual(mb.wall_space(p), mb.BACK_SPACE)
        self.assertEqual(mb.wall_space(c), mb.BACK_SPACE)

    def test_short_range_moves_two_but_stops_at_one(self):
        ahri, talon = setup_pair("アーリ", "タロン")             # 距離3
        quiet(mb.approach, talon, ahri)
        self.assertEqual(mb.distance(ahri, talon), 1)           # 3 → 1
        quiet(mb.approach, talon, ahri)
        self.assertEqual(mb.distance(ahri, talon), 1)           # 1より近づけない

    def test_long_range_moves_one(self):
        ahri, talon = setup_pair("アーリ", "タロン")
        quiet(mb.approach, ahri, talon)
        self.assertEqual(mb.distance(ahri, talon), 2)

    def test_retreat_stops_at_wall(self):
        ahri, kassadin = setup_pair("アーリ", "カサンテ", distance=1, p_pos=0)
        self.assertEqual(mb.wall_space(ahri), 0)
        self.assertEqual(mb.retreat_steps(ahri, kassadin), 0)
        _, out = quiet(mb.retreat, ahri, kassadin)
        self.assertIn("壁に阻まれた", out)
        self.assertEqual(mb.distance(ahri, kassadin), 1)

    def test_retreat_stops_at_max_distance(self):
        p, c = setup_pair("タロン", "ヤスオ", distance=2, p_pos=3)
        quiet(mb.retreat, p, c)                                  # 2マス動けるが最大距離3まで
        self.assertEqual(mb.distance(p, c), mb.MAX_DISTANCE)


class TestTurn(unittest.TestCase):
    def test_faster_retreat_makes_attack_miss(self):
        ahri, kassadin = setup_pair("アーリ", "カサンテ", distance=1)
        quiet(mb.play_turn, ahri, kassadin, "retreat", "attack", NO_CRIT)
        self.assertEqual(ahri.hp, ahri.max_hp)                   # 先に下がられて空振り
        self.assertEqual(mb.distance(ahri, kassadin), 2)

    def test_cornered_long_range_cannot_escape(self):
        ahri, kassadin = setup_pair("アーリ", "カサンテ", distance=1, p_pos=0)
        quiet(mb.play_turn, ahri, kassadin, "retreat", "attack", NO_CRIT)
        self.assertLess(ahri.hp, ahri.max_hp)                    # 壁際なので攻撃が当たる

    def test_special_cooldown_cycle(self):
        talon, kassadin = setup_pair("タロン", "カサンテ", distance=1)
        quiet(mb.play_turn, talon, kassadin, "special", "defend", NO_CRIT)
        usable = []
        for _ in range(4):
            usable.append(talon.can_use_special())
            quiet(mb.play_turn, talon, kassadin, "defend", "defend", NO_CRIT)
        self.assertEqual(usable, [False, False, False, True])    # 3ターン使えない

    def test_missed_special_still_uses_cooldown(self):
        ahri, talon = setup_pair("アーリ", "タロン", distance=2)
        quiet(mb.play_turn, ahri, talon, "special", "retreat", NO_CRIT)   # タロンが先に下がる
        self.assertEqual(talon.hp, talon.max_hp)
        self.assertFalse(ahri.can_use_special())

    def test_defeated_second_actor_does_not_act(self):
        talon, kassadin = setup_pair("タロン", "カサンテ", distance=1)
        kassadin.hp = 1
        quiet(mb.play_turn, talon, kassadin, "attack", "attack", NO_CRIT)
        self.assertFalse(kassadin.is_alive())
        self.assertEqual(talon.hp, talon.max_hp)


class TestBarrel(unittest.TestCase):
    def test_barrel_explodes_end_of_next_turn(self):
        gp, xin = setup_pair("ガングプランク", "シン・ジャオ", distance=2)
        quiet(mb.play_turn, gp, xin, "special", "defend", NO_CRIT)
        self.assertEqual(xin.hp, xin.max_hp)                     # 置いたターンは爆発しない
        self.assertEqual(gp.barrel, 0)
        _, out = quiet(mb.play_turn, gp, xin, "defend", "defend", NO_CRIT)
        self.assertIn("樽が爆発した", out)
        self.assertLess(xin.hp, xin.max_hp)                      # 距離2なので命中
        self.assertIsNone(gp.barrel)

    def test_barrel_can_be_escaped(self):
        gp, talon = setup_pair("ガングプランク", "タロン", distance=1)
        quiet(mb.play_turn, gp, talon, "special", "defend", NO_CRIT)
        _, out = quiet(mb.play_turn, gp, talon, "defend", "retreat", NO_CRIT)
        self.assertEqual(mb.distance(gp, talon), 3)
        self.assertIn("範囲外に逃れた", out)
        self.assertEqual(talon.hp, talon.max_hp)

    def test_barrel_cycle_is_four_turns(self):
        gp, kassadin = setup_pair("ガングプランク", "カサンテ", distance=3)
        quiet(mb.play_turn, gp, kassadin, "special", "defend", NO_CRIT)
        usable = []
        for _ in range(4):
            usable.append(gp.can_use_special())
            quiet(mb.play_turn, gp, kassadin, "defend", "defend", NO_CRIT)
        self.assertEqual(usable, [False, False, False, True])

    def test_simultaneous_barrels_follow_speed_order(self):
        p, c = setup_pair("ガングプランク", "ガングプランク", distance=1)
        p.barrel = c.barrel = 0
        p.hp = c.hp = 1
        c.spd = p.spd + 1                                        # CPU側が速い
        quiet(mb.play_turn, p, c, "defend", "defend", NO_CRIT)
        self.assertTrue(c.is_alive())                            # 速いCPUの樽が先に爆発
        self.assertFalse(p.is_alive())


class TestDisplay(unittest.TestCase):
    def test_no_barrel_warning_after_battle(self):
        gp, talon = setup_pair("ガングプランク", "タロン")
        gp.barrel = 0
        _, during = quiet(mb.show_status, gp, talon)
        _, after = quiet(mb.show_status, gp, talon, show_barrel_warning=False)
        self.assertIn("爆発する", during)
        self.assertNotIn("爆発する", after)


class TestCpuPlay(unittest.TestCase):
    def test_cpu_battles_keep_valid_state(self):
        """CPU同士を全組み合わせで戦わせ、行動と状態が常に正しいことを確かめる。"""
        names = list(mb.MONSTERS)
        for a in names:
            for b in names:
                for seed in range(30):
                    rng = random.Random(seed)
                    p, c = mb.Monster(a, "あなた"), mb.Monster(b, "CPU")
                    mb.place_fighters(p, c)
                    for _ in range(200):
                        if not (p.is_alive() and c.is_alive()):
                            break
                        pa = mb.cpu_choose_action(p, c, rng)
                        ca = mb.cpu_choose_action(c, p, rng)
                        for me, opp, act in ((p, c, pa), (c, p, ca)):
                            if act == "approach":
                                self.assertGreater(mb.approach_steps(me, opp), 0)
                            if act == "retreat":
                                self.assertGreater(mb.retreat_steps(me, opp), 0)
                            if act == "special":
                                self.assertTrue(me.can_use_special())
                        quiet(mb.play_turn, p, c, pa, ca, rng)
                        self.assertTrue(mb.MIN_DISTANCE <= mb.distance(p, c) <= mb.MAX_DISTANCE)
                        for m in (p, c):
                            self.assertTrue(0 <= m.pos < mb.FIELD_SIZE)
                            self.assertTrue(0 <= m.hp <= m.max_hp)
                    self.assertFalse(p.is_alive() and c.is_alive(), f"{a} vs {b} が決着しない")


if __name__ == "__main__":
    unittest.main()
