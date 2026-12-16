"""
Tests for a time-dependent (default) secondary temperature in the efficiency classes (issue #521), e.g. a supply
temperature that follows a heating curve. They cover the efficiency classes themselves, and every method that uses them
(hourly simulation, sizing, load optimisation and regeneration).

Two kinds of checks are used:
* a time-dependent temperature that is constant should give exactly the same result as the equivalent scalar default
  secondary temperature;
* a real heating curve gives the reference values (calculated with the original implementation where it worked).
"""

import copy

import numpy as np
import pandas as pd
import pytest

from GHEtool import *
from GHEtool.Methods import (
    optimise_load_profile_power,
    optimise_load_profile_energy,
    optimise_load_profile_balance,
    calculate_regeneration,
)
from GHEtool.VariableClasses.Efficiency._Efficiency import _is_time_dependent, _get_time_dependent_temperature
from GHEtool.Examples.time_dependent_supply_temperature import heating_curve

# heat pump data: [primary temperature, secondary temperature, part load] and the corresponding COP
EFFICIENCY = np.array(
    [
        3.51,
        3.51,
        3.49,
        3.45,
        3.4,
        2.47,
        2.84,
        2.93,
        2.94,
        2.93,
        1.75,
        2.15,
        2.35,
        2.42,
        2.41,
        1.47,
        1.67,
        1.79,
        1.86,
        1.92,
        4.14,
        4.58,
        4.2,
        3.96,
        3.83,
        2.96,
        3.31,
        3.3,
        3.27,
        3.19,
        1.75,
        2.58,
        2.92,
        2.81,
        2.55,
        1.44,
        1.72,
        1.88,
        1.99,
        2.07,
        1.28,
        1.41,
        1.49,
        1.56,
        1.61,
        4.86,
        4.61,
        4.47,
        4.35,
        4.3,
        3.09,
        3.38,
        3.42,
        3.45,
        3.47,
        1.75,
        2.56,
        2.76,
        2.81,
        2.78,
        1.41,
        1.78,
        2,
        2.13,
        2.23,
        1.17,
        1.39,
        1.53,
        1.64,
        1.72,
        5.48,
        4.88,
        4.78,
        4.71,
        4.65,
        3.24,
        3.62,
        3.71,
        3.76,
        3.79,
        2.29,
        2.62,
        2.81,
        2.93,
        2.99,
        1.42,
        1.89,
        2.15,
        2.31,
        2.42,
        1.15,
        1.44,
        1.63,
        1.77,
        1.88,
        5.77,
        5.09,
        4.95,
        4.88,
        4.83,
        3.33,
        3.76,
        3.85,
        3.92,
        3.94,
        2.06,
        2.65,
        2.9,
        3.04,
        3.12,
        1.43,
        1.94,
        2.22,
        2.39,
        2.5,
        1.18,
        1.49,
        1.69,
        1.84,
        1.95,
        7.5,
        6.41,
        6.11,
        6,
        5.99,
        4.53,
        4.59,
        4.64,
        4.66,
        4.68,
        2.51,
        3.19,
        3.48,
        3.63,
        3.71,
        1.72,
        2.33,
        2.61,
        2.76,
        2.86,
        1.47,
        1.82,
        2.01,
        2.13,
        2.21,
    ]
)
POINTS = np.array(
    [
        [-5, 35, 0.75],
        [-5, 35, 1.89],
        [-5, 35, 3.02],
        [-5, 35, 4.14],
        [-5, 35, 5.27],
        [-5, 45, 0.77],
        [-5, 45, 1.81],
        [-5, 45, 2.84],
        [-5, 45, 3.85],
        [-5, 45, 4.86],
        [-5, 55, 1.03],
        [-5, 55, 1.9],
        [-5, 55, 2.77],
        [-5, 55, 3.65],
        [-5, 55, 4.51],
        [-5, 65, 1.29],
        [-5, 65, 1.97],
        [-5, 65, 2.65],
        [-5, 65, 3.32],
        [-5, 65, 4],
        [0, 35, 0.87],
        [0, 35, 2.14],
        [0, 35, 3.43],
        [0, 35, 4.72],
        [0, 35, 6.01],
        [0, 45, 0.77],
        [0, 45, 2],
        [0, 45, 3.19],
        [0, 45, 4.35],
        [0, 45, 5.48],
        [0, 55, 1.03],
        [0, 55, 2],
        [0, 55, 3],
        [0, 55, 4.09],
        [0, 55, 5.06],
        [0, 65, 1.28],
        [0, 65, 2.09],
        [0, 65, 2.91],
        [0, 65, 3.72],
        [0, 65, 4.54],
        [0, 75, 1.51],
        [0, 75, 2.1],
        [0, 75, 2.69],
        [0, 75, 3.28],
        [0, 75, 3.88],
        [5, 35, 1.02],
        [5, 35, 2.47],
        [5, 35, 3.92],
        [5, 35, 5.36],
        [5, 35, 6.83],
        [5, 45, 0.85],
        [5, 45, 2.2],
        [5, 45, 3.55],
        [5, 45, 4.9],
        [5, 45, 6.25],
        [5, 55, 1],
        [5, 55, 2.17],
        [5, 55, 3.34],
        [5, 55, 4.54],
        [5, 55, 5.78],
        [5, 65, 1.26],
        [5, 65, 2.23],
        [5, 65, 3.2],
        [5, 65, 4.17],
        [5, 65, 5.14],
        [5, 75, 1.5],
        [5, 75, 2.22],
        [5, 75, 2.95],
        [5, 75, 3.67],
        [5, 75, 4.37],
        [10, 35, 1.15],
        [10, 35, 2.78],
        [10, 35, 4.42],
        [10, 35, 6.06],
        [10, 35, 7.63],
        [10, 45, 0.94],
        [10, 45, 2.46],
        [10, 45, 4],
        [10, 45, 5.52],
        [10, 45, 7.05],
        [10, 55, 0.98],
        [10, 55, 2.35],
        [10, 55, 3.72],
        [10, 55, 5.08],
        [10, 55, 6.39],
        [10, 65, 1.26],
        [10, 65, 2.4],
        [10, 65, 3.53],
        [10, 65, 4.67],
        [10, 65, 5.81],
        [10, 75, 1.56],
        [10, 75, 2.43],
        [10, 75, 3.29],
        [10, 75, 4.16],
        [10, 75, 5.05],
        [12, 35, 1.2],
        [12, 35, 2.91],
        [12, 35, 4.63],
        [12, 35, 6.34],
        [12, 35, 8.02],
        [12, 45, 0.97],
        [12, 45, 2.56],
        [12, 45, 4.16],
        [12, 45, 5.76],
        [12, 45, 7.35],
        [12, 55, 0.99],
        [12, 55, 2.43],
        [12, 55, 3.88],
        [12, 55, 5.32],
        [12, 55, 6.73],
        [12, 65, 1.26],
        [12, 65, 2.47],
        [12, 65, 3.68],
        [12, 65, 4.89],
        [12, 65, 6.09],
        [12, 75, 1.59],
        [12, 75, 2.52],
        [12, 75, 3.44],
        [12, 75, 4.37],
        [12, 75, 5.31],
        [20, 35, 1.35],
        [20, 35, 3.16],
        [20, 35, 4.96],
        [20, 35, 6.75],
        [20, 35, 8.5],
        [20, 45, 1.13],
        [20, 45, 2.89],
        [20, 45, 4.65],
        [20, 45, 6.41],
        [20, 45, 8.17],
        [20, 55, 1.01],
        [20, 55, 2.72],
        [20, 55, 4.42],
        [20, 55, 6.13],
        [20, 55, 7.82],
        [20, 65, 1.28],
        [20, 65, 2.75],
        [20, 65, 4.23],
        [20, 65, 5.7],
        [20, 65, 7.17],
        [20, 75, 1.57],
        [20, 75, 2.78],
        [20, 75, 3.99],
        [20, 75, 5.21],
        [20, 75, 6.42],
    ]
)

# data of a non-modulating heat pump: condenser temperature, evaporator temperature, power and COP
NON_MODULATING = dict(
    temp_cond=np.array([35, 45, 55, 60, 65] * 6),
    temp_eva=np.repeat([0, 2, 4, 6, 8, 10], 5),
    power=np.array(
        [
            3.52,
            3.19,
            2.86,
            2.65,
            2.44,
            3.69,
            3.36,
            3.01,
            2.8,
            2.61,
            3.86,
            3.51,
            3.16,
            2.94,
            2.76,
            4.02,
            3.67,
            3.3,
            3.08,
            2.88,
            4.18,
            3.88,
            3.44,
            3.2,
            3.00,
            4.33,
            3.95,
            3.57,
            3.33,
            3.11,
        ]
    ),
    efficiency=np.array(
        [
            3.52,
            3.19,
            2.86,
            2.65,
            2.44,
            3.69,
            3.36,
            3.01,
            2.8,
            2.61,
            3.86,
            3.51,
            3.16,
            2.94,
            2.76,
            4.02,
            3.67,
            3.3,
            3.08,
            2.88,
            4.18,
            3.88,
            3.44,
            3.2,
            3.00,
            4.33,
            3.95,
            3.57,
            3.33,
            3.11,
        ]
    ),
)


def _outside_temperature() -> np.ndarray:
    tmy = pd.read_csv(FOLDER.joinpath("test/unit-tests/data/test_epw.epw"), sep=",", header=None, skiprows=8)
    return tmy.iloc[:, 6].to_numpy(dtype=float)


OUTSIDE_TEMPERATURE = _outside_temperature()
# low temperature heating: 35°C at 15°C outside, 55°C at -8°C outside
SUPPLY_TEMPERATURE = heating_curve(OUTSIDE_TEMPERATURE, (15, 35), (-8, 55))
# cooling: chilled water at 18°C when it is mild outside, 12°C when it is hot
COOLING_SUPPLY_TEMPERATURE = heating_curve(OUTSIDE_TEMPERATURE, (20, 18), (30, 12))


def _cop(default_secondary_temperature) -> COP:
    return COP(
        EFFICIENCY, POINTS, part_load=True, secondary=True, default_secondary_temperature=default_secondary_temperature
    )


def _eer(default_secondary_temperature) -> EER:
    # the data is only used to have a three-dimensional efficiency grid
    return EER(
        EFFICIENCY, POINTS, part_load=True, secondary=True, default_secondary_temperature=default_secondary_temperature
    )


def _cop_non_modulating(default_condenser_temperature, **kwargs) -> COPNonModulating:
    return COPNonModulating(
        **NON_MODULATING,
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_condenser_temperature=default_condenser_temperature,
        min_temperature_lift=22,
        **kwargs,
    )


def _eer_non_modulating(default_evaporator_temperature, **kwargs) -> EERNonModulating:
    return EERNonModulating(
        **NON_MODULATING,
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_evaporator_temperature=default_evaporator_temperature,
        min_temperature_lift=22,
        **kwargs,
    )


def _borefield(efficiency_heating, efficiency_cooling=20, simulation_period: int = 2) -> Borefield:
    """Case of the issue: a small residential building with a heating curve."""
    load = HourlyBuildingLoad(
        efficiency_heating=efficiency_heating, efficiency_cooling=efficiency_cooling, efficiency_dhw=_cop(50), dhw=2400
    )
    load.load_hourly_profile(
        FOLDER.joinpath('Examples/hourly_load_temperature_corrected.csv'), col_heating=0, col_cooling=1
    )
    load.simulation_period = simulation_period

    borefield = Borefield()
    borefield.set_max_fluid_temperature(17)
    borefield.load = load
    borefield.fluid_data = TemperatureDependentFluidData('MPG', 25, mass_percentage=False)
    borefield.pipe_data = DoubleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    borefield.flow_data = ConstantDeltaTFlowRate(
        delta_temp_injection=3, delta_temp_extraction=3, min_flow_percentage=30
    )
    borefield.ground_data = GroundFluxTemperature(2, 9.6, 2.4e6, 0.07)
    borefield.create_rectangular_borefield(1, 1, 6, 6, 80, 0.7, 0.075)
    return borefield


### helper functions
def test_heating_curve():
    assert np.allclose(heating_curve(np.array([-10, -8, 3.5, 15, 20]), (15, 35), (-8, 55)), [55, 55, 45, 35, 35])
    # the order of the points does not matter
    assert np.allclose(heating_curve(np.array([-10, 3.5, 20]), (-8, 55), (15, 35)), [55, 45, 35])
    with pytest.raises(ValueError):
        heating_curve(np.array([0]), (15, 35), (15, 55))


def test_is_time_dependent():
    assert not _is_time_dependent(None)
    assert not _is_time_dependent(35)
    assert not _is_time_dependent(35.0)
    assert not _is_time_dependent(np.array(35.0))
    assert _is_time_dependent(np.array([35.0, 40.0]))
    assert _is_time_dependent([35, 40])
    assert _is_time_dependent((35, 40))


def test_get_time_dependent_temperature():
    temperature = np.arange(10.0)
    # without indices: same length, scalar request, repetition and wrong length
    assert np.array_equal(_get_time_dependent_temperature(temperature, 10), temperature)
    assert np.array_equal(_get_time_dependent_temperature(temperature, 1), temperature)
    assert np.array_equal(_get_time_dependent_temperature(temperature, 30), np.tile(temperature, 3))
    assert np.array_equal(_get_time_dependent_temperature(list(temperature), 10), temperature)
    with pytest.raises(ValueError):
        _get_time_dependent_temperature(temperature, 15)
    with pytest.raises(ValueError):
        _get_time_dependent_temperature(temperature, 5)
    # with slices
    assert np.array_equal(_get_time_dependent_temperature(temperature, 3, slice(2, 5)), [2, 3, 4])
    assert np.array_equal(_get_time_dependent_temperature(temperature, 3, slice(None, 3)), [0, 1, 2])
    assert np.array_equal(_get_time_dependent_temperature(temperature, 10, slice(None)), temperature)
    assert np.array_equal(_get_time_dependent_temperature(temperature, 3, slice(4, None)), [4, 5, 6])
    assert np.array_equal(_get_time_dependent_temperature(temperature, 3, slice(1, 7, 2)), [1, 3, 5])
    # a slice in the second 'year' wraps around
    assert np.array_equal(_get_time_dependent_temperature(temperature, 4, slice(8, 12)), [8, 9, 0, 1])
    # with integer (arrays)
    assert _get_time_dependent_temperature(temperature, 1, 13) == 3
    assert np.array_equal(_get_time_dependent_temperature(temperature, 3, np.array([0, 5, 15])), [0, 5, 5])


### efficiency classes
@pytest.mark.parametrize('efficiency_class', [_cop, _eer])
def test_efficiency_time_dependent_default(efficiency_class):
    secondary = SUPPLY_TEMPERATURE[:100]
    primary = np.linspace(-5, 20, 100)
    power = np.linspace(1, 8, 100)
    getter = 'get_COP' if efficiency_class is _cop else 'get_EER'
    efficiency = efficiency_class(secondary)
    reference = efficiency_class(None)
    # list is converted to an array
    assert isinstance(efficiency_class(list(secondary))._default_secondary_temperature, np.ndarray)

    expected = getattr(reference, getter)(primary, secondary, power)
    # same result as when the secondary temperature is given explicitly
    assert np.allclose(getattr(efficiency, getter)(primary, power=power), expected)
    assert np.allclose(getattr(efficiency, getter)(primary, power=power, indices=slice(None)), expected)
    assert np.allclose(
        getattr(efficiency, getter)(primary[10:20], power=power[10:20], indices=slice(10, 20)), expected[10:20]
    )
    assert np.allclose(
        getattr(efficiency, getter)(primary[10:20], power=power[10:20], indices=np.arange(10, 20)), expected[10:20]
    )
    # scalar primary temperature and part load
    assert np.allclose(
        getattr(efficiency, getter)(5, power=4),
        getattr(reference, getter)(np.full(100, 5.0), secondary, np.full(100, 4.0)),
    )
    assert np.allclose(
        getattr(efficiency, getter)(5, power=4, indices=slice(10, 20)),
        getattr(reference, getter)(np.full(10, 5.0), secondary[10:20], np.full(10, 4.0)),
    )
    # a short profile is repeated
    assert np.allclose(getattr(efficiency, getter)(np.tile(primary, 2), power=np.tile(power, 2)), np.tile(expected, 2))
    with pytest.raises(ValueError):
        getattr(efficiency, getter)(primary[:30], power=power[:30])

    # maximum power
    expected_max = reference._get_max_power(primary, secondary)
    assert np.allclose(efficiency._get_max_power(primary), expected_max)
    assert np.allclose(efficiency._get_max_power(primary[10:20], indices=slice(10, 20)), expected_max[10:20])
    assert np.allclose(efficiency._get_max_power(5), reference._get_max_power(np.full(100, 5.0), secondary))
    # minimum power with the secondary temperature resolved
    assert np.allclose(efficiency._get_min_power(primary, secondary), reference._get_min_power(primary, secondary))


def test_SCOP_time_dependent_default():
    secondary = SUPPLY_TEMPERATURE[:100]
    primary = np.linspace(-5, 20, 100)
    power = np.linspace(1, 8, 100)
    assert np.isclose(_cop(secondary).get_SCOP(power, primary), _cop(None).get_SCOP(power, primary, secondary))
    assert np.isclose(_eer(secondary).get_SEER(power, primary), _eer(None).get_SEER(power, primary, secondary))


def test_eer_combined_time_dependent_default():
    secondary = COOLING_SUPPLY_TEMPERATURE[:100]
    primary = np.linspace(5, 25, 100)
    power = np.linspace(1, 8, 100)
    months = np.repeat(np.arange(1, 11), 10)
    # active cooling above 15°C
    eer = EERCombined(20, _eer(secondary), threshold_temperature=15)
    expected = np.where(primary > 15, _eer(None).get_EER(primary, secondary, power), 20)
    assert np.allclose(eer.get_EER(primary, power=power, month_indices=months), expected)
    assert np.allclose(
        eer.get_EER(primary[50:], power=power[50:], month_indices=months[50:], indices=slice(50, 100)), expected[50:]
    )
    # single values
    assert np.isclose(eer.get_EER(20.0, power=4.0, indices=60), _eer(None).get_EER(20.0, secondary[60], 4.0))
    assert eer.get_EER(10.0, power=4.0, indices=60) == 20
    # maximum power
    expected_max = np.where(primary > 15, _eer(None)._get_max_power(primary, secondary), 1e16)
    assert np.allclose(
        eer._get_max_power(primary[50:], month_indices=months[50:], indices=slice(50, 100)), expected_max[50:]
    )
    assert np.isclose(eer._get_max_power(20.0, indices=60), _eer(None)._get_max_power(20.0, secondary[60]))
    assert eer._get_max_power(10.0, indices=60) == 1e16


def test_cop_non_modulating_time_dependent_default():
    secondary = SUPPLY_TEMPERATURE[:100]
    primary = np.linspace(-5, 10, 100)
    cop = _cop_non_modulating(secondary)
    reference = _cop_non_modulating(35)

    expected = reference.get_COP(primary, secondary)
    assert np.allclose(cop.get_COP(primary), expected)
    assert np.allclose(cop.get_COP(primary[10:20], indices=slice(10, 20)), expected[10:20])
    # the length can also follow from the power
    assert np.allclose(cop.get_COP(0, power=np.ones(100)), reference.get_COP(np.zeros(100), secondary))
    assert np.allclose(cop.get_COP(0), reference.get_COP(np.zeros(100), secondary))
    with pytest.raises(ValueError):
        cop.get_COP(primary[:30])
    assert np.isclose(cop.get_SCOP(np.ones(100), primary), reference.get_SCOP(np.ones(100), primary, secondary))

    expected_max = reference._get_max_power(primary, secondary)
    assert np.allclose(cop._get_max_power(primary), expected_max)
    assert np.allclose(cop._get_max_power(primary[10:20], indices=slice(10, 20)), expected_max[10:20])
    assert np.allclose(cop._get_max_power(0), reference._get_max_power(np.zeros(100), secondary))

    # a converted COP keeps the time-dependent temperature
    converted = cop.convert_to_regular_COP(-5, 10)
    assert np.array_equal(converted._default_secondary_temperature, secondary)


def test_eer_non_modulating_time_dependent_default():
    secondary = COOLING_SUPPLY_TEMPERATURE[:100]
    primary = np.linspace(20, 40, 100)
    eer = _eer_non_modulating(secondary)
    reference = _eer_non_modulating(7)

    expected = reference.get_EER(primary, secondary)
    assert np.allclose(eer.get_EER(primary), expected)
    assert np.allclose(eer.get_EER(primary[10:20], indices=slice(10, 20)), expected[10:20])
    assert np.allclose(eer.get_EER(30, power=np.ones(100)), reference.get_EER(np.full(100, 30.0), secondary))
    with pytest.raises(ValueError):
        eer.get_EER(primary[:30])
    assert np.isclose(eer.get_SEER(np.ones(100), primary), reference.get_SEER(np.ones(100), primary, secondary))

    expected_max = reference._get_max_power(primary, secondary)
    assert np.allclose(eer._get_max_power(primary), expected_max)
    assert np.allclose(eer._get_max_power(primary[10:20], indices=slice(10, 20)), expected_max[10:20])
    assert np.allclose(eer._get_max_power(30), reference._get_max_power(np.full(100, 30.0), secondary))


def test_non_modulating_time_dependent_default_delta_t_secondary():
    # with a temperature difference over the secondary side, the time-dependent default is an outlet temperature
    delta_t = 5
    secondary = SUPPLY_TEMPERATURE[:100]
    primary = np.linspace(-5, 10, 100)
    data = dict(NON_MODULATING, temp_cond=NON_MODULATING['temp_cond'] + delta_t / 2)
    cop = COPNonModulating(
        **data,
        min_condenser_temperature=25 + delta_t / 2,
        max_condenser_temperature=55 + delta_t / 2,
        default_condenser_temperature=secondary,
        min_temperature_lift=22,
        delta_t_secondary=delta_t,
    )
    reference = _cop_non_modulating(secondary - delta_t / 2)
    assert np.allclose(cop.get_COP(primary), reference.get_COP(primary))
    assert np.allclose(
        cop.get_COP(primary[10:20], indices=slice(10, 20)), reference.get_COP(primary[10:20], indices=slice(10, 20))
    )
    assert np.allclose(cop._get_max_power(primary), reference._get_max_power(primary))
    assert np.allclose(
        cop._get_max_power(primary[10:20], indices=slice(10, 20)),
        reference._get_max_power(primary[10:20], indices=slice(10, 20)),
    )

    secondary = COOLING_SUPPLY_TEMPERATURE[:100]
    primary = np.linspace(20, 40, 100)
    data = dict(NON_MODULATING, temp_eva=NON_MODULATING['temp_eva'] - delta_t / 2)
    eer = EERNonModulating(
        **data,
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_evaporator_temperature=secondary,
        min_temperature_lift=22,
        delta_t_secondary=delta_t,
    )
    reference = _eer_non_modulating(secondary + delta_t / 2)
    assert np.allclose(eer.get_EER(primary), reference.get_EER(primary))
    assert np.allclose(
        eer.get_EER(primary[10:20], indices=slice(10, 20)), reference.get_EER(primary[10:20], indices=slice(10, 20))
    )
    assert np.allclose(eer._get_max_power(primary), reference._get_max_power(primary))


def test_non_modulating_delta_t_secondary_heating_curve():
    # a borefield with outlet temperatures and delta T gives the same result as with the average temperatures
    delta_t_cond, delta_t_eva = 5, 3
    cop = COPNonModulating(
        **dict(NON_MODULATING, temp_cond=NON_MODULATING['temp_cond'] + delta_t_cond / 2),
        min_condenser_temperature=25 + delta_t_cond / 2,
        max_condenser_temperature=55 + delta_t_cond / 2,
        default_condenser_temperature=SUPPLY_TEMPERATURE,
        min_temperature_lift=22,
        delta_t_secondary=delta_t_cond,
    )
    eer = EERNonModulating(
        **dict(NON_MODULATING, temp_eva=NON_MODULATING['temp_eva'] - delta_t_eva / 2),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_evaporator_temperature=COOLING_SUPPLY_TEMPERATURE,
        min_temperature_lift=22,
        delta_t_secondary=delta_t_eva,
    )
    borefield_outlet = _borefield(cop, eer)
    borefield_outlet.calculate_temperatures(hourly=True)
    borefield_average = _borefield(
        _cop_non_modulating(SUPPLY_TEMPERATURE - delta_t_cond / 2),
        _eer_non_modulating(COOLING_SUPPLY_TEMPERATURE + delta_t_eva / 2),
    )
    borefield_average.calculate_temperatures(hourly=True)
    assert np.allclose(borefield_outlet.results.Tf, borefield_average.results.Tf)
    assert np.isclose(borefield_outlet.load.SCOP_heating, borefield_average.load.SCOP_heating)
    assert np.isclose(borefield_outlet.load.SEER, borefield_average.load.SEER)


### methods
def test_calculate_temperatures_constant_profile_equals_scalar():
    borefield_scalar = _borefield(_cop(50))
    borefield_scalar.calculate_temperatures(hourly=True)
    borefield_array = _borefield(_cop(np.full(8760 * 2, 50.0)))
    borefield_array.calculate_temperatures(hourly=True)
    assert np.allclose(borefield_scalar.results.Tf, borefield_array.results.Tf)
    assert np.isclose(borefield_scalar.load.SCOP_heating, borefield_array.load.SCOP_heating)
    assert np.isclose(borefield_scalar.load.SCOP_total, borefield_array.load.SCOP_total)


def test_calculate_temperatures_heating_curve():
    borefield = _borefield(_cop(np.tile(SUPPLY_TEMPERATURE, 2)))
    borefield.calculate_temperatures(hourly=True)
    assert np.isclose(borefield.load.SCOP_heating, 3.393396927937468)
    assert np.isclose(borefield.load.SCOP_total, 3.162282846057839)

    # the heating curve lies between 35°C and 55°C, so the SCOP should lie in between as well
    scop = []
    for supply_temperature in (35, 55):
        borefield_constant = _borefield(_cop(supply_temperature))
        borefield_constant.calculate_temperatures(hourly=True)
        scop.append(borefield_constant.load.SCOP_heating)
    assert scop[0] > borefield.load.SCOP_heating > scop[1]

    # a single year is repeated over the simulation period
    borefield_single_year = _borefield(_cop(SUPPLY_TEMPERATURE))
    borefield_single_year.calculate_temperatures(hourly=True)
    assert np.allclose(borefield_single_year.results.Tf, borefield.results.Tf)


def test_monthly_calculation_not_possible():
    borefield = _borefield(_cop(np.tile(SUPPLY_TEMPERATURE, 2)))
    with pytest.raises(ValueError):
        borefield.calculate_temperatures(hourly=False)
    with pytest.raises(ValueError):
        borefield.size_L3()


def test_size_L4():
    assert np.isclose(_borefield(_cop(np.tile(SUPPLY_TEMPERATURE, 2))).size_L4(), 130.5681431676334)
    assert np.isclose(_borefield(_cop(np.full(8760 * 2, 50.0))).size_L4(), _borefield(_cop(50)).size_L4())


@pytest.mark.parametrize(
    'method', [optimise_load_profile_power, optimise_load_profile_energy, optimise_load_profile_balance]
)
@pytest.mark.parametrize('cooling', ['constant', 'combined'])
def test_optimise_load_profile_constant_profile_equals_scalar(method, cooling):
    def run(default_secondary_temperature):
        efficiency_cooling = 20 if cooling == 'constant' else EERCombined(20, _eer(15), threshold_temperature=16)
        borefield = _borefield(_cop(default_secondary_temperature), efficiency_cooling)
        return method(borefield, copy.deepcopy(borefield.load))

    for load_scalar, load_array in zip(run(50), run(np.full(8760 * 2, 50.0))):
        assert np.allclose(
            load_scalar.hourly_heating_load_simulation_period, load_array.hourly_heating_load_simulation_period
        )
        assert np.allclose(
            load_scalar.hourly_cooling_load_simulation_period, load_array.hourly_cooling_load_simulation_period
        )
        assert np.allclose(load_scalar.hourly_dhw_load_simulation_period, load_array.hourly_dhw_load_simulation_period)


@pytest.mark.parametrize(
    'method, borefield_heating',
    [
        (optimise_load_profile_power, 13259.8595008422),
        (optimise_load_profile_energy, 14343.35800548183),
        (optimise_load_profile_balance, 826.7143657202826),
    ],
)
def test_optimise_load_profile_heating_curve(method, borefield_heating):
    borefield = _borefield(_cop(np.tile(SUPPLY_TEMPERATURE, 2)))
    borefield_load, external_load = method(borefield, copy.deepcopy(borefield.load))
    total = np.sum(borefield.load.hourly_heating_load_simulation_period)
    assert np.isclose(
        np.sum(borefield_load.hourly_heating_load_simulation_period)
        + np.sum(external_load.hourly_heating_load_simulation_period),
        total,
    )
    assert np.isclose(np.sum(borefield_load.hourly_heating_load_simulation_period), borefield_heating)


def test_regeneration_constant_profile_equals_scalar():
    regeneration = Regeneration(temperature=OUTSIDE_TEMPERATURE, a1=2000)
    _, regeneration_scalar = calculate_regeneration(
        _borefield(_cop(50), simulation_period=1), regeneration, 'yearly', simulation_horizon=168
    )
    _, regeneration_array = calculate_regeneration(
        _borefield(_cop(np.full(8760, 50.0)), simulation_period=1), regeneration, 'yearly', simulation_horizon=168
    )
    assert np.allclose(regeneration_scalar, regeneration_array)


def test_regeneration_heating_curve():
    borefield = _borefield(_cop(SUPPLY_TEMPERATURE), simulation_period=1)
    regeneration = Regeneration(temperature=OUTSIDE_TEMPERATURE, a1=2000)
    load, regeneration_load = calculate_regeneration(borefield, regeneration, 'yearly', simulation_horizon=168)
    # regeneration decides hour by hour, so round-off differences between platforms can change a few hours
    assert np.isclose(np.sum(regeneration_load), 5639.474836252499, rtol=1e-3)
    assert np.allclose(load.hourly_regeneration_load_simulation_period, regeneration_load)


def test_regeneration_heating_curve_limit_to_max_power():
    borefield = _borefield(_cop(SUPPLY_TEMPERATURE), _eer(COOLING_SUPPLY_TEMPERATURE), simulation_period=1)
    borefield.load._limit_to_max_heat_pump_power = True
    regeneration = Regeneration(temperature=OUTSIDE_TEMPERATURE, a1=2000)
    _, regeneration_load = calculate_regeneration(borefield, regeneration, 'yearly', simulation_horizon=168)
    # regeneration decides hour by hour, so round-off differences between platforms can change a few hours
    assert np.isclose(np.sum(regeneration_load), 5507.362880765913, rtol=1e-3)


### example with non-modulating heat pumps
def test_non_modulating_constant_profile_equals_scalar():
    borefield_scalar = _borefield(_cop_non_modulating(45), _eer_non_modulating(15))
    borefield_scalar.calculate_temperatures(hourly=True)
    borefield_array = _borefield(_cop_non_modulating(np.full(8760 * 2, 45.0)), _eer_non_modulating(np.full(8760, 15.0)))
    borefield_array.calculate_temperatures(hourly=True)
    assert np.allclose(borefield_scalar.results.Tf, borefield_array.results.Tf)
    assert np.isclose(borefield_scalar.load.SCOP_total, borefield_array.load.SCOP_total)


def test_non_modulating_heating_curve():
    borefield = _borefield(
        _cop_non_modulating(SUPPLY_TEMPERATURE, efficiency_model="quadratic"),
        _eer_non_modulating(COOLING_SUPPLY_TEMPERATURE, efficiency_model="quadratic"),
    )
    borefield.calculate_temperatures(hourly=True)
    assert np.isclose(borefield.load.SCOP_heating, 3.424355803732346)
    assert np.isclose(borefield.load.SEER, 4.351593870505008)
    assert np.isclose(borefield.size_L4(), 133.05873828841436)

    borefield_load, _ = optimise_load_profile_energy(borefield, copy.deepcopy(borefield.load))
    assert np.isclose(np.sum(borefield_load.hourly_heating_load_simulation_period), 16200)

    _, regeneration_load = calculate_regeneration(
        _borefield(
            _cop_non_modulating(SUPPLY_TEMPERATURE, efficiency_model="quadratic"),
            _eer_non_modulating(COOLING_SUPPLY_TEMPERATURE, efficiency_model="quadratic"),
            simulation_period=1,
        ),
        Regeneration(temperature=OUTSIDE_TEMPERATURE, a1=2000),
        'yearly',
        simulation_horizon=168,
    )
    # regeneration decides hour by hour, so round-off differences between platforms can change a few hours
    assert np.isclose(np.sum(regeneration_load), 5436.338558253043, rtol=1e-3)
