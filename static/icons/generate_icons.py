"""
Run this script once to generate placeholder app icons.
Requires: pip install Pillow
"""
try:
    from PIL import Image, ImageDraw, ImageFont
    import os

    def create_icon(size, path):
        img = Image.new('RGB', (size, size), '#0a0e1a')
        draw = ImageDraw.Draw(img)
        # Gradient-ish background circle
        cx, cy, r = size//2, size//2, size//2 - 4
        draw.ellipse([cx-r, cy-r, cx+r, cy+r], fill='#00d4ff')
        # Inner circle
        r2 = r - size//8
        draw.ellipse([cx-r2, cy-r2, cx+r2, cy+r2], fill='#0a0e1a')
        # Lightning bolt text
        font_size = size // 3
        try:
            font = ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf', font_size)
        except Exception:
            font = ImageFont.load_default()
        text = '⚡'
        try:
            bbox = draw.textbbox((0, 0), text, font=font)
            w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        except Exception:
            w, h = font_size, font_size
        draw.text((cx - w//2, cy - h//2), text, fill='#00d4ff', font=font)
        img.save(path, 'PNG')
        print(f'Created {path}')

    os.makedirs(os.path.dirname(__file__), exist_ok=True)
    icon_dir = os.path.dirname(os.path.abspath(__file__))
    create_icon(192, os.path.join(icon_dir, 'icon-192.png'))
    create_icon(512, os.path.join(icon_dir, 'icon-512.png'))

except ImportError:
    print("Pillow not installed. Creating minimal placeholder PNGs...")
    import struct, zlib, os

    def create_minimal_png(size, path, bg_color=(10,14,26)):
        # Create a minimal solid-color PNG without Pillow
        def png_chunk(chunk_type, data):
            c = chunk_type + data
            return struct.pack('>I', len(data)) + c + struct.pack('>I', zlib.crc32(c) & 0xffffffff)

        raw = b''
        for _ in range(size):
            row = b'\x00'
            for _ in range(size):
                row += bytes(bg_color)
            raw += row

        compressed = zlib.compress(raw, 9)
        ihdr = struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0)
        signature = b'\x89PNG\r\n\x1a\n'
        png = (signature +
               png_chunk(b'IHDR', ihdr) +
               png_chunk(b'IDAT', compressed) +
               png_chunk(b'IEND', b''))
        with open(path, 'wb') as f:
            f.write(png)
        print(f'Created placeholder {path}')

    icon_dir = os.path.dirname(os.path.abspath(__file__))
    create_minimal_png(192, os.path.join(icon_dir, 'icon-192.png'))
    create_minimal_png(512, os.path.join(icon_dir, 'icon-512.png'))
    print("Placeholder icons created. For proper icons, run with Pillow installed.")
