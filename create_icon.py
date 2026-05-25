"""
Gera o icon.ico do Disparador de Promocoes a partir da imagem base.
Execute: python create_icon.py
"""

from PIL import Image, ImageDraw
import os

def create_rounded_mask(size, radius):
    mask = Image.new('L', size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, size[0], size[1]), radius=radius, fill=255)
    return mask

def main():
    base_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
    input_path = os.path.join(base_path, 'icon_base.png')
    output_path = os.path.join(base_path, 'icon.ico')

    if not os.path.exists(input_path):
        print(f"Erro: {input_path} não encontrado!")
        return

    img = Image.open(input_path).convert("RGBA")
    
    # Criar mascara arredondada para o icone
    mask = create_rounded_mask(img.size, radius=int(img.size[0] * 0.225))
    
    # Aplicar a mascara na imagem base
    rounded_img = Image.new('RGBA', img.size, (0, 0, 0, 0))
    rounded_img.paste(img, (0, 0), mask=mask)
    
    # Salva como .ico multi-resolucao usando a funcionalidade nativa do PIL
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    rounded_img.save(
        output_path,
        format='ICO',
        sizes=sizes
    )
    print(f'icon.ico gerado com sucesso em {output_path}.')

if __name__ == '__main__':
    main()
