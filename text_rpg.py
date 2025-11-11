#!/usr/bin/env python3
"""
Full text-RPG with:
- Grid world map, exploration, shops, dungeons
- Random encounters (light)
- Search with stat-scaling + rare items
- Skill tree, leveling, class specialization (cheaper skills)
- Dragon befriend (65% success) -> forced battle on fail
- Defend option in combat (improved by Guard Stance)
"""

import random
import sys
import textwrap

# -------------------------
# SETTINGS
# -------------------------
ENCOUNTER_RATE = 0.20     # light encounters on movement
NPC_MEET_RATE = 0.18
ITEM_FIND_RATE = 0.12
DUNGEON_BASE_REWARD = (5, 25)

# -------------------------
# Helpers
# -------------------------
def prompt(msg="> "):
    try:
        return input(msg).strip()
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye.")
        sys.exit()

def wrap(s):
    print(textwrap.fill(s, width=78))

# -------------------------
# Character & Enemy classes
# -------------------------
class Character:
    def __init__(self, name, role, strength, agility, magic, max_hp, inventory=None):
        self.name = name
        self.role = role
        self.strength = strength
        self.agility = agility
        self.magic = magic
        self.max_hp = max_hp
        self.hp = max_hp
        self.inventory = inventory or []
        self.defending = False

        # progression
        self.level = 1
        self.xp = 0
        self.skill_points = 0

        # skill tree levels (all start 0)
        self.skills = {
            # Offense
            "power_strike": 0,    # +strength per level
            "precise_blows": 0,   # crit chance %
            "executioner": 0,     # damage bonus vs low-HP enemies

            # Defense
            "fortified_body": 0,  # +maxHP
            "guard_stance": 0,    # better defend reduction
            "last_stand": 0,      # temporary buff when low HP

            # Utility / Exploration
            "keen_eye": 0,        # +search item find chance
            "silent_step": 0,     # reduce encounter chance on move
            "treasure_sense": 0,  # increased rare item find chance
        }

        self._low_hp_buff_active = False

    def is_alive(self):
        return self.hp > 0

    # Attack power includes power_strike
    def attack_power(self):
        bonus = 2 * self.skills["power_strike"]
        base = self.strength + random.randint(1, 4)
        return int(base + bonus)

    # Magic power unaffected by these offensive skills, but could be extended
    def magic_power(self):
        base = self.magic + random.randint(1, 6)
        return int(base)

    def take_damage(self, damage):
        # Quick evasion from precise_blows is NOT implemented; only crits use precise_blows
        # Apply defend reduction
        if self.defending:
            # guard_stance increases reduction: base 0.5 -> 0.7 per level of guard_stance (capped)
            if self.skills["guard_stance"] > 0:
                reduction = 0.7 + 0.05 * (self.skills["guard_stance"] - 1)
                reduction = min(reduction, 0.85)
            else:
                reduction = 0.5
            damage = int(damage * (1 - reduction))
            print("You brace and reduce the incoming damage.")
            self.defending = False

        # apply damage
        self.hp -= damage
        if self.hp < 0:
            self.hp = 0

        # last_stand: apply on falling below 25% max HP
        if self.skills["last_stand"] > 0:
            threshold = 0.25 * self.max_hp
            if self.hp > 0 and self.hp <= threshold and not self._low_hp_buff_active:
                # apply temporary buff
                self._low_hp_buff_active = True
                # bonuses scale with skill level
                self.strength += 3 * self.skills["last_stand"]
                self.agility += 3 * self.skills["last_stand"]
                wrap("Adrenal surge: Last Stand grants you a temporary burst of strength and agility!")
            # remove buff when healed above threshold
            if self._low_hp_buff_active and self.hp > threshold:
                self._low_hp_buff_active = False
                self.strength -= 3 * self.skills["last_stand"]
                self.agility -= 3 * self.skills["last_stand"]
        return damage

    def heal(self, amount):
        prev = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        # check if last_stand buff should be removed
        if self._low_hp_buff_active and self.hp > 0.25 * self.max_hp:
            self._low_hp_buff_active = False
            self.strength -= 3 * self.skills["last_stand"]
            self.agility -= 3 * self.skills["last_stand"]
        return self.hp - prev

    def gain_xp(self, amount):
        self.xp += amount
        leveled = False
        while self.xp >= xp_to_level(self.level):
            self.xp -= xp_to_level(self.level)
            self.level += 1
            self.skill_points += 1
            # modest stat growth on level up
            self.max_hp += 3 + 2 * self.skills["fortified_body"]  # fortified_body increases gains indirectly
            self.strength += 1
            self.magic += 1
            self.hp = self.max_hp
            leveled = True
            wrap(f"You've reached level {self.level}! You gain 1 Skill Point.")
        return leveled

class Enemy:
    def __init__(self, name, strength, agility, magic, max_hp, xp_reward=5, gold_reward=5):
        self.name = name
        self.strength = strength
        self.agility = agility
        self.magic = magic
        self.max_hp = max_hp
        self.hp = max_hp
        self.xp_reward = xp_reward
        self.gold_reward = gold_reward

    def is_alive(self):
        return self.hp > 0

    def attack_power(self):
        return self.strength + random.randint(1, 5)

# -------------------------
# XP formula
# -------------------------
def xp_to_level(level):
    return int(10 * (level ** 1.5))

# -------------------------
# Items & enemies
# -------------------------
ITEMS = {
    "Healing Herb": {"type": "heal", "value": 10, "price": 8},
    "Mana Crystal": {"type": "buff_magic", "value": 2, "price": 10},
    "Sharpened Arrow": {"type": "buff_strength", "value": 2, "price": 9},
    "Smoke Bomb": {"type": "buff_agility", "value": 3, "price": 12},
    "Gold Nugget": {"type": "gold", "value": 15, "price": 0},
    "Minor Potion": {"type": "heal", "value": 20, "price": 18},
    # rare
    "Elixir of Stars": {"type": "rare", "desc": "Huge HP boost"},
    "Dragonbone Shard": {"type": "rare", "desc": "Great strength boost"},
}

COMMON_ITEM_KEYS = [k for k,v in ITEMS.items() if v.get("type") not in ("rare","gold")]
RARE_ITEM_KEYS = ["Elixir of Stars", "Dragonbone Shard"]

REGION_ENEMIES = {
    "Haunted Forest": [
        lambda: Enemy("Forest Wraith", 5, 3, 2, 18, xp_reward=8, gold_reward=6),
        lambda: Enemy("Hollow Stag", 6, 4, 1, 20, xp_reward=9, gold_reward=7),
    ],
    "Bandit Lair": [
        lambda: Enemy("Bandit Scout", 4, 5, 1, 16, xp_reward=7, gold_reward=6),
        lambda: Enemy("Bandit Captain", 7, 5, 1, 22, xp_reward=14, gold_reward=12),
    ],
    "Dungeon": [
        lambda: Enemy("Cave Crawler", 4, 4, 0, 14, xp_reward=6, gold_reward=5),
        lambda: Enemy("Skeleton Guard", 6, 3, 1, 18, xp_reward=9, gold_reward=8),
        lambda: Enemy("Wicked Wisp", 3, 6, 3, 12, xp_reward=8, gold_reward=6),
    ],
}

# -------------------------
# Combat system (with skill effects)
# -------------------------
def combat(player, enemy):
    wrap(f"A {enemy.name} confronts you!")
    while player.is_alive() and enemy.is_alive():
        print(f"\n{player.name} - HP: {player.hp}/{player.max_hp} | {enemy.name} - HP: {enemy.hp}/{enemy.max_hp}")
        action = prompt("(A)ttack, (M)agic, (D)efend, (I)nventory, (R)un: ").lower().strip()
        if action == "":
            print("Choose an action.")
            continue

        # Player attack
        if action.startswith("a"):
            base = player.attack_power()
            # critical from precise_blows
            crit_chance = 5 * player.skills["precise_blows"]  # 5% per level
            crit = random.randint(1,100) <= crit_chance
            dmg = base * (2 if crit else 1)

            # executioner bonus: extra damage vs low-HP enemies
            if player.skills["executioner"] > 0:
                threshold = 0.30 * enemy.max_hp
                if enemy.hp <= threshold:
                    # each level gives +15% damage vs low HP
                    dmg = int(dmg * (1 + 0.15 * player.skills["executioner"]))
                    if player.skills["executioner"] == 1:
                        wrap("Executioner: you strike the weakened foe harder!")

            enemy.hp -= dmg
            if crit:
                wrap(f"Critical! You deal {dmg} damage.")
            else:
                wrap(f"You hit for {dmg} damage.")

        elif action.startswith("m"):
            dmg = player.magic_power()
            enemy.hp -= dmg
            wrap(f"You cast a spell dealing {dmg} damage.")

        elif action.startswith("d"):
            player.defending = True
            wrap("You brace yourself for the next strike.")

        elif action.startswith("i"):
            manage_inventory(player)
            continue

        elif action.startswith("r"):
            escape_chance = min(0.75, 0.3 + (player.agility - enemy.agility) * 0.03)
            if random.random() < escape_chance:
                wrap("You slip away from the fight.")
                return False
            else:
                wrap("You fail to escape!")
                # enemy gets a free hit below as usual
        else:
            print("Not a valid command.")
            continue

        # Enemy turn
        if enemy.is_alive():
            dmg = enemy.attack_power()
            # enemy crit based on agility small chance
            if random.random() < (enemy.agility * 0.02):
                dmg += 2
                print("A fierce blow! (crit)")
            taken = player.take_damage(dmg)
            if taken:
                print(f"The {enemy.name} hits you for {taken} damage.")

    if not player.is_alive():
        wrap("Your body goes cold. The tale ends here.")
        sys.exit()

    # victory
    wrap(f"You have defeated the {enemy.name}!")
    xp = enemy.xp_reward
    player.gain_xp(xp)
    wrap(f"You gain {xp} XP.")
    return True

# -------------------------
# Inventory & items
# -------------------------
def manage_inventory(player):
    if not player.inventory:
        print("Your bag is empty.")
        return
    while True:
        print("\nInventory:")
        for i, item in enumerate(player.inventory, 1):
            print(f"{i}. {item}")
        print("U) Use  D) Drop  B) Back")
        c = prompt("Action: ").lower().strip()
        if c.startswith("b"):
            return
        if c.startswith("d"):
            try:
                idx = int(prompt("Which number to drop? ")) - 1
                item = player.inventory.pop(idx)
                wrap(f"You discard the {item}.")
            except Exception:
                print("Invalid selection.")
            continue
        if c.startswith("u"):
            try:
                idx = int(prompt("Which number to use? ")) - 1
                item = player.inventory[idx]
            except Exception:
                print("Invalid selection.")
                continue
            apply_item(player, item)
            # consume common consumables
            if ITEMS.get(item, {}).get("type") in ("heal","gold"):
                player.inventory.pop(idx)
            return

def apply_item(player, item):
    info = ITEMS.get(item)
    if not info:
        wrap("Nothing happens.")
        return
    t = info.get("type")
    if t == "heal":
        amount = info["value"]
        player.heal(amount)
        wrap(f"You heal {amount} HP.")
    elif t == "buff_magic":
        player.magic += info["value"]
        wrap("Mystic energy flows through you.")
    elif t == "buff_strength":
        player.strength += info["value"]
        wrap("You feel stronger.")
    elif t == "buff_agility":
        player.agility += info["value"]
        wrap("You move with sharper reflexes.")
    elif t == "gold":
        player.gold += info["value"]
        wrap(f"You pocket {info['value']} gold.")
    elif t == "rare":
        # apply rare effect
        if item == "Elixir of Stars":
            player.max_hp += 10
            player.hp = player.max_hp
            wrap("Elixir of Stars: your life force surges permanently.")
        elif item == "Dragonbone Shard":
            player.strength += 4
            wrap("Dragonbone Shard: raw strength floods you.")

# -------------------------
# Search with skill scaling + rare items
# -------------------------
def search_room(player, room):
    wrap(room.description)
    # compute base chances
    base_item = 0.30
    base_enc = 0.40

    # skill scaling
    item_chance = base_item + (player.magic * 0.02) + (0.15 * player.skills["keen_eye"])
    encounter_chance = base_enc - (player.agility * 0.015) - (0.07 * player.skills["silent_step"])

    # treasure sense increases rare find chance
    rare_bonus = 0.05 * player.skills["treasure_sense"]

    # clamp
    item_chance = min(item_chance, 0.70)
    encounter_chance = max(encounter_chance, 0.10)
    nothing_chance = max(0.0, 1.0 - item_chance - encounter_chance)

    # roll
    r = random.random()
    if r < item_chance:
        # rare roll
        rare_roll = random.random()
        if rare_roll < (0.12 + rare_bonus):
            item = random.choice(RARE_ITEM_KEYS)
        else:
            item = random.choice(COMMON_ITEM_KEYS)
        wrap(f"You find a {item}.")
        player.inventory.append(item)
        return
    r -= item_chance
    if r < encounter_chance:
        # trigger encounter from room region if exists, else generic wilderness
        if room.region:
            pool = REGION_ENEMIES.get(room.region, [])
            if pool:
                enemy = random.choice(pool)()
                combat(player, enemy)
                # small chance to drop gold nugget
                if random.random() < 0.15:
                    player.inventory.append("Gold Nugget")
                    wrap("You find a small gold nugget after the fight.")
                return
        # fallback generic
        enemy = random.choice(list(REGION_ENEMIES["Dungeon"]))()
        combat(player, enemy)
        return
    wrap("You find nothing of interest.")

# -------------------------
# Town / Shop / NPC
# -------------------------
def shop_interface(player, shop_name):
    wrap(f"You enter {shop_name}. Shelves line the walls.")
    catalog = [
        ("Minor Potion", ITEMS["Minor Potion"]["price"]),
        ("Healing Herb", ITEMS["Healing Herb"]["price"]),
        ("Mana Crystal", ITEMS["Mana Crystal"]["price"]),
        ("Sharpened Arrow", ITEMS["Sharpened Arrow"]["price"]),
        ("Smoke Bomb", ITEMS["Smoke Bomb"]["price"]),
    ]
    while True:
        print(f"\nGold: {getattr(player,'gold',0)}")
        print("Items for sale:")
        for i, (name, price) in enumerate(catalog, 1):
            print(f"{i}. {name} - {price}g")
        print("B) Back")
        c = prompt("Buy number or B: ").lower().strip()
        if c.startswith("b"):
            return
        try:
            idx = int(c) - 1
            name, price = catalog[idx]
            # game doesn't enforce currency strictly; for now let purchases succeed but report
            wrap(f"You obtain {name} (cost {price}g).")
            player.inventory.append(name)
        except Exception:
            print("Invalid choice.")

def npc_interaction(player, npc):
    if npc == "Healer":
        wrap("An old healer tends to bruises and mends hearts.")
        while True:
            print("\n1) Heal (5g)  2) Small Tonic (free)  3) Talk  4) Back")
            c = prompt("Choice: ").strip()
            if c == "1":
                player.heal(15)
                wrap("The healer mends your wounds.")
            elif c == "2":
                player.heal(5)
                wrap("A simple tonic soothes you.")
            elif c == "3":
                wrap("Healer: 'There are rumors of a dragon at the castle.'")
            elif c == "4" or c == "":
                return
            else:
                print("Not a valid option.")
    else:
        wrap("They have nothing to say.")

# -------------------------
# Dungeon generator
# -------------------------
def generate_dungeon(width=3, height=3):
    dungeon = {}
    for y in range(height):
        for x in range(width):
            cell = {"type": "room"}
            r = random.random()
            if r < 0.12:
                cell["type"] = "treasure"
                cell["content"] = random.choice(COMMON_ITEM_KEYS)
            elif r < 0.45:
                cell["type"] = "enemy"
                cell["enemy_factory"] = random.choice(REGION_ENEMIES["Dungeon"])
            dungeon[(x,y)] = cell
    dungeon[(0,0)]["type"] = "entrance"
    dungeon[(width-1,height-1)]["type"] = "exit"
    return dungeon, width, height

def explore_dungeon(player):
    wrap("You descend into the dungeon...")
    dungeon, w, h = generate_dungeon(width=random.randint(2,4), height=random.randint(2,4))
    pos = (0,0)
    visited = set()
    while True:
        cell = dungeon[pos]
        if pos not in visited:
            visited.add(pos)
            if cell["type"] == "room":
                wrap("A dim chamber.")
            elif cell["type"] == "treasure":
                item = cell["content"]
                player.inventory.append(item)
                wrap(f"You find a {item} tucked away.")
                cell["type"] = "room"
            elif cell["type"] == "enemy":
                enemy = cell["enemy_factory"]()
                wrap(f"A {enemy.name} prowls here!")
                combat(player, enemy)
                cell["type"] = "room"
            elif cell["type"] == "entrance":
                wrap("The light above is distant; you are below.")
            elif cell["type"] == "exit":
                wrap("You see a shaft of light — the exit.")
        if pos == (w-1, h-1):
            gold_found = random.randint(*DUNGEON_BASE_REWARD)
            player.gold = getattr(player, "gold", 0) + gold_found
            wrap(f"You retrieve {gold_found} gold from the altar and leave.")
            return
        print("\nMove: N S E W  or (L)eave dungeon")
        m = prompt("Move: ").lower().strip()
        if m.startswith("l"):
            wrap("You climb out and return to the surface.")
            return
        new = None
        x,y = pos
        if m.startswith("n"):
            new = (x, y-1)
        elif m.startswith("s"):
            new = (x, y+1)
        elif m.startswith("e"):
            new = (x+1, y)
        elif m.startswith("w"):
            new = (x-1, y)
        else:
            print("Invalid movement.")
            continue
        if 0 <= new[0] < w and 0 <= new[1] < h:
            pos = new
        else:
            print("You cannot go that way.")

# -------------------------
# Exploration mechanics
# -------------------------
class Room:
    def __init__(self, name, description, region=None, shop=None, npc=None, dungeon_entrance=False):
        self.name = name
        self.description = description
        self.region = region
        self.shop = shop
        self.npc = npc
        self.dungeon_entrance = dungeon_entrance

WORLD_MAP = {}

def build_world():
    WORLD_MAP.clear()
    WORLD_MAP[(0,0)] = Room("Crossroads", "A lonely crossroads under a grey sky.")
    WORLD_MAP[(0,-1)] = Room("Haunted Forest", "Dark trees whisper and block the sun.", region="Haunted Forest")
    WORLD_MAP[(1,-1)] = Room("Deep Forest", "Thicker woods. The air tastes like iron.", region="Haunted Forest")
    WORLD_MAP[(-1,0)] = Room("Bandit Outskirts", "Broken wagons and footprints.", region="Bandit Lair")
    WORLD_MAP[(-2,0)] = Room("Bandit Lair", "A lair of rough men and worse intentions.", region="Bandit Lair")
    WORLD_MAP[(0,1)] = Room("Road to Town", "You see a dust road leading to a village.")
    WORLD_MAP[(0,2)] = Room("Gullhaven", "A small town with a market and a healer.", npc="Healer", shop="General Store")
    WORLD_MAP[(1,1)] = Room("Farmland", "Fields rustle in the wind.")
    WORLD_MAP[(2,1)] = Room("Hilltop Ruins", "Old stones rise. A faint glow emanates.")
    WORLD_MAP[(2,-1)] = Room("Mossy Cave", "A cave mouth yawns; cold wind breathes.", dungeon_entrance=True)
    WORLD_MAP[(3,-1)] = Room("Enchanted Castle", "A castle of living stone and riddles.")
    return (0,0)

def random_encounter(player, room):
    # chance adjusted by silent_step skill (reduces move encounter chance)
    silent_reduction = 0.07 * player.skills["silent_step"]
    encounter_ch = max(0.05, ENCOUNTER_RATE - silent_reduction)

    if room.region:
        pool = REGION_ENEMIES.get(room.region, [])
        if pool and random.random() < encounter_ch:
            enemy = random.choice(pool)()
            combat(player, enemy)
            if random.random() < 0.15:
                player.inventory.append("Gold Nugget")
                wrap("You find a small gold nugget after the fight.")
            return True

    # NPC / event chance
    if random.random() < NPC_MEET_RATE:
        event_roll = random.random()
        if event_roll < 0.5:
            wrap("A weary traveler crosses your path and offers a trinket.")
            if random.random() < 0.6:
                it = random.choice(COMMON_ITEM_KEYS)
                player.inventory.append(it)
                wrap(f"They hand you a {it} and move on.")
            else:
                wrap("They point you toward the castle and depart.")
        else:
            wrap("You spot footprints that lead into the brush... but nothing else.")
        return True
    return False

# -------------------------
# Enchanted castle (simple menu A)
# -------------------------
def enchanted_castle_encounter(player):
    wrap("\nThe Enchanted Castle looms above the valley. Storms coil around its turrets.")
    wrap("A colossal dragon descends, scales like hammered starlight.")
    while True:
        print("\n1) Fight the Dragon")
        print("2) Attempt to Befriend the Dragon")
        print("3) Leave")
        choice = prompt("Choose 1-3: ").strip()
        if choice == "1":
            combat(player, Enemy("Ancient Dragon", 10, 6, 6, 60, xp_reward=60, gold_reward=75))
            return "hero"
        elif choice == "2":
            wrap("You lower your weapon and speak with reverence.")
            if random.random() < 0.65:
                wrap("The dragon inclines its head. It accepts you.")
                return "sage"
            else:
                wrap("The dragon rejects your plea and scorches the earth. Fight!")
                combat(player, Enemy("Ancient Dragon", 10, 6, 6, 70, xp_reward=80, gold_reward=90))
                return "survivor"
        elif choice == "3":
            wrap("You step back from the castle's shadow.")
            return None
        else:
            print("Enter 1, 2, or 3.")

# -------------------------
# Skill tree UI & class specialization
# -------------------------
# Skill cost base (some skills cost 2 points)
SKILL_BASE_COST = {
    "power_strike": 1,
    "precise_blows": 1,
    "executioner": 2,
    "fortified_body": 1,
    "guard_stance": 1,
    "last_stand": 2,
    "keen_eye": 1,
    "silent_step": 1,
    "treasure_sense": 2,
}

# Class specialization gives -1 cost on a set of skills (min cost 1)
CLASS_SPECIALIZATION = {
    "Knight": {"fortified_body", "guard_stance", "last_stand"},
    "Mage": {"keen_eye", "treasure_sense", "precise_blows"},
    "Archer": {"power_strike", "precise_blows", "executioner"},
    "Rogue": {"silent_step", "treasure_sense", "precise_blows"},
}

def skill_cost_for(player, skill_key):
    base = SKILL_BASE_COST.get(skill_key, 1)
    spec = CLASS_SPECIALIZATION.get(player.role, set())
    if skill_key in spec:
        base = max(1, base - 1)
    return base

def skill_tree_menu(player):
    wrap(f"Skill points available: {player.skill_points}")
    while player.skill_points > 0:
        print("\nSkills (key: current level, cost shown):")
        for idx, key in enumerate(player.skills.keys(), 1):
            name = key.replace("_"," ").title()
            cost = skill_cost_for(player, key)
            print(f"{idx}) {name} - Level {player.skills[key]} (Cost {cost})")
        print("B) Back")
        c = prompt("Spend point on (number) or B: ").lower().strip()
        if c.startswith("b"):
            return
        try:
            idx = int(c) - 1
            keys = list(player.skills.keys())
            chosen = keys[idx]
        except Exception:
            print("Invalid selection.")
            continue
        cost = skill_cost_for(player, chosen)
        if player.skill_points < cost:
            wrap("Not enough skill points for that upgrade.")
            continue
        # spend points
        player.skill_points -= cost
        player.skills[chosen] += 1
        # immediate effects for some skills
        if chosen == "fortified_body":
            # each level gives +8 max HP immediately
            player.max_hp += 8
            player.hp += 8
            wrap("Fortified Body: your constitution increases (+8 Max HP).")
        elif chosen == "power_strike":
            # +2 strength per level applied when calculating attack; reflect permanently
            player.strength += 2
            wrap("Power Strike: your raw power grows (+2 STR).")
        elif chosen == "precise_blows":
            wrap("Precise Blows: your strikes may now crit more often.")
        elif chosen == "guard_stance":
            wrap("Guard Stance: your defenses improve while defending.")
        elif chosen == "last_stand":
            wrap("Last Stand learned: temporary surge when critically wounded.")
        elif chosen == "keen_eye":
            wrap("Keen Eye: your searches will yield more items.")
        elif chosen == "silent_step":
            wrap("Silent Step: you are harder to spot while traveling.")
        elif chosen == "treasure_sense":
            wrap("Treasure Sense: rare finds are more likely on search.")
        else:
            wrap("Skill applied.")

# -------------------------
# Utility & UI
# -------------------------
def print_status(player):
    print("\n-- Status --")
    print(f"Name: {player.name}  Role: {player.role}")
    print(f"Level: {player.level} XP: {player.xp}/{xp_to_level(player.level)}")
    print(f"HP: {player.hp}/{player.max_hp}")
    print(f"STR: {player.strength}  AGI: {player.agility}  MAG: {player.magic}")
    print(f"Skill Points: {player.skill_points}")
    print("Skills:")
    for k, v in player.skills.items():
        print(f"  {k}: {v}")
    print("Inventory:", ", ".join(player.inventory) if player.inventory else "Empty")

def print_map(player_pos):
    px, py = player_pos
    print("\nMap (P = you):")
    for y in range(py-2, py+3):
        row = ""
        for x in range(px-2, px+3):
            if (x,y) == player_pos:
                row += " P "
            elif (x,y) in WORLD_MAP:
                name = WORLD_MAP[(x,y)].name
                if name == "Gullhaven":
                    row += " T "  # town
                elif name == "Enchanted Castle":
                    row += " C "
                elif WORLD_MAP[(x,y)].dungeon_entrance:
                    row += " D "
                else:
                    row += " . "
            else:
                row += " ~ "
        print(row)

def display_ending(kind, player):
    print("\n" + "="*78)
    if kind == "hero":
        wrap("ENDING: The Hero of Flame — your deeds are sung across the realm.")
    elif kind == "sage":
        wrap("ENDING: The Sage of Scales — knowledge and secrets are yours.")
    elif kind == "survivor":
        wrap("ENDING: Survivor — scars and wisdom remain; you live to see another dawn.")
    else:
        wrap("You drift into stories untold.")
    print("="*78)
    wrap(f"Final status — Level {player.level}, Gold {getattr(player,'gold',0)}.")
    print("Thank you for playing.")

# -------------------------
# World setup and main loop
# -------------------------
def build_world():
    WORLD_MAP.clear()
    WORLD_MAP[(0,0)] = Room("Crossroads", "A lonely crossroads under a grey sky.")
    WORLD_MAP[(0,-1)] = Room("Haunted Forest", "Dark trees whisper and block the sun.", region="Haunted Forest")
    WORLD_MAP[(1,-1)] = Room("Deep Forest", "Thicker woods. The air tastes like iron.", region="Haunted Forest")
    WORLD_MAP[(-1,0)] = Room("Bandit Outskirts", "Broken wagons and footprints.", region="Bandit Lair")
    WORLD_MAP[(-2,0)] = Room("Bandit Lair", "A lair of rough men and worse intentions.", region="Bandit Lair")
    WORLD_MAP[(0,1)] = Room("Road to Town", "You see a dust road leading to a village.")
    WORLD_MAP[(0,2)] = Room("Gullhaven", "A small town with a market and a healer.", npc="Healer", shop="General Store")
    WORLD_MAP[(1,1)] = Room("Farmland", "Fields rustle in the wind.")
    WORLD_MAP[(2,1)] = Room("Hilltop Ruins", "Old stones rise. A faint glow emanates.")
    WORLD_MAP[(2,-1)] = Room("Mossy Cave", "A cave mouth yawns; cold wind breathes.", dungeon_entrance=True)
    WORLD_MAP[(3,-1)] = Room("Enchanted Castle", "A castle of living stone and riddles.")
    return (0,0)

# -------------------------
# Main game
# -------------------------
def main():
    print("="*78)
    wrap("A land of fog and flame. Your name will be etched by choices.")
    print("="*78)
    name = prompt("Your name: ").strip() or "Traveler"

    roles = {
        "1": ("Knight", 7, 3, 1, 30, ["Healing Herb"]),
        "2": ("Mage",   2, 3, 8, 20, ["Mana Crystal"]),
        "3": ("Archer", 5, 7, 2, 25, ["Sharpened Arrow"]),
        "4": ("Rogue",  4, 8, 1, 22, ["Smoke Bomb"]),
    }
    print("\nChoose your path:")
    for k, v in roles.items():
        print(f"{k}) {v[0]}")
    while True:
        r = prompt("Class (1-4): ").strip()
        if r in roles:
            role_name, strg, agil, mag, hp, inv = roles[r]
            player = Character(name, role_name, strg, agil, mag, hp, inventory=list(inv))
            # give small immediate benefit for role: Knight starts with 1 extra defense skill point?
            # (we'll keep simple and rely on specialization costs)
            break
        print("Pick 1-4.")
    wrap(f"You are {player.name}, the {player.role}.")

    pos = build_world()
    while True:
        x,y = pos
        room = WORLD_MAP.get(pos, Room("Wilderness", "A stretch of lonely land."))
        print("\n---")
        print(f"Location: {room.name} | HP: {player.hp}/{player.max_hp} | Level: {player.level} XP: {player.xp}/{xp_to_level(player.level)}")
        print(room.description)

        # show possible commands including explicit enter
        cmd_list = ["N S E W", "search", "i(nventory)", "m(skill)", "map", "status", "quit"]
        if room.dungeon_entrance:
            cmd_list.append("enter (dungeon)")
        if room.shop:
            cmd_list.append("enter (shop)")
        if room.npc:
            cmd_list.append("talk")
        if room.name == "Enchanted Castle":
            cmd_list.append("enter (castle)")
        print("Commands:", " | ".join(cmd_list))

        cmd = prompt("Action: ").lower().strip()

        if cmd in ("quit", "q", "exit"):
            wrap("You lay down your sword and walk away. Farewell.")
            return
        if cmd in ("map",):
            print_map(pos)
            continue
        if cmd in ("status",):
            print_status(player)
            continue
        if cmd in ("i", "inventory"):
            manage_inventory(player)
            continue
        if cmd in ("m", "skill", "skills"):
            skill_tree_menu(player)
            continue
        if cmd in ("search",):
            search_room(player, room)
            continue
        if cmd in ("talk",) and room.npc:
            npc_interaction(player, room.npc)
            continue
        if cmd.startswith("enter"):
            if room.dungeon_entrance and ("dungeon" in cmd or "enter (dungeon)" in cmd):
                explore_dungeon(player)
                continue
            if room.shop and ("shop" in cmd or "enter (shop)" in cmd):
                shop_interface(player, room.shop)
                continue
            if room.name == "Enchanted Castle" and ("castle" in cmd or "enter (castle)" in cmd):
                ending = enchanted_castle_encounter(player)
                if ending:
                    display_ending(ending, player)
                    return
                else:
                    continue
            print("There is nothing obvious to enter here.")
            continue

        # Movement handling
        new = None
        if cmd in ("n","north"):
            new = (x, y-1)
        elif cmd in ("s","south"):
            new = (x, y+1)
        elif cmd in ("e","east"):
            new = (x+1, y)
        elif cmd in ("w","west"):
            new = (x-1, y)
        else:
            print("Unknown command.")
            continue

        pos = new
        room = WORLD_MAP.get(pos, Room("Wilderness", "Open land with tall grass."))
        wrap(f"You move to: {room.name}.")

        # random encounter on move (adjusted by silent_step)
        encountered = random_encounter(player, room)
        # chance to find item on move
        if random.random() < ITEM_FIND_RATE:
            found = random.choice(COMMON_ITEM_KEYS)
            player.inventory.append(found)
            wrap(f"You stumble across a {found} and take it.")

# -------------------------
# Entrypoint / globals
# -------------------------
def print_welcome_and_start():
    main()

if __name__ == "__main__":
    print_welcome_and_start()
