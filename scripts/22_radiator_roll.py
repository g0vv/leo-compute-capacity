"""Radiator pointing: directional catalogue proxy versus absorbed Earth IR.

Run .venv/Scripts/python scripts/22_radiator_roll.py from repo root. Reads the
pinned GCAT extract. Pass --extract to recreate it from the original GCAT file
in data/external. See docs/radiator-roll-pl.md. No collision probabilities.
"""
import os
for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[var] = "1"

import hashlib
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CAT = ROOT / "data/external/gcat-currentcat.tsv"
SNAPSHOT = ROOT / "data/reference/gcat-radiator-20261210.csv"
CAT_HASH = "c72f655e127a82e26e698157a80bf1df65007f0bd1b5712ec74ad5118b8ac345"
RE, MU = 6378.137, 398600.4418
AREA, ALPHA, OLR = 160., .9, 239.5  # m² planform, assumed absorptivity, W/m²
INC, ALT = 97.7, 575.
RAD = np.pi/180


def extract():
    if hashlib.sha256(CAT.read_bytes()).hexdigest() != CAT_HASH:
        raise ValueError("This study uses the 10 Dec 2026 GCAT snapshot. See data/reference for the extract.")
    df = pd.read_csv(CAT, sep="\t", skiprows=[1], quoting=3, dtype=str, na_filter=False)
    m = df.ExpandedStatus.str.strip().str.startswith("In Earth orbit") & df.Active.str.strip().isin(["D", "C"])
    sub = df.loc[m, ["Active", "Perigee", "Apogee", "Inc"]].apply(lambda c: c.str.strip())
    rp, ra, inc = sub[["Perigee","Apogee","Inc"]].apply(pd.to_numeric,errors="coerce").to_numpy().T
    band = (rp < 600) & (ra >= 550) & (rp <= ra) & (rp > 0) & (inc > 0) & (inc < 180)
    sub.loc[band].to_csv(SNAPSHOT,index=False,lineterminator="\n")


def catalogue():
    return pd.read_csv(SNAPSHOT,dtype=str)


def crossings(df, height, width, n_e, only_d):
    """Eccentric anomaly quadrature over the exact part of each orbit inside the shell.
    Sample the outbound leg only. We analytically average over both radial signs later.
    """
    sub = df.loc[df.Active == "D"] if only_d else df
    rp, ra, inc = sub[["Perigee", "Apogee", "Inc"]].apply(pd.to_numeric, errors="coerce").dropna().to_numpy().T
    lo, hi = height-width/2, height+width/2
    m = (rp < hi) & (ra >= lo) & (rp <= ra) & (rp > 0) & (inc > 0) & (inc < 180)
    a, ae = RE+(rp[m]+ra[m])/2, (ra[m]-rp[m])/2
    e = ae/a
    def eccentric_anomaly(h):
        return np.arccos(np.clip((a-RE-h)/np.maximum(ae, 1.e-12), -1, 1))
    start = np.where(ae == 0, 0, eccentric_anomaly(lo))
    end = np.where(ae == 0, np.pi, eccentric_anomaly(hi))
    x, w = np.polynomial.legendre.leggauss(n_e)
    E = start[:, None]+(end-start)[:, None]*(x+1)/2
    r = a[:, None]-ae[:, None]*np.cos(E)
    weight = (end-start)[:, None]/(2*np.pi)*w*r/a[:, None]
    vt = np.sqrt(MU*a*(1-e*e))[:, None]/r
    vr = np.sqrt(MU*a)[:, None]*e[:, None]*np.sin(E)/r
    return inc[m]*RAD, weight, vt, vr


def sky(df, height, inc, width, nz, ne, only_d):
    """Random nodes and arguments of perigee. Mix in equal-area sin(latitude)
    strips as in script 13. Use the actual overlap for heading at turning points.
    Outputs velocities in the satellite radial, tangential and orbit-normal basis.
    """
    other, w, vt, vr = crossings(df, height, width, ne, only_d)
    vs = np.sqrt(MU/(RE+height))
    ss, sd = np.sin(inc*RAD), np.sin(other)
    cs, cd = np.cos(inc*RAD), np.cos(other)
    cells = []
    for j in range(nz):
        l, h = max(-ss, 2*j/nz-1), min(ss, 2*(j+1)/nz-1)
        if l >= h:
            continue
        a, b = np.arcsin(np.clip([l/ss,h/ss], -1, 1))
        m = (sd > l) & (-sd < h)
        if not m.any():
            continue
        z1, z2 = np.maximum(l,-sd[m]), np.minimum(h,sd[m])
        p = (np.arcsin(z2/sd[m])-np.arcsin(z1/sd[m]))/np.pi
        z = (z1+z2)/2
        cp = np.sqrt(1-z*z)
        es, ed = cs/cp, cd[m]/cp  # east components
        ns, nd = np.sqrt(np.maximum(0,1-es*es)), np.sqrt(np.maximum(0,1-ed*ed))
        weight = (w[m]*p[:, None]*(b-a)*nz/(4*np.pi)).ravel()
        for sign_s, u in [(1,(a+b)/2),(-1,np.pi-(a+b)/2)]:
            vels = []
            for sign_d in (1,-1):
                along = es*ed+sign_s*sign_d*ns*nd
                cross = es*sign_d*nd-sign_s*ns*ed
                vels.append(np.array([vr[m].ravel(), (vt[m]*along[:,None]-vs).ravel(),
                                      (vt[m]*cross[:,None]).ravel()]))
            # Fold the weights into the velocities. All projections are homogeneous.
            vel = np.concatenate(vels,axis=1)*np.tile(weight,2)
            cells.append((u,vel))
    flux = sum(np.linalg.norm(v, axis=0).sum() for u,v in cells)
    return cells, flux, int(np.count_nonzero(w.sum(axis=1)>0))


def normals(u, inc, ltan, nseason, roll):
    """Two-sided plate. Ideal constant apparent solar time at the ascending node.
    Roll measured from the normal closest to the outward radius about the Sun ray.
    """
    decl = np.arcsin(np.sin(23.439*RAD)*np.sin(2*np.pi*np.arange(nseason)/nseason))
    node = (ltan-12)*15*RAD
    m = np.cos(decl)*np.cos(node)
    p = -np.cos(decl)*np.sin(node)*np.cos(inc*RAD)+np.sin(decl)*np.sin(inc*RAD)
    q = np.cos(decl)*np.sin(node)*np.sin(inc*RAD)+np.sin(decl)*np.cos(inc*RAD)
    sr, st = m*np.cos(u)+p*np.sin(u), -m*np.sin(u)+p*np.cos(u)
    d = np.sqrt(1-sr*sr)
    basis = np.stack([d,-sr*st/d,-sr*q/d],axis=-1)
    side = np.stack([sr*0, q/d,-st/d],axis=-1)
    n = np.cos(roll[:,None,None])*basis+np.sin(roll[:,None,None])*side
    assert np.max(np.abs(np.sum(n*np.stack([sr,st,q],axis=-1),axis=-1))) < 1e-10
    assert np.max(np.abs(np.sum(n*n,axis=-1)-1)) < 1e-10
    return n


def earth_ir(height):
    """Lambertian Earth, two plate faces. Integral of |n dot ray| / pi over
    the Earth disc. Analytic azimuth mean of |a+b cos(phi)|, quadrature in cos(theta).
    """
    rho = np.arcsin(RE/(RE+height))
    x, w = np.polynomial.legendre.leggauss(128)
    t = np.cos(rho)+(x+1)*(1-np.cos(rho))/2
    mu = np.linspace(0,1,2001)[:,None]
    a, b = mu*t, np.sqrt((1-mu**2)*(1-t**2))
    avg = 2/np.pi*(np.sqrt(np.maximum(0,b*b-a*a))+a*np.arcsin(np.minimum(1,a/np.maximum(b,1e-12))))
    factors = (avg@w)*(1-np.cos(rho))
    assert abs(factors[-1]-np.sin(rho)**2) < 1e-7
    assert abs(factors[0]-(2*rho-np.sin(2*rho))/np.pi) < 1e-6
    return lambda radial: np.interp(np.abs(radial),mu.ravel(),factors)*AREA*ALPHA*OLR/1000


def evaluate(df, height=ALT, inc=INC, width=50, ltan=18, nz=180, ne=2, seasons=12,
             only_d=False, angles=(0,90)):
    cells, flux, count = sky(df,height,inc,width,nz,ne,only_d)
    # Uniform orbital phase for thermal loading, encounter-weighted for exposure.
    roll = np.array(angles)*RAD
    heat = earth_ir(height)
    samples = np.arange(360)*np.pi/180
    ir = np.mean([heat(normals(u,inc,ltan,seasons,roll)[:,:,0]) for u in samples],axis=0)
    hits = np.zeros_like(ir)
    reference = np.zeros(3)
    for u,v in cells:
        n = normals(u,inc,ltan,seasons,roll).reshape(-1,3)
        # Half sum of absolute projections for +vr and -vr is max(|a|,|b|).
        z = np.abs(n[:,1:]@v[1:])
        np.maximum(z, np.abs(n[:,0,None])*v[0], out=z)
        hits += z.sum(axis=1).reshape(ir.shape)
        reference += np.abs(v).sum(axis=1)
    exposure = AREA*hits/flux
    assert np.all((exposure>=0)&(exposure<=AREA))
    return dict(height_km=height,inc_deg=inc,width_km=width,ltan=ltan,latitude_bins=nz,
                radial_nodes=ne,seasons=seasons,debris_only=only_d,objects=count,
                fixed_RTN_m2=(AREA*reference/flux).tolist(),roll_deg=list(angles),
                exposure_m2=exposure.mean(axis=1).tolist(),ir_kw=ir.mean(axis=1).tolist(),
                seasonal_exposure_m2=exposure.tolist(),seasonal_ir_kw=ir.tolist())


def independent_geometry(df, nnode, width=50, seasons=24):
    """Check reference endpoints without sin(latitude) strips. For two planes
    with mutual angle gamma the area Jacobian at the intersections is sin(gamma).
    Both antipodal crossings give the same projection after radial sign averaging.
    Equal-inclination singularities are regularised by finite node spacing. This
    is a numerical cross-check with the same catalogue, not independent data.
    """
    other, w, vt, vr = crossings(df, ALT, width, 3, False)
    i = INC*RAD
    hs = np.array([0.,-np.sin(i),np.cos(i)])
    sun_decl = np.arcsin(np.sin(23.439*RAD)*np.sin(2*np.pi*np.arange(seasons)/seasons))
    sun = np.stack([np.zeros(seasons),-np.cos(sun_decl),np.sin(sun_decl)],axis=-1)
    sn = sun@hs
    vs = np.sqrt(MU/(RE+ALT))
    a, b, denom = 0., 0., 0.
    for nodes in np.array_split((np.arange(nnode)+.5)*2*np.pi/nnode, nnode//8):
        hd = np.stack([np.sin(other)[:,None]*np.sin(nodes), -np.sin(other)[:,None]*np.cos(nodes),
                       np.cos(other)[:,None]+0*nodes],axis=-1)
        r = np.cross(hs, hd)
        sg = np.linalg.norm(r,axis=-1)
        r /= sg[:,:,None]
        t = np.cross(hs, r)
        wr = (w[:,None,:]/sg[:,:,None]).reshape(-1,1)
        rt = ((hd@hs)[:,:,None]*vt[:,None,:]-vs).reshape(-1,1)
        rn = (sg[:,:,None]*vt[:,None,:]).reshape(-1,1)
        rr = np.broadcast_to(vr[:,None,:],(len(vr),len(nodes),vr.shape[1])).reshape(-1,1)
        sr = np.repeat(r.reshape(-1,3)@sun.T,vr.shape[1],axis=0)
        st = np.repeat(t.reshape(-1,3)@sun.T,vr.shape[1],axis=0)
        d = np.sqrt(1-sr*sr)
        a += np.sum(wr*np.maximum(rr*d,np.abs(sr*(rt*st+rn*sn)/d)))
        b += np.sum(wr*np.abs((rt*sn-rn*st)/d))
        denom += seasons*np.sum(wr*np.sqrt(rr*rr+rt*rt+rn*rn))
    return dict(relative_nodes=nnode, seasons=seasons, width_km=width,exposure_m2=[AREA*a/denom, AREA*b/denom])


def independent_ir():
    """Direct disc quadrature including azimuth, check both faces and normalisation."""
    rho = np.arcsin(RE/(RE+ALT))
    z = 1-(np.arange(512)+.5)/512*(1-np.cos(rho))
    x = np.sqrt(1-z[:,None]**2)*np.cos(2*np.pi*np.arange(1024)/1024)
    mu = np.linspace(0,1,11)
    approx = np.array([np.mean(np.abs(c*z[:,None]+np.sqrt(1-c*c)*x)) for c in mu])
    approx *= 2*(1-np.cos(rho))*ALPHA*OLR*AREA/1000
    return float(np.max(np.abs(approx-earth_ir(ALT)(mu))))


def matched_heat(row):
    """Compare plate sizes for equal heat rejection. Ideal grey, isothermal faces.
    Arrays in roll order (0, 90). Directional vs isotropic mixture is a stress test.
    """
    heat_w, sigma = 175000., 5.670374419e-8
    absorbed = np.array(row["ir_kw"])*1000/AREA
    # The 0-degree normal can be radial twice per orbit. At 90 it is always tangential.
    peak = np.array([earth_ir(row["height_km"])(1.)*1000/AREA, absorbed[-1]])
    output = []
    for celsius in (40,60,80):
        emitted = 2*ALPHA*sigma*(celsius+273.15)**4
        for load, ir in [("mean", absorbed), ("peak", peak)]:
            required = heat_w/(emitted-ir)
            assert np.all(required > 0) and np.allclose(required*(emitted-ir),heat_w)
            directional = np.array(row["exposure_m2"])/AREA
            # The share is a fraction of scalar incident flux, before projection.
            mix = []
            for isotropic in (0., .25, .5, .75, 1.):
                effective = required*((1-isotropic)*directional+isotropic*.5)
                mix.append(dict(isotropic_fraction=isotropic, effective_m2=effective.tolist(),
                                reduction_fraction=1-effective[0]/effective[1]))
            output.append(dict(heat_w=heat_w, temperature_c=celsius,ir_load=load,
                               physical_m2=required.tolist(),area_increase_fraction=required[0]/required[1]-1,
                               exposure=mix))
    return output


def main():
    if "--extract" in sys.argv:
        extract()
    df = catalogue()
    tests = {
        "reference": dict(nz=360, ne=3, seasons=48),
        "roll_scan": dict(nz=180, ne=2, seasons=24, angles=list(range(0,91,5))),
        "fine": dict(nz=720, ne=4, seasons=48),
        "coarse": dict(nz=180, ne=2, seasons=12),
        "debris_only": dict(nz=360, ne=3, seasons=24, only_d=True),
        "band_20": dict(nz=360, ne=3, seasons=24, width=20),
        "band_5": dict(nz=360, ne=3, seasons=24, width=5),
        "band_1": dict(nz=360, ne=3, seasons=24, width=1),
        "dawn": dict(nz=360, ne=3, seasons=24, ltan=6),
        "hour_early": dict(nz=360, ne=3, seasons=24, ltan=17),
        "hour_late": dict(nz=360, ne=3, seasons=24, ltan=19),
        "at_565": dict(nz=360, ne=3, seasons=24, height=565, width=10),
        "at_585": dict(nz=360, ne=3, seasons=24, height=585, width=10),
    }
    out = {}
    for key, options in tests.items():
        row = out[key] = evaluate(df, **options)
        a,b = row["exposure_m2"][0],row["exposure_m2"][-1]
        q = row["ir_kw"][0]-row["ir_kw"][-1]
        print(f"{key:14} {row['objects']:5}  {a:5.1f}  {b:5.1f} m2  {1-a/b:5.1%}  {q:5.2f} kW",flush=True)
    checks = dict(nodes=[independent_geometry(df,n) for n in (64,256)],
                  ir_max_error_kw=independent_ir())
    print(checks,flush=True)
    stamp = "# Updated 2026 Dec 10 0138:39"
    meta = dict(source="J. McDowell, GCAT currentcat, CC BY 4.0", catalogue_date=stamp,
                url="https://planet4589.org/space/gcat/tsv/derived/currentcat.tsv",
                sha256=CAT_HASH,
                panel_area_m2=AREA, ir_absorptivity=ALPHA, olr_w_m2=OLR,
                season_axis="Uniform solar longitude from March equinox, endpoint excluded",
                exposure="Flux-weighted projected plate area for catalogue D+C or D only. No risk prediction.",
                heat="Absorbed terrestrial longwave only, ideal plate with two exposed sides")
    result = dict(metadata=meta, runs=out, checks=checks, matched=matched_heat(out["reference"]))
    (ROOT/"results/radiator_roll.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
