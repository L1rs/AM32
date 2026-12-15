# draws doc/polling-sector.svg: python3 doc/polling-sector.py doc/polling-sector.svg
import sys
W,H=1000,660; x0,x1=120,960; span=x1-x0; N=12; per=span/N; on=0.62
fx=lambda f:x0+f*span
xb,xc,xz=fx(.30),fx(.36),fx(.66)
C=dict(navy='#1F3A5F',blue='#2E7FD9',red='#D64545',orange='#F08A24',green='#2E9E5B',purple='#7B4BC4',grey='#8A94A6',ink='#24292F',faint='#C9D1DC')
o=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Inter,Helvetica,Arial,sans-serif" font-size="13" fill="{C["ink"]}">',
   f'<rect width="{W}" height="{H}" fill="#ffffff"/>']
def T(x,y,s,**k):
    a=' '.join(f'{p.replace("_","-")}="{v}"' for p,v in k.items()); o.append(f'<text x="{x:.1f}" y="{y:.1f}" {a}>{s}</text>')
def L(xa,ya,xb_,yb,col,w=1.5,dash=None):
    d=f' stroke-dasharray="{dash}"' if dash else ''; o.append(f'<line x1="{xa:.1f}" y1="{ya:.1f}" x2="{xb_:.1f}" y2="{yb:.1f}" stroke="{col}" stroke-width="{w}"{d} stroke-linecap="round"/>')
def badge(x,y,n,col):
    o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="{col}"/>'); T(x,y+4.5,n,fill='#fff',font_size='12',font_weight='700',text_anchor='middle')
def tri(x,y,col,op=1):
    o.append(f'<path d="M{x-6:.1f},{y+5:.1f} L{x+6:.1f},{y+5:.1f} L{x:.1f},{y-6:.1f} Z" fill="{col}" fill-opacity="{op}"/>')
T(x0-90,34,'One commutation step in polling mode',font_size='20',font_weight='700',fill=C['navy'])
T(x0-90,56,'The floating phase rises through zero; AM32 commutates a fixed time after it sees the zero cross.',font_size='13',fill=C['grey'])
for x,l,a in ((x0,'commutation','start'),(x1,'next commutation','end')): T(x,86,l,font_size='12',fill=C['grey'],text_anchor=a)

def panel(top,title,new):
    h=265; o.append(f'<rect x="{x0-100}" y="{top}" width="{span+120}" height="{h}" rx="10" fill="#F6F8FB"/>')
    T(x0-88,top+24,title,font_size='15',font_weight='700',fill=C['navy'])
    z=top+125; ycl=z-58; ylo=z+42; yhi=ylo-(x1-xc)*(ylo-z)/(xz-xc)
    if new:
        o.append(f'<rect x="{x0}" y="{top+40}" width="{xb-x0:.1f}" height="{h-52}" fill="{C["blue"]}" fill-opacity="0.12"/>')
        badge(x0+16,top+58,'1',C['blue']); T(x0+30,top+62,'blanking window',fill=C['blue'],font_weight='600')
    for x in (x0,x1): L(x,top+36,x,top+h-10,C['faint'],1,'4 4')
    T(x0-88,z+4,'phase',font_size='12',fill=C['grey']); L(x0,z,x1,z,C['faint'],1); T(x1+6,z+4,'0',font_size='12',fill=C['grey'])
    # demag clamp, back-EMF
    o.append(f'<rect x="{x0}" y="{ycl-4}" width="{xc-x0:.1f}" height="8" rx="4" fill="{C["red"]}"/>')
    T(x0+(26 if not new else 30),ycl-12 if not new else ycl-12,'demag: freewheeling current holds the phase up',fill=C['red'],font_size='12') if not new else T(xb+8,ycl-12,'lasts longer at high current',fill=C['red'],font_size='12')
    L(xc,ycl,xc,ylo,C['ink'],1.2); L(xc,ylo,x1,yhi,C['ink'],2.2)
    o.append(f'<circle cx="{xz:.1f}" cy="{z}" r="5" fill="#fff" stroke="{C["ink"]}" stroke-width="2"/>')
    T(xz+4,z+22,'true zero cross',font_size='12')
    # PWM-off misreads on the phase
    for k in range(N):
        m=x0+k*per+per*(on+1)/2
        if m>xc+4:
            y=ylo+(yhi-ylo)*(m-xc)/(x1-xc); L(m,y+3,m,y+17,C['orange'],2.2)
    if not new: T(fx(.70),ylo+8,'PWM off: this comparator',fill=C['orange'],font_size='12')
    if not new: T(fx(.70),ylo+23,'reads the phase too low',fill=C['orange'],font_size='12')
    # reading row with a small PWM trace
    yr=top+h-46; T(x0-88,yr+4,'readings',font_size='12',fill=C['grey'])
    p=''
    for k in range(N):
        a=x0+k*per; b=a+per*on; p+=f'M{a:.1f},{yr+8} L{a:.1f},{yr-8} L{b:.1f},{yr-8} L{b:.1f},{yr+8} L{a+per:.1f},{yr+8} '
    o.append(f'<path d="{p}" fill="none" stroke="{C["faint"]}" stroke-width="1.2"/>')
    T(x1+6,yr-4,'PWM',font_size='10',fill=C['grey'])
    if not new:
        step=per*50/62.5; xs=[x0+14+i*step for i in range(int((span-14)/step)+1)]
        for i,x in enumerate(xs):
            if i==2: continue
            o.append(f'<circle cx="{x:.1f}" cy="{yr}" r="4" fill="{C["grey"]}" fill-opacity="{1 if i<2 else 0.3}"/>')
        x=xs[2]; L(x-6,yr-6,x+6,yr+6,C['red'],3); L(x-6,yr+6,x+6,yr-6,C['red'],3)
        L(x,yr-14,x,top+40,C['red'],1.5,'5 4')
        T(x+8,ycl+26,'commutates here, far too early',fill=C['red'],font_weight='600',font_size='12')
        T(x0,yr+30,'a reading every 50 us, anywhere in the PWM cycle, takes the demag for the zero cross',fill=C['grey'],font_size='12')
    else:
        acc=None; seen=0; first=None
        for k in range(N):
            x=x0+k*per+per*on-3.5
            if x<xb: tri(x,yr,C['green'],.3)
            elif x<xc: o.append(f'<path d="M{x-6:.1f},{yr+5:.1f} L{x+6:.1f},{yr+5:.1f} L{x:.1f},{yr-6:.1f} Z" fill="#fff" stroke="{C["purple"]}" stroke-width="1.5"/>')
            elif first is None: first=x; tri(x,yr,C['purple'])
            else:
                tri(x,yr,C['green'])
                if x>xz:
                    seen+=1
                    if seen==2 and acc is None: acc=x
        badge(first+16,yr-30,'3',C['purple']); T(first+30,yr-26,'wait until a reading is before the zero cross',fill=C['purple'],font_weight='600',font_size='12')
        badge(x0+10,yr+26,'2',C['green']); T(x0+24,yr+30,'one reading per PWM cycle, 3 us before PWM off',fill=C['green'],font_weight='600',font_size='12')
        o.append(f'<path d="M{acc-6:.1f},{yr+16} l4,5 l9,-10" fill="none" stroke="{C["green"]}" stroke-width="2.5" stroke-linecap="round"/>')
        T(acc+12,yr+30,'zero cross accepted',fill=C['green'],font_size='12')
panel(100,'Stock AM32',False)
panel(385,'With the three changes',True)
T(x0-90,H-6,'',font_size='1')
o.append('</svg>'); open(sys.argv[1],'w').write('\n'.join(o))
