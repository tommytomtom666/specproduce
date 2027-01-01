# Building the user interface

The app does not need Node to run, `studio/static/studio/app.css` is included. Rebuild only if you change classes in the templates:

    cd frontend
    npm install tailwindcss@4.3.5 @tailwindcss/cli@4.3.5
    npx @tailwindcss/cli -i app.css -o ../studio/static/studio/app.css --minify

## Code editor

`studio/static/studio/vendor/codemirror.js` is [CodeMirror 6](https://codemirror.net/) in one file. To update it, write `in.js` in an empty folder:

    export { basicSetup, EditorView } from "codemirror";
    export { python } from "@codemirror/lang-python";
    export { keymap } from "@codemirror/view";
    export { Prec } from "@codemirror/state";
    export { indentWithTab } from "@codemirror/commands";
    export { setDiagnostics } from "@codemirror/lint";

and bundle it there:

    npm install esbuild codemirror @codemirror/lang-python @codemirror/view @codemirror/state @codemirror/commands @codemirror/lint
    npx esbuild in.js --bundle --minify --format=esm --outfile=codemirror.js

## Texts and languages

The source language is English. The German texts are in `locale/de/LC_MESSAGES/`, the compiled `.mo` files are included, so the app does not need gettext to run.

| File | Texts | Maintained |
|---|---|---|
| `django.po` | templates, `{% translate "…" %}` | `django-admin makemessages -l de --no-location --ignore=node_modules`, then fill in |
| `messages.po` | everything Python writes: errors, log, status, names in the examples | by hand |
| `page.po` | `page.js`, `blocks.js` and `measure.js` in `studio/static/studio/` | by hand, those of `measure.js` also in `docs/examples/page.js` |

Python code writes and stores English, because the agents read the same texts. Templates translate them with `|say` when the page is shown, see `studio/wording.py`.
In `messages.po` `{}` stands for any text and `{n}` for a number, the translation refers to them as `{0}`, `{1}`.

After a change, compile and test:

    for x in django messages page; do msgfmt -c -o locale/de/LC_MESSAGES/$x.mo locale/de/LC_MESSAGES/$x.po; done
    python manage.py test studio.tests_language
