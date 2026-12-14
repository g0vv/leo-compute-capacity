"""Plot the two simulated seasonal series and annual means from script 22."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from matplotlib import font_manager
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
src = json.loads((ROOT / "results/radiator_roll.json").read_text(encoding="utf-8"))
ref, meta = src["runs"]["reference"], src["metadata"]
low, high = ref["exposure_m2"]
hot, cool = ref["ir_kw"]
assert ref["roll_deg"] == [0,90] and ref["ltan"] == 18

W,H = 1600,1000
bg,fg,dim,blue,amber = "#070e19","#f2f7ff","#adbdd0","#7cd9ff","#ffb976"
fig = plt.figure(figsize=(16,10),dpi=100,facecolor=bg)
ax = fig.add_axes((0,0,1,1))
ax.set(xlim=(0,W),ylim=(H,0))
ax.axis("off")
names = {f.name for f in font_manager.fontManager.ttflist}
sans = "Segoe UI" if "Segoe UI" in names else "DejaVu Sans"
code = "Consolas" if "Consolas" in names else "DejaVu Sans Mono"


def txt(x,y,text,px,color=fg,bold=False,mono=False,align="left"):
    ax.text(x,y,text,fontsize=px*.72,color=color,va="center",ha=align,
            family=code if mono else sans,weight="bold" if bold else "normal")


def line(x,y,xx,yy,c="#2a3a50",w=1):
    ax.plot([x,xx],[y,yy],color=c,lw=w,solid_capstyle="round")


txt(74,54,"STARLITICS    /    ORBITAL COMPUTE",22,blue,True,True)
txt(1526,54,"DESIGN STUDY    •    PRELIMINARY",21,dim,False,True,"right")
txt(72,134,"Same Sun angle. Different debris exposure.",66,fg,True)
txt(75,212,f"Roll a {meta['panel_area_m2']:.0f} m² radiator 90° while keeping its edge toward the Sun.",34)
txt(75,263,f"Model at {ref['height_km']:.0f} km   /   {ref['inc_deg']}° inclination   /   Dusk ascending node   /   Two-sided panel",25,dim)
line(74,312,1526,312)

txt(75,369,"Area exposed to catalogue flux",34,fg,True)
txt(75,415,"Seasonal values averaged over each orbit, m²",24,dim)
x0,x1,y0,y1 = 148,886,765,461
X = lambda f: x0+(x1-x0)*f
Y = lambda v: y0-(y0-y1)*v/150
for i in [0,50,100,150]:
    line(x0,Y(i),x1,Y(i),"#304156" if i else "#8190a3")
    txt(x0-17,Y(i),str(i),22,dim,mono=True,align="right")
for j,month in enumerate(["Mar","Jun","Sep","Dec","Mar"]):
    x = X(j/4)
    line(x,y0,x,y0+7,dim)
    txt(x,y0+34,month,23,dim,mono=True,align="center")
for row,c in zip(ref["seasonal_exposure_m2"],[blue,amber]):
    a = np.r_[row,row[0]]
    x = X(np.linspace(0,1,len(a)))
    ax.plot(x,Y(a),color=c,linewidth=3.5,solid_capstyle="round")
    for j in np.linspace(0,len(row),5).astype(int):
        ax.add_patch(Circle((x[j],Y(a[j])),6,color=c,ec=bg,lw=1.5))
txt(x0+19,Y(85),"Edge toward Earth",24,amber,True)
txt(x0+19,Y(68),"Face tilted toward Earth",24,blue,True)
line(953,354,953,809)
txt(1015,367,"Annual means",32,fg,True)
txt(1015,415,"Projected area   /   Earth IR absorbed",24,dim)
for y,t,c,a,q in [(475,"Edge toward Earth",amber,high,cool),(612,"Face tilted toward Earth",blue,low,hot)]:
    txt(1015,y,t,24,c,True)
    txt(1015,y+54,f"{a:.1f} m²",43,fg,True)
    txt(1240,y+54,"/",36,"#576b82")
    txt(1285,y+54,f"{q:.1f} kW",43,fg,True)
line(1015,720,1526,720)
txt(1015,767,f"−{1-low/high:.0%} area",35,blue,True)
txt(1255,767,f"+{hot-cool:.1f} kW IR",35,amber,True)
line(74,853,1526,853)
txt(75,899,"Exposure is geometric. The model omits small untracked fragments, impact damage and reflected sunlight.",24,dim)
txt(75,949,"M. Gofryk   /   Starlitics     •     Orbital elements from J. McDowell, GCAT, CC BY 4.0     •     10 Dec 2026 snapshot",20,dim)
fig.savefig(ROOT / "docs/radiator-roll.png",dpi=100,facecolor=bg)
plt.close(fig)

fixed = next(r for r in src["matched"] if r["temperature_c"]==60 and r["ir_load"]=="peak")
area_a, area_b = fixed["physical_m2"]
expo_a, expo_b = fixed["exposure"][0]["effective_m2"]
extra = fixed["area_increase_fraction"]
benefit = fixed["exposure"][0]["reduction_fraction"]
fig = plt.figure(figsize=(16,10),dpi=100,facecolor=bg)
ax = fig.add_axes((0,0,1,1))
ax.set(xlim=(0,W),ylim=(H,0))
ax.axis("off")
txt(74,54,"STARLITICS    /    ORBITAL COMPUTE",22,blue,True,True)
txt(1526,54,"DESIGN STUDY    •    PRELIMINARY",21,dim,False,True,"right")
txt(72,134,"What if both panels must cool 175 kW?",66,fg,True)
txt(75,210,f"Tilting a face toward Earth needs {extra:.1%} more panel area to handle the extra infrared heat.",31)
txt(75,260,"Both panels stay edge-on to the Sun   /   575 km   /   97.7°   /   Dusk ascending node",25,dim)
line(74,310,1526,310)
for i,(title,amounts,caption) in enumerate([
    ("Required panel area",[area_b,area_a],"Peak Earth IR load, two faces at 60°C"),
    ("Area exposed to catalogue flux",[expo_b,expo_a],"Annual mean, weighted by relative speed and density")]):
    x = 75+i*751
    txt(x,371,title,34,fg,True)
    txt(x,419,caption,23,dim)
    for k,(a,c,s) in enumerate(zip(amounts,[amber,blue],["Edge toward Earth","Face tilted toward Earth"])):
        y = 494+106*k
        txt(x,y,s,25,c,True)
        txt(x+655,y,f"{a:.1f} m²",31,fg,True,align="right")
        ax.barh(y+42,655,left=x,height=14,color="#223246")
        ax.barh(y+42,655*a/180,left=x,height=14,color=c)
line(74,705,1526,705)
txt(75,764,f"With catalogue directions, projected area falls {benefit:.0%}.",39,blue,True)
txt(75,826,f"With directions equally likely from all sides, it grows {extra:.1%}. Actual small debris is the open question.",29)
txt(75,902,"Ideal plates with IR absorptivity and emissivity of 0.9. No albedo, shielding, damage model or failure prediction.",23,dim)
txt(75,949,"M. Gofryk   /   Starlitics     •     Orbital elements from J. McDowell, GCAT, CC BY 4.0     •     10 Dec 2026 snapshot",20,dim)
fig.savefig(ROOT / "docs/radiator-equal-heat.png",dpi=100,facecolor=bg)
plt.close(fig)

