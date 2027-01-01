"""
This document contains the validation of the groundwater flow (moving finite line source, MFLS) in GHEtool.

The MFLS is compared with:

    1. the moving infinite line source, using published values of the Hantush well function (hantush_table)
    2. the published steady-state g-functions of the infinite and finite moving line source (steady_state)
    3. the validity ranges of the finite and moving infinite line source of Molina-Giraldo et al. (molina_giraldo)
    4. the finite line source, for very low flow velocities (low_flow_convergence)
    5. MODFLOW 6, for one vertical borehole (modflow_single)
    6. MODFLOW 6, for six random borefields with vertical and tilted boreholes (modflow_random)
    7. MODFLOW 6, for a borefield in two ground layers with a different groundwater flow (modflow_layered)
    8. MODFLOW 6, for one borehole and a borefield during 50 years, with and without ground layers (modflow_50yr)

All the GHEtool results are calculated when this file is run, using the same code as for the g-functions. The results
from literature and MODFLOW are stored (in this file and in the folder groundwater_flow_data). The columns 'dT_mfls' in
that folder are only used to check that the implementation still gives the same results as during its development.

The MODFLOW results were calculated with MODFLOW 6.8.2:

    * GWF model: steady, uniform Darcy flux from linear heads on the boundary (flow solver closure 1e-11 m). For the
      50-year models, the closure is relative (1e-7 of the imposed Darcy flux per cell and of its head drop per metre),
      since 1e-11 m could not be met on the large grids. The imposed flux is still reproduced to 1e-10 (relative).
    * GWE model: TVD advection, no dispersion, porosity 0.25, k_water 0.58 and k_solid 2.4733 W/(m·K) (bulk 2.0),
      rho*c of water 4.18e6 J/(m³·K), rho_s 2650 kg/m³ and c_s 681.76 J/(kg·K) (bulk 2.4e6 J/(m³·K)). The top layer of
      0.5 m and the inflow are kept at a temperature change of 0.
    * Grid: horizontal cells of 1 m x 1 m over the field (+6 m), 3 m vertically, growing with a factor 1.3 outwards.
    * Time: 6 implicit time steps per output interval.
    * Sources: every source is spread trilinearly over the surrounding cell centres.

In a grid study on the single borehole, cells of 1 m and 0.5 m agree within 2 %. Without flow, MODFLOW agrees with the
exact finite line source within 0.6-1.5 % after 3 years.

References
----------
Carslaw, H. S., & Jaeger, J. C. (1959). Conduction of heat in solids (2nd ed.). Oxford University Press.
Cobb, P. M., McElwee, C. D., & Butt, M. A. (1981). Evaluation of leaky aquifer pumping test data: An automated numerical solution using sensitivity analysis (Open-File Report 81-2). Kansas Geological Survey.
Diao, N., Li, Q., & Fang, Z. (2004). Heat transfer in ground heat exchangers with groundwater advection. International Journal of Thermal Sciences, 43(12), 1203–1211.
Langevin, C. D., Hughes, J. D., Provost, A. M., Russcher, M. J., & Panday, S. (2024). MODFLOW as a configurable multi-model hydrologic simulator. Groundwater, 62(1), 111–123.
Molina-Giraldo, N., Blum, P., Zhu, K., Bayer, P., & Fang, Z. (2011). A moving finite line source model to simulate borehole heat exchangers with groundwater advection. International Journal of Thermal Sciences, 50(12), 2506–2513.
Pasquier, P., & Lamarche, L. (2022). Analytic expressions for the moving infinite line source model. Geothermics, 103, 102413.
Van de Ven, A., Koenigsdorff, R., & Bayer, P. (2021). Enhanced steady-state solution of the infinite moving line source model for the thermal design of grouted borehole heat exchangers with groundwater advection. Geosciences, 11(10), 410.
"""

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pygfunction as gt
from scipy.integrate import quad
from scipy.special import i0, k0

from GHEtool import FOLDER, GroundConstantTemperature, GroundLayer
from GHEtool.VariableClasses import GFunction
from GHEtool.VariableClasses.Gfunctions.MovingLineSource import DetailedGroundwater, gFunction, mls_to_points

DATA = FOLDER.joinpath('Validation/groundwater_flow_data')
YEAR = 365.25 * 24 * 3600  # s

# bulk ground properties of the MODFLOW models
K_S = 2.0  # W/(m·K)
RHO_CP = 2.4e6  # J/(m³·K)
# MODFLOW keeps the temperature change at 0 in the centre of its top layer, instead of at the surface
SURFACE = 0.25  # m

COLORS = ['#257de0', '#f47230', '#00b894', '#f2a600']
BLUES = ['#84b9f3', '#519ced', '#257de0', '#1b64be', '#0f4a96']
MARKERS = ['o', 's', '^', 'D']


def _circle_average(time, alpha: float, U: float, borehole, r: float, z: float, n: int = 64) -> np.ndarray:
    """
    Dimensionless temperature change Theta = 4 pi k dT / q', averaged over a circle around a vertical borehole.

    Parameters
    ----------
    time : array
        Time values [s], or [np.inf] for the steady state
    alpha : float
        Thermal diffusivity of the ground [m²/s]
    U : float
        Effective heat transport velocity [m/s]
    borehole : pygfunction.boreholes.Borehole
        Vertical borehole at (0, 0)
    r : float
        Radius of the circle [m]
    z : float
        Depth of the circle below the surface [m]
    n : int
        Number of points on the circle

    Returns
    -------
    np.ndarray
        Theta for all the time values
    """
    phi = np.linspace(0, 2 * np.pi, n, endpoint=False)
    points = np.column_stack([r * np.cos(phi), r * np.sin(phi), np.full(n, -z)])
    return 2 * np.mean(mls_to_points(time, alpha, U, 0.0, borehole, points), axis=0)


def _temperature_change(
    sources: list, ground: GroundConstantTemperature, times, points, nb_of_segments: int = 12
) -> np.ndarray:
    """
    Temperature change at the points due to all the sources, calculated with the code that is used for the g-functions:
    the ground data gives the flow (layers), GFunction converts this to options (and aligns the borehole segments with
    the ground layers) and DetailedGroundwater calculates the thermal response factors. The points are added to the
    borefield as boreholes with a length of 1 cm, which do not emit any heat.

    Parameters
    ----------
    sources : list
        Sources as dictionaries with x, y, L, D [m], tilt, ori [rad] and qp [W/m]
    ground : GroundConstantTemperature
        Ground data, with the groundwater flow
    times : array
        Time values [s]
    points : array
        x, y, z of the points [m]
    nb_of_segments : int
        Number of segments per borehole. Since the heat flux is uniform, 1 segment is exact for vertical boreholes

    Returns
    -------
    np.ndarray
        Temperature change [K], shape (nb. of points, nb. of times)
    """
    borefield = gt.borefield.Borefield.from_boreholes(
        [
            gt.boreholes.Borehole(s['L'], s['D'] - SURFACE, 0.075, s['x'], s['y'], tilt=s['tilt'], orientation=s['ori'])
            for s in sources
        ]
    )
    depth = np.max(borefield.D + borefield.H * np.cos(borefield.tilt))
    start_depth = np.min(borefield.D)

    gfunction = GFunction()
    gfunction.set_options_gfunction_calculation({'groundwater_flow': True, 'nSegments': nb_of_segments})
    gfunction.set_groundwater_flow(ground.groundwater_flow(depth, start_depth))
    options = gfunction._pygfunction_options()
    options.pop('method')
    if 'flow_layers' in options:
        options.update(gfunction._align_segments_with_layers(borefield, options))
    else:
        options['segment_ratios'] = [gt.utilities.segment_ratios(options['nSegments'])] * len(sources)
        options['nSegments'] = [options['nSegments']] * len(sources)

    # add the points
    dz = 0.01
    options['nSegments'] = options['nSegments'] + [1] * len(points)
    options['segment_ratios'] = options['segment_ratios'] + [np.array([1.0])] * len(points)
    receivers = [gt.boreholes.Borehole(dz, -z - SURFACE - dz / 2, 0.075, x, y) for x, y, z in points]
    solver = DetailedGroundwater(borefield.to_boreholes() + receivers, None, times, 'UBWT', **options)
    alpha = ground.alpha(depth, start_depth)
    response_factors = solver.thermal_response_factors(np.asarray(times), alpha).y[-len(points) :, : -len(points), 1:]
    qp = np.repeat([s['qp'] for s in sources], options['nSegments'][: len(sources)])
    return np.einsum('ijk,j->ik', response_factors, qp) / (2 * np.pi * ground.k_s(depth, start_depth))


def _temperature_change_exact(sources: list, U: float, direction: float, times, points) -> np.ndarray:
    """
    Temperature change at the points due to all the sources for a uniform flow, calculated directly with mls_to_points.
    Here, the boreholes are not divided into segments and the points are no boreholes, so this is also fast without flow
    (for which _temperature_change uses the adaptive integration of pygfunction between all the boreholes and points).

    Parameters
    ----------
    sources : list
        Sources as dictionaries with x, y, L, D [m], tilt, ori [rad] and qp [W/m]
    U : float
        Effective heat transport velocity [m/s], 0 for the finite line source
    direction : float
        Direction the groundwater flows towards [rad]
    times : array
        Time values [s]
    points : array
        x, y, z of the points [m]

    Returns
    -------
    np.ndarray
        Temperature change [K], shape (nb. of points, nb. of times)
    """
    shifted_points = np.array(points) + [0, 0, SURFACE]
    result = np.zeros((len(points), len(times)))
    for s in sources:
        borehole = gt.boreholes.Borehole(s['L'], s['D'] - SURFACE, 0.075, s['x'], s['y'], s['tilt'], s['ori'])
        h = mls_to_points(times, K_S / RHO_CP, U, direction, borehole, shifted_points)
        result += s['qp'] / (2 * np.pi * K_S) * h
    return result


def _ground(q_darcy: float, direction: float) -> GroundConstantTemperature:
    """Ground of the MODFLOW models with a uniform Darcy flux [m/s] and direction [rad]."""
    ground = GroundConstantTemperature(K_S, 10, RHO_CP)
    ground.set_groundwater_flow(q_darcy, np.degrees(direction))
    return ground


def _layered_ground(layers: list, source: dict) -> tuple:
    """
    Ground of the MODFLOW models with a different groundwater flow in the ground layers.

    Parameters
    ----------
    layers : list
        Layers as (depth_top [m], depth_bottom [m], qx [m/s], qy [m/s]), with the components of the Darcy flux
    source : dict
        Borehole for which the flow is averaged

    Returns
    -------
    GroundConstantTemperature, GroundConstantTemperature
        Ground with these layers, and with the thickness-weighted average of the Darcy flux vectors along the borehole
    """
    ground = GroundConstantTemperature(T_g=10)
    average_flux = np.zeros(2)
    for idx, (top, bottom, qx, qy) in enumerate(layers):
        thickness = None if idx == len(layers) - 1 else bottom - max(top, SURFACE)
        ground.add_layer_on_bottom(
            GroundLayer(K_S, RHO_CP, thickness, None, np.hypot(qx, qy), np.degrees(np.arctan2(qy, qx)))
        )
        length = min(bottom, source['D'] + source['L']) - max(top, source['D'])
        average_flux += np.array([qx, qy]) * length / source['L']
    return ground, _ground(np.hypot(*average_flux), np.arctan2(*average_flux[::-1]))


def hantush_table() -> None:
    """
    For a very long borehole, the MFLS equals the moving infinite line source. Averaged over a circle, this is
    Theta = I0(beta) W(u, beta), with u = r²/(4 alpha t), beta = U r/(2 alpha) and W the Hantush well function
    (Pasquier & Lamarche, 2022). This is checked with the values printed by Cobb et al. (1981) and with a numerical
    integration.

    Returns
    -------
    None
    """
    alpha, r = 1e-6, 1.0
    borehole = gt.boreholes.Borehole(4000, 0, 0.075, 0, 0)

    def mfls(inverse_u, beta: float) -> np.ndarray:
        """W according to GHEtool"""
        time = np.atleast_1d(inverse_u) * r**2 / (4 * alpha)
        return _circle_average(time, alpha, 2 * alpha * beta / r, borehole, r, 2000) / i0(beta)

    # u, r/B, W(u, r/B) from Cobb et al. (1981)
    table = [  # figure 10b, exact table values
        (0.05, 0.2, 2.3110),
        (0.01, 0.6, 1.5550),
        (0.0001, 0.03, 7.2122),
    ]
    program = [  # figure 10a and example of program HANTUSH, calculated by their program
        (4.41, 0.9392, 0.0022),
        (0.7350, 0.9392, 0.2896),
        (0.5625, 0.3354, 0.4760),
        (1.3496, 0.3354, 0.1236),
        (0.018750, 0.13333, 3.213409),
        (0.000469, 0.06667, 5.626895),
        (0.001875, 0.13333, 4.259999),
    ]

    print('Hantush well function: values of Cobb et al. (1981)')
    for u, beta, W in table + program:
        W_mfls = mfls(1 / u, beta)[0]
        print(f'  u = {u:g}, r/B = {beta:g}: literature {W:.4f}, GHEtool {W_mfls:.4f}')
        assert abs(W_mfls - W) < 3e-4
        if (u, beta, W) in table:
            assert abs(W_mfls / W - 1) < 5e-5

    inverse_u = np.logspace(-1, 5, 25)  # 4 alpha t / r²
    fig, ax = plt.subplots(figsize=(8, 5.5), layout='constrained')
    for idx, beta in enumerate(sorted({beta for _, beta, _ in table + program})):
        W_mfls = mfls(inverse_u, beta)

        # integration over v = ln(y)
        def integrand(v):
            return np.exp(-np.exp(v) - beta**2 / 4 * np.exp(-v))

        W = np.array([quad(integrand, np.log(1 / x), 5.0, epsabs=1e-13, epsrel=1e-13, limit=500)[0] for x in inverse_u])
        error = np.max(np.abs(W_mfls - W))
        print(f'  r/B = {beta:g}, numerical integration: max. difference {error:.1e}')
        assert error < 1e-9
        ax.semilogx(inverse_u, W_mfls, color=BLUES[-1], lw=1.5, label='GHEtool (MFLS)' if idx == 0 else None)
        ax.annotate(f'r/B = {beta:g}', (inverse_u[-1], W_mfls[-1]), (4, 0), textcoords='offset points', va='center')
    for values, marker, color, label in (
        (table, 'o', COLORS[1], 'Cobb et al. (1981), table values'),
        (program, 'D', COLORS[2], 'Cobb et al. (1981), program'),
    ):
        ax.semilogx([1 / u for u, _, _ in values], [W for _, _, W in values], marker, color=color, ms=8, label=label)
    ax.set(
        xlabel='1/u = 4αt/r² [-]', ylabel='W(u, r/B) [-]', title='Long borehole versus literature (Hantush function)'
    )
    ax.set_xlim(0.1, 1e6)
    ax.legend()
    plt.show()


# digitised from figure 8 of Van de Ven et al. (2021): Péclet number and g-function of the infinite moving line source
VAN_DE_VEN_8 = np.array(
    [(0.4, 1.747), (0.5, 1.562), (0.75, 1.201), (1, 0.977), (1.5, 0.700), (2, 0.535), (3, 0.357), (4, 0.262)]
    + [(5, 0.208), (6, 0.172), (7, 0.149), (8, 0.131), (9, 0.115)]
)
# digitised from figure 3a of Van de Ven et al. (2021): Péclet number and the difference between the infinite and finite
# moving line source [%], for a borehole length of 10 m and 20 m
VAN_DE_VEN_3 = {
    10: np.array(
        [(0.75, 1.79), (3.5, 0.73), (4.5, 0.64), (5.5, 0.58), (6.5, 0.53), (7.5, 0.49), (8.5, 0.46), (9.5, 0.43)]
    ),
    20: np.array(
        [(0.4, 1.33), (0.6, 1.02), (0.75, 0.89), (1.25, 0.65), (1.5, 0.6), (2.5, 0.44), (8.5, 0.23), (9.5, 0.22)]
    ),
}


def steady_state() -> None:
    """
    The steady-state g-function of the moving infinite line source is g = I0(Pe/2) K0(Pe/2), with Pe = U r_b/alpha
    (Diao et al., 2004). This is compared with the MFLS for a very long borehole.
    For short boreholes, the difference with the infinite line source is compared with the finite moving line source of
    Van de Ven et al. (2021), averaged over the borehole length.
    The values from literature are digitised from the figures, so they have a limited accuracy.

    Returns
    -------
    None
    """
    alpha, r_b = 1e-6, 0.075

    def g_function(Pe, H: float) -> np.ndarray:
        """g-function of GHEtool for a uniform heat flux, after a very long time"""
        field = gt.borefield.Borefield.from_boreholes([gt.boreholes.Borehole(H, 0, r_b, 0, 0)])
        return np.array(
            [
                gFunction(
                    field,
                    alpha,
                    np.array([1e11, 1e12]),
                    boundary_condition='UHTR',
                    options={'nSegments': 1, 'u_flow': pe * alpha / r_b},
                ).gFunc[-1]
                for pe in Pe
            ]
        )

    def infinite(Pe) -> np.ndarray:
        return i0(np.asarray(Pe) / 2) * k0(np.asarray(Pe) / 2)

    # infinite moving line source
    Pe = np.logspace(np.log10(0.06), 1, 40)
    borehole = gt.boreholes.Borehole(4000, 0, 0.075, 0, 0)
    long_borehole = np.array([_circle_average([np.inf], alpha, pe * alpha, borehole, 1.0, 2000)[0] / 2 for pe in Pe])
    error = np.max(np.abs(long_borehole / infinite(Pe) - 1))
    print(f'Steady state: max. relative difference with the analytical solution {error:.1e}')
    assert error < 1e-10
    error = np.max(np.abs(np.interp(VAN_DE_VEN_8[:, 0], Pe, long_borehole) - VAN_DE_VEN_8[:, 1]))
    print(f'  Van de Ven et al. (2021), infinite line source: max. difference {error:.3f}')
    assert error < 0.03

    fig, axes = plt.subplots(1, 2, figsize=(12, 5), layout='constrained')
    axes[0].plot(Pe, long_borehole, color=BLUES[-1], lw=2, label='GHEtool (MFLS, 4000 m)')
    axes[0].plot(*VAN_DE_VEN_8.T, 'o', color=COLORS[1], ms=7, label='Van de Ven et al. (2021), figure 8')
    axes[0].set(xlabel='Pe = Ur$_b$/α [-]', ylabel='g-function [-]', title='Infinite line source, steady state')

    # finite moving line source
    for idx, (H, literature) in enumerate(VAN_DE_VEN_3.items()):
        difference = 100 * (infinite(literature[:, 0]) / g_function(literature[:, 0], H) - 1)
        error = np.max(np.abs(difference - literature[:, 1]))
        print(f'  Van de Ven et al. (2021), finite line source of {H} m: max. difference {error:.3f} percentage points')
        assert error < 0.05
        curve = 100 * (infinite(Pe) / g_function(Pe, H) - 1)
        axes[1].plot(Pe, curve, color=COLORS[2 * idx], lw=2, label=f'GHEtool (MFLS), H = {H} m')
        axes[1].plot(
            *literature.T, MARKERS[idx], color=COLORS[1], ms=7, label=f'Van de Ven et al. (2021), figure 3a, H = {H} m'
        )
    axes[1].set(
        xlabel='Pe = Ur$_b$/α [-]',
        ylabel='(g$_{infinite}$ - g$_{finite}$)/g$_{finite}$ [%]',
        title='Finite line source',
    )
    for ax in axes:
        ax.legend()
    plt.show()


def molina_giraldo() -> None:
    """
    Molina-Giraldo et al. (2011) state that the moving infinite line source (MILS) can be used for Pe >= 10 and the
    finite line source (FLS) for Pe <= 1.2 (difference smaller than 1 %), with Pe = U H / alpha.
    The first two panels are similar to figure 6 of that article (without its data points), the last one shows the limits.

    Returns
    -------
    None
    """
    alpha, H, r = 8.889e-7, 50.0, 0.1
    Fo = np.logspace(-3, 0, 25)
    time = Fo * H**2 / alpha
    borehole = gt.boreholes.Borehole(H, 0, 0.05, 0, 0)
    borehole_long = gt.boreholes.Borehole(1e5, 0, 0.05, 0, 0)

    def ratios(Pe: float):
        U = Pe * alpha / H
        mfls = _circle_average(time, alpha, U, borehole, r, H / 2)
        mils = _circle_average(time, alpha, U, borehole_long, r, 5e4)
        return mfls / mils, mfls / fls

    fls = _circle_average(time, alpha, 0.0, borehole, r, H / 2)

    print('Molina-Giraldo et al. (2011)')
    for Pe in (10, 20, 50):
        minimum = np.min(ratios(Pe)[0])
        print(f'  Pe = {Pe}: min. MFLS/MILS {minimum:.4f}')
        assert minimum > 0.99
    minimum = np.min(ratios(8)[0])
    print(f'  Pe = 8: min. MFLS/MILS {minimum:.4f}')
    assert minimum < 0.99
    for Pe in (0.5, 1.2):
        minimum = np.min(ratios(Pe)[1])
        print(f'  Pe = {Pe}: min. MFLS/FLS {minimum:.4f}')
        assert minimum > 0.99

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5), layout='constrained')
    for panel, (ax, name, Pes) in enumerate(zip(axes, ('MILS', 'FLS'), ((1, 2, 5, 10, 50), (0.5, 1.2, 5, 10, 50)))):
        for Pe, color in zip(Pes, BLUES):
            ax.semilogx(Fo, ratios(Pe)[panel], color=color, lw=2, label=f'Pe = {Pe:g}')
        ax.axhline(0.99, color='#666666', lw=1, ls='--')
        ax.set(xlabel='Fo = αt/H² [-]', ylabel=f'MFLS / {name} [-]', title=f'GHEtool (MFLS) compared to {name}')
        ax.legend()

    Pes = np.logspace(-0.5, 1.7, 20)
    minima = np.array([[np.min(ratio) for ratio in ratios(Pe)] for Pe in Pes])
    axes[2].semilogx(Pes, minima[:, 0], color=COLORS[0], lw=2, label='GHEtool: min. MFLS / MILS')
    axes[2].semilogx(Pes, minima[:, 1], color=COLORS[2], lw=2, label='GHEtool: min. MFLS / FLS')
    axes[2].semilogx(
        [1.2, 10], [0.99, 0.99], 'o', color=COLORS[1], ms=8, label='Limits of Molina-Giraldo et al. (2011)'
    )
    axes[2].set(xlabel='Pe = UH/α [-]', ylabel='Minimum ratio [-]', title='Validity of FLS and MILS', ylim=(0.9, 1.005))
    axes[2].legend(loc='upper center', bbox_to_anchor=(0.5, -0.15))
    plt.show()


def low_flow_convergence() -> None:
    """
    For a very low velocity, the MFLS should converge to the FLS of pygfunction. Without flow, it should be identical.

    Returns
    -------
    None
    """
    alpha = 1e-6
    H = 100.0
    time = np.exp(np.linspace(-8.5, 3.5, 12)) * H**2 / (9 * alpha)
    fields = {
        'Vertical (4x3)': gt.borefield.Borefield.rectangle_field(4, 3, 6, 6, H, 4, 0.075),
        'Tilted (3 boreholes)': gt.borefield.Borefield.from_boreholes(
            [gt.boreholes.Borehole(H, 4, 0.075, 6.0 * i, 0, tilt=0.3, orientation=2.0 * i) for i in range(3)]
        ),
    }
    velocities = np.logspace(-14, -9, 6)
    tolerances = {'Vertical (4x3)': (1e-10, 1e-8), 'Tilted (3 boreholes)': (1e-8, 1e-8)}

    print('Convergence to the FLS')
    fig, ax = plt.subplots()
    for idx, (name, field) in enumerate(fields.items()):
        options = {'nSegments': 8}
        fls = gt.gfunction.gFunction(field, alpha, time, method='detailed', options=options).gFunc
        zero = gFunction(field, alpha, time, method='detailed', options={'u_flow': 0.0, **options}).gFunc
        assert np.array_equal(fls, zero)
        deviations = []
        for U in velocities:
            mfls = gFunction(field, alpha, time, options={'u_flow': U, 'flow_direction': 0.4, **options}).gFunc
            deviations.append(np.max(np.abs(mfls / fls - 1)))
            print(f'  {name}, U = {U:.0e} m/s: max. relative deviation {deviations[-1]:.1e}')
        assert deviations[0] < tolerances[name][0]
        assert deviations[2] < tolerances[name][1]
        ax.loglog(velocities, deviations, '-' + MARKERS[idx], color=COLORS[idx], lw=2, label=name)
    ax.set(xlabel='U [m/s]', ylabel='max |MFLS/FLS - 1| [-]', title='Convergence to the finite line source')
    ax.legend()
    plt.show()


def modflow_single() -> None:
    """
    One vertical borehole (H = 100 m, D = 4 m, 30 W/m) with a Darcy flux of 0, 1e-8, 1e-7 and 3e-7 m/s along the x-axis.
    The error is given with respect to the largest temperature change for that flux, from one year on.

    Returns
    -------
    None
    """
    data = pd.read_csv(DATA.joinpath('modflow_single.csv'))
    source = [{'x': 0.0, 'y': 0.0, 'L': 100.0, 'D': 4.0, 'tilt': 0.0, 'ori': 0.0, 'qp': 30.0}]

    print('MODFLOW, single borehole')
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), sharex=True, layout='constrained')
    for ax, (q_darcy, case) in zip(axes.flat, data.groupby('q_darcy')):
        times = np.sort(case['time_s'].unique())
        points = case.drop_duplicates('point').sort_values('point')[['x', 'y', 'z']].to_numpy()
        modflow = case.pivot(index='point', columns='time_s', values='dT_modflow').to_numpy()
        mfls = _temperature_change(source, _ground(q_darcy, 0.0), times, points)
        stored = case.pivot(index='point', columns='time_s', values='dT_mfls').to_numpy()
        assert np.allclose(mfls, stored, rtol=1e-6, atol=1e-9)

        after_one_year = times >= 0.999 * YEAR
        error = np.max(np.abs(modflow - mfls)[:, after_one_year])
        relative_error = error / np.max(modflow)
        print(f'  Darcy flux {q_darcy:.0e} m/s: max. error {error:.3f} K ({relative_error:.1%})')
        assert relative_error <= (0.04 if q_darcy > 0 else 0.0035)

        for idx, (x, y, _) in enumerate(points):
            ax.semilogx(times / YEAR, mfls[idx], color=COLORS[idx], lw=2, label=f'GHEtool ({x:g}, {y:g}) m')
            ax.semilogx(times / YEAR, modflow[idx], MARKERS[idx], color=COLORS[idx], label=f'MODFLOW ({x:g}, {y:g}) m')
        ax.set(xlabel='Time [years]', ylabel='ΔT [K]', title=f'Darcy flux {q_darcy:.0e} m/s')
    axes[0, 0].legend(fontsize=8)
    plt.show()


def modflow_random() -> None:
    """
    Six random borefields of 4-8 boreholes (60 % is tilted 5-25°) with a random flux and flow direction.
    The error is given with respect to the largest temperature change in the field at that time, from one year on.

    Returns
    -------
    None
    """
    with open(DATA.joinpath('modflow_cases.json'), encoding='utf-8') as file:
        inputs = json.load(file)
    data = pd.read_csv(DATA.joinpath('modflow_results.csv'))
    times = np.array(inputs['times_s'])

    print('MODFLOW, random borefields')
    fig, ax = plt.subplots()
    errors, all_values = [], []
    for case in inputs['cases']:
        results = data[data['case'] == case['case']]
        modflow = results.pivot(index='point', columns='time_s', values='dT_modflow').to_numpy()
        ground = _ground(case['q_darcy'], case['flow_direction'])
        mfls = _temperature_change(case['sources'], ground, times, case['points'])
        all_values.append((modflow.ravel(), mfls.ravel()))

        # check the implementation. For tilted boreholes, the solver is slightly less accurate than mls_to_points
        ((_, _, U, direction),) = ground.groundwater_flow()
        exact = _temperature_change_exact(case['sources'], U, direction, times, case['points'])
        stored = results.pivot(index='point', columns='time_s', values='dT_mfls').to_numpy()
        assert np.allclose(exact, stored, rtol=1e-6, atol=1e-12)
        assert np.allclose(mfls, exact, rtol=0, atol=1e-3)

        after_one_year = times >= 0.999 * YEAR
        error = np.max(np.abs(modflow - mfls), axis=0)[after_one_year]
        errors.extend(error / np.max(modflow, axis=0)[after_one_year])
        print(f'  Case {case["case"]}: max. error {np.max(error):.2f} K')
        ax.plot(modflow.ravel(), mfls.ravel(), 'o', color=COLORS[0], mec='white')
    r = np.corrcoef(np.hstack(all_values))[0, 1]
    print(f'  Error: median {np.median(errors):.1%}, max. {np.max(errors):.1%}, Pearson r {r:.5f}')
    assert np.max(errors) <= 0.07
    assert r >= 0.9998

    limit = data['dT_modflow'].max()
    ax.plot([0, limit], [0, limit], color='#666666', lw=1)
    ax.set(xlabel='ΔT MODFLOW [K]', ylabel='ΔT GHEtool [K]', title='Six random borefields')
    plt.show()


def modflow_layered() -> None:
    """
    Borefield of 3x3 boreholes in two ground layers (interface at 54 m) with a different groundwater flow:

        * A: 2e-7 m/s above a layer without flow
        * B: 1e-7 m/s to the east above 1e-7 m/s to the north

    In GHEtool, the heat emitted in a layer moves with the velocity of that layer. The alternative is to use the
    thickness-weighted average of the velocity vectors for the whole borehole.
    The error is given with respect to the largest temperature change at that time, from one year on. A positive error
    means that GHEtool overestimates the temperature change, which is on the safe side for the borefield design.

    Returns
    -------
    None
    """
    with open(DATA.joinpath('modflow_layered_cases.json'), encoding='utf-8') as file:
        inputs = json.load(file)
    data = pd.read_csv(DATA.joinpath('modflow_layered_results.csv'))
    times = np.array(inputs['times_s'])
    points = np.array(inputs['obs'])
    after_one_year = times >= 0.999 * YEAR

    print('MODFLOW, two ground layers')
    inside = (np.abs(points[:, 0]) <= 6) & (np.abs(points[:, 1]) <= 6)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5), layout='constrained')
    for ax, (name, layers) in zip(axes, inputs['cases'].items()):
        modflow = data[data['case'] == name].pivot(index='point', columns='time_s', values='dT_modflow').to_numpy()

        layered_ground, average_ground = _layered_ground(layers, inputs['sources'][0])
        per_layer = _temperature_change(inputs['sources'], layered_ground, times, points)
        average = _temperature_change(inputs['sources'], average_ground, times, points)

        for values, column in ((per_layer, 'dT_mfls_per_layer'), (average, 'dT_mfls_vector_average')):
            stored = data[data['case'] == name].pivot(index='point', columns='time_s', values=column).to_numpy()
            assert np.allclose(values, stored, rtol=1e-5, atol=1e-9)

        peak = np.max(modflow, axis=0)[after_one_year]
        signed_error = (per_layer - modflow)[:, after_one_year] / peak
        signed_error_average = (average - modflow)[:, after_one_year] / peak
        for depth in (30, 54, 78):
            at_depth = np.isclose(points[:, 2], -depth)
            error, error_inside = signed_error[at_depth], signed_error[at_depth & inside]
            print(
                f'  {name}, {depth} m: error from {np.min(error):+.1%} to {np.max(error):+.1%}, '
                f'between the boreholes from {np.min(error_inside):+.1%} to {np.max(error_inside):+.1%} '
                f'(mean {np.mean(error_inside):+.1%}). '
                f'Vector average: {np.min(signed_error_average[at_depth]):+.1%} to '
                f'{np.max(signed_error_average[at_depth]):+.1%}'
            )
            assert np.max(np.abs(error)) <= (0.18 if depth == 54 else 0.09)

        interface = np.isclose(points[:, 2], -54)
        limit = 1.05 * max(np.max(modflow), np.max(per_layer), np.max(average))
        ax.fill_between([0, limit], [0, limit], limit, color='#efefef', lw=0)
        ax.plot([0, limit], [0, limit], color='#666666', lw=1)
        for values, marker, color, label in (
            (average, 's', COLORS[1], 'Vector average (not used)'),
            (per_layer[~interface], 'o', COLORS[0], 'GHEtool, inside the layers'),
            (per_layer[interface], '^', COLORS[2], 'GHEtool, at the interface'),
        ):
            reference = modflow if values is average else modflow[interface if marker == '^' else ~interface]
            ax.plot(reference.ravel(), values.ravel(), marker, color=color, mec='white', ms=7, label=label)
        ax.text(0.03, 0.72, 'Overestimation\n(safe side)', transform=ax.transAxes)
        ax.text(0.97, 0.05, 'Underestimation\n(unsafe side)', transform=ax.transAxes, ha='right')
        ax.set(xlabel='ΔT MODFLOW [K]', ylabel='ΔT calculated [K]', title=name.replace('_', ' '))
        ax.set(xlim=(0, limit), ylim=(0, limit))
        ax.legend(loc='upper left')
    plt.show()


def modflow_50yr() -> None:
    """
    One borehole and a borefield of 5x5 boreholes (6 m apart), with H = 100 m, D = 4 m and 30 W/m, during 50 years with a
    Darcy flux from 1e-8 to 1e-6 m/s:

        * S1 and S2: flow over the full length (one borehole and the borefield)
        * S3: flow in the top half only (one borehole)
        * S4 and S5: top half towards +x, bottom half towards -x (one borehole and the borefield)

    The temperature change is averaged over rings with a radius of 2 m around the boreholes. The error is the largest
    difference from one year on, with respect to the largest temperature change. A positive error means that GHEtool
    overestimates the temperature change (safe side).

    When the layers flow in opposing directions, GHEtool underestimates the temperature change: heat that is conducted
    to the other layer is carried back towards the borefield, which cannot be modelled by superposing moving line
    sources. The limits for S3-S5 only check that the results do not change, they are no claim on the accuracy.
    The error for one borehole at 1e-6 m/s is mostly caused by the grid of MODFLOW (2.7 % with cells of 0.5 m).

    Returns
    -------
    None
    """
    with open(DATA.joinpath('modflow_50yr_cases.json'), encoding='utf-8') as file:
        inputs = json.load(file)
    rings = pd.read_csv(DATA.joinpath('modflow_50yr_rings.csv'), dtype={'depth': str})
    extra_points = pd.read_csv(DATA.joinpath('modflow_50yr_points.csv'))
    times = np.array(inputs['times_s'])
    depths = np.array(inputs['ring_depths'])
    fluxes = inputs['darcy_fluxes']
    after_one_year = times >= 0.999 * YEAR
    # setup: (title, max. error [%] per Darcy flux)
    setups = {
        'S1_single_full': ('One borehole, flow over the full length', (2, 2, 2, 2, 7)),
        'S2_field_full': ('5x5 field, flow over the full length', (2, 2, 2, 2, 7)),
        'S3_single_tophalf': ('One borehole, flow in the top half only', (1.7, 1.7, 2.8, 9.8, 18.3)),
        'S4_single_opposing': ('One borehole, opposing flow in both halves', (1.7, 4.3, 10.1, 13.0, 20.1)),
        'S5_field_opposing': ('5x5 field, opposing flow in both halves', (1.6, 8.4, 24.4, 31.1, 32.5)),
    }

    def calculate(sources: list, ground: GroundConstantTemperature, points: list) -> tuple:
        """Average over the rings (per time, and per depth after 50 years) and the values in the extra points"""

        def temperature_change(at_points: list) -> np.ndarray:
            if not any(layer.darcy_velocity > 0 for layer in ground.layers):
                # vector average of opposing flows: no flow
                return _temperature_change_exact(sources, 0.0, 0.0, times, at_points)
            return _temperature_change(sources, ground, times, at_points, nb_of_segments=1)

        per_depth = np.zeros((len(depths), len(times)))
        for angle in np.radians(inputs['ring_angles_deg']):
            dx, dy = inputs['ring_radius'] * np.cos(angle), inputs['ring_radius'] * np.sin(angle)
            ring_points = [(s['x'] + dx, s['y'] + dy, -depth) for depth in depths for s in sources]
            values = temperature_change(ring_points)
            per_depth += values.reshape(len(depths), len(sources), -1).mean(axis=1) / len(inputs['ring_angles_deg'])
        points_values = temperature_change(points)
        return per_depth.mean(axis=0), per_depth[:, -1], points_values

    print('MODFLOW, 50 years')
    errors = {}
    for name, (title, limits) in setups.items():
        case = inputs['cases'][name]
        is_layered = len(case['flow_layers'][f'{fluxes[0]:.0e}']) > 1
        no_flow = None  # vector average of opposing flows, the same for every flux
        errors[name] = {'per_layer': [], 'averaged': []}

        fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), layout='constrained')
        for idx, (q_darcy, limit) in enumerate(zip(fluxes, limits)):
            layered_ground, average_ground = _layered_ground(case['flow_layers'][f'{q_darcy:.0e}'], case['sources'][0])
            results = {'per_layer': calculate(case['sources'], layered_ground, case['extra_points'])}
            if not is_layered:
                results['averaged'] = results['per_layer']
            elif average_ground.groundwater_flow():
                results['averaged'] = calculate(case['sources'], average_ground, case['extra_points'])
            else:
                no_flow = no_flow or calculate(case['sources'], average_ground, case['extra_points'])
                results['averaged'] = no_flow

            data = rings[(rings['setup'] == name) & np.isclose(rings['q_darcy'], q_darcy, rtol=1e-6)]
            in_time = data[data['depth'] == 'all'].sort_values('time_s')
            at_depth = data[data['depth'] != 'all'].astype({'depth': float}).sort_values('depth')
            in_points = extra_points[
                (extra_points['setup'] == name) & np.isclose(extra_points['q_darcy'], q_darcy, rtol=1e-6)
            ]
            assert np.allclose(at_depth['depth'], depths)

            # check the implementation (the values in the files have 6 significant digits)
            for model, (ring_time, ring_depth, points_values) in results.items():
                column = f'dT_mfls_{model}'
                stored = in_points.pivot(index='point', columns='time_s', values=column).to_numpy()
                assert np.allclose(ring_time, in_time[column], rtol=1e-5)
                assert np.allclose(ring_depth, at_depth[column], rtol=1e-5)
                assert np.allclose(points_values, stored, rtol=1e-5, atol=1e-6)

                difference = (ring_time - in_time['dT_modflow'].to_numpy())[after_one_year]
                largest = difference[np.argmax(np.abs(difference))]
                errors[name][model].append(100 * largest / np.max(in_time['dT_modflow']))

            error, error_average = errors[name]['per_layer'][-1], errors[name]['averaged'][-1]
            average_text = f', vector average {error_average:+.1f}%' if is_layered else ''
            print(f'  {title}, {q_darcy:.0e} m/s: error {error:+.1f}%{average_text}')
            assert abs(error) <= limit
            assert abs(error) <= abs(error_average)

            # figure of this setup
            label = f'{q_darcy:.0e} m/s'
            axes[0].semilogx(times / YEAR, results['per_layer'][0], color=BLUES[idx], lw=2, label=f'GHEtool, {label}')
            axes[1].plot(results['per_layer'][1], depths, color=BLUES[idx], lw=2)
            if results['averaged'] is no_flow and idx == 0:
                style = {'color': '#666666', 'lw': 1.5, 'ls': '--'}
                axes[0].semilogx(times / YEAR, no_flow[0], **style, label='Vector average (not used), all fluxes')
                axes[1].plot(no_flow[1], depths, **style)
            style = {'marker': 'osD^v'[idx], 'color': COLORS[1], 'mfc': BLUES[idx], 'mew': 1.5, 'ls': ''}
            axes[0].semilogx(times / YEAR, in_time['dT_modflow'], **style, label=f'MODFLOW, {label}')
            axes[1].plot(at_depth['dT_modflow'], depths, **style)
        axes[0].set(xlabel='Time [years]', ylabel='Mean ΔT on the rings [K]', title=title)
        axes[1].set(xlabel='Mean ΔT on the rings [K]', ylabel='Depth [m]', title='After 50 years')
        axes[1].invert_yaxis()
        if is_layered:
            axes[1].axhline(54, color='#666666', lw=1, ls=':')
        axes[0].legend(fontsize=8)
        plt.show()

    # summary
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), layout='constrained')
    for idx, (name, (title, _)) in enumerate(setups.items()):
        style = {'marker': 'osD^v'[idx], 'color': [*COLORS, '#7a5bd6'][idx], 'lw': 2}
        axes[0].semilogx(fluxes, errors[name]['per_layer'], **style, label=title)
        axes[1].loglog(fluxes, np.abs(errors[name]['per_layer']), **style, label=title)
        if idx > 1:
            style.update(mfc='white', ls='--', lw=1.5)
            axes[1].loglog(fluxes, np.abs(errors[name]['averaged']), **style)
    axes[0].axhline(0, color='#666666', lw=1)
    axes[0].text(0.02, 0.95, 'Overestimation (safe side)', transform=axes[0].transAxes)
    axes[0].text(0.02, 0.55, 'Underestimation (unsafe side)', transform=axes[0].transAxes)
    axes[0].set(xlabel='Darcy flux [m/s]', ylabel='Max. error [% of peak]', title='GHEtool, with sign')
    axes[1].set(
        xlabel='Darcy flux [m/s]', ylabel='Max. |error| [% of peak]', title='GHEtool (-) and vector average (- -)'
    )
    axes[0].legend(fontsize=8, loc='lower left')
    plt.show()


if __name__ == '__main__':  # pragma: no cover
    hantush_table()
    steady_state()
    molina_giraldo()
    low_flow_convergence()
    modflow_single()
    modflow_random()
    modflow_layered()
    modflow_50yr()
