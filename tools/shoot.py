import asyncio, sys
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path('/workspace/site-build')
OUT = ROOT / 'assets'
OUT.mkdir(exist_ok=True)

# name, path, viewport w,h, clip_h (None = viewport only, 'full' = whole page), jpeg quality, scale,
# skip_demo_bar (crop the top sample notice strip out of the shot)
TARGETS = [
    ('goyojae-desktop', 'goyojae/index.html', 1440, 900, None, 82, 1, False),
    ('goyojae-mobile', 'goyojae/index.html', 390, 844, 860, 74, 2, True),
    ('qr-mobile', 'qr-sample/index.html', 390, 844, 860, 76, 2, True),
    ('portfolio-desktop', 'index.html', 1440, 900, None, 82, 1, False),
    ('portfolio-mobile', 'index.html', 390, 844, 'full', 78, 2, False),
]

async def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for name, rel, w, h, clip_h, q, scale, skip_bar in TARGETS:
            if only and only not in name:
                continue
            ctx = await b.new_context(viewport={'width': w, 'height': h},
                                      device_scale_factor=scale,
                                      is_mobile=(w < 600),
                                      has_touch=(w < 600))
            pg = await ctx.new_page()
            await pg.goto((ROOT / rel).resolve().as_uri(), wait_until='load')
            await pg.wait_for_timeout(700)
            await pg.evaluate("""async () => {
                const step = window.innerHeight;
                for (let y = 0; y < document.body.scrollHeight; y += step) {
                    window.scrollTo(0, y);
                    await new Promise(r => setTimeout(r, 110));
                }
                window.scrollTo({top: 0, behavior: 'instant'});
                await new Promise(r => setTimeout(r, 500));
            }""")
            top = 0
            if skip_bar:
                top = await pg.evaluate("""() => {
                    const bar = document.querySelector('.demo-bar');
                    return bar ? Math.round(bar.offsetHeight) : 0;
                }""")
                await pg.evaluate("y => window.scrollTo({top: y, behavior: 'instant'})", top)
                await pg.wait_for_timeout(450)
            path = OUT / f'{name}.jpg'
            if clip_h is None or skip_bar:
                await pg.screenshot(path=str(path), type='jpeg', quality=q)
            else:
                if clip_h == 'full':
                    height = await pg.evaluate("() => document.documentElement.scrollHeight")
                else:
                    height = clip_h
                await pg.screenshot(path=str(path), type='jpeg', quality=q,
                                    clip={'x': 0, 'y': top, 'width': w, 'height': height - top})
            print(name, path.stat().st_size, 'bytes', 'top=', top)
            await ctx.close()
        await b.close()

asyncio.run(main())
