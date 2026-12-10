# Build with AI project gallery

The course team curates this static gallery. The initial ten listings are instructor-built examples. Each project owns its source and deployment.

Edit `site/apps.json` to change a listing. Store its preview under `site/assets/previews/`. The original example build records are in `projects/`. The gallery address and repository are in `site/config.json`.

Run `python3 scripts/build.py` and `python3 scripts/serve.py`, then open the local address it prints. The build checks listing data, images and internal links. GitHub Pages uses the Actions workflow to deploy only `dist/` from `main`.
