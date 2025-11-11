# 🐉 EternalQuest RPG
### A text-based fantasy adventure with exploration, combat, skill trees, NPC towns, and dynamic encounters.

# 🧠 About
EternalQuest is a terminal-based RPG inspired by classic adventure games. Travel across a grid-based world, explore towns and dungeons, fight monsters, level up, learn skills, collect items, and eventually face — or befriend — the Dragon in the Enchanted Castle. Encounters are dynamic, exploration matters, and your build changes your playstyle.

# ✨ Core Features
✅ ASCII visual world map for navigation  
✅ Turn-based combat (attack / defend / crits / effects)  
✅ NPC Towns with healing and item shops  
✅ Skill Trees & Leveling with meaningful build choices  
✅ Procedurally-generated dungeons (new layout every run)  
✅ Search System with skill-scaled loot and rarity tiers  
✅ Usable Weapon Artifacts:
- Ancient Blade Shard (temporary attack boost)
- Wyvern Fang (applies poison over time in battle)
- Forgemaster Steel (permanently upgrades your weapon)
✅ Dragon encounter includes **Enter / Befriend / Attack** options  
✅ Befriend success chance ~65%, failure forces battle

# 🎮 Gameplay Controls

N = Move Up
W = Move Left
S = Move Down
E = Move Right
Search = Look for items/loot
Inventory = View/use items
Enter Town / Enter Dungeon = When standing on the corresponding tile
Befriend / Attack Dragon = When at the Castle tile


# 🗺️ Exploration
The world is represented on an ASCII grid. Your character moves through plains, towns, forests, lakes, and dungeon entrances. Searching increases item discovery chance and scales with your Search Skill.

# ⚔️ Combat
Turn-based. Damage, crit chance, block reductions, and special effects scale with your stats and skills. Certain items like Wyvern Fang apply damage-over-time effects.

# 🔥 Skill Trees
Earn XP through battles and exploration. Leveling up grants Skill Points to specialize into different combat styles, defense, magic, or search-based utility skills.

# 🛒 Towns & Shops
Towns offer:
- Resting (restore HP)
- Buying items and basic gear upgrades
- NPC dialog and hints

# 🏰 Procedural Dungeons
Each dungeon floor is randomly generated. Fight stronger enemies, find loot, and progress deeper for better rewards.

# 🐲 Dragon Encounter
At the Enchanted Castle:
Enter
Befriend (65% success → otherwise forced battle)
Attack (start final fight immediately)


# 🛠️ Requirements
- Python 3.8 or newer
- No external libraries required

# 🚀 Run the Game
python3 text_rpg.py


# 📁 File Structure

text_rpg.py Main game script
README.md Game documentation
assets/ (Optional images or project reference files)


# 🧪 Example Output

You strike the Goblin for 6 damage!
The Goblin claws back for 3 damage!
You are victorious!
You gained 12 XP!

You search the area...
You found: Ancient Blade Shard (usable in combat)

The Dragon gazes at you...
Attempt to Befriend?


# 📄 License
MIT License

# 📬 Contact
Patch Arnold  
Email: **pumkinpatch9210@gmail.com**  
GitHub: https://github.com/Patch-Arnold  
LinkedIn: https://www.linkedin.com/in/patch-arnold-a79522386/

# 🚀 Push to GitHub

git add .

git commit -m "Add EternalQuest RPG"

git push

