# Vendored front-end assets (ADR-013: no CDN, CSP `'self'`)

| Package | Version | Source | npm integrity (verified 2026-12-16) |
|---|---|---|---|
| bootstrap | 5.3.9 | registry.npmjs.org (`npm pack`) | sha512-20cU0rcfw8WdxtVbmfU+xT2EjvVTw9Ror/h1Qvd7DXCujRg8OO9mdBCsmTHdJFf3BuadmBNJtgIuUXsBqSkk/w== |
| bootstrap-icons | 1.13.2 | registry.npmjs.org (`npm pack`) | sha512-fAU1Ly3dH7hwRg+CB8EZ0Vl0fF80zgXHeUVJyfUOKzoURr+TbwISbCW5tKUoQLERaWYG2emTCybcPbD96hdD1A== |

Files copied: `dist/css/bootstrap.min.css`, `dist/js/bootstrap.bundle.min.js`, `font/bootstrap-icons.min.css`, `font/fonts/*`, LICENSE files.
Only change: the trailing `sourceMappingURL` comment was removed from the two Bootstrap files because the `.map` files are not shipped (ManifestStaticFilesStorage would fail on the missing reference).
