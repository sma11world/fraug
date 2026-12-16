# {skill}

A skill that lets Claude turn any picture or NFT into a **{name}**: {description}. Ask for a
profile picture, or drop in a meme and get it back with {names} in place of its people.

![{name}](assets/{picture})

## Install

You need a Mac or Linux computer, Python 3.11, and your own [fal.ai](https://fal.ai) account: you
pay for your own pictures.

<!-- if published -->
```sh
git clone {skill_home}.git ~/.claude/skills/{skill}
```

Then start Claude Code and say:
<!-- end -->
<!-- if unpublished -->
Copy this folder to `~/.claude/skills/{skill}`. Then start Claude Code and say:
<!-- end -->

- "set up {name}"
- "make me {a_name} from ~/Pictures/me.png"
- "turn this meme into {names}: ~/Desktop/meme.png"
- "make {a_name} of {asset}"

Claude finds the tool that makes the pictures, or offers to get it, and walks you through the rest.

**Where it works:** Claude Code, and Claude Desktop with the chat tools connected
([setup](references/setup.md)). Claude in a browser or on a phone can't make pictures with it,
because the tool and your key stay on your computer.

## What to expect

- **You're asked before anything is paid.** Claude says what it will make and what it costs.
- **Your key never goes through Claude.** You type it into your own terminal. A monthly cap you
  choose is checked before every paid picture.
<!-- if collection -->
- **SKINs that exist are free.** If someone already shared one for your NFT, you get that.
<!-- end -->
- **You decide what's kept.** Claude never approves a picture for you.
<!-- if about -->

{about}
<!-- end -->

## More

[Setup and problems](references/setup.md) · [House rules](references/rules.md) ·
[Reviewing](references/reviewing.md) · [{changing}](references/contributing.md) ·
[Words](references/lingo.md)
<!-- if home -->

<!-- if collection -->
The tool, the gallery and the rules live at {home}.
<!-- end -->
<!-- if no_collection -->
The tool and the rules live at {home}.
<!-- end -->
<!-- end -->

This skill is written by `fraug skill` from that project, so change it there, not here.
