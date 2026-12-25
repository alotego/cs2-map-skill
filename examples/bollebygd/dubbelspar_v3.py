import sys,json,numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
W=sys.argv[1]
# --- 1757 flyttas ut från spåret nära broarna
f=W+'/bollebygd_v3/linjer.json';J=json.load(open(f,encoding='utf-8'));p=np.array(J['vag']['1757']);r=np.array(J['vag']['rail'])
X=np.array([(-2911,-5981),(4746,-3785),(5645,-3423)],float)
def rs(p,st):
    s=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))];q=np.linspace(0,s[-1],max(2,round(s[-1]/st)+1));return np.c_[np.interp(q,s,p[:,0]),np.interp(q,s,p[:,1])]
# --- spåret flyttas några meter bort från å (33 m till mitten) och sjö (17 m till kanten)
lm=np.load('bollebygd_v3/lakemask.npy');y,x=np.nonzero(lm);sj=np.c_[x*3.5+1.75-7168,7168-y*3.5-1.75];d=cKDTree(r).query(sj)[0];sj=sj[d<60]
a=np.vstack([rs(np.array(q),3) for q in J['a'].values()]);ta,ts=cKDTree(a),cKDTree(sj);r0=r.copy();dA=ta.query(r)[0];bro=np.zeros(len(r),bool)
for c in [(-5041,-6540),(-4449,-6400)]:bro|=np.hypot(*(r-c).T)<160
for _ in range(10):
    mv=np.zeros_like(r)
    for tt,pts,mal in((ta,a,33.),(ts,sj,17.)):
        d,i=tt.query(r);v=(r-pts[i])/np.maximum(d,1)[:,None];mv+=v*(np.clip(mal-d,0,3)*(~bro))[:,None]
    r=r+gaussian_filter1d(mv,4,axis=0)*.8
r=gaussian_filter1d(r,2.5,axis=0,mode='nearest');r[0],r[-1]=r0[0],r0[-1];r=rs(r,10)
print('spåret flyttat max %.0f m, minst till å %.0f, till sjö %.0f'%(cKDTree(rs(r0,2)).query(r)[0].max(),ta.query(r)[0][np.hypot(*(r-(-5041,-6540)).T)>160].min(),ts.query(r)[0].min()));J['vag']['rail']=r.round(1).tolist()
R=rs(r,4);T=np.gradient(R,axis=0);T/=np.hypot(*T.T)[:,None];tr=cKDTree(R);p0=p.copy()
for _ in range(8):
    d,i=tr.query(p);n=np.c_[-T[i,1],T[i,0]];sd=((p-R[i])*n).sum(1);dx=np.min([np.hypot(*(p-x).T) for x in X],0)
    mal=27+11*np.clip((330-dx)/120,0,1);need=np.minimum(mal,np.maximum(0,dx-10)*.6)*(np.abs(p).max(1)<7100)
    mv=np.where(np.abs(sd)<need,np.sign(sd)*(need-np.abs(sd)),0);p=p+gaussian_filter1d(n*mv[:,None],3,axis=0)
p=rs(gaussian_filter1d(p,1.2,axis=0,mode='nearest'),10);p[0]=p0[0];p[-1]=p0[-1]
print('1757 flyttad max %.0f m'%cKDTree(rs(p0,2)).query(p)[0].max());J['vag']['1757']=p.round(1).tolist();json.dump(J,open(f,'w',encoding='utf-8'),ensure_ascii=False)
# --- forma_v3: planskilt 1757/rail + bredare bana
g=W+'/skript/forma_v3.py';s=open(g,encoding='utf-8').read()
def byt(a,b):
    global s;assert s.count(a)==1,(s.count(a),a);s=s.replace(a,b)
byt("'rail': (0.015, 6, 28, 500)","'rail': (0.015, 10, 26, 500)")
byt("S = lambda t:","SKILT = [((-2911, -5981), '1757', -3.3), ((4746, -3785), '1757', -2.4), ((5645, -3423), 'rail', 5.0)]   # OSM bridge=yes: (plats, vad som går över, spårets höjdändring)\nS = lambda t:")
byt("    order = ['V40', 'rail',","    for x, over, dz in SKILT: i = near('rail', x); fix['rail'].append((i, Z['rail'][i] + dz, 25, 0.02))\n    order = ['V40', 'rail',")
byt("                for x in xs: fix[k].append((near(k, x), Z[a][near(a, x)], 12, SPEC[k][0]))",
"""                for x in xs:
                    sk = [o for q, o, _ in SKILT if {k, a} == {'1757', 'rail'} and np.hypot(*(np.array(q) - x)) < 60]
                    fix[k].append((near(k, x), Z[a][near(a, x)] + (0 if not sk else CLEAR if sk[0] == k else -CLEAR), 25 if sk else 12, SPEC[k][0]))""")
byt("        W = w ** 2 /","""        if k in ('rail', '1757'):                                    # öppning under de nya broarna
            for x, over, _ in SKILT:
                if over != k: continue
                u = 'rail' if k == '1757' else '1757'; yy, xx = np.mgrid[0:N, 0:N]; nar = np.hypot(xx * PX - H - x[0], H - yy * PX - x[1]) < 170
                V = np.array([q for q in L[u] if np.hypot(*(q - np.array(x))) < 260]); V = np.vstack([V[:-1] + (V[1:] - V[:-1]) * t for t in (0, .25, .5, .75)]); from scipy.spatial import cKDTree
                ry, rx = np.nonzero(nar); du = cKDTree(V).query(np.c_[rx * PX + 1.75 - H, H - ry * PX - 1.75])[0]; w[ry[du < 19], rx[du < 19]] = 0
        W = w ** 2 /""")
open(g,'w',encoding='utf-8').write(s)
g=W+'/skript/lagg_vagar.py';s=open(g,encoding='utf-8').read();byt("'Twoway Train Track'","'Double Train Track'");open(g,'w',encoding='utf-8').write(s)
