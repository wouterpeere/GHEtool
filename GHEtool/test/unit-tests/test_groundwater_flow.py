import math
import sys
import warnings

import numpy as np
import pygfunction as gt
import pytest
from scipy.special import erf, erfc, i0, k0

import GHEtool.VariableClasses.Gfunctions.MovingLineSource as mls
import GHEtool.VariableClasses.Gfunctions.PygfunctionV3 as v3
from GHEtool import (
    Borefield,
    CustomGFunction,
    GroundConstantTemperature,
    GroundLayer,
    MonthlyGeothermalLoadAbsolute,
)
from GHEtool.VariableClasses import GFunction

# the package exports the class under the same name as the module
gfunction_module = sys.modules['GHEtool.VariableClasses.Gfunctions.GFunction']

ALPHA = 1e-6
U = mls.effective_flow_velocity(1e-7, 2.4e6)
OPTIONS = {'nSegments': 8}
TIME = np.exp(np.linspace(-8.5, 3.5, 25)) * 100**2 / (9 * ALPHA)
TIME_SHORT = TIME[::3]


def rectangle(n_1, n_2):
    return gt.borefield.Borefield.rectangle_field(n_1, n_2, 6, 6, 100, 4, 0.075)


def tilted(n=3):
    return gt.borefield.Borefield.from_boreholes(
        [gt.boreholes.Borehole(100, 4, 0.075, 6.0 * i, 0, tilt=0.3, orientation=2.0 * i) for i in range(n)]
    )


def gfunc(field, time=TIME_SHORT, **options):
    return mls.gFunction(field, ALPHA, time, method='detailed', options={**OPTIONS, **options}).gFunc


# ----------------------------------------- MovingLineSource -----------------------------------------


@pytest.mark.parametrize('method', ['equivalent', 'similarities', 'detailed'])
@pytest.mark.parametrize(
    'flow', [{}, {'u_flow': 0.0}, {'u_flow': None}, {'flow_layers': [(0, 50, 0, 0), (50, 1e9, 0, 0)]}]
)
def test_no_flow_identical_to_pygfunction(method, flow):
    field = rectangle(3, 2)
    reference = gt.gfunction.gFunction(field, ALPHA, TIME_SHORT, method=method, options=OPTIONS).gFunc
    assert np.array_equal(
        reference, mls.gFunction(field, ALPHA, TIME_SHORT, method=method, options={**OPTIONS, **flow}).gFunc
    )


def test_detailed_groundwater_without_flow():
    field = rectangle(2, 1)
    solver = mls.DetailedGroundwater(field.to_boreholes(), None, TIME_SHORT, 'UBWT', **OPTIONS)
    reference = gt.gfunction.gFunction(field, ALPHA, TIME_SHORT, method='detailed', options=OPTIONS).gFunc
    assert np.array_equal(reference, solver.solve(TIME_SHORT, ALPHA))


@pytest.mark.parametrize('field, limits', [(rectangle(4, 3), (1e-10, 1e-8)), (tilted(), (1e-8, 1e-8))])
def test_low_flow_convergence(field, limits):
    reference = gt.gfunction.gFunction(field, ALPHA, TIME_SHORT, method='detailed', options=OPTIONS).gFunc
    for velocity, limit in zip((1e-14, 1e-12), limits):
        assert np.max(np.abs(gfunc(field, u_flow=velocity) / reference - 1)) < limit


def test_regression_values():
    ln_t = np.log(25 * 365.25 * 24 * 3600)
    for options, value in (
        ({'u_flow': U, 'flow_direction': 0.0}, 17.533),
        ({'u_flow': U, 'flow_direction': np.pi / 2}, 13.457),
        ({}, 23.133),
    ):
        assert np.isclose(np.interp(ln_t, np.log(TIME), gfunc(rectangle(10, 3), TIME, **options)), value, rtol=1e-4)


def test_flow_direction():
    field = rectangle(4, 4)
    reference = gfunc(field, u_flow=U, flow_direction=0.0)
    for direction in (np.pi / 2, np.pi):
        np.testing.assert_allclose(gfunc(field, u_flow=U, flow_direction=direction), reference, rtol=1e-10)

    # negative velocity
    field = rectangle(3, 1)
    np.testing.assert_allclose(
        gfunc(field, u_flow=-U, flow_direction=0.3), gfunc(field, u_flow=U, flow_direction=0.3 + np.pi), rtol=1e-10
    )


def test_approximate_fls_is_ignored():
    field = rectangle(2, 1)
    with pytest.warns(UserWarning, match='approximate_FLS'):
        result = gfunc(field, u_flow=U, approximate_FLS=True)
    assert np.array_equal(result, gfunc(field, u_flow=U))


def test_evaluate_later_and_disp(capsys):
    field = rectangle(2, 1)
    gfunction = mls.gFunction(field, ALPHA, options={**OPTIONS, 'u_flow': U, 'disp': True})
    assert np.array_equal(gfunction.evaluate_g_function(TIME_SHORT), gfunc(field, u_flow=U))
    assert 'MLS response factors' in capsys.readouterr().out


def test_erf_difference():
    A = np.array([0.5, 3.0, 9.0, -1.5, -8.0, 2.0])
    B = np.array([-0.5, 1.5, 8.0, -3.0, -9.0, -2.0])
    m, v = mls._erf_difference(A, B)
    # erfc is used when both arguments have the same sign, since the difference of erf is then not accurate
    reference = np.where(B > 0, erfc(B) - erfc(A), np.where(A < 0, erfc(-A) - erfc(-B), erf(A) - erf(B)))
    np.testing.assert_allclose(np.exp(m) * v, reference, rtol=1e-12)


def circle_average(time, velocity):
    phi = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    points = np.column_stack([np.cos(phi), np.sin(phi), np.full(64, -2000.0)])
    borehole = gt.boreholes.Borehole(4000, 0, 0.075, 0, 0)
    return 2 * np.mean(mls.mls_to_points(time, ALPHA, velocity, 0.0, borehole, points), axis=0)[0]


@pytest.mark.parametrize('u, beta, W', [(0.05, 0.2, 2.3110), (0.01, 0.6, 1.5550), (1e-4, 0.03, 7.2122)])
def test_hantush_table(u, beta, W):
    assert np.isclose(circle_average([1 / (4 * ALPHA * u)], 2 * ALPHA * beta), i0(beta) * W, rtol=5e-5)


@pytest.mark.parametrize('beta', [0.03, 0.2, 0.6, 2.0])
def test_steady_state(beta):
    assert np.isclose(circle_average([np.inf], 2 * ALPHA * beta), 2 * i0(beta) * k0(beta), rtol=1e-8)


def test_points_tilted():
    # a borehole with a negligible tilt equals a vertical one
    points = [[3.0, 1.0, -40.0], [-4.0, 2.0, -110.0]]
    vertical, inclined = (
        mls.mls_to_points(TIME_SHORT[4:], ALPHA, U, 0.4, gt.boreholes.Borehole(100, 4, 0.075, 0, 0, tilt=t), points)
        for t in (0.0, 1e-5)
    )
    assert vertical.shape == (2, 5)
    np.testing.assert_allclose(inclined, vertical, rtol=1e-3, atol=1e-6)


def test_points_tilted_without_flow():
    borehole = gt.boreholes.Borehole(100, 4, 0.075, 0, 0, tilt=0.3)
    no_flow, low_flow = (mls.mls_to_points(TIME_SHORT, ALPHA, u, 0.0, borehole, [3, 1, -40]) for u in (0, 1e-14))
    np.testing.assert_allclose(no_flow, low_flow, rtol=1e-6, atol=1e-9)


def test_heat_extraction_shares():
    field = rectangle(3, 1)
    gfunction = mls.gFunction(field, ALPHA, TIME_SHORT, options={**OPTIONS, 'u_flow': U, 'profiles': True})
    shares = mls.borehole_heat_extraction_shares(gfunction)
    assert np.isclose(np.mean(shares), 1)
    assert shares[0] > 1 and shares[0] > shares[1] > shares[2]
    with pytest.raises(ValueError):
        mls.borehole_heat_extraction_shares(mls.gFunction(field, ALPHA, TIME_SHORT, options={'u_flow': U}))


def test_flow_layers():
    field = rectangle(3, 3)
    uniform = gfunc(field, u_flow=U)
    assert np.array_equal(uniform, gfunc(field, flow_layers=[(0, 1e9, U, 0)]))
    layered = gfunc(field, flow_layers=[(0, 54, 2 * U, 0), (54, 1e9, 0, 0)])
    assert np.isclose(layered[-1], 11.509, rtol=1e-4)
    assert np.isclose(uniform[-1], 10.106, rtol=1e-4)
    assert np.isclose(gfunc(field)[-1], 17.561, rtol=1e-4)

    # layer below the boreholes
    below = gfunc(field, flow_layers=[(0, 54, 2 * U, 0), (54, 200, 0, 0), (200, 1e9, U, 0)])
    assert np.array_equal(layered, below)

    # negative velocity
    np.testing.assert_allclose(
        gfunc(field, flow_layers=[(0, 54, -U, 0.2), (54, 1e9, 0, 0)]),
        gfunc(field, flow_layers=[(0, 54, U, 0.2 + np.pi), (54, 1e9, 0, 0)]),
        rtol=1e-10,
    )


# ----------------------------------------- Ground data -----------------------------------------


def test_ground_layer():
    layer = GroundLayer(2, 2.4e6, 10)
    assert layer.darcy_velocity == 0 and layer.flow_direction == 0
    assert layer == GroundLayer(2, 2.4e6, 10, None, 0, 0)
    assert layer != GroundLayer(2, 2.4e6, 10, darcy_velocity=1e-7)
    assert GroundLayer(2, darcy_velocity=1e-7) != GroundLayer(2, darcy_velocity=1e-7, flow_direction=90)
    for velocity in (-1e-9, float('nan')):
        with pytest.raises(ValueError):
            GroundLayer(2, darcy_velocity=velocity)

    export = {'Thickness [m]': 10, 'Conductivity [W/(m·K)]': 2, 'Volumetric heat capacity [MJ/(m³·K)]': 2.4}
    flow = {'Darcy velocity [m/s]': 1e-7, 'Groundwater flow direction [°]': 45}
    assert layer.__export__() == export
    assert GroundLayer(2, 2.4e6, 10, None, 1e-7, 45).__export__() == {**export, **flow}
    assert GroundLayer(2, 2.4e6, 10, 11, 1e-7, 45).__export__() == {**export, 'Temperature [°C]': 11, **flow}


def test_ground_data_export():
    ground = GroundConstantTemperature(2, 10)
    assert 'Darcy velocity [m/s]' not in ground.__export__()
    ground.set_groundwater_flow(1e-7, 45)
    assert ground.__export__()['Darcy velocity [m/s]'] == 1e-7
    assert ground.__export__()['Groundwater flow direction [°]'] == 45
    ground = GroundConstantTemperature(T_g=10)
    ground.add_layer_on_bottom([GroundLayer(2, thickness=10), GroundLayer(2, darcy_velocity=1e-7)])
    assert 'Darcy velocity [m/s]' not in ground.__export__()['layers'][1]
    assert ground.__export__()['layers'][2]['Darcy velocity [m/s]'] == 1e-7


def test_groundwater_flow_one_layer():
    ground = GroundConstantTemperature(2, 10, 2.4e6)
    assert ground.groundwater_flow(104, 4) == []
    ground.set_groundwater_flow(1e-7, 90)
    assert ground.groundwater_flow(104, 4) == [(4, 104, 1e-7 * 4.18e6 / 2.4e6, math.pi / 2)]
    ground.set_groundwater_flow(0.0, 90)
    assert ground.groundwater_flow(104, 4) == []
    with pytest.raises(ValueError):
        ground.set_groundwater_flow(-1e-7)


def test_groundwater_flow_layers():
    ground = GroundConstantTemperature(T_g=10)
    ground.add_layer_on_bottom(
        [
            GroundLayer(2, 2.0e6, 20, darcy_velocity=1e-7, flow_direction=180),
            GroundLayer(2, 2.4e6, 30, flow_direction=20),
            GroundLayer(2, 2.8e6, 100, darcy_velocity=2e-7, flow_direction=45),
        ]
    )
    heat_capacity = (16 * 2.0e6 + 30 * 2.4e6 + 54 * 2.8e6) / 100
    result = ground.groundwater_flow(104, 4)
    np.testing.assert_allclose(
        result,
        [
            (4, 20, 1e-7 * 4.18e6 / heat_capacity, math.pi),
            (20, 50, 0, 0),
            (50, 104, 2e-7 * 4.18e6 / heat_capacity, math.pi / 4),
        ],
    )
    # layers which are not in contact with the borehole
    assert len(ground.groundwater_flow(40, 4)) == 2
    assert len(ground.groundwater_flow(104, 30)) == 2
    assert ground.groundwater_flow(45, 25) == []

    # below the last layer
    with pytest.warns(UserWarning):
        assert ground.groundwater_flow(200, 4)[-1][:2] == (50, 200)
    ground.last_layer_infinite = False
    with pytest.raises(ValueError):
        ground.groundwater_flow(200, 4)

    # the same flow in all the layers is merged
    ground.set_groundwater_flow(1e-7, 30)
    assert all(layer.darcy_velocity == 1e-7 and layer.flow_direction == 30 for layer in ground.layers)
    assert len(ground.groundwater_flow(104, 4)) == 1


@pytest.mark.parametrize(
    'flows, is_opposing',
    [
        ([(1e-7, 0), (1e-7, 180)], True),
        ([(1e-7, 0), (1e-7, 90)], False),
        ([(1e-7, 0), (5e-9, 180)], False),
        ([(1e-7, 0), (1e-8, 180)], True),
        ([(1e-7, 0), (1e-7, 91)], True),
        ([(1e-7, 350), (1e-7, 10)], False),
        ([(1e-7, -100), (1e-7, 360)], True),
        ([(1e-7, 0), (0, 0), (1e-7, 180)], True),  # layers which are not adjacent
        ([(1e-7, 0), (1e-7, 0), (0, 180)], False),
    ],
)
def test_opposing_flow_warning(flows, is_opposing):
    ground = GroundConstantTemperature(T_g=10)
    ground.add_layer_on_bottom([GroundLayer(2, 2.4e6, 30, None, *flow) for flow in flows])
    depth = 30 * len(flows)
    if is_opposing:
        with pytest.warns(UserWarning, match='opposing directions'):
            ground.groundwater_flow(depth)
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        if not is_opposing:
            ground.groundwater_flow(depth)
        # only the first layer is in contact with the borehole
        ground.groundwater_flow(30)


# ----------------------------------------- GFunction -----------------------------------------

LAYERS = [(4, 54, 2 * U, 0), (54, 104, 0, 0)]


def test_pygfunction_options():
    gfunction = GFunction()
    gfunction.set_groundwater_flow([(4, 104, U, 0.5)])
    assert not gfunction._mfls_active()
    assert gfunction._pygfunction_options() == {'method': 'equivalent'}

    gfunction.set_options_gfunction_calculation({'groundwater_flow': True, 'pygfunction3_for_tilted': False})
    assert gfunction._mfls_active()
    assert gfunction._pygfunction_options() == {'method': 'equivalent', 'u_flow': U, 'flow_direction': 0.5}
    gfunction.set_groundwater_flow([(4, 54, U, 0.5), (54, 104, U, 0.5)])
    assert 'flow_layers' not in gfunction._pygfunction_options()
    gfunction.set_groundwater_flow(LAYERS)
    # the first layer starts at the surface
    assert gfunction._pygfunction_options() == {
        'method': 'equivalent',
        'flow_layers': [[0, 54, 2 * U, 0], [54, 104, 0, 0]],
    }
    gfunction.set_groundwater_flow([(4, 104, 0, 0)])
    assert gfunction.groundwater_flow == ()
    assert not gfunction._mfls_active()
    assert gfunction._pygfunction_options() == {'method': 'equivalent'}


def test_stored_data_is_removed():
    gfunction = GFunction()
    field = rectangle(2, 1)

    def is_removed(function, *args):
        gfunction.calculate(TIME_SHORT, field, ALPHA)
        assert gfunction.borehole_length_array.size == 1
        function(*args)
        return gfunction.borehole_length_array.size == 0

    options = gfunction.set_options_gfunction_calculation
    assert is_removed(options, {'groundwater_flow': True})
    assert not is_removed(options, {'groundwater_flow': True})
    assert not is_removed(options, {'nSegments': 8})
    assert is_removed(gfunction.set_groundwater_flow, [(4, 104, U, 0)])
    assert not is_removed(gfunction.set_groundwater_flow, [(4, 104, U, 0)])
    # only the length of the borehole changes
    assert not is_removed(gfunction.set_groundwater_flow, [(4, 110, U, 0)])
    assert gfunction.groundwater_flow == ((4, 110, U, 0),)
    assert is_removed(gfunction.set_groundwater_flow, [(4, 110, U, 1)])
    assert is_removed(gfunction.set_groundwater_flow, [(4, 110, 2 * U, 1)])
    assert is_removed(gfunction.set_groundwater_flow, LAYERS)
    assert is_removed(gfunction.set_groundwater_flow, [(4, 60, 2 * U, 0), (60, 104, 0, 0)])
    assert is_removed(options, {'pygfunction3_for_tilted': False})
    assert is_removed(gfunction.set_options_gfunction_calculation, {'method': 'equivalent'}, False)


@pytest.mark.parametrize(
    'options, expected',
    [
        ({'nSegments': 4, 'segment_ratios': None}, [0.25, 0.25, 0.1, 0.15, 0.25]),
        ({'nSegments': 2, 'segment_ratios': lambda n: np.full(n, 1 / n)}, [0.5, 0.1, 0.4]),
        ({'nSegments': 2, 'segment_ratios': np.array([0.3, 0.7])}, [0.3, 0.3, 0.4]),
        ({'nSegments': 2, 'segment_ratios': [np.array([0.3, 0.7])] * 2}, [0.3, 0.3, 0.4]),
        # coincides with an existing edge
        ({'nSegments': 2, 'segment_ratios': np.array([0.6, 0.4])}, [0.6, 0.4]),
    ],
)
def test_align_segments(options, expected):
    layers = [[0, 64, U, 0], [64, 1000, 0, 0], [1000, 2000, U, 0]]
    result = GFunction._align_segments_with_layers(rectangle(2, 1), {**options, 'flow_layers': layers})
    assert result['nSegments'] == [len(expected)] * 2
    for ratio in result['segment_ratios']:
        np.testing.assert_allclose(ratio, expected)


def test_align_segments_default_and_tilted():
    layers = [[0, 54, U, 0], [54, 104, 0, 0]]
    result = GFunction._align_segments_with_layers(tilted(2), {'flow_layers': layers})
    for ratio in result['segment_ratios']:
        assert np.isclose(np.sum(ratio), 1)
        depths = 4 + 100 * math.cos(0.3) * np.cumsum(ratio)
        assert np.min(np.abs(depths - 54)) < 1e-9


def test_layered_flow_is_continuous():
    # without segments that are aligned with the layers, the g-function jumps when a segment moves to another layer
    borefield = create_borefield(2, 2)
    ground = GroundConstantTemperature(T_g=10)
    ground.add_layer_on_bottom([GroundLayer(2, thickness=40), GroundLayer(2, darcy_velocity=2e-7, flow_direction=45)])
    borefield.ground_data = ground
    borefield.set_options_gfunction_calculation({'groundwater_flow': True})
    borefield.calculation_setup(interpolate_gfunctions=False)
    lengths = np.arange(50, 62, 2.0)
    g_values = np.array([borefield.gfunction(np.array([1e6, 6.3e8]), H)[-1] for H in lengths])
    assert np.max(np.abs(np.diff(g_values) / g_values[1:])) < 0.02
    assert borefield.size() > 0


# ----------------------------------------- Borefield -----------------------------------------


def create_borefield(n_1=10, n_2=3, flow=None):
    n = n_1 * n_2
    extraction = np.array([0.155, 0.148, 0.125, 0.099, 0.064, 0, 0, 0, 0.061, 0.087, 0.117, 0.144]) * 2500 * n
    injection = np.array([0.025, 0.05, 0.05, 0.05, 0.075, 0.1, 0.2, 0.2, 0.1, 0.075, 0.05, 0.025]) * 700 * n
    peak_extraction = np.array([160, 142, 102, 55, 0, 0, 0, 0, 40.4, 85, 119, 136]) / 120 * n
    ground = GroundConstantTemperature(2, 10, 2.4e6)
    if flow is not None:
        ground.set_groundwater_flow(*flow)
    borefield = Borefield(load=MonthlyGeothermalLoadAbsolute(extraction, injection, peak_extraction, np.zeros(12)))
    borefield.create_rectangular_borefield(n_1, n_2, 6, 6, 100, 4, 0.075)
    borefield.ground_data = ground
    borefield.Rb = 0.12
    borefield.set_max_fluid_temperature(25)
    borefield.set_min_fluid_temperature(0)
    return borefield


def test_option_is_off_by_default():
    reference, borefield = create_borefield(3, 2), create_borefield(3, 2, (1e-7, 0))
    assert np.array_equal(reference.gfunction(TIME_SHORT, 80), borefield.gfunction(TIME_SHORT, 80))
    assert reference.size() == borefield.size()


def test_size():
    borefield = create_borefield(flow=(1e-7, 0))
    no_flow = borefield.size()
    borefield.set_options_gfunction_calculation({'groundwater_flow': True})
    parallel = borefield.size()
    borefield.ground_data.set_groundwater_flow(1e-7, 90)
    perpendicular = borefield.size()
    assert perpendicular < parallel < no_flow
    borefield.ground_data.set_groundwater_flow(2e-7, 90)
    assert borefield.size() < perpendicular
    borefield.set_options_gfunction_calculation({'groundwater_flow': False})
    assert np.isclose(borefield.size(), no_flow, atol=0.05)


def test_opposing_flow_warning_borefield():
    borefield = create_borefield(2, 1)
    ground = GroundConstantTemperature(T_g=10)
    ground.add_layer_on_bottom(
        [GroundLayer(2, thickness=50, darcy_velocity=1e-7), GroundLayer(2, darcy_velocity=1e-7, flow_direction=180)]
    )
    borefield.ground_data = ground
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        borefield.gfunction(TIME_SHORT, 100)
    borefield.set_options_gfunction_calculation({'groundwater_flow': True})
    with pytest.warns(UserWarning, match='opposing directions'):
        borefield.gfunction(TIME_SHORT, 100)


def test_gfunction_uses_current_length():
    borefield = create_borefield(2, 1, (1e-7, 0))
    borefield.set_options_gfunction_calculation({'groundwater_flow': True})
    borefield.gfunction(TIME_SHORT)
    assert borefield.gfunction_calculation_object.groundwater_flow[0][:2] == (4, 104)
    borefield.gfunction(TIME_SHORT, 70)
    assert borefield.H == 70
    assert borefield.gfunction_calculation_object.groundwater_flow[0][:2] == (4, 74)


def test_neural_network():
    borefield = create_borefield(3, 2, (1e-7, 0))
    borefield.set_options_gfunction_calculation({'groundwater_flow': True})
    reference = borefield.gfunction(TIME_SHORT, 80)
    borefield.gfunction_calculation_object.remove_previous_data()
    borefield.calculation_setup(use_neural_network=True)
    with pytest.warns(UserWarning, match='do not include groundwater flow'):
        assert np.array_equal(borefield.gfunction(TIME_SHORT, 80), reference)


def test_precalculated_dataset(monkeypatch):
    borefield = create_borefield(3, 2, (1e-7, 0))
    borefield.custom_gfunction = CustomGFunction()
    monkeypatch.setattr(CustomGFunction, 'within_range', lambda *args: True)
    monkeypatch.setattr(CustomGFunction, 'calculate_gfunction', lambda *args: 'dataset')
    assert borefield.gfunction(TIME_SHORT, 80) == 'dataset'
    borefield.set_options_gfunction_calculation({'groundwater_flow': True})
    assert isinstance(borefield.gfunction(TIME_SHORT, 80), np.ndarray)


# ----------------------------------------- pygfunction v3 -----------------------------------------


def tilted_field():
    x, y = (a.ravel() for a in np.meshgrid(np.arange(5) * 6.0, np.arange(2) * 6.0, indexing='ij'))
    orientation = np.arctan2(y - 3, x - 12)
    return gt.borefield.Borefield(100, 4, 0.075, x, y, tilt=math.radians(20), orientation=orientation)


def test_use_pygfunction3(monkeypatch):
    # does not depend on the installation of pygfunction v3
    vertical, inclined = rectangle(2, 1), tilted()
    monkeypatch.setattr(v3, 'HAS_PYGFUNCTION3', False)
    assert not v3.use_pygfunction3(inclined)
    monkeypatch.setattr(v3, 'HAS_PYGFUNCTION3', True)
    monkeypatch.setattr(v3, 'HAS_PYGFUNCTION3_MFLS', False)
    assert v3.use_pygfunction3(inclined)
    assert not v3.use_pygfunction3(vertical)
    assert not v3.use_pygfunction3(inclined, True)
    monkeypatch.setattr(v3, 'HAS_PYGFUNCTION3_MFLS', True)
    assert v3.use_pygfunction3(inclined, True)
    assert not v3.use_pygfunction3(vertical, True)


def test_backend_selection(monkeypatch):
    # does not depend on the installation of pygfunction v3
    monkeypatch.setattr(v3, 'HAS_PYGFUNCTION3', True)
    monkeypatch.setattr(v3, 'HAS_PYGFUNCTION3_MFLS', True)
    calls = []

    def backend(*args):
        calls.append(args[3:])
        return np.arange(len(args[2])) + 1.0

    monkeypatch.setattr(gfunction_module, 'gfunction_pygfunction3', backend)
    gfunction = GFunction()
    gfunction.set_options_gfunction_calculation({'method': 'similarities', 'groundwater_flow': True})
    time = TIME_SHORT[-3:]
    result = gfunction.calculate(time, tilted(), ALPHA)
    assert np.array_equal(result, [1, 2, 3])
    assert np.array_equal(gfunction.previous_gfunctions, result)
    gfunction.set_groundwater_flow([(4, 100, U, 0.5)])
    gfunction.set_options_gfunction_calculation({'nSegments': 6})
    gfunction.calculate(time, tilted(), ALPHA)
    gfunction.set_groundwater_flow(LAYERS)
    gfunction.calculate(time, tilted(), ALPHA)
    layers = [[0, 54, 2 * U, 0], [54, 104, 0, 0]]
    assert calls == [(12, 0.0, 0.0, None), (6, U, 0.5, None), (6, 0.0, 0.0, layers)]

    # vertical field, v3 without moving line source, cylindrical correction and option off
    monkeypatch.setattr(v3, 'HAS_PYGFUNCTION3_MFLS', False)
    gfunction.set_options_gfunction_calculation({'nSegments': 4})
    gfunction.calculate(time, rectangle(2, 1), ALPHA)
    gfunction.set_groundwater_flow(LAYERS)
    gfunction.calculate(time, tilted(2), ALPHA)
    gfunction.set_groundwater_flow([])
    gfunction.set_options_gfunction_calculation({'cylindrical_correction': True})
    gfunction.calculate(time, tilted(2), ALPHA)
    gfunction.set_options_gfunction_calculation({'cylindrical_correction': False, 'pygfunction3_for_tilted': False})
    gfunction.calculate(time, tilted(2), ALPHA)
    assert len(calls) == 3


@pytest.mark.parametrize('flow, old, new', [((), 12.228, 12.250), ([(4, 104, U, 0)], 7.518, 7.531)])
def test_pygfunction3(flow, old, new):
    gt3 = pytest.importorskip('pygfunction3')
    if flow and not v3.HAS_PYGFUNCTION3_MFLS:
        pytest.skip('The installed pygfunction v3 has no moving line source.')
    field = tilted_field()
    gfunction = GFunction()
    gfunction.set_options_gfunction_calculation({'method': 'similarities', 'groundwater_flow': True, 'nSegments': 8})
    gfunction.set_groundwater_flow(flow)
    result = gfunction.calculate(TIME, field, ALPHA)
    assert np.isclose(result[-1], new, rtol=1e-4)
    assert np.isclose(result[-1], old, rtol=5e-3)

    field_3 = gt3.Borefield(
        field.H, field.D, field.r_b, np.column_stack([field.x, field.y]), tilt=field.tilt, orientation=field.orientation
    )
    options = {'velocity': U, 'flow_direction': 0.0} if flow else {}
    direct = gt3.g_function(
        field_3, TIME, ALPHA, 1.0, gt3.Basis(8), boundary_condition='UBWT', disp=False, options=options
    )
    np.testing.assert_allclose(result, direct, rtol=1e-12)


def random_field(n_1, n_2, tilt, H=(120, 120), D=(2, 2), seed=0):
    rng = np.random.default_rng(seed)
    n = n_1 * n_2
    x, y = (a.ravel() for a in np.meshgrid(np.arange(n_1) * 6.0, np.arange(n_2) * 6.0, indexing='ij'))
    tilt = np.radians(rng.uniform(*tilt, n))
    orientation = np.arctan2(y - np.mean(y), x - np.mean(x)) + rng.uniform(-0.4, 0.4, n)
    return gt.borefield.Borefield(
        rng.uniform(*H, n), rng.uniform(*D, n), 0.075, x, y, tilt=tilt, orientation=orientation
    )


@pytest.mark.parametrize(
    'field',
    [
        random_field(1, 1, (5, 5)),
        random_field(1, 1, (40, 40)),
        random_field(2, 1, (10, 40)),
        random_field(3, 2, (1, 30)),
        random_field(3, 2, (1, 30), H=(50, 250)),
        random_field(3, 2, (1, 30), D=(0.5, 15)),
        random_field(3, 2, (1, 30), H=(50, 250), D=(0.5, 15), seed=1),
    ],
)
def test_pygfunction3_equals_pygfunction2(field):
    # compared with the 'detailed' solver, since the 'similarities' solver of pygfunction 2.3.1 treats a single tilted
    # borehole as a vertical one in its thermal response factors, which overestimates the g-function
    pytest.importorskip('pygfunction3')
    time = np.array([1e6, 3e7, 7.9e8])
    reference = gt.gfunction.gFunction(field, ALPHA, time, method='detailed', options=OPTIONS).gFunc
    np.testing.assert_allclose(v3.gfunction_pygfunction3(field, ALPHA, time, 12), reference, rtol=5e-3)


@pytest.mark.parametrize('layers', [LAYERS, [(4, 54, U, 0), (54, 104, U, np.pi / 2)]])
def test_pygfunction3_layers(layers):
    pytest.importorskip('pygfunction3')
    if not v3.HAS_PYGFUNCTION3_MFLS:
        pytest.skip('The installed pygfunction v3 has no moving line source.')
    result = []
    for use_v3 in (True, False):
        gfunction = GFunction()
        gfunction.set_options_gfunction_calculation(
            {'groundwater_flow': True, 'nSegments': 12, 'pygfunction3_for_tilted': use_v3}
        )
        gfunction.set_groundwater_flow(layers)
        result.append(gfunction.calculate(TIME_SHORT, tilted(2), ALPHA))
    assert not np.array_equal(*result)
    np.testing.assert_allclose(*result, rtol=5e-3)


def test_pygfunction3_number_of_nodes():
    pytest.importorskip('pygfunction3')
    twelve, twenty = (v3.gfunction_pygfunction3(tilted(), ALPHA, TIME_SHORT, n) for n in (12, 20))
    assert np.array_equal(twelve, twenty)


def test_pygfunction3_option_off():
    gfunction = GFunction()
    gfunction.set_options_gfunction_calculation(
        {'method': 'similarities', 'pygfunction3_for_tilted': False, 'nSegments': 8}
    )
    reference = gt.gfunction.gFunction(tilted(), ALPHA, TIME_SHORT, method='similarities', options=OPTIONS).gFunc
    assert np.array_equal(gfunction.calculate(TIME_SHORT, tilted(), ALPHA), reference)
