"""Known-trait and species lists for the deviant catalog. Run to regenerate known_traits.csv / known_species.csv."""
import csv, re
S='HESIA sheet'; H='Games Hub'
R=[]
def add(cat,src,text):
    for l in text.strip().splitlines():
        p=[x.strip() for x in l.split('|')]+['','','']
        R.append(dict(trait=p[0],category=cat,highest_level_known=p[1],effect_or_variant=p[2],aliases=p[3],source=src))
add('General',S+' + '+H,'''Cheer Up|3|Max Mood up, Power recovery -5%
Covert Energy|5|Max Power up|Convert Energy
Optimist|5|Max Mood up
Growing Pains|3|Max Power up, Mood recovery -5%
Power Rewind|2|Power recovery up
Rise and Shine|5|Mood recovery up
Stable Energy||Max Power +30
Stable Vitality||Max Mood +30
Upper Hand||At 0 Power, uses Mood to recover Power''')
add('General (negative)',H,'''Feeling Blue|2|Max Mood down
Worn-out|2|Max Power down|Worn Out''')
add('Combat',S,'''Crack Shot||Weapon DMG +5%
Sedantary||Seen on screen in the Dec 29 recording; effect not known
Psychic Kid||Status DMG +5%
Heavy and Solid||More load, more torso DMG reduction
Lighten Your Mind||Less load, more head DMG reduction
Power King||Max Load +25, move speed -5%
Brute Force||Max Load +15, move speed -5%
Long Distance Runner||Stamina use -20%, move speed -10%
Save Energy||Stamina use -10%, move speed -5%
Vegetative Calm||Max Stamina +15, move speed -5%|Vegatative Calm
Beast of Burden||Max Load +8
City Folk||Max Load +15 in settlements
Durability||Stamina use -5%
Move More, Live Better||Gains Power while sprinting
Street Rascal||Move speed +10% in settlements
Two-Shift System||Day: Max Load +16. Night: roll speed +12%
Wellbeing||Max Stamina +10
Run Fast||Move speed +5%''')
add('Combat',H,'Stay Indoors||Stamina use +8% in settlements')
add('Crafting',S,'''Buy 1 Get 2||5% chance +1 unit
Byproduct||Mood over 90%: 10% chance others get Power +2
Come As One||+1 unit per Territory deviant
Efficiency Above All||Speed +20%, storage -30%
Efficiency First||Power drain interval -5% as printed
Leftover||Mood over 20%: 10% chance others get Power +1, storage -20%
Mineral Talent||Oil Field: 20% chance +1 unit
One More Bottle||2% chance +2 units
Out of Scratch||3% chance no Power used
Piece of Cake||5% chance no Mood used
Productivity First||Production interval -5%
Speed Up||Production interval -10%
Stardust Empowerment||Pollution Zone: 20% chance no Power used
The Last Night||Production interval -15%
Waste Not||Mood over 90%: 5% chance others get Power +10
Work of Proficiency||5% chance no Power used''')
add('Crafting',H,'''Eureka Moment||1% chance +10 units, interval +50%. Same name as a Deviated trait
The Joy of Slacking Off||10% chance no Mood used, speed -20%
Smooth Sheep Rustler||Mood under 20%: takes 5 Power from others''')
add('Crafting (negative)','Game screenshot 3','No Such Thing As a Small Cup||Max storage capacity -10%')
add('Territory',S,'''A World of Charm||Dormant: 10% chance others get Mood +20|World of Charm
An Old Hand Knows the Ropes||Work speed +10%, drains faster
Anti-Burnout||Dormant: 20% chance others get Power +5
Devoted Laborer||Drain interval +20%
Dream Wild||Dormant: 10% chance others get Power +10
Gilded Oracle||Extra ores (Digby Boy)
Hydrophilic||Dormant by water: Power recovery +30%
Living Map||Production interval -5%
OnePlus||5% chance of rare crystals, slower return
Panovision||Gather time -10%
Stardust Affinity||Pollution Zone: 20% chance no Mood used
Sweet Talk||Dormant: 20% chance others get Mood +5
Toxicologist||Chance to bring back Acid (H37)
Voluntary Overtime||10% chance no Mood used
Water Dormancy||Dormant by water: Mood recovery +30%|Water Dormacy
Wild Wood Spirit||5% chance of a deviated flower (Fetch-A-Lot)
Workaholic||Drain interval +10%''')
add('Territory (negative or mixed)',H,'''Lazy Bones||Territory work speed -5%
Slacking Off||Territory drain +5%
Baffling Behavior||Own Power drop: 10% chance others lose Power
Holding the Team Back||Own Mood drop: 10% chance others lose Mood
Heartthrob||May drain others' Power, may give Mood at rest
Snooze Aficionado||May drain others' Mood, may give Power at rest''')
add('Deviated',S+' + '+H,'''Brute Force Rules||From Bear
Feline Creatures||From Leopard
Foul Symbiosis||From Boar
Herbivore||From Deer or Goat
Mind Massage||From Capybara
Moonlight Assault||From Wolf
Nightmare Waters||From Crocodile
Polar Beast||From Polar Bear
Top Grunt||From Buffalo
Clean and Hygienic||From Sink
Eureka Moment||From Small Signal Light. Same name as a Crafting trait
Extra Load||From any Carton
Knights of the Round Table||From any Table
Master of Temperatures||From any Fan
Music Resonance||From Jukebox
Neon Flicker||From "Like" sign
Pollution Adaptation||From Modern Toilet
Precision Moment||From Desktop Electronic Clock
Warm Flame||From Candelabra
Forever Young||From Toy Statue''')
# Keep Chaos and Infrasonic Illusion: always record, even if the box carries the SCP icon.
add('Special',S,'Chaos||From Chaos Mutagens, works outside SCP. Always record')
add('Variant',S,'''Ancient Scroll||Butterfly's Emissary
Glistening Blue||Butterfly's Emissary (Weakspot Master)|Weakspot Master; Weakspot Master - Glistening Blue; Glistering Blue
Starry Night||Butterfly's Emissary (Praise the Moon)|Praise the Moon
Bursting Magma||By-the-Wind, Lonewolf's Whisper, Mini Wonder
Frigid Touch||By-the-Wind
Lunar Oracle||By-the-Wind, Festering Gel, Lonewolf's Whisper, Pyro Dino, Snowsprite, Zapcam, Zeno-Purifier, Atomic Snail, Electric Eel
Christmas Spirit||Dr. Teddy, Pyro Dino, Atomic Snail, Chefosaurus Rex, Logging Beaver, Paper Doll
Aberrant Progeny||Dr. Teddy, Snow Globe, Upper World Spawn, Growshroom, Rain Man, Rebecca
Infrasonic Illusion||Many species, obtained in SCP, works outside it. Always record
Guardian Block||Dr. Teddy
Pharaoh||Enchanting Void
Starfall Inversion||Enchanting Void, Invincible Sun, Mini Feaster, Mini Wonder, Polar Jelly, Voodoo Doll
Gravity Abyss||Zapamander, Atomic Lighter, The Digby Boy
Marine Star||Festering Gel (Starry Sky)|Starry Sky
Milk Sugar||Festering Gel
Spring Rose||Festering Gel (Praise the Sun)|Praise the Sun
Violet Robe||Grumpy Bulb
Malevolent Sun||Invincible Sun
Distant Tears||Lonewolf's Whisper
Radiant Variant||Lonewolf's Whisper, Polar Jelly
Star Devourer||Mini Feaster
Chefosaurus Rex Warrior||Mr. Wish
Penguin Hope||Mr. Wish
Mr. Wishmonmon||Mr. Wishmonmon
Sailor Suit||Shattered Maiden
Wandering Witch||Shattered Maiden
Spring's Return||Snowsprite
Fluffy Curse||Voodoo Doll
Don't Get Wet||Whalepup
Pink Block||Zapamander
Fool's Memory||Zapcam
Dissonant Resonance||Artisan's Touch, Gazocchio, Wish Box
Gold Lightning||Atomic Snail, Pup Buddy, Electric Eel
Oceanic Cottage||Gingerbread House
Sunken Treasure||Snow Globe|Sunken Treause
Water Cube||Space Turner
White Cliff Remnants||Space Turner
Pumpkin Lantern||Buzzy Bee
Radiant Flourish||Buzzy Bee
Vacation||Director Fox
Good Fortune||Extradimensional Cat (Optimism)
Heavy Ginger||Extradimensional Cat (Water Dormancy)
Moonlit Jewels||Extradimensional Cat (Daydreaming)|Daydreaming
Alice||Fetch-A-Lot Bunny (Woodland Spirit)|Woodland Spirit
Aquarius||Fetch-A-Lot Bunny
Dark Rebel||Fetch-A-Lot Bunny (Toxicologist)
Gluttonous Bunny||Fetch-A-Lot Bunny
Golden Toad||Flame Essence
Prince||Flame Essence
Extra Large||Growshroom (Optimist)
Green Touch||Growshroom (Toxicologist)
Shadowshroom||Growshroom
Prototype||H37
Submarine Attitude||H37
Evergreen||Hydronaut Fish
Silver Gentleman||Nutcracker (Sweet Talk)
Admiral||Nutcracker
Christmas||Nutcracker
Clear Lake||Nutcracker
Copper Green||Nutcracker
Lights and Shadows||Nutcracker - Dappled Light (Workaholic)
Dark Block||Nutcracker
Date Brown||Nutcracker
Deep Purple||Nutcracker
Diamond Duke||Nutcracker - Diamond Count
Twisted Fairy Tale||Nutcracker - Displaced Fairy Tale (Reserved Energy)|Reserved Energy
Elegant Purple||Nutcracker (Imperfect Endless Motion)|Imperfect Endless Motion
Golden Era||Nutcracker (Stable Vitality)
Green Field||Nutcracker|Green Filed
Vivid Purple||Nutcracker (Feisty Vitality)
Purple||Nutcracker - Normal (Power Rewind)|Power Rewind - Purple
Ocean Blue||Nutcracker (Stardust Affinity)
Sugar Guard||Nutcracker|Suger Guard
Tin Soldier||Nutcracker (Stable Energy)
Wood Yellow||Nutcracker
Witch's Beloved||Paper Doll
Childlike Whimsy||Rain Man
Light Rain||Rain Man
Youthful Heart||Rain Man
Fine Brew||Tar Pudding
Radiance||Tar Pudding
Emerald||The Digby Boy
Fortune Dice||The Digby Boy
Free Passage||The Digby Boy
Prism||The Digby Boy (Voluntary Overtime)
Pure Gold||The Digby Boy (Gilded Oracle)''')

add('Ignored (SCP)','Game screenshot 2','Crit DMG||SCP scenario trait, cosmetic elsewhere. Skip: never record or flag')

SPECIES='''Combat: Behemoth; Brave George; Butterfly's Emissary; By-the-Wind; Radiant One; Dr. Teddy; Enchanting Void; Festering Gel; Grumpy Bulb; Invincible Sun; Lonewolf's Whisper; Mini Feaster; Mini Wonder; Chaos Mini Wonder; Mr. Wish; Mr. Wishmonmon; Chaos Mr. Wish; Polar Jelly; Pyro Dino; Chaosaurus; Shattered Maiden; Silent Statue; Snowsprite; Chaos Snowsprite; Soul Summoner; Voodoo Doll; Whalepup; Zapamander; Zapcam; Zeno-Purifier
Crafting: Artisan's Touch; Atomic Lighter; Atomic Snail; Disco Ball; Dreamcatcher; Frog the Leaper; Gingerbread House; Harveseed; Hug-In-A-Bowl; Ice Pot; Masonic Pyramid; Orb Lightning; Party Monkey; Pup Buddy; Snow Globe; Space Turner; Strange Door; Upper World Spawn
Territory: Buzzy Bee; Berserkosaurus Rex; Blackback; Cattiva; Chillet; Chefosaurus Rex; Duet; Director Fox; Doctor Raven; Doberman; Electric Eel; Extradimensional Cat; Chaotic Extradimensional Cat; Fetch-A-Lot Bunny; Flame Essence; Gazocchio; Gentleman Rabbit; German Shepherd; Growshroom; H37; Dream Zone: H37; Hydronaut Fish; Labrador; Logging Beaver; Nutcracker; Paper Doll; Peach Weasel; Rain Man; Rebecca; Chaos - Rebecca; Tar Pudding; The Digby Boy; Wish Box; Dream Zone: Wish Box'''

norm=lambda s:re.sub(r'[^a-z0-9]','',s.lower())
names=[r['trait'] for r in R]
for r in R:
    lv=r['highest_level_known']
    # Names whose ending decides what they are: never accept them until the end of the name was seen.
    longer=sorted({n for n in names if n!=r['trait'] and norm(n).startswith(norm(r['trait']))})
    r['confused_with']='; '.join(longer)
    r['if_no_number_and_end_seen']=('X' if r['trait'] in ('Cheer Up','Feeling Blue') else '1') if lv else 'No level shown'
    r['if_end_not_seen']='X'
    if r['category'].startswith('Ignored'): r['if_no_number_and_end_seen']=r['if_end_not_seen']='skip'
cols=['trait','category','highest_level_known','if_no_number_and_end_seen','if_end_not_seen','confused_with','effect_or_variant','aliases','source']
if __name__=='__main__':
    with open('known_traits.csv','w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,cols); w.writeheader(); w.writerows(R)
    sp=[(n.strip(),l.split(': ',1)[0]) for l in SPECIES.splitlines() for n in l.split(': ',1)[1].split(';')]
    with open('known_species.csv','w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f); w.writerow(['species','type']); w.writerows(sp)
    from collections import Counter
    print(len(R),'rows;',len(set(names)),'unique;',Counter(r['category'] for r in R))
    print('dupes',[n for n,c in Counter(names).items() if c>1]); print('prefix',[(r['trait'],r['confused_with']) for r in R if r['confused_with']])
    print('leveled',[(r['trait'],r['highest_level_known']) for r in R if r['highest_level_known']]); print(len(sp),'species; dupes',[n for n,c in Counter(sp).items() if c>1])
