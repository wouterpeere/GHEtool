"""
Groundwater flow (moving line source) for g-function calculations with an
unmodified pygfunction (2.3.x).

* gFunction - drop-in replacement of pygfunction.gfunction.gFunction with two
  extra options: 'u_flow' (effective heat transport velocity, m/s,
  U = q_darcy (rho cp)_w / (rho cp)_ground) and 'flow_direction' (radians,
  counter-clockwise from +x). Without them (or u_flow = 0) the call is passed
  unchanged to pygfunction. With flow, the 'detailed' solver is used with
  moving-line-source thermal response factors.
* DetailedGroundwater - pygfunction's 'detailed' solver with MLS response factors.
* mls_vertical / mls_inclined - pairwise MLS between segments.

In pygfunction's variable s = 1/sqrt(4 alpha tau) the moving point source only
multiplies the FLS integrand by exp(-gamma^2/(4 s^2)) and exp(gamma (P-P').e_U),
gamma = U/(2 alpha). Horizontal flow keeps the method of images exact.

References: Carslaw & Jaeger (1959); Molina-Giraldo et al. (2011);
Pasquier & Lamarche (2022).
"""

import warnings
from time import perf_counter

import numpy as np
from scipy.integrate import quad_vec
from scipy.interpolate import interp1d
from scipy.special import erf, erfcx, i0, roots_legendre

import pygfunction as gt
from pygfunction.solvers import Detailed

_SQRT_PI = np.sqrt(np.pi)


def effective_flow_velocity(q_darcy, rhoCp_ground, rhoCp_water=4.18e6):
    """Effective heat transport velocity of groundwater (m/s)."""
    return q_darcy * rhoCp_water / rhoCp_ground


def _erfint(x):
    """int_0^x erf(t) dt."""
    return x * erf(x) - (1.0 - np.exp(-x * x)) / _SQRT_PI


def _erf_difference(A, B):
    """erf(A) - erf(B) = exp(m) * v (A > B), without cancellation."""
    m = np.zeros(np.broadcast(A, B).shape)
    v = erf(A) - erf(B)
    pos = B > 1.0
    if np.any(pos):
        a, b = A[pos], B[pos]
        m[pos] = -(b**2)
        v[pos] = erfcx(b) - erfcx(a) * np.exp(b**2 - a**2)
    neg = A < -1.0
    if np.any(neg):
        a, b = A[neg], B[neg]
        m[neg] = -(a**2)
        v[neg] = erfcx(-a) - erfcx(-b) * np.exp(a**2 - b**2)
    return m, v


def _integrate_in_time(f, time, alpha, size, epsabs=1e-6, epsrel=1e-8):
    """h(t_k) = int_{1/sqrt(4 alpha t_k)}^inf f(s) ds for all k; (size, n_times)."""
    time = np.atleast_1d(time)
    a = 1.0 / np.sqrt(4.0 * alpha * time)
    b = np.concatenate(([np.inf], a[:-1]))
    with np.errstate(over='ignore', under='ignore', invalid='ignore', divide='ignore'):
        h = np.cumsum(
            np.stack([quad_vec(f, a_k, b_k, epsabs=epsabs, epsrel=epsrel)[0] for a_k, b_k in zip(a, b)], axis=-1),
            axis=-1,
        )
    return h.reshape(size, len(time))


def mls_vertical(time, alpha, U, dis, delta, H_i, D_i, H_j, D_j, r_b_i=None, coaxial=None):
    """
    Moving line source between vertical segments (pairwise arrays).
    dis: horizontal distance (clipped to r_b); delta: distance from emitting
    segment j to receiving segment i along the flow. Returns (n_pairs, n_times).
    """
    gamma = 0.5 * U / alpha
    dis = np.atleast_1d(np.asarray(dis, dtype=float))
    n = dis.size
    ones = np.ones(n)
    p = np.array([1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0])
    q = np.stack(
        [
            (D_i + H_i - D_j) * ones,
            (D_i - D_j) * ones,
            (D_i - (D_j + H_j)) * ones,
            (D_i + H_i - (D_j + H_j)) * ones,
            (D_i + H_i + D_j) * ones,
            (D_i + D_j) * ones,
            (D_i + D_j + H_j) * ones,
            (D_i + H_i + D_j + H_j) * ones,
        ]
    )
    dis2 = dis**2
    g2 = 0.25 * gamma**2

    def f(s):
        return s**-2 * np.exp(-dis2 * s**2 - g2 / s**2) * (p @ _erfint(q * s))

    h = 0.5 / (H_i * ones)[:, None] * _integrate_in_time(f, time, alpha, n)
    factor = np.exp(gamma * np.asarray(delta, dtype=float)) * ones
    if coaxial is not None and gamma > 0.0:
        factor = np.where(coaxial, factor * i0(gamma * r_b_i), factor)
    return h * factor[:, None]


def mls_inclined(
    time,
    alpha,
    U,
    flow_direction,
    x_i,
    y_i,
    H_i,
    D_i,
    tilt_i,
    ori_i,
    r_b_i,
    x_j,
    y_j,
    H_j,
    D_j,
    tilt_j,
    ori_j,
    r_b_j,
    M=11,
):
    """Moving line source between (possibly) inclined segments. i receives, j emits."""
    gamma = 0.5 * U / alpha
    arrs = np.broadcast_arrays(x_i, y_i, H_i, D_i, tilt_i, ori_i, r_b_i, x_j, y_j, H_j, D_j, tilt_j, ori_j, r_b_j)
    x_i, y_i, H_i, D_i, tilt_i, ori_i, r_b_i, x_j, y_j, H_j, D_j, tilt_j, ori_j, r_b_j = [
        np.atleast_1d(np.asarray(a, dtype=float)) for a in arrs
    ]
    n = x_i.size
    sb_i, cb_i, sb_j, cb_j = np.sin(tilt_i), np.cos(tilt_i), np.sin(tilt_j), np.cos(tilt_j)
    st_i, ct_i, st_j, ct_j = np.sin(ori_i), np.cos(ori_i), np.sin(ori_j), np.cos(ori_j)
    dx, dy = x_j - x_i, y_j - y_i
    dis_true = np.sqrt(dx**2 + dy**2)
    dis = np.maximum(dis_true, r_b_j)
    ct_ij = np.cos(ori_j - ori_i)
    dzRea, dzImg = D_j - D_i, D_j + D_i
    p = np.array([1.0, -1.0])
    k0 = np.stack([sb_j * sb_i * ct_ij + cb_j * cb_i, sb_j * sb_i * ct_ij - cb_j * cb_i])
    k1 = np.stack([sb_j * (ct_j * dx + st_j * dy) + cb_j * dzRea, sb_j * (ct_j * dx + st_j * dy) + cb_j * dzImg])
    k2 = np.stack([sb_i * (ct_i * dx + st_i * dy) + cb_i * dzRea, sb_i * (ct_i * dx + st_i * dy) - cb_i * dzImg])
    q = dis**2 + np.stack([dzRea, dzImg]) ** 2

    xg, wg = roots_legendre(M)
    u = 0.5 * xg + 0.5
    w = 0.5 * wg
    E_i = sb_i * np.cos(ori_i - flow_direction)
    G_j = sb_j * np.cos(ori_j - flow_direction)
    delta = -(dx * np.cos(flow_direction) + dy * np.sin(flow_direction))

    uHj = np.multiply.outer(u, np.ones_like(k0) * H_j)  # (M, 2, n)
    X = k2 + uHj * k0
    Q2 = -q + uHj**2 * (k0**2 - 1) + 2 * uHj * (k0 * k2 - k1) + k2**2
    lin = gamma * (delta - uHj * G_j + E_i * X)
    g2 = 0.25 * gamma**2 * (1.0 - E_i**2)
    cE = 0.5 * gamma * E_i

    log_avg = np.zeros_like(k0)
    if gamma > 0.0:
        perp = np.sqrt(np.maximum(dis_true**2 + dzRea**2 - k2[0] ** 2, 0.0))
        coaxial = (perp < r_b_i) & (np.abs(k0[0] - 1.0) < 1e-9)
        log_avg[0] = np.where(coaxial, np.log(i0(gamma * r_b_i * np.sqrt(np.maximum(1 - E_i**2, 0)))), 0.0)

    def f(s):
        m, v = _erf_difference(s * X + cE / s, s * (X - H_i) + cE / s)
        integrand = np.exp(s**2 * Q2 + lin - g2 / s**2 + m + log_avg) * v  # (M, 2, n)
        return H_j / s * (p @ np.tensordot(w, integrand, axes=(0, 0)))

    # same tolerances as pygfunction's inclined finite line source
    return 0.5 / H_i[:, None] * _integrate_in_time(f, time, alpha, n, epsabs=1e-4, epsrel=1e-6)


def mls_to_points(time, alpha, U, flow_direction, borehole, points, M=201, dz=0.01):
    """
    Response at points to a uniform line source (validation and plotting).

    Returns h, shape (n_points, n_times), such that the temperature change at
    each point is dT = q' / (2 pi k) * h, with q' the heat injection rate per
    metre of the source. Each point is represented by a vertical receiving
    segment of length dz centred on it; M Gauss points along the source (a
    point close to a long tilted source needs M of about 200).

    Parameters
    ----------
    time : array
        Increasing times (s), or [np.inf] for steady state (U > 0 only).
    borehole : pygfunction.boreholes.Borehole
        Emitting borehole (x, y, D, H, tilt, orientation).
    points : array, shape (n, 3)
        x, y, z of the points, z negative below the surface.
    """
    p = np.atleast_2d(np.asarray(points, dtype=float))
    b = borehole
    if b.is_vertical():
        dx, dy = p[:, 0] - b.x, p[:, 1] - b.y
        return mls_vertical(
            time,
            alpha,
            U,
            np.maximum(np.hypot(dx, dy), 1e-6),
            dx * np.cos(flow_direction) + dy * np.sin(flow_direction),
            dz,
            -p[:, 2] - dz / 2,
            b.H,
            b.D,
        )
    return mls_inclined(
        time,
        alpha,
        U,
        flow_direction,
        p[:, 0],
        p[:, 1],
        dz,
        -p[:, 2] - dz / 2,
        0.0,
        0.0,
        b.r_b,
        b.x,
        b.y,
        b.H,
        b.D,
        b.tilt,
        b.orientation,
        b.r_b,
        M=M,
    )


def _unique_rows(keys, decimals=9):
    _, first, inverse = np.unique(np.round(keys, decimals), axis=0, return_index=True, return_inverse=True)
    return first, inverse.ravel()


class DetailedGroundwater(Detailed):
    """pygfunction's 'detailed' solver with groundwater flow (moving line source)."""

    def __init__(self, *args, u_flow=0.0, flow_direction=0.0, flow_layers=None, **kwargs):
        """
        flow_layers (experimental): list of (depth_top, depth_bottom, U, direction) with depths in m
        (positive downwards), U the effective velocity [m/s] and direction [rad] of each layer. Each
        emitting segment uses the velocity of the layer holding its mid-point (heuristic; the
        analytical MLS assumes a uniform velocity). Overrides u_flow / flow_direction.
        """
        self.u_flow = float(u_flow or 0.0)
        if self.u_flow < 0:
            self.u_flow, flow_direction = -self.u_flow, flow_direction + np.pi
        self.flow_direction = float(flow_direction)
        self.flow_layers = (
            [(float(a), float(b), abs(float(U)), float(p) + (np.pi if U < 0 else 0.0)) for a, b, U, p in flow_layers]
            if flow_layers
            else None
        )
        super().__init__(*args, **kwargs)

    def thermal_response_factors(self, time, alpha, kind='linear'):
        if self.u_flow == 0.0 and not self.flow_layers:
            return super().thermal_response_factors(time, alpha, kind=kind)
        tic = perf_counter()
        time = np.atleast_1d(time)
        nt = len(time)
        segs = self.boreSegments
        g_ = dict(
            x=np.array([b.x for b in segs]),
            y=np.array([b.y for b in segs]),
            H=np.array([b.H for b in segs]),
            D=np.array([b.D for b in segs]),
            r_b=np.array([b.r_b for b in segs]),
            tilt=np.array([b.tilt for b in segs]),
            ori=np.array([b.orientation for b in segs]),
        )
        g_['bh'] = np.concatenate(
            [np.full(i1 - i0, k) for k, (i0, i1) in enumerate(zip(self._i0Segments, self._i1Segments))]
        )
        n = len(segs)
        I, J = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')  # I receives, J emits
        I, J = I.ravel(), J.ravel()
        h_ij = np.zeros((n, n, nt + 1), dtype=self.dtype)
        if not self.flow_layers:
            h_ij[I, J, 1:] = self._pair_responses(I, J, self.u_flow, self.flow_direction, time, alpha, g_)
        else:
            # each emitting segment takes the velocity of the layer that holds its mid-point
            z_mid = g_['D'] + 0.5 * g_['H'] * np.cos(g_['tilt'])
            layer_of = np.array(
                [
                    next(
                        (k for k, (top, bottom, _, _) in enumerate(self.flow_layers) if top <= z < bottom),
                        len(self.flow_layers) - 1,
                    )
                    for z in z_mid
                ]
            )
            for k, (_, _, U_k, phi_k) in enumerate(self.flow_layers):
                sel = layer_of[J] == k
                if np.any(sel):
                    h_ij[I[sel], J[sel], 1:] = self._pair_responses(I[sel], J[sel], U_k, phi_k, time, alpha, g_)
        h_ij = interp1d(np.hstack((0.0, time)), h_ij, kind=kind, copy=True, axis=2)
        if self.disp:
            print(f'MLS response factors: {perf_counter() - tic:.3f} sec')
        return h_ij

    def _pair_responses(self, I, J, U, phi, time, alpha, g_):
        """MLS response factors h (n_pairs, n_times) of receiving segments I to emitting segments J."""
        x, y, H, D, r_b, tilt, ori, bh = (g_[k] for k in ('x', 'y', 'H', 'D', 'r_b', 'tilt', 'ori', 'bh'))
        dx, dy = x[I] - x[J], y[I] - y[J]
        if np.all(np.abs(tilt) < 1e-6):
            dis = np.maximum(np.sqrt(dx**2 + dy**2), r_b[J])
            coaxial = bh[I] == bh[J]
            first, inv = _unique_rows(np.column_stack([dis, H[I], D[I], H[J], D[J], coaxial, r_b[I]]), decimals=8)
            h_u = mls_vertical(
                time,
                alpha,
                U,
                dis[first],
                0.0,
                H[I][first],
                D[I][first],
                H[J][first],
                D[J][first],
                r_b_i=r_b[I][first],
                coaxial=coaxial[first],
            )
            return h_u[inv] * np.exp(0.5 * U / alpha * (dx * np.cos(phi) + dy * np.sin(phi)))[:, None]
        keys = np.column_stack([dx, dy, H[I], D[I], tilt[I], ori[I], r_b[I], H[J], D[J], tilt[J], ori[J], r_b[J]])
        first, inv = _unique_rows(keys, decimals=8)
        f, g = I[first], J[first]
        h_u = mls_inclined(
            time,
            alpha,
            U,
            phi,
            x[f],
            y[f],
            H[f],
            D[f],
            tilt[f],
            ori[f],
            r_b[f],
            x[g],
            y[g],
            H[g],
            D[g],
            tilt[g],
            ori[g],
            r_b[g],
            M=self.mQuad,
        )
        return h_u[inv]


class gFunction(gt.gfunction.gFunction):
    """Drop-in replacement of pygfunction.gfunction.gFunction with optional groundwater flow."""

    def __init__(
        self,
        boreholes_or_network,
        alpha,
        time=None,
        method='equivalent',
        boundary_condition=None,
        m_flow_borehole=None,
        m_flow_network=None,
        cp_f=None,
        options={},
    ):
        options = dict(options)
        u_flow = options.pop('u_flow', None)
        flow_direction = options.pop('flow_direction', 0.0)
        flow_layers = options.pop('flow_layers', None)
        if flow_layers is not None and not any(abs(layer[2]) > 0 for layer in flow_layers):
            flow_layers = None
        if not u_flow and not flow_layers:
            super().__init__(
                boreholes_or_network,
                alpha,
                time=time,
                method=method,
                boundary_condition=boundary_condition,
                m_flow_borehole=m_flow_borehole,
                m_flow_network=m_flow_network,
                cp_f=cp_f,
                options=options,
            )
            return
        if options.pop('approximate_FLS', False):
            warnings.warn("'approximate_FLS' is not available with groundwater flow and is ignored.")
        super().__init__(
            boreholes_or_network,
            alpha,
            time=None,
            method='detailed',
            boundary_condition=boundary_condition,
            m_flow_borehole=m_flow_borehole,
            m_flow_network=m_flow_network,
            cp_f=cp_f,
            options=options,
        )
        self.method = 'detailed'
        self.solver = DetailedGroundwater(
            self.boreholes,
            self.network,
            time,
            self.boundary_condition,
            self.m_flow_borehole,
            self.m_flow_network,
            self.cp_f,
            u_flow=u_flow,
            flow_direction=flow_direction,
            flow_layers=flow_layers,
            **options,
        )
        self.time = time
        if time is not None:
            self.gFunc = self.evaluate_g_function(time)


def borehole_heat_extraction_shares(gfunc, time_index=-1):
    """Relative heat extraction rate of each borehole (field average = 1); needs options['profiles']=True."""
    solver = gfunc.solver
    if not getattr(solver, 'profiles', False) or not hasattr(solver, 'Q_b'):
        raise ValueError("Calculate the g-function with options['profiles'] = True.")
    Q_b = np.asarray(solver.Q_b)
    Q_b = Q_b[..., time_index] if Q_b.ndim > 1 else Q_b
    lengths = solver.segment_lengths()
    q = np.array(
        [
            np.sum(Q_b[i0:i1] * lengths[i0:i1]) / np.sum(lengths[i0:i1])
            for i0, i1 in zip(solver._i0Segments, solver._i1Segments)
        ]
    )
    H = np.array([np.sum(lengths[i0:i1]) for i0, i1 in zip(solver._i0Segments, solver._i1Segments)])
    return q / (np.sum(q * H) / np.sum(H))
