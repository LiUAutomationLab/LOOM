# Home page pictures

The Start screen shows two kinds of pictures, both baked from the running app, so they are always real models:

- `public/thumbs/<Model>.jpg`: the card picture of each sample.
- `public/showcase/<Model>-<n>.jpg` plus `public/showcase/index.json`: what the hero plays. Each step of a model's History is a frame: a picture of the model at that step and the real MT code that builds it. The hero types the code out, then fades the picture in as the last line lands, and moves to the next step. When a loop ends it picks another model at random.

There are two kinds of entry. A **film** (`film: true` in `SHOW`) bakes the real triangles of every History step into `showcase/<Model>-film.json`; the hero draws them live with three.js: the model bursts into glowing wireframe pieces, drifts, and is put back together step by step, each piece turning solid as it lands, while the code of each step is written down both sides. Click the film to pause it. A **picture** entry (`labels: [...]`) bakes a clean picture per step, and the hero types the code in the left panel and fades each picture in as its code lands.

`index.json` is `{ "plate": false, "models": [...] }`. Set `plate` to `true` to bring the drawn "Standoff" demo back into the rotation. Only the iPhone is listed for now. Pictures of other models that were baked (the Bicycle, Kernel showcase, B3 Sloped roof, B5 Woven curves, Sheet-metal bracket) are still in `public/showcase` and only show if they are listed in `index.json`; to bring the bicycle back, re-run the bake with `window.__bakeOnly` set to its path (see `bakeShowcase.js`).

## To showcase different models

1. Start the app (for example `python run_server.py`, as usual) and open it in a browser.
2. Edit the `SHOW` list at the top of `ui/tools/bakeShowcase.js`: for each model, its `.mt` path, a title, and either `film: true` or the History steps (`labels`, output names in order) to show as pictures. A film suits models of a few thousand triangles (the iPhone is about 14,000 and its file is 0.7 MB); a very heavy model such as the bicycle is better as pictures.
3. Start the receiver, which saves what the browser sends into `ui/public` and also serves the script:

   ```
   python ui/tools/showcase_receiver.py
   ```

4. In the browser console on the app, run:

   ```js
   (0, eval)(await (await fetch('http://127.0.0.1:3091/bakeShowcase.js')).text())
   ```

   Wait for `window.__bakeDone` to become `true` (a few minutes; large models are slower).
5. Add the code of each step, read from the `.mt` source (pass `--library` for each model library root that holds the models):

   ```
   python ui/tools/showcase_code.py --library model_library
   ```

6. Stop the receiver and run `npx vite build` in `ui`.

A model needs at least two of the listed steps in its History to be a showcase. A card for the model has to exist on the Start screen (see `SAMPLES` in `StartScreen.jsx`), because the script opens it from there.

## The ToolBox film (a packing film in three chapters)

`python ui/tools/bake_pack_film.py --library model_library` bakes `public/showcase/ToolBox-film.json` straight from the model, with no browser:
the compartments are the model's `// ---- name: caption` comments, each tool is a `module ToolBox.library.<Class>` line with the parts it
places, and the box is built again at nine values of `openFraction` and `lidAngle` so the film can close and open it for real (each part's
move between poses is one rigid transform; the bake stops if a part does not move rigidly). It adds the `ToolBox` entry to `index.json`
(`kind: "pack"`, three chapters) and keeps the others. The film is drawn by `src/PackFilm.jsx`; its timeline is `src/packFilm.js`
(tested by `test-pack-film.mjs`). Re-run the bake after changing the ToolBox model.

On the Start screen the file chip of the film window is a menu: pick any film, or one chapter of the ToolBox film, to keep playing it,
or "Play all" for the random rotation. The choice is remembered in the browser (`mt-hero-film`).
