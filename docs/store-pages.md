# CurseForge and Wago pages (copy-paste kit)

Owner steps only (accounts, tokens). Nothing here is published by the agent.

## 1. CurseForge
1. https://authors.curseforge.com/ > Create project > World of Warcraft > Addons.
2. Name: `Wowish`. Slug: `wowish`. License: GPL-3.0-or-later. Main category: Quests & Leveling; extra: Miscellaneous.
3. Summary (max 250 chars):
   `Passive out-of-combat advisor for WoW Forever: quests to hand in, trainer, repair, gold plan, bags and quest log. No route, no automation, never in combat.`
4. Source URL: https://github.com/SimaAlexandru99/wowish-addon  Issues URL: .../issues
5. Description: paste README.md sections "Wowish" to "Optional helpers" (Markdown is accepted via the editor's source mode).
6. After creating: copy the numeric Project ID (right sidebar) and send it here.
7. API token: https://wow.curseforge.com/account/api-tokens > create > repo secret `CF_API_TOKEN`
   (`gh secret set CF_API_TOKEN`, paste at the prompt).
8. Check the game-version list has a WoW Forever entry; if not, the packager cannot tag the file for it (see Risk).

## 2. Wago Addons
1. https://addons.wago.io/ > Add addon (sign in with GitHub or Wago account).
2. Name `Wowish`, same summary and description as above, license GPL-3.0-or-later, same links.
3. Copy the Wago ID from the addon page URL/settings and send it here.
4. API token: Wago account > API keys > repo secret `WAGO_API_TOKEN` (`gh secret set WAGO_API_TOKEN`).

## 3. Then (agent, via PR to main, needs your GO to merge)
- Add to `Wowish.toc`: `## X-Curse-Project-ID: <id>` and `## X-Wago-ID: <id>`.
- Tag `v0.7.2` (after the IDs are in the TOC) so the packager uploads. Re-running `v0.7.1` cannot work: its TOC has no IDs.

## Risk
- Forever is a new flavor. The packager (`-forever` in the zip name) may be rejected by CurseForge/Wago if they have no
  matching game version. If the upload fails with an unknown game version, publish the zip by hand from the GitHub
  release and ask the store support to add Forever.
- Never paste tokens in chat; use `gh secret set`.
