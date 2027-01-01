# Pages for the examples

These files create `studio/example/*/README.md`, `studio/example/*/output/` and the pages in `examples/`.
Change the sources here, not the generated files.

| File | Content |
|---|---|
| `texts.yaml` | Texts in English and German, one entry per example, in the order of the pages |
| `de.json` | German for texts of the specifications and results |
| `outputs.py` | Copies selected results out of the app, draws the FEM results and writes the compact 3D model |
| `pages.py` | Writes READMEs and pages, and names every text without a German version |
| `page.css`, `page.js` | Look, language switch and 3D view of the pages. Measuring comes from the app, `studio/static/studio/measure.js` |

After a change to an example:

```bash
export SPECPRODUCE_DATA=/tmp/specproduce-data
python manage.py migrate && python manage.py example     # builds all examples, about 11 GB of memory
python docs/examples/outputs.py 4_rope_cross_table       # without a name: all
python docs/examples/pages.py
```
