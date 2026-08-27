import numpy as np
from numba import njit


@njit(cache=True, fastmath=True)
def solve_rc_two_node(I: np.ndarray, V: np.ndarray, R1: np.ndarray, R2: np.ndarray, C1: float, C2: float, dt=3600,
                      x0=(0, 0)):
    """
    This function solves the second order RC ladder for the short-term effects in the borefield.

    The exact equations used are:
        C1 dV1/dt = I - (V1-V2)/R1
        C2 dV2/dt = (V1-V2)/R1 - (V2-V)/R2
    R1, R2 vary per step (assumed constant within a step); C1, C2 are scalars.
    I, V, R1, R2 must be same-length float64 arrays.

    Parameters
    ----------
    I : np.ndarray (float64)
        Power per unit borehole length to the fluid [W]
    V : np.ndarray (float64)
        Temperature of the borehole wall [°C]
    R1 : np.ndarray (float64)
        Thermal resistance between the fluid and the grout [W/K]
    R2 : np.ndarray (float64)
        Thermal resistance between the grout and the borehole [W/K]
    C1 : float
        Thermal capacity of the fluid in one meter of borehole [J/K]
    C2 : float
        Thermal capacity of the grout in one meter of borehole [J/K]
    Returns
    -------
    V1 : np.ndarray (float64)
        Fluid temperature [°C]
    I2 : np.array (float64)
        Power per unit borehole length delivered to the ground (I2 = (V2 - V) / R2)
    """
    n = I.shape[0]
    V1 = np.empty(n, dtype=np.float64)
    I2 = np.empty(n, dtype=np.float64)
    x1, x2 = x0[0], x0[1]

    for k in range(n):
        a = 1.0 / (R1[k] * C1)
        b = 1.0 / (R1[k] * C2)
        c = 1.0 / (R2[k] * C2)

        # A = [[-a, a], [b, -(b+c)]]
        trace = -(a + b + c)
        det = a * c
        disc = trace * trace - 4.0 * det

        Bu1 = I[k] / C1
        Bu2 = V[k] * c

        # A^{-1} = 1/det * [[-(b+c), -a], [-b, -a]]
        invA11 = -(b + c) / det
        invA12 = -a / det
        invA21 = -b / det
        invA22 = -a / det

        if disc >= 0.0:
            sq = np.sqrt(disc)
            lam1 = 0.5 * (trace + sq)
            lam2 = 0.5 * (trace - sq)
            if abs(lam1 - lam2) < 1e-12:
                lam2 = lam1 - 1e-9  # avoid divide-by-zero on repeated root

            e1 = np.exp(lam1 * dt)
            e2 = np.exp(lam2 * dt)
            denom = lam1 - lam2

            P1_11 = (-a - lam2) / denom
            P1_12 = a / denom
            P1_21 = b / denom
            P1_22 = (-(b + c) - lam2) / denom

            Ad11 = e1 * P1_11 + e2 * (1.0 - P1_11)
            Ad12 = e1 * P1_12 + e2 * (-P1_12)
            Ad21 = e1 * P1_21 + e2 * (-P1_21)
            Ad22 = e1 * P1_22 + e2 * (1.0 - P1_22)
        else:
            re = 0.5 * trace
            im = 0.5 * np.sqrt(-disc)
            ed = np.exp(re * dt)
            cosd = np.cos(im * dt)
            s = np.sin(im * dt) / im

            Ad11 = ed * (cosd + s * (-a - re))
            Ad12 = ed * (s * a)
            Ad21 = ed * (s * b)
            Ad22 = ed * (cosd + s * (-(b + c) - re))

        AdmI11 = Ad11 - 1.0
        AdmI22 = Ad22 - 1.0

        # M = A^{-1} (Ad - I)
        M11 = invA11 * AdmI11 + invA12 * Ad21
        M12 = invA11 * Ad12 + invA12 * AdmI22
        M21 = invA21 * AdmI11 + invA22 * Ad21
        M22 = invA21 * Ad12 + invA22 * AdmI22

        Bd_u1 = M11 * Bu1 + M12 * Bu2
        Bd_u2 = M21 * Bu1 + M22 * Bu2

        x1_new = Ad11 * x1 + Ad12 * x2 + Bd_u1
        x2_new = Ad21 * x1 + Ad22 * x2 + Bd_u2

        x1, x2 = x1_new, x2_new
        V1[k] = x1
        I2[k] = (x2 - V[k]) / R2[k]

    return V1, I2


def _discretize_constant(R1, R2, C1, C2, dt):
    """Compute Ad (2x2) and Bd (2x2) once for constant R1, R2, C1, C2."""
    a = 1.0 / (R1 * C1)
    b = 1.0 / (R1 * C2)
    c = 1.0 / (R2 * C2)

    trace = -(a + b + c)
    det = a * c
    disc = trace * trace - 4.0 * det

    invA11 = -(b + c) / det
    invA12 = -a / det
    invA21 = -b / det
    invA22 = -a / det

    if disc >= 0.0:
        sq = np.sqrt(disc)
        lam1 = 0.5 * (trace + sq)
        lam2 = 0.5 * (trace - sq)
        if abs(lam1 - lam2) < 1e-12:
            lam2 = lam1 - 1e-9

        e1 = np.exp(lam1 * dt)
        e2 = np.exp(lam2 * dt)
        denom = lam1 - lam2

        P1_11 = (-a - lam2) / denom
        P1_12 = a / denom
        P1_21 = b / denom
        P1_22 = (-(b + c) - lam2) / denom

        Ad11 = e1 * P1_11 + e2 * (1.0 - P1_11)
        Ad12 = e1 * P1_12 + e2 * (-P1_12)
        Ad21 = e1 * P1_21 + e2 * (-P1_21)
        Ad22 = e1 * P1_22 + e2 * (1.0 - P1_22)
    else:
        re = 0.5 * trace
        im = 0.5 * np.sqrt(-disc)
        ed = np.exp(re * dt)
        cosd = np.cos(im * dt)
        s = np.sin(im * dt) / im

        Ad11 = ed * (cosd + s * (-a - re))
        Ad12 = ed * (s * a)
        Ad21 = ed * (s * b)
        Ad22 = ed * (cosd + s * (-(b + c) - re))

    AdmI11 = Ad11 - 1.0
    AdmI22 = Ad22 - 1.0

    M11 = invA11 * AdmI11 + invA12 * Ad21
    M12 = invA11 * Ad12 + invA12 * AdmI22
    M21 = invA21 * AdmI11 + invA22 * Ad21
    M22 = invA21 * Ad12 + invA22 * AdmI22

    Bd11 = M11 / C1
    Bd12 = M12 * c
    Bd21 = M21 / C1
    Bd22 = M22 * c

    return Ad11, Ad12, Ad21, Ad22, Bd11, Bd12, Bd21, Bd22


@njit(cache=True, fastmath=True)
def _propagate_constant(I, V, Ad11, Ad12, Ad21, Ad22, Bd11, Bd12, Bd21, Bd22, R2, x1_0, x2_0):
    n = I.shape[0]
    V1 = np.empty(n, dtype=np.float64)
    I2 = np.empty(n, dtype=np.float64)
    x1, x2 = x1_0, x2_0

    for k in range(n):
        x1_new = Ad11 * x1 + Ad12 * x2 + Bd11 * I[k] + Bd12 * V[k]
        x2_new = Ad21 * x1 + Ad22 * x2 + Bd21 * I[k] + Bd22 * V[k]
        x1, x2 = x1_new, x2_new
        V1[k] = x1
        I2[k] = (x2 - V[k]) / R2

    return V1, I2


def solve_rc_two_node_constant(I, V, R1, R2, C1, C2, dt=3600.0, x0=(0.0, 0.0)):
    """
    Same model as solve_rc_two_node, but R1, R2, C1, C2 are all scalars (constant
    over the whole series). Ad, Bd are computed once, then applied as a cheap
    affine recursion - no per-step eigendecomposition, sqrt, exp, or trig calls.
    """
    Ad11, Ad12, Ad21, Ad22, Bd11, Bd12, Bd21, Bd22 = _discretize_constant(R1, R2, C1, C2, dt)
    return _propagate_constant(I, V, Ad11, Ad12, Ad21, Ad22, Bd11, Bd12, Bd21, Bd22, R2, x0[0], x0[1])
