"""One transparent Pillow layer per caption group at master resolution."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from functools import lru_cache
from pathlib import Path
import os, shutil, subprocess

@lru_cache(None)
def face(family, size):
    key = {'Inter':'ASDK_INTER_BOLD','Barlow Condensed':'ASDK_BARLOW_BOLD'}[family]
    path = os.environ.get(key)
    if not path and shutil.which('fc-match'):
        path = subprocess.check_output(['fc-match','-f','%{file}',family+':style=Bold'], text=True)
    if not path or not Path(path).is_file():
        raise RuntimeError(f'Set {key} to the static {family} Bold font file')
    font = ImageFont.truetype(path,size)
    if font.getname() != (family,'Bold') or _variable(font):
        raise RuntimeError(f'Expected static {family} Bold at {path}')
    return font

def _variable(font):
    try:
        return bool(font.get_variation_axes())
    except (OSError, AttributeError):
        return False

def layer(words, watermark='@yourhandle'):
    text = ' '.join(words.split())
    if len(text.split()) > 3:
        raise ValueError('Split into groups of 1–3 words')
    out = Image.new('RGBA',(1296,2304))
    def draw(value, family, size, y, stroke, opacity):
        f = face(family,size)
        box = f.getbbox(value,stroke_width=stroke)
        if box[2]-box[0] > 948:
            raise ValueError('Split or rephrase oversized text: '+value)
        p = (648-round((box[0]+box[2])/2),y-round((box[1]+box[3])/2))
        if stroke:
            shadow = Image.new('RGBA',out.size)
            ImageDraw.Draw(shadow).text((p[0],p[1]+4),value,font=f,fill=(0,0,0,110),stroke_width=stroke)
            out.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(3)))
        ImageDraw.Draw(out).text(p,value,font=f,fill=(255,255,255,opacity),
                                stroke_width=stroke,stroke_fill=(12,17,23,255))
    if watermark:
        draw(watermark,'Barlow Condensed',60,138,0,102)
    if text:
        draw(text,'Inter',104,1797,5,255)
    return out
