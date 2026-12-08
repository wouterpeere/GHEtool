import pytest

import numpy as np

from GHEtool.VariableClasses import HourlyBuildingLoadMultiYear


def test_checks_multiyear():
    load = HourlyBuildingLoadMultiYear()
    assert not load._check_input(2)
    assert not load._check_input(np.ones(8759))
    assert not load._check_input(-1 * np.ones(8760))
    assert load._check_input([1] * 8760)
    assert load._check_input(np.ones(8760))
    assert load._check_input(np.ones(8760 * 3))
    assert not load._check_input(np.ones(9000))


def test_set_hourly_load_multi_year():
    load = HourlyBuildingLoadMultiYear()
    load.hourly_heating_load = np.linspace(0, 8759 * 2 + 1, 8760 * 2)
    load.hourly_cooling_load = np.linspace(0, 8759 * 2 + 1, 8760 * 2)
    assert len(load._hourly_heating_load) == 8760 * 2
    assert len(load.hourly_heating_load) == 8760
    assert load.max_peak_heating, 8759 * 2 + 1
    assert load.max_peak_cooling, 8759 * 2 + 1
    assert load.simulation_period == 2
    assert np.array_equal(load.hourly_heating_load, np.linspace(0 + 8760 / 2, 8759 + 8760 / 2, 8760))
    assert np.array_equal(load.hourly_heating_load_simulation_period, load._hourly_heating_load)
    assert len(load._hourly_cooling_load) == 8760 * 2
    assert len(load.hourly_cooling_load) == 8760
    assert load.simulation_period == 2
    assert np.array_equal(load.hourly_cooling_load, np.linspace(0 + 8760 / 2, 8759 + 8760 / 2, 8760))
    assert np.array_equal(load.hourly_cooling_load_simulation_period, load._hourly_cooling_load)
    load._hourly_cooling_load = load._hourly_cooling_load - 20
    assert np.allclose(
        load.hourly_net_resulting_injection_power,
        load._hourly_cooling_load * 21 / 20 - load._hourly_heating_load * 4 / 5,
    )
    assert np.isclose(load.imbalance, 18999345.0)
    load.hourly_regeneration_load_simulation_period = np.ones(8760 * 2)
    assert np.allclose(
        load.hourly_net_resulting_injection_power,
        load._hourly_cooling_load * 21 / 20 - load._hourly_heating_load * 4 / 5 + 1,
    )
    assert np.isclose(load.imbalance, 18999345.0 + 8760)


def test_regeneration():
    load = HourlyBuildingLoadMultiYear()
    load.hourly_heating_load = np.linspace(0, 8759 * 2 + 1, 8760 * 2)
    load.hourly_cooling_load = np.linspace(0, 8759 * 2 + 1, 8760 * 2)
    assert np.isclose(load.imbalance, 19183305.0)
    load_with_regen = HourlyBuildingLoadMultiYear()
    load_with_regen.hourly_heating_load = np.linspace(0, 8759 * 2 + 1, 8760 * 2)
    load_with_regen.hourly_cooling_load = np.linspace(0, 8759 * 2 + 1, 8760 * 2)

    load_with_regen.hourly_regeneration_load_simulation_period = np.ones(8760 * 2)
    assert np.allclose(
        load_with_regen.hourly_extraction_load_simulation_period, load.hourly_extraction_load_simulation_period
    )
    assert np.allclose(
        load_with_regen.hourly_injection_load_simulation_period, load.hourly_injection_load_simulation_period
    )
    assert np.allclose(
        load_with_regen.hourly_extraction_load_simulation_period_with_regeneration,
        load.hourly_extraction_load_simulation_period_with_regeneration,
    )
    assert np.allclose(
        load_with_regen.hourly_injection_load_simulation_period_with_regeneration,
        load.hourly_injection_load_simulation_period_with_regeneration + 1,
    )
    assert np.isclose(load_with_regen.imbalance, load.imbalance + 8760)
    load_with_regen.hourly_regeneration_load_simulation_period = np.ones(8760 * 2) * (-1)
    assert np.allclose(
        load_with_regen.hourly_extraction_load_simulation_period, load.hourly_extraction_load_simulation_period
    )
    assert np.allclose(
        load_with_regen.hourly_injection_load_simulation_period, load.hourly_injection_load_simulation_period
    )
    assert np.allclose(
        load_with_regen.hourly_extraction_load_simulation_period_with_regeneration,
        load.hourly_extraction_load_simulation_period_with_regeneration + 1,
    )
    assert np.allclose(
        load_with_regen.hourly_injection_load_simulation_period_with_regeneration,
        load.hourly_injection_load_simulation_period_with_regeneration,
    )
    assert np.isclose(load_with_regen.imbalance, load.imbalance - 8760)


def test_imbalance_multi_year():
    load = HourlyBuildingLoadMultiYear(np.ones(8760 * 2) * 10, np.ones(8760 * 2))
    assert np.isclose(load.imbalance, -60882)
    load = HourlyBuildingLoadMultiYear(np.ones(8760 * 2), np.ones(8760 * 2) * 10)
    assert np.isclose(load.imbalance, 84972)
    load.dhw = np.ones(8760 * 2)
    assert np.isclose(load.imbalance, 84972 - 8760 * 3 / 4)


def test_set_hourly_values_multi_year():
    load = HourlyBuildingLoadMultiYear()
    with pytest.raises(ValueError):
        load.set_hourly_heating_load(np.ones(10))
    with pytest.raises(ValueError):
        load.set_hourly_cooling_load(np.ones(10))


def test_monthly_based_on_hourly_multi_year():
    load = HourlyBuildingLoadMultiYear(
        heating_load=np.arange(0, 8760 * 2, 1), cooling_load=np.arange(0, 8760 * 2, 1) * 2
    )
    heating = np.array(
        [
            729,
            1459,
            2189,
            2919,
            3649,
            4379,
            5109,
            5839,
            6569,
            7299,
            8029,
            8759,
            9489,
            10219,
            10949,
            11679,
            12409,
            13139,
            13869,
            14599,
            15329,
            16059,
            16789,
            17519,
        ]
    )
    heating_bl = np.array([np.sum(np.arange(0, 8760 * 2, 1)[i - 730 : i]) for i in range(730, 8760 * 2 + 1, 730)])
    assert np.allclose(load.monthly_peak_heating_simulation_period, heating)
    assert np.allclose(load.monthly_peak_cooling_simulation_period, heating * 2)
    assert np.allclose(load.monthly_baseload_heating_simulation_period, heating_bl)
    assert np.allclose(load.monthly_baseload_cooling_simulation_period, heating_bl * 2)
    assert np.allclose(load.monthly_peak_extraction_simulation_period, heating * 4 / 5)
    assert np.allclose(load.monthly_peak_injection_simulation_period, heating * 2 * 21 / 20)
    assert np.allclose(load.monthly_baseload_extraction_simulation_period, heating_bl * 4 / 5)
    assert np.allclose(load.monthly_baseload_injection_simulation_period, heating_bl * 2 * 21 / 20)


def test_resample_to_monthly_multiyear():
    load = HourlyBuildingLoadMultiYear()
    peak, baseload = load.resample_to_monthly(np.tile(np.linspace(0, 729, 730), 24))
    assert np.array_equal(peak, np.full(24, 729))
    assert np.array_equal(baseload, np.full(24, 266085))
    load.all_months_equal = False
    peak, baseload = load.resample_to_monthly(np.tile(np.linspace(0, 729, 730), 24))
    assert np.array_equal(
        peak, np.tile(np.array([729.0, 685.0, 729.0, 729.0, 729.0, 729.0, 729.0, 729.0, 729.0, 729.0, 729.0, 729.0]), 2)
    )
    assert np.array_equal(
        baseload,
        np.tile(
            np.array(
                [
                    266176.0,
                    234864.0,
                    275780.0,
                    259140.0,
                    275836.0,
                    259100.0,
                    275892.0,
                    276088.0,
                    258920.0,
                    276144.0,
                    258880.0,
                    276200.0,
                ]
            ),
            2,
        ),
    )


def test_yearly_loads_multiyear():
    load = HourlyBuildingLoadMultiYear(
        heating_load=np.linspace(0, 8759 * 2 + 1, 8760 * 2), cooling_load=np.linspace(0, 8759 * 2 + 1, 8760 * 2) * 2
    )
    assert np.array_equal(load.yearly_cooling_load_simulation_period, [76728840, 115102020 * 2])
    assert np.array_equal(load.yearly_heating_load_simulation_period, [38364420, 115102020])
    assert np.array_equal(load.yearly_cooling_peak_simulation_period, [17518, 35038])
    assert np.array_equal(load.yearly_heating_peak_simulation_period, [8759, 17519])
    assert np.array_equal(load.yearly_dhw_load_simulation_period, [0, 0])


def test_dhw():
    HourlyBuildingLoadMultiYear(np.zeros(8760 * 10), np.ones(8760 * 10), 5, 20, np.ones(8760 * 10), 3)
    load = HourlyBuildingLoadMultiYear(np.zeros(8760 * 10), np.linspace(1, 8760 * 10 - 1, 8760 * 10) * 2, 6, 5)
    assert np.allclose(load.dhw, 0)

    with pytest.raises(ValueError):
        load.add_dhw(100)
    with pytest.raises(ValueError):
        load.add_dhw('test')
    with pytest.raises(ValueError):
        load.add_dhw(np.full(120, 10))
    with pytest.raises(ValueError):
        load.dhw = 100
    with pytest.raises(ValueError):
        load.dhw = 'test'
    with pytest.raises(ValueError):
        load.dhw = np.full(120, 10)
    with pytest.raises(ValueError):
        load.set_hourly_dhw_load(-100)
    with pytest.raises(ValueError):
        load.set_hourly_dhw_load('test')
    with pytest.raises(ValueError):
        load.set_hourly_dhw_load(np.full(120, 10))

    assert np.allclose(load.dhw, 0)
    assert np.allclose(load.hourly_dhw_load_simulation_period, np.zeros(87600))
    assert np.allclose(load.hourly_dhw_load, np.zeros(8760))
    assert np.allclose(load.monthly_baseload_dhw, np.zeros(12))
    assert np.allclose(load.monthly_peak_dhw, np.zeros(12))
    assert np.allclose(load.monthly_baseload_dhw_simulation_period, np.zeros(120))
    assert np.allclose(load.monthly_baseload_dhw_power_simulation_period, np.zeros(120))
    assert np.allclose(load.monthly_peak_dhw_simulation_period, np.zeros(120))
    assert np.allclose(load.monthly_baseload_extraction_power_simulation_period, np.zeros(120))
    assert np.allclose(load.monthly_peak_extraction_simulation_period, np.zeros(120))
    assert np.allclose(load.yearly_dhw_load_simulation_period, np.zeros(10))
    assert np.isclose(load.yearly_average_dhw_load, 0)
    assert load.max_peak_dhw == 0
    load.exclude_DHW_from_peak = True
    assert np.allclose(load.monthly_peak_extraction_simulation_period, np.zeros(120))
    load.exclude_DHW_from_peak = False

    arr = np.tile(np.linspace(1, 8760, 8760), 10)
    load.dhw = arr
    assert np.allclose(load.dhw, arr)
    assert np.allclose(load.monthly_baseload_dhw, np.sum(arr.reshape(-1, 730), axis=1)[:12])
    assert np.allclose(load.monthly_peak_dhw, np.sum(arr.reshape(-1, 730), axis=1)[:12] / 730)
    assert np.allclose(load.monthly_baseload_dhw_simulation_period, np.sum(arr.reshape(-1, 730), axis=1))
    assert np.allclose(load.monthly_baseload_dhw_power_simulation_period, np.sum(arr.reshape(-1, 730), axis=1) / 730)
    assert np.allclose(
        load.monthly_baseload_extraction_power_simulation_period, np.sum(arr.reshape(-1, 730), axis=1) / 730 * 3 / 4
    )
    assert np.allclose(load.monthly_peak_extraction_simulation_period, np.max(arr.reshape(-1, 730), axis=1) * 3 / 4)
    assert np.allclose(load.yearly_dhw_load_simulation_period, np.full(10, np.sum(arr[:8760])))
    assert np.isclose(load.yearly_average_dhw_load, np.sum(arr[:8760]))
    assert load.max_peak_dhw == 8760
    load.exclude_DHW_from_peak = True
    # idem since we started with an hourly data resolution
    assert np.allclose(load.monthly_peak_extraction_simulation_period, np.zeros(120))
    load.exclude_DHW_from_peak = False

    load = HourlyBuildingLoadMultiYear(
        np.zeros(8760 * 10),
        np.linspace(1, 8760 * 10 - 1, 8760 * 10) * 2,
        6,
        5,
        dhw=np.tile(np.linspace(1, 8760, 8760), 10),
    )
    assert np.allclose(load.dhw, arr)
    assert np.allclose(load.monthly_baseload_dhw, np.sum(arr.reshape(-1, 730), axis=1)[:12])
    assert np.allclose(load.monthly_peak_dhw, np.sum(arr.reshape(-1, 730), axis=1)[:12] / 730)
    assert np.allclose(load.monthly_baseload_dhw_simulation_period, np.sum(arr.reshape(-1, 730), axis=1))
    assert np.allclose(load.monthly_baseload_dhw_power_simulation_period, np.sum(arr.reshape(-1, 730), axis=1) / 730)
    assert np.allclose(
        load.monthly_baseload_extraction_power_simulation_period, np.sum(arr.reshape(-1, 730), axis=1) / 730 * 3 / 4
    )
    assert np.allclose(load.monthly_peak_extraction_simulation_period, np.max(arr.reshape(-1, 730), axis=1) * 3 / 4)
    assert np.allclose(load.yearly_dhw_load_simulation_period, np.full(10, np.sum(arr[:8760])))
    assert np.isclose(load.yearly_average_dhw_load, np.sum(arr[:8760]))
    assert load.max_peak_dhw == 8760
    load.exclude_DHW_from_peak = True
    # idem since we started with an hourly data resolution
    assert np.allclose(load.monthly_peak_extraction_simulation_period, np.zeros(120))
    load.exclude_DHW_from_peak = False

    arr = np.tile(np.linspace(1, 8760, 8760), 10)
    load.hourly_dhw_load = arr
    assert np.allclose(load.dhw, arr)
    assert np.allclose(load.monthly_baseload_dhw, np.sum(arr.reshape(-1, 730), axis=1)[:12])
    assert np.allclose(load.monthly_peak_dhw, np.sum(arr.reshape(-1, 730), axis=1)[:12] / 730)
    assert np.allclose(load.monthly_baseload_dhw_simulation_period, np.sum(arr.reshape(-1, 730), axis=1))
    assert np.allclose(load.monthly_baseload_dhw_power_simulation_period, np.sum(arr.reshape(-1, 730), axis=1) / 730)
    assert np.allclose(
        load.monthly_baseload_extraction_power_simulation_period, np.sum(arr.reshape(-1, 730), axis=1) / 730 * 3 / 4
    )
    assert np.allclose(load.monthly_peak_extraction_simulation_period, np.max(arr.reshape(-1, 730), axis=1) * 3 / 4)
    assert np.allclose(load.yearly_dhw_load_simulation_period, np.full(10, np.sum(arr[:8760])))
    assert np.isclose(load.yearly_average_dhw_load, np.sum(arr[:8760]))
    assert load.max_peak_dhw == 8760
    load.exclude_DHW_from_peak = True
    # idem since we started with an hourly data resolution
    assert np.allclose(load.monthly_peak_extraction_simulation_period, np.zeros(120))
    load.exclude_DHW_from_peak = False


def test_time_array():
    load = HourlyBuildingLoadMultiYear(np.zeros(8760 * 10), np.linspace(1, 8760 * 10 - 1, 8760 * 10) * 2, 6, 5)
    assert np.allclose(load.month_indices, np.tile(np.repeat(np.arange(1, 13), load.UPM), 10))


def test_repr_():
    load = HourlyBuildingLoadMultiYear(np.zeros(8760 * 10), np.linspace(1, 8760 * 10 - 1, 8760 * 10) * 2, 6, 5)

    assert {
        'type': 'Multiyear hourly building load',
        'Efficiency heating': {'SCOP [-]': 6},
        'Efficiency cooling': {'SEER [-]': 5},
        'Peak cooling duration [hour]': 6.0,
        'Peak heating duration [hour]': 6.0,
    } == load.__export__()
