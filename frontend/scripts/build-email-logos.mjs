/**
 * Builds the PNG logos used in emails from the SVG lockups in public/brand.
 * Email apps do not show SVG. Run `npm run build:email-logos` after the logo changes.
 */
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import sharp from 'sharp';

const brandDir = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'public', 'brand');

// Three times the 124x34 display size, for sharp logos on dense screens.
const WIDTH = 372;
const HEIGHT = 102;

for (const variant of ['ink', 'white']) {
    const target = path.join(brandDir, `email-logo-${variant}.png`);

    await sharp(path.join(brandDir, `lockup-${variant}.svg`), { density: 144 })
        .resize(WIDTH, HEIGHT, { fit: 'contain', position: 'left', background: { r: 0, g: 0, b: 0, alpha: 0 } })
        .png({ compressionLevel: 9 })
        .toFile(target);

    console.info(`Wrote ${path.relative(process.cwd(), target)}`);
}
