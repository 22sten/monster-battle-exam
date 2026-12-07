"""モンスターバトル(CLI版)

プレイヤー対CPUの1対1ターン制バトル。
仕様は README.md を参照。
"""

import random
import unicodedata

# ===== パラメータ =====
# range: 射程タイプ(大/小)  special: "barrel" は樽を置く必殺技
# special_mult / crit_mult を省略したキャラは共通の倍率を使う
MONSTERS = {
    "アーリ": {"type": "バランス型", "range": "大", "hp": 101, "atk": 21, "df": 14, "spd": 16,
             "special_mult": 1.3},
    "ヤスオ": {"type": "パワー型", "range": "小", "hp": 84, "atk": 26, "df": 7, "spd": 18,
             "crit_mult": 2.5},
    "カサンテ": {"type": "守備型", "range": "小", "hp": 136, "atk": 16, "df": 23, "spd": 6},
    "ガングプランク": {"type": "パワー型", "range": "小", "hp": 86, "atk": 32, "df": 6, "spd": 15,
                "special": "barrel", "special_mult": 2.5},
    "タロン": {"type": "アサシン型", "range": "小", "hp": 64, "atk": 33, "df": 5, "spd": 30},
    "シン・ジャオ": {"type": "バランス型", "range": "小", "hp": 105, "atk": 21, "df": 16, "spd": 16},
}

# 射程タイプごとの「攻撃が届く距離」と「1回の移動で動ける距離」
RANGE_TYPES = {
    "大": {"reach": 2, "move": 1},
    "小": {"reach": 1, "move": 2},
}
MIN_DISTANCE = 1
MAX_DISTANCE = 3
START_DISTANCE = 3

BARREL_REACH = 2            # 樽の爆発が届く距離
BARREL_DELAY = 1            # 置いた次のターンの終わりに爆発

RANDOM_RANGE = (0.8, 1.2)   # ダメージのぶれ
CRITICAL_RATE = 0.10        # クリティカル発生率
CRITICAL_MULTIPLIER = 1.5   # 共通のクリティカル倍率
SPECIAL_MULTIPLIER = 1.8    # 共通の必殺技倍率
SPECIAL_COOLDOWN = 3        # 必殺技を使った後に使えないターン数
DEFEND_MULTIPLIER = 0.5     # 防御時の被ダメージ倍率
HP_BAR_LENGTH = 20

ACTIONS = {"1": "attack", "2": "defend", "3": "special", "4": "approach", "5": "retreat"}


class Monster:
    def __init__(self, name, owner):
        stats = MONSTERS[name]
        self.name = name
        self.owner = owner
        self.type = stats["type"]
        self.range_type = stats["range"]
        self.reach = RANGE_TYPES[self.range_type]["reach"]
        self.move = RANGE_TYPES[self.range_type]["move"]
        self.max_hp = stats["hp"]
        self.hp = stats["hp"]
        self.atk = stats["atk"]
        self.df = stats["df"]
        self.spd = stats["spd"]
        self.special_kind = stats.get("special", "normal")
        self.special_mult = stats.get("special_mult", SPECIAL_MULTIPLIER)
        self.crit_mult = stats.get("crit_mult", CRITICAL_MULTIPLIER)
        self.cooldown = 0
        self.defending = False
        self.barrel = None  # 樽が爆発するまでの残りターン(置いていなければ None)

    @property
    def label(self):
        return f"{self.owner}の{self.name}"

    def is_alive(self):
        return self.hp > 0

    def can_use_special(self):
        return self.cooldown == 0 and self.barrel is None

    def take_damage(self, amount):
        self.hp = max(0, self.hp - amount)


def can_approach(distance):
    return distance > MIN_DISTANCE


def can_retreat(distance):
    return distance < MAX_DISTANCE


def special_description(monster):
    if monster.special_kind == "barrel":
        return (f"樽を置く(次のターンの終わりに爆発・距離{BARREL_REACH}以内・"
                f"攻撃の{monster.special_mult}倍)")
    return f"攻撃の{monster.special_mult}倍"


def features(stats):
    """キャラ選択画面に出す特徴の一覧。"""
    notes = []
    if stats.get("special") == "barrel":
        notes.append("必殺技:樽")
    elif "special_mult" in stats:
        notes.append(f"必殺技{stats['special_mult']}倍")
    if "crit_mult" in stats:
        notes.append(f"クリティカル{stats['crit_mult']}倍")
    return f" [{' / '.join(notes)}]" if notes else ""


def hp_bar(monster):
    filled = round(HP_BAR_LENGTH * monster.hp / monster.max_hp)
    if monster.hp > 0:
        filled = max(1, filled)  # 生きている間は最低1マス表示
    return "■" * filled + "□" * (HP_BAR_LENGTH - filled)


def calc_damage(attacker, defender, action, rng):
    """ダメージ量とクリティカルの有無を返す。"""
    base = max(1, attacker.atk - defender.df / 2)
    if action == "special":
        base *= attacker.special_mult
    base *= rng.uniform(*RANDOM_RANGE)
    critical = rng.random() < CRITICAL_RATE
    if critical:
        base *= attacker.crit_mult
    if defender.defending:
        base *= DEFEND_MULTIPLIER
    return max(1, round(base)), critical


def turn_order(a, b, rng):
    """素早さが高いほうが先攻。同じならランダム。"""
    if a.spd != b.spd:
        return (a, b) if a.spd > b.spd else (b, a)
    return (a, b) if rng.random() < 0.5 else (b, a)


def cpu_choose_action(cpu, opponent, distance, rng):
    """CPUの行動選択(簡易AI)。"""
    # 相手の樽がこのターンの終わりに爆発する: 逃げ切れるなら下がる、無理なら防御
    if opponent.barrel == 0 and distance <= BARREL_REACH:
        if distance + cpu.move > BARREL_REACH and rng.random() < 0.5:
            return "retreat"
        if distance + cpu.move <= BARREL_REACH and rng.random() < 0.4:
            return "defend"
    # 樽は距離に関係なく置ける
    if cpu.special_kind == "barrel" and cpu.can_use_special() and rng.random() < 0.3:
        return "special"
    if distance > cpu.reach:
        return "approach" if rng.random() < 0.9 else "defend"
    # 大射程は小射程に張り付かれたら距離を取ることがある
    if cpu.reach == 2 and opponent.reach == 1 and distance == 1 and rng.random() < 0.4:
        return "retreat"
    if cpu.reach == 1 and rng.random() < 0.05:
        return "retreat"
    if cpu.special_kind != "barrel" and cpu.can_use_special() and rng.random() < 0.3:
        return "special"
    if cpu.hp <= cpu.max_hp * 0.3 and rng.random() < 0.3:
        return "defend"
    return "attack"


def ask_choice(prompt, valid):
    """有効な入力が得られるまで繰り返し尋ねる。"""
    while True:
        answer = input(prompt).strip()
        if answer in valid:
            return answer
        print(f"  {' / '.join(valid)} のいずれかを入力してください。")


def choose_monster():
    names = list(MONSTERS)
    print("\nモンスターを選んでください。")
    for i, name in enumerate(names, 1):
        s = MONSTERS[name]
        print(f"  {i}. {name}({s['type']}・射程{s['range']}) "
              f"HP:{s['hp']} 攻撃:{s['atk']} 防御:{s['df']} 素早さ:{s['spd']}{features(s)}")
    choice = ask_choice("番号 > ", [str(i) for i in range(1, len(names) + 1)])
    return names[int(choice) - 1]


def player_choose_action(player, distance):
    out_of_reach = "(今は届かない)" if distance > player.reach else ""
    print(f"\n行動を選んでください。(距離 {distance} / あなたの射程 {player.reach})")
    print(f"  1. 通常攻撃{out_of_reach}")
    print("  2. 防御(このターンの被ダメージ半減)")
    valid = ["1", "2"]

    if player.barrel is not None:
        print("  3. 必殺技(樽の爆発待ち)")
    elif player.cooldown > 0:
        print(f"  3. 必殺技(あと{player.cooldown}ターン使用不可)")
    else:
        note = out_of_reach if player.special_kind != "barrel" else ""
        print(f"  3. 必殺技:{special_description(player)}{note}")
        valid.append("3")

    if can_approach(distance):
        print(f"  4. 詰める({player.move}マス)")
        valid.append("4")
    else:
        print("  4. 詰める(これ以上近づけない)")
    if can_retreat(distance):
        print(f"  5. 下がる({player.move}マス)")
        valid.append("5")
    else:
        print("  5. 下がる(これ以上離れられない)")

    return ACTIONS[ask_choice("番号 > ", valid)]


def display_width(text):
    """全角文字を幅2として文字列の表示幅を数える。"""
    return sum(2 if unicodedata.east_asian_width(ch) in "FWA" else 1 for ch in text)


def pad(text, width):
    return text + " " * max(0, width - display_width(text))


def show_status(player, cpu, distance):
    print()
    width = max(display_width(m.label) for m in (player, cpu))
    for m in (player, cpu):
        print(f"  {pad(m.label, width)}  HP {m.hp:>3}/{m.max_hp:<3} "
              f"[{hp_bar(m)}] 射程{m.range_type}")
    print(f"  距離 {distance}  あなた {'ー' * distance} CPU")
    for m in (player, cpu):
        if m.barrel == 0:
            print(f"  ※ {m.label}の樽が、このターンの終わりに爆発する!"
                  f"(距離{BARREL_REACH}以内なら巻き込まれる)")


def move(actor, distance, step):
    """距離を step だけ動かす(範囲外にははみ出さない)。"""
    new = min(MAX_DISTANCE, max(MIN_DISTANCE, distance + step))
    if new == distance:
        print(f"{actor.label}は動こうとしたが、これ以上動けない。")
    elif step < 0:
        print(f"{actor.label}は距離を詰めた!(距離 {distance} → {new})")
    else:
        print(f"{actor.label}は下がった!(距離 {distance} → {new})")
    return new


def execute_action(actor, target, action, distance, rng):
    """行動を処理し、処理後の距離を返す。"""
    if action == "defend":
        return distance  # 防御はターン開始時に処理済み
    if action == "approach":
        return move(actor, distance, -actor.move)
    if action == "retreat":
        return move(actor, distance, actor.move)
    if action == "special" and actor.special_kind == "barrel":
        actor.cooldown = SPECIAL_COOLDOWN + 1  # このターン終了時に1減る
        actor.barrel = BARREL_DELAY
        print(f"{actor.label}は樽を置いた! 次のターンの終わりに爆発する!")
        return distance

    if action == "special":
        print(f"{actor.label}の必殺技!")
        actor.cooldown = SPECIAL_COOLDOWN + 1  # このターン終了時に1減る
    else:
        print(f"{actor.label}の攻撃!")
    if distance > actor.reach:
        print("  しかし攻撃は届かなかった!")
        return distance
    hit(actor, target, action, rng)
    return distance


def hit(attacker, target, action, rng):
    damage, critical = calc_damage(attacker, target, action, rng)
    if critical:
        print("  クリティカルヒット!")
    if target.defending:
        print(f"  {target.label}は防御している!")
    target.take_damage(damage)
    print(f"  {target.label}に {damage} のダメージ!")


def explode_barrels(player, cpu, distance, rng):
    """ターンの終わりに樽の爆発を処理する(防御はまだ有効)。"""
    for owner, target in ((player, cpu), (cpu, player)):
        if owner.barrel is None or not owner.is_alive() or not target.is_alive():
            continue
        if owner.barrel > 0:
            owner.barrel -= 1
            continue
        owner.barrel = None
        print(f"{owner.label}の樽が爆発した!")
        if distance <= BARREL_REACH:
            hit(owner, target, "special", rng)
        else:
            print(f"  {target.label}は爆発の範囲外に逃れた!")


def play_turn(player, cpu, player_action, cpu_action, distance, rng):
    """1ターンを処理し、処理後の距離を返す。"""
    actions = {player: player_action, cpu: cpu_action}

    # 防御は素早さに関係なくターンの最初に効果を発揮する
    for m in (player, cpu):
        m.defending = actions[m] == "defend"
        if m.defending:
            print(f"{m.label}は身を守っている。")

    first, second = turn_order(player, cpu, rng)
    for actor, target in ((first, second), (second, first)):
        if not actor.is_alive() or not target.is_alive():
            break
        distance = execute_action(actor, target, actions[actor], distance, rng)

    explode_barrels(player, cpu, distance, rng)

    for m in (player, cpu):
        m.defending = False
        if m.cooldown > 0:
            m.cooldown -= 1
    return distance


def battle(rng):
    player = Monster(choose_monster(), "あなた")
    cpu = Monster(rng.choice(list(MONSTERS)), "CPU")
    distance = START_DISTANCE
    print(f"\n{player.label} VS {cpu.label}({cpu.type}・射程{cpu.range_type})")
    print(f"距離 {distance} からバトル開始!")

    turn = 1
    while player.is_alive() and cpu.is_alive():
        print(f"\n===== ターン {turn} =====")
        show_status(player, cpu, distance)
        player_action = player_choose_action(player, distance)
        cpu_action = cpu_choose_action(cpu, player, distance, rng)
        print()
        distance = play_turn(player, cpu, player_action, cpu_action, distance, rng)
        turn += 1

    show_status(player, cpu, distance)
    print()
    if player.is_alive():
        print(f"{cpu.label}は倒れた! あなたの勝ち!")
    else:
        print(f"{player.label}は倒れた… あなたの負け…")


def main():
    rng = random.Random()
    print("=" * 30)
    print("    モンスターバトル")
    print("=" * 30)
    while True:
        battle(rng)
        print("\n1. もう一度遊ぶ  2. 終了")
        if ask_choice("番号 > ", ["1", "2"]) == "2":
            print("遊んでくれてありがとう!")
            break


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nゲームを終了します。")
