#!/usr/bin/env python3
"""Dibuja la capa transparente (el mando con sus etiquetas) que GameFix pone sobre el fondo del menú «Mando» de Max Payne 1.
Solo se usa al desarrollar: escribe gamefix/datos/mp1-mando-capa.z (640x480, BGRA, de arriba abajo, comprimida con zlib).
La capa es dibujo propio; el fondo del juego NO se guarda aquí, se lee de la instalación del usuario al aplicar la receta.
Necesita Pillow y las fuentes Noto Sans Condensed. Uso: python3 tools/dibujo_mando_mp1.py"""
import os, sys, zlib
from PIL import Image, ImageDraw, ImageFont
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gamefix", "datos", "mp1-mando-capa.z")
ov=Image.new("RGBA",(1280,720),(0,0,0,0)); d=ImageDraw.Draw(ov)
F="/usr/share/fonts/google-noto/NotoSans-Condensed%s.ttf"
def f(n,b=False):
    try: return ImageFont.truetype(F%("Bold" if b else "Medium"),n)
    except Exception: return ImageFont.truetype("/usr/share/fonts/google-noto/NotoSans-Regular.ttf",n)
fl,fb,fs=f(21),f(21,True),f(19)
LINE=(214,214,208,255); DIM=(150,150,146,255); TXT=(232,230,222,255)
# panel
d.rounded_rectangle((660,96,1262,632),18,fill=(6,8,10,150),outline=(120,120,116,160),width=2)
d.text((961,108),"MANDO",font=f(26,True),fill=TXT,anchor="ma")
cx,cy=961,318
k=0.84
def P(x,y): return (cx+x*k,cy+y*k)
def R(x0,y0,x1,y1): return (cx+x0*k,cy+y0*k,cx+x1*k,cy+y1*k)
W=max(2,round(3*k))
BODY=(24,25,27,255)
d.rounded_rectangle(R(-150,-62,150,62),int(48*k),fill=BODY,outline=LINE,width=W)
for gx in (-112,112):
    d.ellipse(R(gx-52,10,gx+52,112),fill=BODY,outline=LINE,width=W)
d.rounded_rectangle(R(-146,-58,146,58),int(44*k),fill=BODY)
for gx in (-112,112):
    d.ellipse(R(gx-49,13,gx+49,109),fill=BODY)
d.rounded_rectangle(R(-146,-58,146,40),int(44*k),fill=BODY)
for sx in (-1,1):
    x0=sx*100
    d.rounded_rectangle(R(x0-34,-108,x0+34,-72),int(12*k),fill=(34,35,38,255),outline=LINE,width=W)
    d.rounded_rectangle(R(x0-48,-66,x0+48,-52),int(7*k),fill=(34,35,38,255),outline=LINE,width=W)
def stick(x,y,r=27):
    d.ellipse(R(x-r,y-r,x+r,y+r),fill=(12,12,13,255),outline=LINE,width=W); d.ellipse(R(x-r+9,y-r+9,x+r-9,y+r-9),outline=DIM,width=2)
stick(-92,-14); stick(34,44)
dx,dy=-34,44
for a_ in ((dx-8,dy-27,dx+8,dy+27),(dx-27,dy-8,dx+27,dy+8)): d.rounded_rectangle(R(*a_),3,fill=(12,12,13,255),outline=LINE,width=2)
d.rectangle(R(dx-6,dy-25,dx+6,dy+25),fill=(12,12,13,255)); d.rectangle(R(dx-25,dy-6,dx+25,dy+6),fill=(12,12,13,255))
bx,by=92,-14
for l,(ox,oy),c in (("Y",(0,-25),(190,170,70)),("X",(-25,0),(80,120,180)),("B",(25,0),(180,80,70)),("A",(0,25),(90,150,90))):
    d.ellipse(R(bx+ox-14,by+oy-14,bx+ox+14,by+oy+14),fill=(18,18,20,255),outline=c+(255,),width=W)
    d.text(P(bx+ox,by+oy),l,font=f(16,True),fill=c+(255,),anchor="mm")
for x in (-16,16): d.ellipse(R(x-7,-21,x+7,-7),fill=(18,18,20,255),outline=LINE,width=2)
def lab(x,y,lines,al):
    for i,t in enumerate(lines):
        d.text((x,y+i*24),t,font=fb if i==0 else fl,fill=TXT,anchor=("ra" if al=="r" else "la"))
def ln(p): d.line(p,fill=DIM,width=2,joint="curve")
L=cx-150*k-8; Rr=cx+150*k+8
lab(L,196,["Tiempo bala","y esquiva"],"r");  ln([(L+4,212),P(-100,-90)])
lab(L,252,["Arma anterior"],"r");            ln([(L+4,264),P(-146,-59)])
lab(L,304,["Mover","clic: agacharse"],"r");  ln([(L+4,318),P(-100,-14)])
lab(L,380,["Tipo de arma"],"r");             ln([(L+4,392),P(dx-24,dy+4)])
lab(Rr,196,["Disparar"],"l");                ln([(Rr-4,212),P(100,-90)])
lab(Rr,252,["Arma siguiente"],"l");          ln([(Rr-4,264),P(146,-59)])
for i,(l,t,c) in enumerate((("Y","Usar",(190,170,70)),("X","Recargar",(80,120,180)),("B","Analgésicos",(180,80,70)),("A","Saltar",(90,150,90)))):
    y=288+i*23; d.text((Rr,y),l,font=fb,fill=c+(255,)); d.text((Rr+22,y),t,font=fl,fill=TXT)
lab(Rr,392,["Apuntar y cámara","clic: zoom"],"l"); ln([(Rr-4,404),P(60,44)])
# leyenda inferior
d.line((690,462,1232,462),fill=(120,120,116,150),width=1)
def tri(x,y,dirn,c=TXT):
    p={"u":[(x,y-8),(x-8,y+7),(x+8,y+7)],"d":[(x,y+8),(x-8,y-7),(x+8,y-7)],"l":[(x-8,y),(x+7,y-8),(x+7,y+8)],"r":[(x+8,y),(x-7,y-8),(x-7,y+8)]}[dirn]
    d.polygon(p,fill=c)
d.text((690,474),"Cruceta · tipo de arma",font=fb,fill=TXT)
for i,(dr,t) in enumerate((("u","Pistolas"),("r","Escopetas"),("d","Automáticas"),("l","Granadas"))):
    x=702+(i%2)*270; y=512+(i//2)*32; tri(x,y+11,dr); d.text((x+22,y),t,font=fl,fill=TXT)
d.text((690,584),"View: guardar  ·  Menú: pausa  ·  Al morir, Y carga",font=fl,fill=(190,188,180,255))
small=ov.convert("RGBa").resize((640,480),Image.LANCZOS).convert("RGBA")
raw=bytearray()
for r,g,b_,a_ in small.getdata():
    raw += bytes((b_,g,r,a_))
os.makedirs(os.path.dirname(OUT),exist_ok=True)
open(OUT,"wb").write(zlib.compress(bytes(raw),9))
print("escrito",OUT,len(raw),"->",os.path.getsize(OUT))
