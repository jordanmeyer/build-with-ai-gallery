# Build with AI project gallery

The course team curates this static gallery. The initial ten listings are instructor-built examples. Each project owns its source and deployment.

Edit `site/apps.json` to change a listing. Store its preview under `site/assets/previews/`. Use the optional `buildStory` HTTPS URL for a public account of how the project was built or evaluated. The original example build records are in `projects/`. List student work only after all contributors separately approve the public listing, byline and contribution text. Private course projects stay off the gallery, including screenshots and build-story links. A public repository alone does not indicate gallery consent. The gallery address and repository are in `site/config.json`.

Run `python3 scripts/build.py` and `python3 scripts/serve.py`, then open the local address it prints. The build checks listing data, images and internal links. GitHub Pages uses the Actions workflow to deploy only `dist/` from `main`.
