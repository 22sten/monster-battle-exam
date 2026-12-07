"""モンスターバトル(CLI版)

プレイヤー対CPUの1対1ターン制バトル。
仕様は README.md を参照。
"""

import random
import unicodedata

# ===== パラメータ =====
MONSTERS = {
    "リザードマン": {"type": "バランス型", "hp": 100, "atk": 22, "df": 14, "spd": 16},
    "ドラゴン": {"type": "パワー型", "hp": 90, "atk": 30, "df": 8, "spd": 12},
    "ゴーレム": {"type": "守備型", "hp": 130, "atk": 16, "df": 22, "spd": 6},
}

RANDOM_RANGE = (0.8, 1.2)   # ダメージのぶれ
CRITICAL_RATE = 0.10        # クリティカル発生率
CRITICAL_MULTIPLIER = 1.5
SPECIAL_MULTIPLIER = 1.8    # 必殺技の倍率
SPECIAL_COOLDOWN = 3        # 必殺技を使った後に使えないターン数
DEFEND_MULTIPLIER = 0.5     # 防御時の被ダメージ倍率
HP_BAR_LENGTH = 20

ACTIONS = {"1": "attack", "2": "defend", "3": "special"}
ACTION_NAMES = {"attack": "通常攻撃", "defend": "防御", "special": "必殺技"}


class Monster:
    def __init__(self, name, owner):
        stats = MONSTERS[name]
        self.name = name
        self.owner = owner
        self.type = stats["type"]
        self.max_hp = stats["hp"]
        self.hp = stats["hp"]
        self.atk = stats["atk"]
        self.df = stats["df"]
        self.spd = stats["spd"]
        self.cooldown = 0
        self.defending = False

    @property
    def label(self):
        return f"{self.owner}の{self.name}"

    def is_alive(self):
        return self.hp > 0

    def can_use_special(self):
        return self.cooldown == 0

    def take_damage(self, amount):
        self.hp = max(0, self.hp - amount)


def hp_bar(monster):
    filled = round(HP_BAR_LENGTH * monster.hp / monster.max_hp)
    if monster.hp > 0:
        filled = max(1, filled)  # 生きている間は最低1マス表示
    return "■" * filled + "□" * (HP_BAR_LENGTH - filled)


def calc_damage(attacker, defender, action, rng):
    """ダメージ量とクリティカルの有無を返す。"""
    base = max(1, attacker.atk - defender.df / 2)
    if action == "special":
        base *= SPECIAL_MULTIPLIER
    base *= rng.uniform(*RANDOM_RANGE)
    critical = rng.random() < CRITICAL_RATE
    if critical:
        base *= CRITICAL_MULTIPLIER
    if defender.defending:
        base *= DEFEND_MULTIPLIER
    return max(1, round(base)), critical


def turn_order(a, b, rng):
    """素早さが高いほうが先攻。同じならランダム。"""
    if a.spd != b.spd:
        return (a, b) if a.spd > b.spd else (b, a)
    return (a, b) if rng.random() < 0.5 else (b, a)


def cpu_choose_action(cpu, rng):
    """CPUの行動選択(簡易AI)。"""
    if cpu.can_use_special() and rng.random() < 0.3:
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
        print(f"  {i}. {name}({s['type']}) "
              f"HP:{s['hp']} 攻撃:{s['atk']} 防御:{s['df']} 素早さ:{s['spd']}")
    choice = ask_choice("番号 > ", [str(i) for i in range(1, len(names) + 1)])
    return names[int(choice) - 1]


def player_choose_action(player):
    print("\n行動を選んでください。")
    print("  1. 通常攻撃")
    print("  2. 防御(このターンの被ダメージ半減)")
    if player.can_use_special():
        print("  3. 必殺技(攻撃の1.8倍)")
        valid = ["1", "2", "3"]
    else:
        print(f"  3. 必殺技(あと{player.cooldown}ターン使用不可)")
        valid = ["1", "2"]
    return ACTIONS[ask_choice("番号 > ", valid)]


def display_width(text):
    """全角文字を幅2として文字列の表示幅を数える。"""
    return sum(2 if unicodedata.east_asian_width(ch) in "FWA" else 1 for ch in text)


def pad(text, width):
    return text + " " * max(0, width - display_width(text))


def show_status(player, cpu):
    print()
    width = max(display_width(m.label) for m in (player, cpu))
    for m in (player, cpu):
        print(f"  {pad(m.label, width)}  HP {m.hp:>3}/{m.max_hp:<3} [{hp_bar(m)}]")


def execute_action(actor, target, action, rng):
    if action == "defend":
        return  # 防御はターン開始時に処理済み
    if action == "special":
        print(f"{actor.label}の必殺技!")
        actor.cooldown = SPECIAL_COOLDOWN + 1  # このターン終了時に1減る
    else:
        print(f"{actor.label}の攻撃!")
    damage, critical = calc_damage(actor, target, action, rng)
    if critical:
        print("  クリティカルヒット!")
    if target.defending:
        print(f"  {target.label}は防御している!")
    target.take_damage(damage)
    print(f"  {target.label}に {damage} のダメージ!")


def play_turn(player, cpu, player_action, cpu_action, rng):
    actions = {player: player_action, cpu: cpu_action}

    # 防御は素早さに関係なくターンの最初に効果を発揮する
    for m in (player, cpu):
        m.defending = actions[m] == "defend"
        if m.defending:
            print(f"{m.label}は身を守っている。")

    first, second = turn_order(player, cpu, rng)
    for actor, target in ((first, second), (second, first)):
        if not actor.is_alive():
            break
        execute_action(actor, target, actions[actor], rng)
        if not target.is_alive():
            break

    for m in (player, cpu):
        m.defending = False
        if m.cooldown > 0:
            m.cooldown -= 1


def battle(rng):
    player = Monster(choose_monster(), "あなた")
    cpu = Monster(rng.choice(list(MONSTERS)), "CPU")
    print(f"\n{player.label} VS {cpu.label}({cpu.type})")
    print("バトル開始!")

    turn = 1
    while player.is_alive() and cpu.is_alive():
        print(f"\n===== ターン {turn} =====")
        show_status(player, cpu)
        player_action = player_choose_action(player)
        cpu_action = cpu_choose_action(cpu, rng)
        print()
        play_turn(player, cpu, player_action, cpu_action, rng)
        turn += 1

    show_status(player, cpu)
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
