# Brackets: the example plugin

A small, complete plugin to copy when you make your own. It adds:

- a class, `Plugins.Brackets.LBracket`: an L-shaped angle bracket (a base plate and an upright plate, `leg`, `width`, `thickness`);
- a **Brackets** tab in the Design workspace with two buttons: **L bracket** inserts one, **Bracket pair** runs a command;
- a command, `bracket-pair`: two brackets of the same size, a distance apart along X, made with the Studio's own `module.insert`;
- a skill for the Studio's agents, `l-bracket`, with a worked example;
- a check model, `checks/OneBracket.mt`, that must build one solid before the plugin can be turned on.

It runs no code of its own: everything is MT, which the compiler checks, or the Studio's own editing commands.

## Turn it on

Preferences (the gear, or Ctrl+,) > **Plugins** > Brackets > enable. The Studio checks the plugin first (manifest, classes, commands,
buttons, the check model) and says what is wrong if anything is. Plugins are off until a person enables them, and a plugin whose files
change is turned off until it is enabled (and checked) again.

## The files

    plugin.json                          the manifest: id, name, version, what it needs, ribbon, commands, checks
    classes/LBracket.mt                  installed as Standard Library/Plugins/Brackets/LBracket.mt
    checks/OneBracket.mt                 built when the plugin is enabled; must give 1 solid
    skills/l-bracket/SKILL.md            what an agent reads while the plugin is on
    skills/l-bracket/examples/*.mt       the skill's worked example

## Make your own from it

1. Copy this folder to `plugins/<yours>/` beside your library (a person's plugins) or in the repository (shipped examples).
2. In `plugin.json`, give a new `id` (`you.something`) and `name` (one capitalised word; your classes become `Plugins.<Name>.<Class>`),
   and replace `Plugins.Brackets.` everywhere, in the `.mt` files too.
3. Keep `needs` honest: `library.classes` for classes, `ribbon` for buttons, `model.edit` for commands, `agent.skills` for skills.
   A plugin that does something it did not declare is refused.
4. Give every class a check model, so a broken class is caught before anyone turns the plugin on.

The full format and the rules the check applies are in docs/architecture/PLUGINS.md.
