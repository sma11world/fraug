# Your own character

This goes from an idea to a character other people can use in a chat. Steps 1, 2 and 7 are free. The
rest cost what you choose to make: a profile picture is 1 picture and a meme is 3, at the price in
`config.json` (today $0.04 a picture). Your monthly cap holds throughout.

You need a Mac or Linux computer, git, Python 3.11, and 1 to 4 pictures of your character. Good
pictures show the whole head clearly, on a plain background, at least 512 pixels wide.

## 1. Make the project (free)

```sh
git clone --depth 1 https://github.com/sma11world/fraug.git
cd fraug
make setup
.venv/bin/fraug new-character ../robo
```

It asks for a name, one line on what it is, the pictures, and two things you can leave out: a
Cardano policy ID and where you'll publish it. It shows what it will write and asks before it does.
`../robo` is then a project of its own, with its own git history: the engine, and a starter
character in `character/`. The rest of this guide happens there.

```sh
cd ../robo
make setup
make test
```

## 2. Your key and cap (free)

```sh
.venv/bin/fraug init --cap 20
```

That's your monthly limit in dollars, then your [fal key](https://fal.ai/dashboard/keys), typed
hidden. Both stay on your computer. More: [running it](running.md).

## 3. A first picture and a first meme (about $0.16)

```sh
.venv/bin/fraug run
```

Open http://127.0.0.1:8765. On **SKIN**, upload any character picture and press **Fraugify** (1
picture, about $0.04). On **Meme**, drop in a meme (3 pictures, about $0.12).

Look at them at full size next to your own pictures. Is it your character, at first glance? Did only
the costume come from the figure?

## 4. Fix the prompt and the rules (a few pictures)

The starter's wording is general, so the first pictures are usually close but not right.

1. **`character/prompts.toml` first.** Say what makes your character itself and must never change:
   the shape of its head, its eyes and mouth, what it's made of. Plain and concrete works best: "two
   round white eyes on top of a flat head", not "cute eyes".
2. **Then `character/rules.toml`.** When the same thing goes wrong twice, add one sentence that says
   what the picture shows instead. Each `[reasons.<key>]` is a button on the review page with the
   fix it adds to a redo.
3. Press **Run again** on the same picture (1 picture) and compare. The page uses the files as they
   are now, with no restart.

Change one thing at a time, and use the same two or three pictures to compare. Expect to do this
often: fraug's own rules came from reviewing more than 1,600 SKINs.

Run `make check-character` after each edit. It says what is wrong, and what is still missing before
you publish.

## 5. Add a collection, if it has one (free)

```sh
.venv/bin/fraug add-collection
```

This gives it a shared gallery and lets you teach its traits: [collections](collections.md). A
mascot needs none.

## 6. Review and teach (what you choose to make)

Make some pictures, then judge them on the **REVIEW** tab: ♥ approves one, and a click on a picture
sends it back with a reason. With a collection, `make batch N=20` makes 20 at once (20 pictures,
about $0.80), and a trait that keeps failing gets its own rule: [teaching](teaching.md).

Without a collection, the reasons and notes you use most tell you what to change in
`character/rules.toml`.

## 7. Publish it (free)

1. Say in `README.md` what others may do with your character's pictures. The code's license (MIT)
   doesn't cover them.
2. Make an empty repo, for example on GitHub, and put its address in `character/character.toml` as
   `home`. If you'll publish the skill too, add its address at the end of the file:

   ```toml
   [skill]
   home = "https://github.com/you/robo-skin"
   ```

3. `make check-character test lint`, then commit and push. CI runs the same checks on every pull
   request.
4. `make skill` writes the chat skill next to the project. Commit and push that folder to its own
   repo. People install it with one `git clone`: [the chat skill](skill.md).

Before you push, look at what's in it: `git log --stat`. Your key, your spending and the pictures
you made are in files git ignores, so they're never included.

## Later: a newer engine

```sh
git fetch fraug
.venv/bin/fraug update
make setup test
```

`fraug update` replaces the engine's files (`src/`, `tests/`, `docs/` and the build files) with the
newest version's and leaves the change staged, for you to look at and commit. It never touches
`character/`, `config.json` or `README.md`. Don't use `git merge` for this: it would mix fraug's
character into yours.

So keep your own changes in `character/`. If you change the engine itself, an update replaces that;
better to propose it to fraug.

## Every file of a character

| In `character/` | What it does |
|---|---|
| `character.toml` `name`, `description` | The words chat, the page and the skill use |
| `character.toml` `article`, `plural` | For names where "a" or an added "s" is wrong |
| `character.toml` `references`, `refs/` | The pictures every new one starts from |
| `character.toml` `plain` | What memes use until you pick a try: "Memes use the original …" |
| `character.toml` `note_example` | The example note in chat and on the page |
| `character.toml` `accent` | The page's colour (`#rrggbb`; a neutral grey without it) |
| `character.toml` `home` | Where the project is published |
| `character.toml` `[[quick_notes]]` | One-click notes on the REVIEW tab (`label`, `text`) |
| `prompts.toml` | What the image model is told (below) |
| `rules.toml` `general` | The rules sent with every profile picture |
| `rules.toml` `[reasons.<key>]` | The REVIEW tab's "why" buttons: `label`, and the `fix` a redo gets |
| `collections/<slug>/` | One NFT collection: its rules, gallery and picks |
| `character.toml` `default_collection` | The one used first; `add-collection` writes it |
| `character.toml` `[skill]`, `skill/` | The [chat skill](skill.md)'s name, address and extra words |
| `tests/` | Tests about this character only; `make test` runs them too |

The wording in `prompts.toml`. Only `pfp` is required:

| Key | Used for | May contain |
|---|---|---|
| `pfp` | A profile picture. The rules follow it. | `{base}` ("Image 1 shows"), `{last}` (the number of the figure's image), `{figure}` (what that image is) |
| `meme` | A meme, with the plain character | `{refs}` ("Image 2 shows"), `{name}`, `{description}` |
| `meme_chosen` | A meme, with one look you chose | the same |
| `refine` | Changing one thing in a finished picture | `{note}`, `{name}`, `{description}` |
