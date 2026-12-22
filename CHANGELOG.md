# Changelog

## v0.7.2
- Packaging only, no change in the game: release notes now come from this file, and a developer note no longer ships
  in the download.

## v0.7.1
- A tip you hide or snooze no longer takes a place in the top 5: the next tip moves up.
- Hiding the bag space, quest log, repair, next zone or gold plan tip now holds until the situation itself changes
  (almost full becomes full), not until the next loot or coin changes a number in it.
- Gold plan: if you could not afford Apprentice Riding at 40, Wowish keeps reminding you about it instead of going
  quiet or jumping to Journeyman.

## v0.7.0
- Show hidden: a button in the window (and `/wowish unhide`) brings back tips you hid or snoozed.
- Snooze: the z on a card (and `/wowish snooze N`) hides a tip for 30 minutes.
- The bar under the minimap: click takes you to the #1 tip when it has a place; right-click opens the window.
- The welcome screen also has the level-up line and Hearthstone hint options, and says the vendor helpers are off.
- `/wowish hide N` hides tip N from the keyboard, the same as the card's x.
- `/wowish new` lists what is new in this version (the lines live in `Changes.lua`: update them each release).
- Tests for the repair thresholds (20% and 5%), the new commands and the next-tip bar click.

There was no v0.6.2: its change (`/wowish hide N`) ships here.

## v0.6.1
- Hearthstone hint: when your inn is within 300 yards of a tip's place and you are far from it, the card and the
  "Take me there" chat line say your Hearthstone is ready (or ready in under 5 minutes). Wowish learns where your
  inn is when you set it or land there, and never uses the stone for you. Left to ShortestPathForever when it is
  installed. Can be turned off in the settings.
- Quests that give no XP: with three or more unfinished grey quests in your log, a low tip names them.
- Quest log space: a tip when two or fewer slots are left, higher when the log is full; it names the grey quests
  to drop first. Wowish never abandons a quest.
- The class trainer is recognised on clients in any language, so training costs and the visited trainer are
  recorded there too.

## v0.6.0
- Places you visited: Wowish remembers where you opened a repairing vendor or your class trainer, so the repair and
  trainer tips have Take me there without QuestieDB too.
- Right here: a repair or trainer tip moves up the list and says the distance when its NPC is within 200 yards.
- Level-up line: after a level-up, one chat line with the new spells at your trainer, about what they cost and your
  unspent talent points. Nothing when there is nothing to do. Can be turned off in the settings.

## v0.5.0
- Quest rewards: when a quest lets you choose, Wowish marks the reward worth taking and says why in chat: a higher
  item level of your armor type, else the one that sells for the most (weapons are not compared). You still pick
  it. Can be turned off in the settings.

## v0.4.0
- Optional vendor helpers, all off until you turn them on: sell grey items, repair, and for Hunters top up ammo to
  the stacks you set (1-10, default 3). Only while a vendor window you opened is shown, never in combat; hold Shift
  as it opens to skip. One chat line says what was done. With OneForAll or Polestar loaded, Wowish leaves selling
  and repairs to them. Ammo never spends the gold kept for riding.
- Gold plan: the riding card now says what is free to spend once the riding gold is saved, and what the next class
  training costs (as your trainer asked at this level, else an estimate).

## v0.3.0
- Gold for riding: save from level 30 for Apprentice Riding (level 40) and from 50 for Journeyman Riding (level 60),
  then the way to your race's riding trainer.
- Commissions ready: with Commissions Forever installed, a card when a commission in your log has all its
  materials in your bags; its button routes to the hand-ins.
- "Take me there" says when it replaced a route another addon had started.
- Minimap button flashes once when a new tip arrives.
