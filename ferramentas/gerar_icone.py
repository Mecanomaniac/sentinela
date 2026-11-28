"""Gera icone.ico (Windows) e icone.png (Linux) do Sentinela: guardião dourado com núcleo de energia azul (desenho próprio)."""
import os

from PIL import Image, ImageDraw, ImageFilter

S = 1024  # desenha grande e reduz (bordas suaves)
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((24, 24, S - 24, S - 24), radius=210, fill="#17181c")

cx, cy = S // 2, S // 2 + 20

# brilho azul de fundo
brilho = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ImageDraw.Draw(brilho).ellipse((cx - 300, cy - 300, cx + 300, cy + 300), fill=(60, 200, 255, 120))
brilho = brilho.filter(ImageFilter.GaussianBlur(90))
mascara = Image.new("L", (S, S), 0)
ImageDraw.Draw(mascara).rounded_rectangle((24, 24, S - 24, S - 24), radius=210, fill=255)
img.paste(brilho, (0, 0), Image.composite(brilho, Image.new("RGBA", (S, S)), mascara).split()[3])
d = ImageDraw.Draw(img)

OURO, OURO_ESC, OURO_CLARO = "#e0a82e", "#9c6b12", "#ffd77a"

# lâminas laterais: duas "asas" afiladas que abraçam o núcleo
for lado in (-1, 1):
    pts = [(cx + lado * 120, cy - 250), (cx + lado * 330, cy - 120), (cx + lado * 360, cy + 70),
           (cx + lado * 250, cy + 250), (cx + lado * 170, cy + 120), (cx + lado * 215, cy - 20)]
    d.polygon(pts, fill=OURO)
    d.polygon([pts[0], pts[1], pts[2], (cx + lado * 215, cy - 20)], fill=OURO_CLARO)
    d.line(pts + [pts[0]], fill=OURO_ESC, width=14, joint="curve")

# crista superior e ponta inferior
d.polygon([(cx, cy - 400), (cx + 95, cy - 230), (cx, cy - 175), (cx - 95, cy - 230)], fill=OURO,
          outline=OURO_ESC, width=14)
d.polygon([(cx, cy - 400), (cx + 95, cy - 230), (cx, cy - 175)], fill=OURO_CLARO)
d.polygon([(cx - 70, cy + 230), (cx + 70, cy + 230), (cx, cy + 380)], fill=OURO, outline=OURO_ESC,
          width=14)

# núcleo de energia
halo = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ImageDraw.Draw(halo).ellipse((cx - 190, cy - 190, cx + 190, cy + 190), fill=(90, 220, 255, 230))
halo = halo.filter(ImageFilter.GaussianBlur(40))
img.alpha_composite(halo)
d = ImageDraw.Draw(img)
d.ellipse((cx - 135, cy - 135, cx + 135, cy + 135), fill="#3fc6ff", outline="#0b6f9e", width=12)
d.ellipse((cx - 90, cy - 90, cx + 90, cy + 90), fill="#9be7ff")
d.ellipse((cx - 45, cy - 45, cx + 45, cy + 45), fill="#ffffff")

saida = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "icone.ico")
img.resize((256, 256), Image.LANCZOS).save(
    saida, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.resize((256, 256), Image.LANCZOS).save(saida.replace(".ico", ".png"))  # Linux
print("ok", saida)
