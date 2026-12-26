---
name: write-a-plugin
description: Write a plugin for LOOM from what a person says - buttons, commands made of the Studio's own editing steps, new part classes, Chat commands or standing notes - try it on a copy of the library and hand over a draft the person saves and turns on. Use when someone asks for a plugin, their own ribbon button, or a command that repeats the same steps. Not for teaching agents a method (write-a-skill) or a single part in one project (part-modelling).
when: [plugin, plug-in, ribbon button, custom command, own button]
says: [a plugin that, a plugin for, a plugin with, make a plugin, create a plugin, write a plugin, a button that, a button for, a button to, a command that]
unless: [turn off the plugin, turn on the plugin, uninstall, remove the plugin]
tools: [plugin.draft, mt.find_class, mt.describe_class, mt.check]
checks: [model.builds]
uses: [working-with-the-designer]
---
# Write a plugin

A good plugin does one job a person repeats, with as few parts as possible. It runs no code: whatever it does, the Studio's own commands do.

## Is it a plugin

- **The same few steps in many models** (two brackets a distance apart): a command, and a button for it.
- **A part of your own that takes sizes**: a class, with a button that inserts it. First look with `mt_find_class`: the library may have it.
- **The same question to the Chat again and again**: a Chat command.
- **Rules every agent must keep**: notes. A method with choices in it is a skill instead (write-a-skill).
- **Parts that need a method to use well** (bricks built up course by course): a skill inside the plugin, with a worked example that uses
  its classes. It is switched on and off with the plugin.
- **A part for one project only**: model it there. A plugin is for every project.
- **Reading a file, calling another program, a new kind of geometry**: that needs code, and a plugin holds none. Say so, and offer to note it
  as a missing tool (report-a-bug).

## Ask little

Ask what only the person knows and what changes the plugin, at most two or three things: what the button must make, which sizes are asked
each time. Names, icons and defaults you choose, and list in `assumed`.

## Write it in this order

1. Find the classes with `mt_find_class` and read their inputs with `mt_describe_class`. Never write an input you have not read there.
2. Write the command: its inputs, each with a default and its unit, then its steps. `{input}` puts a value in a step. The next step reads
   the one before as `steps.<name>.<output>`. Name the modules after an input, so the command can run twice in one model.
3. Write a class only when no library class will do: one `MT Name { ... }` file, its sizes as parameters with a default and a domain, its
   position as x, y, z. Give it a small check model that uses it, with how many solids that must make.
4. Give each button a label of one to three words and a tip that says what appears.
5. A skill, only when the parts need a method: the steps in order, the mistakes, "## Check before you finish", as write-a-skill says,
   and an example model that does what the steps teach. Agents copy the example more than they follow the text. Leave out its
   "// expected volume" line: the check builds the example, measures it and writes the line.

A command that makes two posts a distance apart:

    {"id": "post-pair", "label": "Post pair", "description": "Two round posts a distance apart along X.",
     "inputs": [{"name": "name", "description": "Name of the pair", "default": "post"},
                {"name": "span", "description": "Distance between their centres", "default": "120 mm"}],
     "steps": [{"command": "module.insert", "params": {"class": "Geometry.Points.PointXYZ", "name": "{name}BAt", "bindings": {"x": "{span}"}, "expose": false}},
               {"command": "module.insert", "params": {"class": "Geometry.Solids.Cylinder", "name": "{name}A"}},
               {"command": "module.insert", "params": {"class": "Geometry.Solids.Cylinder", "name": "{name}B", "bindings": {"base": "steps.{name}BAt.point"}}}]}

## Hand it over

Call `plugin_draft` once with all of it. It is tried on a copy of the library: the classes are built, the check models counted, each command
run on an empty model, each skill checked and its example built. Fix what it finds and call it again. Then tell the person in two lines what it adds and what you assumed, and that it
waits under Agentic > Plugins, where they press **Save plugin** and turn it on. You cannot install it, so never say that it is installed.

## Check before you finish

- Does every button make something on an empty model with its defaults?
- Is there a part, button or note nobody asked for? Take it out.
- Can the command run twice in one model without a name clash?
