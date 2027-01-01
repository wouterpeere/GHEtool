import warnings

import pytest

import numpy as np

from GHEtool.VariableClasses import (
    GroundFluxTemperature,
    GroundConstantTemperature,
    GroundTemperatureGradient,
    GroundLayer,
    ConstantFluidData,
    GroundLayeredTemperature,
)


def test_ground_layer_class():
    layer_1 = GroundLayer(1, 2, 3)
    layer_2 = GroundLayer(2, 2, 3)
    assert layer_1 != layer_2
    layer_2 = GroundLayer(1, 2, 3)
    assert layer_1 == layer_2
    layer_1 = GroundConstantTemperature(10, 10)
    assert layer_1 != layer_2
    assert layer_2 != layer_1
    assert 10 == layer_2.non_negative(10)
    assert None is layer_2.non_negative(None)
    with pytest.raises(ValueError):
        layer_2.non_negative(0)
    with pytest.raises(ValueError):
        layer_2.non_negative(-10)


def test_empty():
    ground_flux_temperature = GroundFluxTemperature()
    ground_constant_temperature = GroundConstantTemperature()
    assert not ground_constant_temperature.check_values()
    assert not ground_flux_temperature.check_values()


def test_ground_data_equal():
    data = GroundFluxTemperature(3, 10, 2.4 * 10**6, 0.06)
    data2 = GroundFluxTemperature(3, 10, 2.4 * 10**6, 0.06)
    assert data == data2
    data = GroundConstantTemperature(3, 10, 2.4 * 10**6)
    data2 = GroundConstantTemperature(3, 10, 2.4 * 10**6)
    assert data == data2


def test_ground_data_unequal():
    data = GroundFluxTemperature(3, 10, 2.4 * 10**6)
    data2 = GroundFluxTemperature(3, 11, 2.4 * 10**6)
    assert data != data2
    data = GroundConstantTemperature(3, 10, 2.4 * 10**6)
    data2 = GroundConstantTemperature(3, 11, 2.4 * 10**6)
    assert data != data2
    fluid = ConstantFluidData(0.3, 3, 9710, 4165, 0.0001)
    assert fluid != data


def test_alpha():
    data = GroundFluxTemperature(3)
    assert np.isclose(data.alpha(100), 3 / data.volumetric_heat_capacity(100))
    data = GroundFluxTemperature()
    assert data.alpha() is None


def test_Tg():
    ground_flux_temperature = GroundFluxTemperature(3, 10, 2.4 * 10**6, 0.06)
    ground_constant_temperature = GroundConstantTemperature(3, 10)
    ground_temperature_gradient = GroundTemperatureGradient(3, 10, 2.4 * 10**6, 2)

    assert ground_constant_temperature.calculate_Tg(100) == 10
    assert ground_constant_temperature.calculate_Tg(100, 1) == 10
    assert ground_flux_temperature.calculate_Tg(0) == 10
    assert ground_flux_temperature.calculate_Tg(100) == 11
    assert ground_flux_temperature.calculate_Tg(100, 10) == 11.1
    assert ground_temperature_gradient.calculate_Tg(0) == 10
    assert ground_temperature_gradient.calculate_Tg(100) == 11
    assert ground_temperature_gradient.calculate_Tg(100, 10) == 11.1
    assert np.isclose(ground_temperature_gradient.calculate_Tg(100, 99.9), 11.998999999999114)


def test_delta_H():
    ground_flux_temperature = GroundFluxTemperature(3, 11, 2.4 * 10**6, 0.06)
    ground_constant_temperature = GroundConstantTemperature(3, 11)
    ground_temperature_gradient = GroundTemperatureGradient(3, 11, 2.4 * 10**6, 2)

    assert ground_constant_temperature.calculate_delta_H(1) == 0
    assert ground_temperature_gradient.calculate_delta_H(1) == 100
    assert ground_flux_temperature.calculate_delta_H(1) == 100
    assert ground_constant_temperature.max_depth(15) == 0
    assert ground_temperature_gradient.max_depth(15) == 400
    assert ground_flux_temperature.max_depth(15) == 400


def test_one_ground_layer_data():
    ground_data = GroundConstantTemperature(3, 10)
    assert ground_data.k_s(0) == 3
    assert ground_data.k_s(1) == 3
    assert ground_data.k_s(10) == 3
    assert ground_data.k_s(1000) == 3
    assert ground_data.k_s(1000, 1) == 3
    assert ground_data.k_s(10e8) == 3

    assert ground_data.volumetric_heat_capacity(0) == 2400000
    assert ground_data.volumetric_heat_capacity(1) == 2400000
    assert ground_data.volumetric_heat_capacity(10) == 2400000
    assert ground_data.volumetric_heat_capacity(1000) == 2400000
    assert ground_data.volumetric_heat_capacity(1000, 1) == 2400000
    assert ground_data.volumetric_heat_capacity(10e8) == 2400000


def test_ground_data_add_multiple_layers():
    layer_1 = GroundLayer(k_s=1, thickness=10)
    layer_2 = GroundLayer(k_s=2, thickness=15)
    layer_3 = GroundLayer(k_s=1, thickness=20)
    layer_4 = GroundLayer(k_s=2, thickness=None)

    constant = GroundConstantTemperature()
    constant.add_layer_on_bottom(layer_1)
    constant.add_layer_on_bottom(layer_2)
    constant.add_layer_on_bottom(layer_3)
    constant.add_layer_on_bottom(layer_4)

    assert np.array_equal(constant.layer_depths, [0, 10, 25, 45])
    assert constant.layers[0] == layer_1
    assert constant.layers[1] == layer_2
    assert constant.layers[2] == layer_3
    assert constant.layers[3] == layer_4

    constant_2 = GroundConstantTemperature()
    constant_2.add_layer_on_bottom([layer_1, layer_2, layer_3, layer_4])
    assert constant_2 == constant_2
    assert np.array_equal(constant_2.layer_depths, [0, 10, 25, 45])

    constant = GroundConstantTemperature()
    constant.add_layer_on_bottom(layer_4)
    assert constant.layers[0] == layer_4
    assert np.array_equal(constant.layer_depths, [0])
    try:
        constant.add_layer_on_bottom(layer_1)
        assert False  # pragma: no cover
    except ValueError:
        assert True

    constant = GroundConstantTemperature(3, 10)
    assert np.array_equal(constant.layer_depths, [0])
    assert constant.layers[0] == GroundLayer(3)
    try:
        constant.add_layer_on_bottom(layer_1)
        assert False  # pragma: no cover
    except ValueError:
        assert True

    constant_top = GroundConstantTemperature()
    constant_top.add_layer_on_top(layer_4)
    constant_top.add_layer_on_top(layer_3)
    constant_top.add_layer_on_top(layer_2)
    constant_top.add_layer_on_top(layer_1)

    assert np.array_equal(constant_top.layer_depths, [0, 10, 25, 45])
    assert constant_top.layers[0] == layer_1
    assert constant_top.layers[1] == layer_2
    assert constant_top.layers[2] == layer_3
    assert constant_top.layers[3] == layer_4

    assert constant_2 == constant_top
    constant_2_top = GroundConstantTemperature()
    constant_2_top.add_layer_on_top([layer_4, layer_3, layer_2, layer_1])
    assert constant_2_top == constant_2
    assert np.array_equal(constant_2_top.layer_depths, [0, 10, 25, 45])

    try:
        constant_2_top.add_layer_on_top(layer_4)
        assert False  # pragma: no cover
    except ValueError:
        assert True

    constant = GroundConstantTemperature(3, 10)
    try:
        constant.add_layer_on_top(layer_4)
        assert False  # pragma: no cover
    except ValueError:
        assert True

    constant_mixed = GroundConstantTemperature()
    constant_mixed.add_layer_on_top(layer_2)
    constant_mixed.add_layer_on_bottom(layer_3)
    constant_mixed.add_layer_on_top(layer_1)
    constant_mixed.add_layer_on_bottom(layer_4)


def test_check():
    ground_data = GroundConstantTemperature()
    try:
        ground_data.check_depth(0)
        assert False  # pragma: no cover
    except ValueError:
        assert True
    ground_data = GroundConstantTemperature(3, 10)
    ground_data.layers[0].thickness = 100
    with pytest.warns():
        assert ground_data.check_depth(100000000)
    ground_data.last_layer_infinite = False
    try:
        ground_data.check_depth(1000)
        assert False  # pragma: no cover
    except ValueError:
        assert True
    try:
        with pytest.warns():
            assert ground_data.check_depth(10)
            assert ground_data.check_depth(100)
        assert False  # pragma: no cover
    except:
        assert True


def test_multilayer_values():
    k_s_array = [1, 2, 1, 2]
    depth_array = [0, 10, 15, 20]
    constant = GroundConstantTemperature()
    assert 1 == constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 0, 0)
    assert 1 == constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 1, 0)
    assert 1 == constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 5, 0)
    assert 1 == constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 10, 0)
    assert 1 == constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 0, 0)
    with pytest.raises(ValueError):
        constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 1, 1)
    assert 1 == constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 5, 1)
    assert 1 == constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 10, 1)
    assert np.isclose(
        1 * 10 / 11 + 2 * 1 / 11, constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 11, 0)
    )
    assert np.isclose(
        ((1 * 10 / 11 + 2 * 1 / 11) * 11 - 1) / 10,
        constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 11, 1),
    )
    assert np.isclose(2, constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 11, 10))
    assert np.isclose(
        1 * 10 / 20 + 2 * 10 / 20, constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 20, 0)
    )
    assert np.isclose(
        1 * 10 / 24 + 2 * 14 / 24, constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 24, 0)
    )
    assert np.isclose(
        1 * 10 / 25 + 2 * 15 / 25, constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 25, 0)
    )
    assert np.isclose(
        1 * 10 / 30 + 2 * 15 / 30 + 1 * 5 / 30,
        constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 30, 0),
    )
    assert np.isclose(1.99997, constant.calculate_value(depth_array, np.cumsum(depth_array), k_s_array, 1000000, 0))

    layer_1 = GroundLayer(k_s=1, thickness=10)
    layer_2 = GroundLayer(k_s=2, thickness=15)
    layer_3 = GroundLayer(k_s=1, thickness=20)
    layer_4 = GroundLayer(k_s=2, thickness=None)

    constant = GroundConstantTemperature()
    constant.add_layer_on_bottom([layer_1, layer_2, layer_3, layer_4])
    assert 1 * 10 / 30 + 2 * 15 / 30 + 1 * 5 / 30 == constant.k_s(30)
    assert 2400000.0 == constant.volumetric_heat_capacity(30)


def test_ground_temp_layer():
    ground = GroundTemperatureGradient(None, 10, gradient=4)
    ground.add_layer_on_bottom(GroundLayer(k_s=1, thickness=50))
    ground.add_layer_on_bottom(GroundLayer(k_s=2, thickness=50))
    assert ground.k_s(100) == 1.5
    assert ground.calculate_Tg(50) == 11
    assert ground.calculate_Tg(100) == 12
    ground = GroundFluxTemperature(None, 10, flux=0.08)
    ground_1 = GroundFluxTemperature(1, 10, flux=0.08)
    ground_15 = GroundFluxTemperature(1.5, 10, flux=0.08)
    ground.add_layer_on_bottom(GroundLayer(k_s=1, thickness=50))
    ground.add_layer_on_bottom(GroundLayer(k_s=2, thickness=50))
    assert ground.k_s(50) == 1
    assert ground_1.calculate_Tg(50) == 12
    assert ground.calculate_Tg(50) == 12
    assert ground.k_s(100) == 1.5
    assert np.isclose(ground_15.calculate_Tg(100), 12.666666666666664)
    assert np.isclose(ground.calculate_Tg(100), 12.666666666666664)


def test_repr_():
    ground_flux_temperature = GroundFluxTemperature(3, 11, 2.4 * 10**6, 0.06)
    ground_constant_temperature = GroundConstantTemperature(3, 11)
    ground_temperature_gradient = GroundTemperatureGradient(3, 11, 2.4 * 10**6, 2)
    assert {
        'type': 'Ground flux temperature',
        'Ground surface temperature [°C]': 11,
        'Ground flux [W/m²]': 0.06,
        'Conductivity [W/(m·K)]': 3,
        'Volumetric heat capacity [MJ/(m³·K)]': 2.4,
    } == ground_flux_temperature.__export__()
    assert {
        'type': 'Constant ground temperature',
        'Ground temperature at infinity [°C]': 11,
        'Conductivity [W/(m·K)]': 3,
        'Volumetric heat capacity [MJ/(m³·K)]': 2.4,
    } == ground_constant_temperature.__export__()
    assert {
        'type': 'Ground gradient temperature',
        'Ground surface temperature [°C]': 11,
        'Gradient [K/100m]': 2,
        'Conductivity [W/(m·K)]': 3,
        'Volumetric heat capacity [MJ/(m³·K)]': 2.4,
    } == ground_temperature_gradient.__export__()

    # layers
    layer_1 = GroundLayer(k_s=1, thickness=10)
    layer_2 = GroundLayer(k_s=2, thickness=15)
    layer_3 = GroundLayer(k_s=1, thickness=20)
    layer_4 = GroundLayer(k_s=2, thickness=None)

    constant = GroundConstantTemperature()
    constant.add_layer_on_bottom([layer_1, layer_2, layer_3, layer_4])
    assert {
        'Ground temperature at infinity [°C]': None,
        'layers': {
            1: {'Conductivity [W/(m·K)]': 1, 'Thickness [m]': 10, 'Volumetric heat capacity [MJ/(m³·K)]': 2.4},
            2: {'Conductivity [W/(m·K)]': 2, 'Thickness [m]': 15, 'Volumetric heat capacity [MJ/(m³·K)]': 2.4},
            3: {'Conductivity [W/(m·K)]': 1, 'Thickness [m]': 20, 'Volumetric heat capacity [MJ/(m³·K)]': 2.4},
            4: {'Conductivity [W/(m·K)]': 2, 'Thickness [m]': None, 'Volumetric heat capacity [MJ/(m³·K)]': 2.4},
        },
        'type': 'Constant ground temperature',
    } == constant.__export__()


#
#   depth [m]   T [°C]   layer
#   0  - 10     10 -> 11   k = 1, gradient 0.1 K/m
#   10 - 20     11 -> 13   k = 2, gradient 0.2 K/m
#   20 - 40     13 -> 15   k = 4, flux from layer 2: q = 2 * (13 - 11) / 10 = 0.4 W/m²
#                                 gradient = q / k = 0.4 / 4 = 0.1 K/m
#   > 40        15 + 0.1 * (z - 40)
#
# Integrals of T(z): 0-10: 105, 10-20: 120, 20-40: 280 (total 0-40: 505)


def _reference_ground(last_thickness=20):
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(
        [
            GroundLayer(k_s=1, thickness=10, temperature=10),
            GroundLayer(k_s=2, thickness=10, temperature=11),
            GroundLayer(k_s=4, thickness=last_thickness, temperature=13),
        ]
    )
    return ground


def test_layered_init():
    ground = GroundLayeredTemperature()
    assert ground.variable_Tg
    assert ground.layers == []
    ground = GroundLayeredTemperature(2, 2.4 * 10**6)
    assert ground.layers[0] == GroundLayer(2, 2.4 * 10**6)
    assert ground.layers[0].temperature is None


def test_layer_depths_mixed_order():
    # the order in which the layers are added should not matter
    layers = [GroundLayer(k_s=1, thickness=10), GroundLayer(k_s=2, thickness=20), GroundLayer(k_s=3, thickness=30)]
    bottom, top, mixed = (GroundConstantTemperature(T_g=10) for _ in range(3))
    bottom.add_layer_on_bottom(layers)
    top.add_layer_on_top(layers[::-1])
    mixed.add_layer_on_top(layers[0])
    mixed.add_layer_on_bottom(layers[1:])
    for ground in (bottom, top, mixed):
        assert ground.layer_depths == [0, 10, 30]
        assert ground == bottom
        assert ground.check_depth(60)
        assert np.isclose(ground.k_s(60), (10 * 1 + 20 * 2 + 30 * 3) / 60)
        assert np.isclose(ground.k_s(40, 5), (5 * 1 + 20 * 2 + 10 * 3) / 35)
        with pytest.warns(UserWarning):
            assert np.isclose(ground.k_s(100), (10 * 1 + 20 * 2 + 70 * 3) / 100)


def test_layered_Tg_follows_top_layer():
    ground = _reference_ground()
    assert ground.Tg == 10
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(GroundLayer(k_s=1, thickness=10, temperature=10))
    ground.add_layer_on_bottom(GroundLayer(k_s=2, thickness=None, temperature=11))
    assert ground.Tg == 10
    # adding a layer on top changes the surface temperature
    ground.add_layer_on_top(GroundLayer(k_s=1, thickness=5, temperature=8))
    assert ground.Tg == 8
    assert np.array_equal(ground.layer_depths, [0, 5, 15])
    # adding a list on top
    ground.add_layer_on_top(
        [GroundLayer(k_s=1, thickness=5, temperature=7), GroundLayer(k_s=1, thickness=5, temperature=6)]
    )
    assert ground.Tg == 6
    assert np.array_equal(ground.layer_depths, [0, 5, 10, 15, 25])


def test_layered_heat_flux_and_gradient():
    ground = _reference_ground()
    assert np.isclose(ground.geothermal_heat_flux, 0.4)
    assert np.isclose(ground.gradient_last_layer, 0.1)

    # the flux uses the conductivity of the second-to-last layer, the gradient that of the last layer
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(
        [
            GroundLayer(k_s=1, thickness=10, temperature=10),
            GroundLayer(k_s=2, thickness=10, temperature=11),
            GroundLayer(k_s=2, thickness=None, temperature=13),
        ]
    )
    assert np.isclose(ground.geothermal_heat_flux, 0.4)
    assert np.isclose(ground.gradient_last_layer, 0.2)

    # negative flux (temperature decreasing with depth)
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(
        [GroundLayer(k_s=2, thickness=10, temperature=12), GroundLayer(k_s=1, thickness=None, temperature=11)]
    )
    with pytest.warns(UserWarning, match='heat flux is negative'):
        assert np.isclose(ground.geothermal_heat_flux, -0.2)
    with pytest.warns(UserWarning, match='heat flux is negative'):
        assert np.isclose(ground.gradient_last_layer, -0.2)


def test_layered_temperature_at_depth():
    ground = _reference_ground()
    assert ground.temperature_at_depth(0) == 10
    assert np.isclose(ground.temperature_at_depth(5), 10.5)
    assert np.isclose(ground.temperature_at_depth(10), 11)  # layer boundary
    assert np.isclose(ground.temperature_at_depth(15), 12)
    assert np.isclose(ground.temperature_at_depth(20), 13)  # top of last layer
    assert np.isclose(ground.temperature_at_depth(30), 14)
    assert np.isclose(ground.temperature_at_depth(40), 15)  # bottom of last layer
    assert np.isclose(ground.temperature_at_depth(50), 16)  # below the profile
    assert isinstance(ground.temperature_at_depth(5), float)
    assert np.allclose(ground.temperature_at_depth(np.array([0, 5, 15, 30, 50])), [10, 10.5, 12, 14, 16])
    assert np.allclose(ground.temperature_at_depth([0, 5, 15, 30, 50]), [10, 10.5, 12, 14, 16])


def test_layered_calculate_Tg():
    ground = _reference_ground()
    # from the surface
    assert np.isclose(ground.calculate_Tg(10), 10.5)  # 105 / 10
    assert np.isclose(ground.calculate_Tg(20), 11.25)  # (105 + 120) / 20
    assert np.isclose(ground.calculate_Tg(30), 12)  # (105 + 120 + 135) / 30
    assert np.isclose(ground.calculate_Tg(40), 12.625)  # 505 / 40
    # with a start depth
    assert np.isclose(ground.calculate_Tg(20, 10), 12)  # exactly one layer
    assert np.isclose(ground.calculate_Tg(15, 5), 11.125)  # (5 * 10.75 + 5 * 11.5) / 10
    assert np.isclose(ground.calculate_Tg(14, 12), 11.6)  # within a single layer: (11.4 + 11.8) / 2
    assert np.isclose(ground.calculate_Tg(40, 20), 14)  # only the last layer
    assert np.isclose(ground.calculate_Tg(35, 5), (10.75 * 5 + 120 + 13.75 * 15) / 30)  # over all layers
    # zero length or start below end: point temperature
    assert ground.calculate_Tg(0) == 10
    assert np.isclose(ground.calculate_Tg(15, 15), 12)
    assert np.isclose(ground.calculate_Tg(10, 15), 11)
    # default arguments: borehole 0 - 100 m
    with pytest.warns():
        assert np.isclose(ground.calculate_Tg(), (505 + 60 * 18) / 100)


def test_layered_calculate_Tg_beyond_last_layer():
    # finite last layer: warning and the heat-flux gradient is continued
    ground = _reference_ground(last_thickness=20)
    with pytest.warns():
        assert np.isclose(ground.calculate_Tg(50, 40), 15.5)
    with pytest.warns():
        assert np.isclose(ground.calculate_Tg(60), 13.75)  # (505 + 20 * 16) / 60

    # infinite last layer: same results, no warning
    ground_inf = _reference_ground(last_thickness=None)
    assert np.isclose(ground_inf.calculate_Tg(50, 40), 15.5)
    assert np.isclose(ground_inf.calculate_Tg(60), 13.75)
    assert np.isclose(ground_inf.calculate_Tg(40), ground.calculate_Tg(40))
    assert np.isclose(ground_inf.calculate_Tg(15, 5), ground.calculate_Tg(15, 5))

    # last layer not infinite: error
    ground.last_layer_infinite = False
    assert np.isclose(ground.calculate_Tg(40), 12.625)
    with pytest.raises(ValueError):
        ground.calculate_Tg(50)


def test_layered_no_warning_for_non_negative_flux():
    # positive flux
    ground = _reference_ground(last_thickness=None)
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        assert np.isclose(ground.geothermal_heat_flux, 0.4)
        ground.calculate_Tg(100)
        ground.max_depth(12)

    # zero flux (equal temperatures)
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(
        [GroundLayer(k_s=2, thickness=10, temperature=10), GroundLayer(k_s=1, thickness=None, temperature=10)]
    )
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        assert ground.geothermal_heat_flux == 0
        assert ground.calculate_Tg(100) == 10

    # single layer
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(GroundLayer(k_s=2, thickness=None, temperature=10))
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        assert ground.geothermal_heat_flux == 0


def test_layered_negative_gradient():
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(
        [GroundLayer(k_s=2, thickness=10, temperature=12), GroundLayer(k_s=1, thickness=None, temperature=11)]
    )
    assert np.isclose(ground.temperature_at_depth(20), 9)
    assert np.isclose(ground.calculate_Tg(20), 10.75)  # (10 * 11.5 + 10 * 10) / 20


def test_layered_single_layer():
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(GroundLayer(k_s=2, thickness=None, temperature=10))
    assert ground.Tg == 10
    assert ground.geothermal_heat_flux == 0
    assert ground.gradient_last_layer == 0
    assert ground.calculate_Tg(0) == 10
    assert ground.calculate_Tg(100) == 10
    assert ground.calculate_Tg(100, 50) == 10
    assert ground.temperature_at_depth(1000) == 10
    assert ground.calculate_delta_H(1) == np.inf
    assert ground.max_depth(15) == np.inf
    assert ground.max_depth(10) == 0
    assert ground.max_depth(5) == 0

    # single layer with finite thickness: still constant, also below the layer
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(GroundLayer(k_s=2, thickness=50, temperature=10))
    with pytest.warns():
        assert ground.calculate_Tg(100) == 10


def test_layered_equals_flux_temperature():
    # equal conductivities and a constant gradient = GroundFluxTemperature
    # gradient = 1 / 50 = 0.02 K/m, flux = 2 * 0.02 = 0.04 W/m²
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(
        [GroundLayer(k_s=2, thickness=50, temperature=10), GroundLayer(k_s=2, thickness=None, temperature=11)]
    )
    flux = GroundFluxTemperature(2, 10, flux=0.04)
    assert np.isclose(ground.geothermal_heat_flux, 0.04)
    for depth, start_depth in [(0, 0), (10, 0), (50, 0), (100, 0), (100, 10), (300, 50)]:
        assert np.isclose(ground.calculate_Tg(depth, start_depth), flux.calculate_Tg(depth, start_depth))
    assert np.isclose(ground.calculate_Tg(100), 11)
    assert np.isclose(ground.calculate_Tg(100, 10), 11.1)


def test_layered_delta_H():
    # constant gradient: average temperature rises 0.01 K/m -> 1 K per 100 m (cf. test_delta_H)
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(
        [GroundLayer(k_s=2, thickness=50, temperature=10), GroundLayer(k_s=2, thickness=None, temperature=11)]
    )
    assert np.isclose(ground.calculate_delta_H(1), 100)
    assert np.isclose(ground.calculate_delta_H(1, 300), 100)
    assert np.isclose(ground.calculate_delta_H(-1), -100)
    assert ground.calculate_delta_H(0) == 0

    # reference profile at H = 20: d(Tavg)/dH = (T(20) - Tavg(20)) / 20 = (13 - 11.25) / 20 = 0.0875
    ground = _reference_ground()
    assert np.isclose(ground.calculate_delta_H(1, 20), 1 / 0.0875)
    assert np.isclose(ground.calculate_delta_H(0.0875, 20), 1)


def test_layered_max_depth():
    # constant gradient: Tavg = 10 + 0.01 * H -> 15 °C at 500 m (cf. test_delta_H)
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(
        [GroundLayer(k_s=2, thickness=50, temperature=10), GroundLayer(k_s=2, thickness=None, temperature=11)]
    )
    assert np.isclose(ground.max_depth(15), 500)
    assert np.isclose(ground.max_depth(11), 100)

    # reference profile: Tavg(30) = 12
    ground = _reference_ground(last_thickness=None)
    assert np.isclose(ground.max_depth(12), 30)
    assert np.isclose(ground.max_depth(12.625), 40)
    assert np.isclose(ground.max_depth(10.5), 10)
    # limit at or below the surface temperature
    assert ground.max_depth(10) == 0
    assert ground.max_depth(5) == 0

    # temperature decreasing with depth: limit never reached
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(
        [GroundLayer(k_s=2, thickness=10, temperature=12), GroundLayer(k_s=1, thickness=None, temperature=11)]
    )
    assert ground.max_depth(13) == np.inf
    assert ground.max_depth(12) == 0


def test_layered_errors():
    # no layers
    ground = GroundLayeredTemperature()
    with pytest.raises(ValueError):
        ground.calculate_Tg(100)
    with pytest.raises(ValueError):
        ground.temperature_at_depth(10)
    with pytest.raises(ValueError):
        ground.geothermal_heat_flux

    # layer without temperature (via k_s in the constructor)
    ground = GroundLayeredTemperature(2)
    with pytest.raises(ValueError):
        ground.calculate_Tg(100)

    # one layer without temperature
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(
        [
            GroundLayer(k_s=1, thickness=10, temperature=10),
            GroundLayer(k_s=2, thickness=10),
            GroundLayer(k_s=4, thickness=None, temperature=13),
        ]
    )
    with pytest.raises(ValueError):
        ground.calculate_Tg(100)
    with pytest.raises(ValueError):
        ground.geothermal_heat_flux

    # invalid layer properties are caught by GroundLayer
    with pytest.raises(ValueError):
        GroundLayer(k_s=0, thickness=10, temperature=10)
    with pytest.raises(ValueError):
        GroundLayer(k_s=1, thickness=-10, temperature=10)

    # a layer without thickness cannot get a layer below it
    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(GroundLayer(k_s=1, thickness=None, temperature=10))
    with pytest.raises(ValueError):
        ground.add_layer_on_bottom(GroundLayer(k_s=1, thickness=10, temperature=11))


def test_layered_equal():
    assert _reference_ground() == _reference_ground()
    assert _reference_ground(20) != _reference_ground(None)
    ground = _reference_ground()
    ground.layers[1].temperature = 12
    assert ground != _reference_ground()
    assert _reference_ground() != GroundFluxTemperature(2, 10, flux=0.04)


def test_layered_export():
    ground = _reference_ground()
    assert {
        'type': 'Ground layered temperature',
        'layers': {
            1: {
                'Thickness [m]': 10,
                'Conductivity [W/(m·K)]': 1,
                'Volumetric heat capacity [MJ/(m³·K)]': 2.4,
                'Temperature [°C]': 10,
            },
            2: {
                'Thickness [m]': 10,
                'Conductivity [W/(m·K)]': 2,
                'Volumetric heat capacity [MJ/(m³·K)]': 2.4,
                'Temperature [°C]': 11,
            },
            3: {
                'Thickness [m]': 20,
                'Conductivity [W/(m·K)]': 4,
                'Volumetric heat capacity [MJ/(m³·K)]': 2.4,
                'Temperature [°C]': 13,
            },
        },
    } == ground.__export__()

    ground = GroundLayeredTemperature()
    ground.add_layer_on_bottom(GroundLayer(k_s=2, thickness=None, temperature=10))
    assert {
        'type': 'Ground layered temperature',
        'Conductivity [W/(m·K)]': 2,
        'Volumetric heat capacity [MJ/(m³·K)]': 2.4,
        'Temperature [°C]': 10,
    } == ground.__export__()
