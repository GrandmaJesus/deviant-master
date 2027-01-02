# Deviant Master

Deviant Master reads a recording or screenshots of your Once Human storage and turns them into a list of every deviant you own, with its ratings, traits and place in storage. Then it rates each one from 0 to 100 and works out your best fusions.

**[Download for Windows](https://github.com/GrandmaJesus/deviant-master/releases/latest/download/Deviant-Master-Setup.exe)** · [Web page](https://grandmajesus.github.io/deviant-master.html) · [Privacy](PRIVACY.md)

![The deviant list, with ratings and storage places](screenshots/list.png)

## What it does

- **Reads your storage, inventory and vending machines.** Give it a screen recording or screenshots. Each place gets its own section. Anything it is not sure about is marked for you to check.
- **Rates every deviant.** A 0 to 100 rating and a rank from D to SSS, based on species, ratings, traits and fusion chances. A red X marks what can never be fused.
- **Plans your fusions.** One button picks the parents, fodder and items for your best fusions, with the chances for each baby. Turn down any pick and it finds the next best.
- **Plans for your pods.** Fill in what is in your pods and the ratings and traits you want. It finds a better one you already have, or the way to make it with the fewest fusions and failures, and says what to get first.
- **Copies your good traits.** Say how many fusions you want to do and it lines up fusions that put your best, scarcest traits on low-ranked deviants, so you have more fodder.
- **Duplicates a deviant.** Pick one you want more of. Pair it with another species to spend fewer fusion chances, or with one of its own kind so every baby is the deviant you want. Yours are never used as fodder, and the babies get the best traits they can. Tick any deviants you want to save and the plan leaves them out.
- **Tells you what to look for.** Tips above your list name every top trait you have too few of for fodder, and which deviants use them. Deviants you would save for your best fusions are not counted.
- **Tracks your projects.** Say which deviants you want and how many, and see everything you still need to collect.
- **Finds anything fast.** Search and filter by species, trait, level, rating or rank, and see where it sits in your storage.
- **Tests a fusion first.** Try any mix on the simulation page before you spend anything in the game.
- **Keeps prices and history.** Note what items cost, save your fusion results and compare them with the expected chances. Real results from GrandmaJesus and trusted players come with the program, and a friend's results only count if you say you trust them.
- **Shares with friends.** Swap lists with friends as a file, or export yours to Excel.

![A fusion plan](screenshots/fusions.png)

![Ranks](screenshots/ranks.png)

## Install

1. Download the setup file and open it. If Windows says it protected your PC, press **More info**, then **Run anyway**.
2. Press **Install**, then **Open Deviant Master**.
3. Press **Read a full recording** or **Add screenshots**.

It needs Windows 10 or 11 and the game in English. To update later, open Settings, Updates and press Look for updates. Versions before 2.0 need the newest setup file once. Your deviant list is kept. To remove it, use Installed apps in Windows settings.

## Run it from the code

You need Python 3.12 on Windows.

```
pip install -r requirements.txt
python app.py
```

`python build.py` makes the program and the setup file in your user folder.

## Good to know

- It only looks at pictures and video. It never clicks or presses keys in the game, and never reads or changes the game's memory or files.
- Fusion chances come from what players have worked out. The game does not publish them all.
- Ranks and trait ratings are GrandmaJesus's opinion. You can change every one of them.

## Thanks

Trait and deviant details come from the Full Deviation Guide & Traits sheet by HESIA (@n4tley), made with Anestic's Discord community.

## License

[BSD 2-Clause](LICENSE). This is a fan project and is not made or endorsed by the makers of Once Human.
