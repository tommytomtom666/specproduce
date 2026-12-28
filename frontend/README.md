# Building the user interface

The app does not need Node to run, `studio/static/studio/app.css` is included. Rebuild only if you change classes in the templates:

    cd frontend
    npm install tailwindcss@4.3.5 @tailwindcss/cli@4.3.5
    npx @tailwindcss/cli -i app.css -o ../studio/static/studio/app.css --minify
