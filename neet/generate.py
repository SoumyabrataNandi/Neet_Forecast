"""Fresh numerical questions with computed answers (so a predicted paper is not only past questions).
Each template is bound to a concept in the taxonomy and returns (question, correct, wrong[], solution)."""
from __future__ import annotations
import math, random

from .syllabus import load

REG: dict[str, list] = {}


def on(chapter: str, topic: str):
    tid = next(t.id for t in load()[chapter].topics if t.name == topic)
    def deco(f):
        REG.setdefault(tid, []).append(f); return f
    return deco


def g(x: float, n=3) -> str:
    if x == 0: return "0"
    e = math.floor(math.log10(abs(x)))
    if -3 < e < 5:
        return f"{float(f'{x:.{n}g}'):g}"
    m = float(f"{x / 10 ** e:.{n - 1}f}")
    return rf"\({m:g}\times 10^{{{e}}}\)"


def num(q, val, wrongs, unit, sol):
    return q, f"{g(val)} {unit}".strip(), [f"{g(w)} {unit}".strip() for w in wrongs], sol


# ------------------------------------------------------------------ Physics
@on("P-units-and-measurements", "Significant figures and errors")
def _(r):
    a, b, c = r.sample([1, 2, 3, 4], 3); p, q, s = r.choice([(2, 3, 1), (3, 2, 1), (1, 2, 3), (2, 1, 3)])
    v = p * a + q * b + s * c
    return num(rf"A physical quantity is given by \(X = \dfrac{{a^{{{p}}} b^{{{q}}}}}{{c^{{{s}}}}}\). The percentage errors in the measurement of a, b and c are {a}%, {b}% and {c}% respectively. The maximum percentage error in X is",
               v, [abs(p * a + q * b - s * c) or v + 5, a + b + c, v + 2, v - 1], "%", rf"\(\frac{{\Delta X}}{{X}} = {p}({a}) + {q}({b}) + {s}({c}) = {v}\%\). Errors always add, including for quantities in the denominator.")

@on("P-units-and-measurements", "Measuring instruments")
def _(r):
    n = r.choice([50, 100]); ms = r.randint(2, 7); cs = r.randint(12, 45); z = r.choice([3, 4, 5]); lc = 1 / n
    v = ms + cs * lc + z * lc
    return num(rf"A screw gauge has a pitch of 1 mm and {n} divisions on its circular scale. It has a zero error of \(-{z}\) divisions. While measuring the diameter of a wire, the main scale reads {ms} mm and the circular scale reads {cs}. The diameter of the wire is",
               v, [ms + cs * lc, ms + cs * lc - z * lc, ms + cs * lc / 10], "mm", rf"Least count = {g(lc)} mm. Reading = {ms} + {cs}×{g(lc)} = {g(ms + cs * lc)} mm. Subtracting the negative zero error adds {g(z * lc)} mm: {g(v)} mm.")

@on("P-motion-in-a-straight-line", "Calculus and graphs of motion")
def _(r):
    a, b, t = r.randint(2, 5), r.randint(2, 9), r.randint(2, 4)
    v = 6 * a * t - 2 * b
    if v in (0, 6 * a * t): v = 6 * a * t - 2 * b
    return num(rf"The position of a particle moving along the x-axis is \(x = {a}t^3 - {b}t^2 + 5\), with x in metres and t in seconds. Its acceleration at t = {t} s is",
               v, [3 * a * t * t - 2 * b * t, 6 * a * t, 6 * a * t + 2 * b, 3 * a * t - b], r"m s\(^{-2}\)", rf"\(a = \ddot x = {6 * a}t - {2 * b}\). At t = {t} s, a = {v} m s\(^{{-2}}\).")

@on("P-motion-in-a-plane", "Projectile motion")
def _(r):
    u = r.choice([20, 30, 40, 50]); th = r.choice([30, 60]); s = math.sin(math.radians(th))
    v = u * u * s * s / 20
    return num(rf"A ball is projected with a speed of {u} m s\(^{{-1}}\) at an angle of {th}° with the horizontal. The maximum height reached is (g = 10 m s\(^{{-2}}\))",
               v, [u * u * s / 20, u * u * s * s / 10, u * u / 20], "m", rf"\(H = \dfrac{{u^2\sin^2\theta}}{{2g}} = \dfrac{{{u}^2 \times {g(s * s)}}}{{20}} = {g(v)}\) m.")

@on("P-laws-of-motion", "Connected bodies and pulleys")
def _(r):
    m1, m2 = r.choice([(6, 4), (7, 3), (3, 2), (9, 1), (5, 3), (8, 2)])
    a = 10 * (m1 - m2) / (m1 + m2)
    return num(rf"Two bodies of masses {m1} kg and {m2} kg are tied to the ends of a light string passing over a frictionless pulley. The acceleration of the system is (g = 10 m s\(^{{-2}}\))",
               a, [10 * m2 / m1, 10 * m1 / (m1 + m2), a / 2, 10], r"m s\(^{-2}\)", rf"\(a = \dfrac{{(m_1-m_2)g}}{{m_1+m_2}} = {g(a)}\) m s\(^{{-2}}\).")

@on("P-laws-of-motion", "Friction")
def _(r):
    mu = r.choice([0.2, 0.3, 0.4, 0.5]); m = r.choice([2, 4, 5]); F = m * r.choice([6, 7, 8])
    a = F / m - mu * 10
    return num(rf"A block of mass {m} kg on a rough horizontal surface (\(\mu = {mu}\)) is pulled by a horizontal force of {F} N. Its acceleration is (g = 10 m s\(^{{-2}}\))",
               a, [F / m, F / m + mu * 10, mu * 10 + 0.5, a / 2], r"m s\(^{-2}\)", rf"Friction = \(\mu mg\) = {g(mu * m * 10)} N, so \(a = ({F} - {g(mu * m * 10)})/{m} = {g(a)}\) m s\(^{{-2}}\).")

@on("P-work-energy-and-power", "Work done by force")
def _(r):
    a, b, x = r.randint(2, 9), r.choice([2, 4, 6]), r.randint(2, 5)
    v = a * x + b * x * x / 2
    return num(rf"A force \(F = {a} + {b}x\) newton acts on a particle along the x-direction, where x is in metres. The work done in displacing it from x = 0 to x = {x} m is",
               v, [a * x + b * x * x, (a + b * x) * x / 2, a + b * x, b * x * x / 2], "J", rf"\(W = \int_0^{{{x}}} ({a}+{b}x)\,dx = {a}({x}) + {b}({x})^2/2 = {g(v)}\) J.")

@on("P-work-energy-and-power", "Power")
def _(r):
    h, m, l = r.choice([40, 50, 60, 80]), r.choice([10, 15, 20]), r.choice([10, 20])
    v = m * 10 * h * (1 - l / 100) / 1000
    return num(rf"Water falls from a height of {h} m at the rate of {m} kg s\(^{{-1}}\) to operate a turbine. If {l}% of the energy is lost to friction, the power generated is (g = 10 m s\(^{{-2}}\))",
               v, [m * h / 100, v * 1.25, m * h * l / 10000, v / 2], "kW", rf"\(P = \dot m g h\times{1 - l / 100:g} = {g(v)}\) kW.")

@on("P-system-of-particles-and-rotational-motion", "Rotational kinematics and energy")
def _(r):
    w = r.choice([4, 5, 6, 10]); I = r.choice([0.2, 0.4, 0.5, 2]); t = r.choice([2, 5, 10])
    v = I * w / t
    return num(rf"A flywheel of moment of inertia {I} kg m\(^2\) rotating at {w} rad s\(^{{-1}}\) is brought to rest uniformly in {t} s. The magnitude of the retarding torque is",
               v, [I * w, I * w * w / 2, w / t, I * w * t], "N m", rf"\(\tau = I\alpha = {I}\times{w}/{t} = {g(v)}\) N m.")

@on("P-system-of-particles-and-rotational-motion", "Moment of inertia")
def _(r):
    n, k, body = r.choice([("ring", (3, 2), "a thin ring about a tangent in its plane"), ("disc", (5, 4), "a uniform disc about a tangent in its plane"), ("sphere", (7, 5), "a solid sphere about a tangent"), ("disc", (3, 2), "a uniform disc about a tangent perpendicular to its plane")])
    f = lambda p: rf"\(\sqrt{{\frac{{{p[0]}}}{{{p[1]}}}}}\,R\)"
    return (rf"The radius of gyration of {body}, in terms of its radius R, is", f(k), [f(x) for x in [(3, 2), (5, 4), (7, 5), (1, 2), (2, 5)] if x != k][:3],
            rf"By the axis theorems \(I = \frac{{{k[0]}}}{{{k[1]}}}MR^2 = Mk^2\), so \(k = \sqrt{{{k[0]}/{k[1]}}}\,R\).")

@on("P-gravitation", "Acceleration due to gravity")
def _(r):
    n = r.choice([2, 3, 4]); W = r.choice([72, 90, 144, 180, 288]) * 1.0
    v = W * (n / (n + 1)) ** 2
    return num(rf"A body weighs {W:g} N on the surface of the earth. The gravitational force on it at a height equal to 1/{n} of the earth's radius is",
               v, [W * (1 - 2 / n) if n > 2 else W / 4, W * n / (n + 1), W / (n + 1), W * (1 - 1 / n)], "N", rf"\(W' = W\left(\dfrac{{R}}{{R+R/{n}}}\right)^2 = {W:g}\times\dfrac{{{n * n}}}{{{(n + 1) ** 2}}} = {g(v)}\) N.")

@on("P-gravitation", "Satellites and escape speed")
def _(r):
    a, b = r.choice([(4, 1), (2, 2), (8, 2), (9, 1), (1, 4), (2, 8)])
    v = 11.2 * math.sqrt(a / b)
    return num(rf"A planet has a mass {a} times that of the earth and a radius {b} times that of the earth. If the escape speed from the earth is 11.2 km s\(^{{-1}}\), the escape speed from this planet is",
               v, [11.2 * a / b, 11.2 * math.sqrt(a * b), 11.2 * math.sqrt(b / a) * 1.0 if a != b else 22.4, 11.2 * 1.5], r"km s\(^{-1}\)", rf"\(v_e = \sqrt{{2GM/R}} \propto \sqrt{{M/R}}\), so \(v = 11.2\sqrt{{{a}/{b}}} = {g(v)}\) km s\(^{{-1}}\).")

@on("P-mechanical-properties-of-solids", "Stress, strain and moduli")
def _(r):
    a, b = r.choice([(2, 1), (1, 2), (2, 3), (3, 1)]); c, d = r.choice([(1, 2), (2, 1), (1, 3)])
    from fractions import Fraction as F
    v = F(a, b) / F(c, d) ** 2; f = lambda z: f"{z.numerator} : {z.denominator}"
    return (rf"Two wires of the same material have lengths in the ratio {a} : {b} and radii in the ratio {c} : {d}. When stretched by the same force, their elongations are in the ratio", f(v),
            [f(F(a, b) / F(c, d)), f(F(a, b) * F(c, d) ** 2), f(1 / v), f(F(a, b)), f(v * 2)], rf"\(\Delta L = \dfrac{{FL}}{{\pi r^2 Y}} \propto L/r^2\), giving {f(v)}.")

@on("P-mechanical-properties-of-fluids", "Surface tension")
def _(r):
    n = r.choice([8, 27, 64, 125, 1000]); k = round(n ** (1 / 3))
    return (rf"{n} identical droplets of a liquid coalesce to form one large drop. The ratio of the total surface energy of the droplets to that of the large drop is", f"{k} : 1",
            [f"1 : {k}", f"{k * k} : 1", f"{n} : 1"], rf"Volume conservation gives \(R = {k}r\). Ratio = \(\dfrac{{{n}\cdot 4\pi r^2}}{{4\pi R^2}} = {n}/{k * k} = {k}\).")

@on("P-thermal-properties-of-matter", "Newton's law of cooling")
def _(r):
    a, b, s, t = r.choice([(80, 60, 20, 5), (90, 70, 20, 6), (70, 60, 25, 4), (60, 50, 25, 10)]); d = 10
    k = ((a - b) / t) / ((a + b) / 2 - s); v = d / (k * (b - d / 2 - s))
    return num(rf"A body cools from {a} °C to {b} °C in {t} minutes when the surroundings are at {s} °C. Using the average-temperature form of Newton's law of cooling, the time taken to cool from {b} °C to {b - d} °C is about",
               v, [t, t * d / (a - b), v * 1.4, v * 0.7], "min", rf"\(\frac{{\Delta T}}{{t}} = K(T_{{av}}-T_s)\). K = {g(k)} per min, then t = {d}/({g(k)}×{b - d / 2 - s:g}) = {g(v)} min.")

@on("P-thermodynamics", "Heat engines and refrigerators")
def _(r):
    T2 = r.choice([300, 270, 360]); e = r.choice([25, 40, 50]); e2 = e + 10
    v = T2 / (1 - e2 / 100) - T2 / (1 - e / 100)
    return num(rf"A Carnot engine whose sink is at {T2} K has an efficiency of {e}%. By how much must the source temperature be raised to increase the efficiency to {e2}%, keeping the sink temperature constant?",
               v, [T2 / (1 - e2 / 100), T2 * 0.1, v * 2, T2 / (1 - e / 100)], "K", rf"\(T_1 = T_2/(1-\eta)\): {g(T2 / (1 - e / 100), 4)} K initially and {g(T2 / (1 - e2 / 100), 4)} K finally, a rise of {g(v)} K.")

@on("P-thermodynamics", "First law and processes")
def _(r):
    n = r.choice([8, 27, 32]); gm, nm, e = {8: ("5/3", "monoatomic", 5 / 3), 27: ("5/3", "monoatomic", 5 / 3), 32: ("7/5", "diatomic", 7 / 5)}[n]
    v = n ** e
    return (rf"An ideal {nm} gas (\(\gamma = {gm}\)) is compressed adiabatically to 1/{n} of its initial volume. The ratio of the final to the initial pressure is", f"{v:.0f}",
            [f"{n}", f"{n ** (e - 1):.0f}", f"{2 * v:.0f}", f"{v / 2:.0f}"], rf"\(PV^\gamma\) = constant, so \(P_2/P_1 = {n}^{{{gm}}} = {v:.0f}\).")

@on("P-kinetic-theory", "Ideal gas and rms speed")
def _(r):
    t = r.choice([27, 47, 7]); n = r.choice([2, 3])
    v = (t + 273) * n * n - 273
    return num(rf"The rms speed of the molecules of an ideal gas at {t} °C becomes {n} times its value at a temperature of",
               v, [t * n * n, (t + 273) * n - 273, (t + 273) * n * n], "°C", rf"\(v_{{rms}}\propto\sqrt{{T}}\), so T = {n * n}×{t + 273} K = {(t + 273) * n * n} K = {v} °C.") if False else \
        (rf"The rms speed of the molecules of an ideal gas at {t} °C becomes {n} times its value at a temperature of", f"{v} °C", [f"{t * n * n} °C", f"{(t + 273) * n - 273} °C", f"{(t + 273) * n * n} °C"],
         rf"\(v_{{rms}}\propto\sqrt{{T}}\), so T = {n * n}×{t + 273} K = {(t + 273) * n * n} K = {v} °C.")

@on("P-oscillations", "SHM equations")
def _(r):
    A, w = r.choice([2, 4, 5, 10]), r.choice([2, 4, 5])
    return num(rf"A particle executes SHM given by \(x = {A}\sin({w}t + \pi/4)\), x in cm and t in s. The magnitude of its maximum acceleration is",
               A * w * w, [A * w, A * A * w, A * w * w / 2, w * w], r"cm s\(^{-2}\)", rf"\(a_{{max}} = \omega^2A = {w}^2\times{A} = {A * w * w}\) cm s\(^{{-2}}\).")

@on("P-waves", "Organ pipes and resonance")
def _(r):
    L = r.choice([25, 50, 85, 17]); v = 340 / (4 * L / 100)
    return num(rf"An air column closed at one end has a length of {L} cm. Its fundamental frequency is (speed of sound = 340 m s\(^{{-1}}\))",
               v, [2 * v, 3 * v, v / 2], "Hz", rf"\(f = v/4L = 340/(4\times{L / 100}) = {g(v)}\) Hz.")

@on("P-electric-charges-and-fields", "Coulomb's law")
def _(r):
    a, b = r.choice([(6, -2), (8, -2), (10, -4), (7, -3)]); 
    v = ((a + b) / 2) ** 2 / abs(a * b)
    return num(rf"Two identical conducting spheres carrying charges \(+{a}\,\mu C\) and \({b}\,\mu C\) attract each other with a force F. They are touched together and returned to their original positions. The force between them becomes",
               v, [1 / v, abs(a + b) / abs(a * b), v * 2, v / 2], "F", rf"Each sphere gets \(({a}{b})/2 = {(a + b) / 2:g}\,\mu C\). Ratio = \({(a + b) / 2:g}^2/{abs(a * b)} = {g(v)}\); the force is now repulsive.")

@on("P-electrostatic-potential-and-capacitance", "Capacitors and combinations")
def _(r):
    a, b = r.choice([(3, 6), (4, 12), (2, 2), (6, 12)]); V = r.choice([10, 12, 20]); c = a * b / (a + b)
    return num(rf"Capacitors of {a} μF and {b} μF are connected in series across a {V} V supply. The charge on each capacitor is",
               c * V, [(a + b) * V, a * V, b * V + 1, c * V / 2], "μC", rf"\(C_{{eq}} = {a}\times{b}/({a}+{b}) = {g(c)}\) μF, so Q = {g(c)}×{V} = {g(c * V)} μC on both.")

@on("P-electrostatic-potential-and-capacitance", "Energy stored")
def _(r):
    C, V = r.choice([4, 10, 20, 50]), r.choice([50, 100, 200]); U = 0.5 * C * 1e-6 * V * V
    return num(rf"A {C} μF capacitor charged to {V} V is disconnected and joined across an identical uncharged capacitor. The energy lost in the process is",
               U / 2, [U, U / 4, 0.75 * U], "J", rf"Initial energy = {g(U)} J. The charge is shared equally, the voltage halves and total energy becomes half, so the loss is {g(U / 2)} J.")

@on("P-current-electricity", "Drift and resistivity")
def _(r):
    R, n = r.choice([2, 4, 5, 10]), r.choice([2, 3, 4])
    return num(rf"A wire of resistance {R} Ω is stretched uniformly to {n} times its original length. Its new resistance is", R * n * n, [R * n, R / n, R * n ** 3, R], "Ω",
               rf"Volume is constant, so \(R\propto L^2\): R' = {n * n}×{R} = {R * n * n} Ω.")

@on("P-current-electricity", "Cells and internal resistance")
def _(r):
    E, i = r.choice([(12, 1), (6, 0.5), (10, 1), (2, 0.2)]); I = r.choice([2, 1.5]); R = E / I - i
    return num(rf"A cell of emf {E} V and internal resistance {i} Ω delivers a current of {I} A to an external resistor. The terminal voltage of the cell is", E - I * i, [E, E + I * i, I * i, (E - I * i) / 2], "V",
               rf"\(V = E - Ir = {E} - {I}\times{i} = {g(E - I * i)}\) V.")

@on("P-moving-charges-and-magnetism", "Field due to currents")
def _(r):
    I, d = r.choice([5, 10, 20, 35]), r.choice([10, 20, 5]); B = 2e-7 * I / (d / 100)
    return num(rf"A long straight wire carries a current of {I} A. The magnetic field at a perpendicular distance of {d} cm from it is (\(\mu_0 = 4\pi\times10^{{-7}}\) T m A\(^{{-1}}\))",
               B, [B * math.pi, B / 2, B / 100, B * 10], "T", rf"\(B = \dfrac{{\mu_0 I}}{{2\pi d}} = \dfrac{{2\times10^{{-7}}\times{I}}}{{{d / 100}}}\) = {g(B)} T.")

@on("P-moving-charges-and-magnetism", "Galvanometer conversion")
def _(r):
    G, ig, I = r.choice([(50, 5, 5), (100, 1, 1), (60, 2, 2), (99, 10, 1)]); S = G * ig * 1e-3 / (I - ig * 1e-3)
    return num(rf"A galvanometer of resistance {G} Ω gives full-scale deflection for {ig} mA. The shunt needed to convert it into an ammeter of range 0–{I} A is about",
               S, [S * 10, G * I / ig, S / 10, S * 2], "Ω", rf"\(S = \dfrac{{I_gG}}{{I-I_g}} = \dfrac{{{ig / 1000}\times{G}}}{{{I - ig / 1000:g}}}\) ≈ {g(S)} Ω.")

@on("P-electromagnetic-induction", "Faraday's and Lenz's laws")
def _(r):
    a, b, t = r.choice([3, 4, 5]), r.choice([2, 5, 6]), r.choice([2, 3]); v = 2 * a * t + b
    return num(rf"The magnetic flux through a coil varies as \(\phi = {a}t^2 + {b}t + 7\) mWb, with t in seconds. The magnitude of the induced emf at t = {t} s is",
               v, [a * t * t + b * t + 7, 2 * a * t, v + b, a * t + b], "mV", rf"\(|e| = d\phi/dt = {2 * a}t + {b} = {v}\) mV.")

@on("P-electromagnetic-induction", "Inductance and energy")
def _(r):
    L, I = r.choice([20, 50, 100, 200]), r.choice([2, 3, 4]); v = 0.5 * L * I * I
    return num(rf"The energy stored in an inductor of inductance {L} mH carrying a steady current of {I} A is", v, [L * I, 2 * v, L * I / 2, v / 4], "mJ", rf"\(U = \frac12LI^2 = {g(v)}\) mJ.")

@on("P-alternating-current", "LCR circuits and resonance")
def _(r):
    R, L, C = r.choice([(3, 14, 10), (30, 60, 20), (40, 50, 20), (6, 12, 4), (5, 20, 8)]); Z = math.hypot(R, L - C)
    return num(rf"In a series LCR circuit, R = {R} Ω, \(X_L\) = {L} Ω and \(X_C\) = {C} Ω. The impedance of the circuit is", Z, [R + L + C, math.hypot(R, L + C), abs(L - C) + R, R], "Ω",
               rf"\(Z = \sqrt{{R^2+(X_L-X_C)^2}} = \sqrt{{{R}^2+{L - C}^2}} = {g(Z)}\) Ω.")

@on("P-alternating-current", "Transformer")
def _(r):
    Vp, Vs, P = r.choice([(220, 11, 44), (220, 22, 110), (230, 23, 46)]); e = r.choice([80, 100]); I = P / (e / 100) / Vp
    return num(rf"A transformer with {e}% efficiency steps {Vp} V down to {Vs} V and delivers {P} W to a load. The current in the primary coil is", I, [P / Vs, P / Vp * e / 100 if e != 100 else P / Vp * 2, I * 5, I / 4], "A",
               rf"Input power = {P}/{e / 100:g} = {g(P / (e / 100))} W, so \(I_p\) = {g(P / (e / 100))}/{Vp} = {g(I)} A.")

@on("P-electromagnetic-waves", "EM wave properties")
def _(r):
    E = r.choice([30, 48, 60, 90, 120]); B = E / 3e8
    return num(rf"In a plane electromagnetic wave in free space the electric field oscillates with amplitude {E} V m\(^{{-1}}\). The amplitude of the magnetic field is", B, [E * 3e8, B * 10, B / 10, B * 2], "T",
               rf"\(B_0 = E_0/c = {E}/(3\times10^8)\) = {g(B)} T.")

@on("P-ray-optics-and-optical-instruments", "Lenses")
def _(r):
    a, b = r.choice([(20, -40), (25, -50), (30, -60), (20, -25), (10, -20)]); P = 100 / a + 100 / b
    return num(rf"A convex lens of focal length {a} cm is placed in contact with a concave lens of focal length {-b} cm. The power of the combination is", P, [100 / a - 100 / b, -P, 100 / a, P / 2], "D",
               rf"\(P = P_1+P_2 = {g(100 / a)} - {g(-100 / b)} = {g(P)}\) D.")

@on("P-ray-optics-and-optical-instruments", "Optical instruments")
def _(r):
    fo, fe = r.choice([(150, 5), (100, 5), (140, 5), (60, 3), (200, 4)])
    return num(rf"An astronomical telescope in normal adjustment has an objective of focal length {fo} cm and an eyepiece of focal length {fe} cm. The magnitude of its magnifying power is", fo / fe, [fo + fe, fo - fe, fo / fe * 1.2, fo / fe / 2], "",
               rf"\(m = f_o/f_e = {fo}/{fe} = {g(fo / fe)}\) (tube length {fo + fe} cm).")

@on("P-wave-optics", "Young's double slit")
def _(r):
    lam, D, d = r.choice([500, 600, 400]), r.choice([1, 2]), r.choice([0.5, 1, 2]); b = lam * 1e-9 * D / (d * 1e-3) * 1e3
    return num(rf"In Young's double slit experiment, light of wavelength {lam} nm is used with slits {d} mm apart and the screen {D} m away. The fringe width is", b, [2 * b, b / 2, b * 10], "mm",
               rf"\(\beta = \lambda D/d = {g(b)}\) mm.")

@on("P-dual-nature-of-radiation-and-matter", "Photoelectric effect")
def _(r):
    E, W = r.choice([(5, 2), (6.2, 4.2), (4.5, 1.9), (3.1, 2.3), (7, 3.5)]); K = round(E - W, 2)
    return num(rf"Photons of energy {E} eV fall on a metal surface of work function {W} eV. The stopping potential is", K, [E, W if W != K else W + 1, E + W, K / 2], "V", rf"\(eV_0 = h\nu-\phi = {E}-{W} = {g(K)}\) eV, so \(V_0\) = {g(K)} V.")

@on("P-dual-nature-of-radiation-and-matter", "de Broglie waves")
def _(r):
    V = r.choice([100, 144, 64, 400, 25]); l = 12.27 / math.sqrt(V)
    return num(rf"The de Broglie wavelength of an electron accelerated from rest through a potential difference of {V} V is about", l, [l / 10, l * 10, l * 2], "Å", rf"\(\lambda = 12.27/\sqrt V\) Å = {g(l)} Å.")

@on("P-atoms", "Bohr model and energy levels")
def _(r):
    a, b = r.choice([(1, 2), (1, 3), (2, 3), (2, 4)]); E = 13.6 * (1 / a ** 2 - 1 / b ** 2)
    return num(rf"The energy needed to excite a hydrogen atom from n = {a} to n = {b} is (ground-state energy −13.6 eV)", E, [13.6 / b ** 2, 13.6 / a ** 2 if a > 1 else 13.6, E / 2, E * 1.5], "eV", rf"\(\Delta E = 13.6\left(\frac1{{{a}^2}}-\frac1{{{b}^2}}\right) = {g(E)}\) eV.")

@on("P-nuclei", "Radioactive decay")
def _(r):
    n, T = r.choice([3, 4, 5]), r.choice([5, 10, 20, 30])
    return num(rf"The half-life of a radioactive sample is {T} minutes. The time in which its activity falls to 1/{2 ** n} of the initial value is", n * T, [2 ** n * T, (n - 1) * T, (n + 1) * T], "min", rf"1/{2 ** n} = \((1/2)^{n}\), i.e. {n} half-lives = {n * T} min.")

@on("P-nuclei", "Nuclear size")
def _(r):
    a, b = r.choice([(27, 125), (27, 64), (8, 64), (8, 27), (64, 125)]); x, y = round(a ** (1 / 3)), round(b ** (1 / 3))
    return (rf"The ratio of the radii of two nuclei with mass numbers {a} and {b} is", f"{x} : {y}", [f"{a} : {b}", f"{y} : {x}", f"{x * x} : {y * y}"], rf"\(R\propto A^{{1/3}}\), so the ratio is {x} : {y}.")

# ------------------------------------------------------------------ Chemistry
@on("C-some-basic-concepts-of-chemistry", "Mole concept")
def _(r):
    d = [("CO₂", 44, 3), ("H₂O", 18, 3), ("NH₃", 17, 4), ("CH₄", 16, 5), ("O₂", 32, 2)]; n, M, k = r.choice(d); x = r.choice([0.5, 0.25, 2]); m = M * x
    v = x * k * 6.022e23
    return num(rf"The total number of atoms present in {m:g} g of {n} is (\(N_A = 6.022\times10^{{23}}\))", v, [v / k, x * M * 6.022e23, v * 2], "", rf"Moles = {m:g}/{M} = {x}; atoms = {x}×{k}×\(N_A\) = {g(v)}.")

@on("C-some-basic-concepts-of-chemistry", "Stoichiometry and limiting reagent")
def _(r):
    p, m = r.choice([20, 50, 10, 25]), r.choice([80, 90, 60]); v = p * m / 100 * 44 / 100
    return num(rf"{p} g of a limestone sample containing {m}% CaCO₃ by mass is completely decomposed by heating. The mass of CO₂ evolved is (Ca = 40, C = 12, O = 16)", v, [p * .44, p * m / 100 * .56, v / 2], "g", rf"Pure CaCO₃ = {g(p * m / 100)} g; 100 g gives 44 g CO₂, so {g(v)} g.")

@on("C-structure-of-atom", "Quantum numbers and orbitals")
def _(r):
    n, l = r.choice([(3, 1), (4, 1), (4, 2), (5, 2), (4, 0), (3, 0), (5, 3)]); s = "spdf"[l]; v = n - l - 1
    return (rf"The numbers of angular nodes and radial nodes in a {n}{s} orbital are, respectively", f"{l} and {v}", [f"{v} and {l}" if v != l else f"{l} and {v + 1}", f"{l} and {n - 1}", f"{n - l} and {l}", f"{l + 1} and {v}"], rf"Angular nodes = l = {l}; radial nodes = n − l − 1 = {v}.")

@on("C-structure-of-atom", "Bohr model and spectra")
def _(r):
    Z, n, nm = r.choice([(2, 2, "He⁺"), (3, 2, "Li²⁺"), (3, 3, "Li²⁺"), (2, 4, "He⁺"), (4, 2, "Be³⁺")]); v = 52.9 * n * n / Z
    return num(rf"The radius of the orbit with n = {n} in {nm} is (Bohr radius = 52.9 pm)", v, [52.9 * n / Z, 52.9 * n * n, 52.9 * n * n / Z ** 2 * 1.0 if Z > 1 else 1, 52.9 * Z / n + 3], "pm", rf"\(r_n = 52.9\,n^2/Z = {g(v)}\) pm.")

@on("C-chemical-thermodynamics", "Work and internal energy")
def _(r):
    P, a, b = r.choice([(2, 1, 6), (3, 4, 6), (1.5, 2, 6), (2.5, 2.5, 4.5)]); v = -P * (b - a) * 101.325
    return num(rf"A gas expands against a constant external pressure of {P} atm from {a} L to {b} L. The work done, w, is (1 L atm = 101.3 J)", v, [-v, v / 101.325, v / 2], "J", rf"\(w = -P\Delta V = -{P}\times{b - a:g}\) L atm = {g(v)} J.")

@on("C-chemical-thermodynamics", "Entropy and spontaneity")
def _(r):
    H, S = r.choice([(30, 100), (35.5, 83.6), (40, 80), (60, 150), (170, 170)]); T = H * 1000 / S
    return (rf"For a reaction, \(\Delta H = {H}\) kJ mol\(^{{-1}}\) and \(\Delta S = {S}\) J K\(^{{-1}}\) mol\(^{{-1}}\). The reaction is spontaneous", f"above {T:.0f} K", [f"below {T:.0f} K", "at all temperatures", "at no temperature"], rf"\(\Delta G<0\) when \(T>\Delta H/\Delta S = {H * 1000:g}/{S} = {T:.0f}\) K.")

@on("C-equilibrium", "pH and ionic equilibrium")
def _(r):
    a, b = r.choice([(75, 25), (60, 40), (55, 45), (100, 50)]); M = 0.1; c = M * (a - b) / (a + b); pH = -math.log10(c)
    return num(rf"{a} mL of 0.1 M HCl is mixed with {b} mL of 0.1 M NaOH. The pH of the resulting solution is", pH, [1.0, 14 - pH, pH + 1, 7], "", rf"Excess \([H^+] = 0.1\times({a}-{b})/{a + b}\) = {g(c)} M, so pH = {g(pH)}.")

@on("C-equilibrium", "Solubility product")
def _(r):
    p, pH = r.choice([("Ca(OH)₂", 9), ("Ca(OH)₂", 10), ("Ba(OH)₂", 12), ("Mg(OH)₂", 10)]); oh = 10.0 ** (pH - 14); k = oh ** 3 / 2
    return num(rf"The pH of a saturated solution of the hydroxide {p} is {pH}. Its solubility product is", k, [k * 2, oh ** 2 / 2, oh ** 3 * 4], "", rf"\([OH^-] = 10^{{{pH - 14}}}\) M, \([M^{{2+}}]\) is half of this, so \(K_{{sp}} = \frac12[OH^-]^3\) = {g(k)}.")

@on("C-equilibrium", "Buffer solutions")
def _(r):
    pk = r.choice([4.74, 4.57]); x = r.choice([10, 0.1, 1])
    v = pk + math.log10(x)
    return num(rf"A buffer contains a weak acid (\(pK_a = {pk}\)) and its sodium salt with [salt]/[acid] = {x}. Its pH is", v, [pk - math.log10(x) if x != 1 else 7, 14 - v, pk + 2, pk / 2], "", rf"\(pH = pK_a + \log\frac{{[salt]}}{{[acid]}} = {pk}+({math.log10(x):g}) = {g(v)}\).")

@on("C-solutions", "Colligative properties")
def _(r):
    m, i, s = r.choice([(0.1, 2, "NaCl"), (0.05, 3, "K₂SO₄"), (0.2, 3, "CaCl₂"), (0.1, 4, "FeCl₃")]); v = 1.86 * m * i
    return num(rf"Assuming complete dissociation, the depression in freezing point of a {m} molal aqueous solution of {s} is (\(K_f\) = 1.86 K kg mol\(^{{-1}}\))", v, [1.86 * m, v / i * (i - 1) if i > 2 else v * 1.5, v * 2], "K", rf"i = {i}; \(\Delta T_f = iK_fm = {i}\times1.86\times{m} = {g(v)}\) K.")

@on("C-solutions", "Raoult's law and ideality")
def _(r):
    a, b, x = r.choice([(200, 400, .25), (100, 300, .4), (450, 700, .3), (120, 80, .5)]); v = a * x + b * (1 - x)
    return num(rf"Liquids A and B form an ideal solution. The vapour pressures of pure A and B are {a} and {b} mm Hg. If the mole fraction of A in the liquid is {x}, the total vapour pressure is", v, [a * (1 - x) + b * x if x != .5 else a, a + b, a * x], "mm Hg", rf"\(P = {a}({x})+{b}({1 - x:g}) = {g(v)}\) mm Hg.")

@on("C-electrochemistry", "Electrolysis and Faraday's law")
def _(r):
    n, M, z, s = r.choice([("Cu", 63.5, 2, "CuSO₄"), ("Ag", 108, 1, "AgNO₃"), ("Al", 27, 3, "molten Al₂O₃")]); I, t = r.choice([(2, 965), (5, 1930), (10, 965)]); v = M * I * t / (z * 96500)
    return num(rf"A current of {I} A is passed through {s} for {t} s. The mass of {n} deposited at the cathode is (atomic mass {M:g}, F = 96500 C mol\(^{{-1}}\))", v, [v * z if z > 1 else v * 2, v / 2, v * 10], "g", rf"\(m = \dfrac{{MIt}}{{zF}} = \dfrac{{{M:g}\times{I}\times{t}}}{{{z}\times96500}} = {g(v)}\) g.")

@on("C-electrochemistry", "Conductance and Kohlrausch's law")
def _(r):
    a, b, c = r.choice([(426, 91, 126), (425.9, 91, 126.4), (400, 90, 130)]); v = a + b - c
    return num(rf"The limiting molar conductivities of HCl, CH₃COONa and NaCl are {a}, {b} and {c} S cm\(^2\) mol\(^{{-1}}\). That of CH₃COOH is", v, [a + b + c, a - b + c, a - b - c], r"S cm\(^2\) mol\(^{-1}\)", rf"By Kohlrausch's law, Λ°(CH₃COOH) = Λ°(HCl) + Λ°(CH₃COONa) − Λ°(NaCl) = {g(v, 4)}.")

@on("C-chemical-kinetics", "First-order and half-life")
def _(r):
    t, n = r.choice([10, 20, 30, 40]), r.choice([2, 3, 4]); p = 100 * (1 - .5 ** n)
    return num(rf"A first-order reaction has a half-life of {t} min. The time required for {p:g}% completion is", n * t, [t * p / 50, (n + 1) * t, (n - 1) * t if n > 2 else t / 2], "min", rf"{p:g}% completion leaves \((1/2)^{n}\) of the reactant: {n} half-lives = {n * t} min.")

@on("C-chemical-kinetics", "Rate law and order")
def _(r):
    a, b, m, n = r.choice([(2, 2, 2, 1), (3, 2, 1, 2), (2, 3, 2, 0), (3, 3, 1, 1), (2, 2, 1, 2)]); v = a ** m * b ** n
    return (rf"The rate law of a reaction is rate = k[A]\(^{m}\)[B]\(^{n}\). If [A] is made {a} times and [B] {b} times, the rate becomes", f"{v} times", [f"{w} times" for w in [a * b, a ** n * b ** m, v * 2, a + b, v + 3]], rf"Factor = \({a}^{m}\times{b}^{n} = {v}\).")

@on("C-d-and-f-block-elements", "Transition metal properties")
def _(r):
    ion, n = r.choice([("Mn²⁺", 5), ("Fe²⁺", 4), ("Co²⁺", 3), ("Ni²⁺", 2), ("Cu²⁺", 1), ("Cr³⁺", 3), ("V³⁺", 2)]); f = lambda k: f"{math.sqrt(k * (k + 2)):.2f} BM"
    return (rf"The calculated spin-only magnetic moment of {ion} is", f(n), [f(k) for k in range(1, 6) if k != n], rf"{ion} has {n} unpaired electron(s): \(\mu = \sqrt{{{n}({n}+2)}}\) = {f(n)}.")

@on("C-coordination-compounds", "Crystal field theory")
def _(r):
    ion, hs, ls, strong, c = r.choice([("Fe³⁺ (d⁵)", 5, 1, "[Fe(CN)₆]³⁻", 1), ("Fe²⁺ (d⁶)", 4, 0, "[Fe(CN)₆]⁴⁻", 1), ("Co³⁺ (d⁶)", 4, 0, "[CoF₆]³⁻", 0), ("Fe²⁺ (d⁶)", 4, 0, "[Fe(H₂O)₆]²⁺", 0), ("Fe³⁺ (d⁵)", 5, 1, "[FeF₆]³⁻", 0)])
    n = ls if c else hs; f = lambda k: f"{math.sqrt(k * (k + 2)):.2f} BM" if k else "0 BM"
    return (rf"The spin-only magnetic moment of {strong}, containing {ion}, is", f(n), [f(k) for k in (hs, ls, 2, 3) if k != n], rf"{'Strong-field ligand: low spin' if c else 'Weak-field ligand: high spin'}, {n} unpaired electron(s), so \(\mu\) = {f(n)}.")


def make(topic_id: str, rng: random.Random, tries=20) -> dict | None:
    fs = REG.get(topic_id)
    if not fs: return None
    f = rng.choice(fs)
    for _ in range(tries):
        q, ok, wrong, sol = f(rng)
        wrong = [w for w in dict.fromkeys(wrong) if w != ok]
        if len(wrong) < 3: continue
        opts = [ok] + wrong[:3]; rng.shuffle(opts)
        return dict(q=q, options=opts, answer=opts.index(ok), explanation=sol, template=f"{topic_id}#{fs.index(f)}")
    return None
