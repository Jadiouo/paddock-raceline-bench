"""S0 sign-convention check (SDD v3 s3.3). Symbolic + numeric helix.
Run: python3 -I -B scripts/v3/s0_sign_check.py  (needs sympy, numpy)
Paper reference: Perantoni & Limebeer 2015 Part 1 (Oxford ORA manuscript), eqs (19),(22),(25):
 R=Rz(th)Ry(mu_p)Rx(phi_p); Omega_B=J[phi_p', mu_p', th']^T, J=[[1,0,-s mu],[0,c phi,c mu s phi],[0,-s phi,c mu c phi]]
 Omega_x=rel. torsion, Omega_y=normal curvature, Omega_z=geodesic curvature.
Spec: R=Rz(th)Ry(-mu)Rx(-phi)  (mu>0 climb, phi>0 left edge lower).
"""
import sympy as sp, numpy as np
th, mu, ph = sp.symbols('theta mu phi', real=True)
thd, mud, phd = sp.symbols('thd mud phd', real=True)  # d/dl of each angle
def Rx(a): return sp.Matrix([[1,0,0],[0,sp.cos(a),-sp.sin(a)],[0,sp.sin(a),sp.cos(a)]])
def Ry(a): return sp.Matrix([[sp.cos(a),0,sp.sin(a)],[0,1,0],[-sp.sin(a),0,sp.cos(a)]])
def Rz(a): return sp.Matrix([[sp.cos(a),-sp.sin(a),0],[sp.sin(a),sp.cos(a),0],[0,0,1]])
R = Rz(th)*Ry(-mu)*Rx(-ph)
# derivative along l: chain rule
Rd = R.diff(th)*thd + R.diff(mu)*mud + R.diff(ph)*phd
S = sp.simplify(R.T*Rd)            # = S(Omega_B) in paper convention, S[i,j]=e_i . de_j/dl
Om_x_p, Om_y_p, Om_z_p = S[2,1], S[0,2], S[1,0]
# spec: kappa_h*cos(mu)=th' ; kg = th' cos(mu); kv = mu' ; phi' = phd
kg = thd*sp.cos(mu); kv = mud
Omega_z = kg*sp.cos(ph) - kv*sp.sin(ph)
kappa_n = kv*sp.cos(ph) + kg*sp.sin(ph)
Omega_x = phd - thd*sp.sin(mu)      # spec: phi' cos(mu)(per ds) -> per l is phd; -kg tan(mu) = -th' sin(mu)
res = {
 'Omega_z_p - Omega_z(spec)': sp.simplify(Om_z_p - Omega_z),
 'Omega_y_p + kappa_n(spec)': sp.simplify(Om_y_p + kappa_n),
 'Omega_x_p + Omega_x(spec)': sp.simplify(Om_x_p + Omega_x),
 'kn^2+Oz^2-(kv^2+kg^2)': sp.simplify(kappa_n**2+Omega_z**2-(kv**2+kg**2)),
}
ok = True
for k,v in res.items():
    print(f'{k:34s} = {v}'); ok &= (v==0)
# numeric helix: radius a, climb angle m0, phi=0. closed forms: kappa=cos^2/a, tau=sin*cos/a
a, m0 = 50.0, 0.12
def frame(t):  # helix x=a cos t, y=a sin t, z=a tan(m0) t ; path length dl = a/cos(m0) dt
    T = np.array([-np.sin(t)*np.cos(m0), np.cos(t)*np.cos(m0), np.sin(m0)])
    n = np.array([-np.cos(t), -np.sin(t), 0.0])*(-1)  # left of travel = horizontal, toward +? choose: left = z x T normalized
    left = np.cross([0,0,1.0], T); left/=np.linalg.norm(left)
    up = np.cross(T, left)
    return np.column_stack([T,left,up])
t0, h = 0.7, 1e-6
dl = a/np.cos(m0)*2*h
Rn = (frame(t0+h)-frame(t0-h))/dl
Sn = frame(t0).T@Rn
Om_x_num, Om_z_num, kn_num = -Sn[2,1], Sn[1,0], Sn[2,0]  # spec: Omega_x:=-e_z.de_y ; Omega_z=e_y.de_x ; kappa_n=e_z.de_x
print('helix numeric  Omega_z=%.9f (hand cos^2/a=%.9f)' % (Om_z_num, np.cos(m0)**2/a))
print('helix numeric  Omega_x=%.9f (hand -sin*cos/a=%.9f)' % (Om_x_num, -np.sin(m0)*np.cos(m0)/a))
print('helix numeric  kappa_n=%.3e (hand 0)' % kn_num)
ok &= abs(Om_z_num-np.cos(m0)**2/a)<1e-8 and abs(Om_x_num+np.sin(m0)*np.cos(m0)/a)<1e-8 and abs(kn_num)<1e-8
# formula from spec 3.3 evaluated for the helix
kh=1/a; kg_=kh*np.cos(m0)**2
print('spec formula   Omega_x=%.9f' % (-kg_*np.tan(m0)))
print('ALL OK' if ok else 'FAILED')
