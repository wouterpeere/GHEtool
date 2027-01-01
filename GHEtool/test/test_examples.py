import pytest

import matplotlib.pyplot as plt
import numpy as np

from GHEtool import *
from GHEtool.Examples.regeneration import office


def test_main_functionalities(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.main_functionalities import main_functionalities

    main_functionalities()


def test_custom_borefield_configuration(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.custom_borefield_configuration import custom_borefield_configuration

    custom_borefield_configuration()


def test_effect_borehole_configuration(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.effect_of_borehole_configuration import effect_borefield_configuration

    effect_borefield_configuration()


@pytest.mark.slow
def test_sizing_with_Rb(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.sizing_with_Rb_calculation import sizing_with_Rb

    sizing_with_Rb()


@pytest.mark.slow
def test_active_passive(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.active_passive_cooling import active_passive_cooling

    active_passive_cooling(FOLDER.joinpath('Examples/active_passive_example.csv'))


def test_start_in_different_month(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.start_in_different_month import start_in_different_month

    start_in_different_month()


def test_groundwater_flow():
    from GHEtool.Examples.groundwater_flow import groundwater_flow

    groundwater_flow()


def test_multiple_ground_layers():
    from GHEtool.Examples.multiple_ground_layers import multiple_ground_layers

    multiple_ground_layers()


def test_sizing_with_building_load(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.sizing_with_building_load import (
        size_with_scop,
        size_with_variable_ground_temperature,
        size_with_part_load_data,
    )

    assert np.allclose(size_with_scop(), (96.21302266398935, 4.072466974615784))
    assert np.allclose(size_with_variable_ground_temperature(), (95.08395079598984, 4.140799927138501))
    assert np.allclose(size_with_part_load_data(), (97.53565571535597, 4.6334444989071955))


def test_sizing_with_building_load_hourly(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.sizing_with_building_load_hourly import L3_sizing, L4_sizing

    assert np.allclose(L3_sizing(), (128.11933240130304, 6.293090881795723))
    assert np.allclose(L4_sizing(), (153.87150862466703, 6.387735092459896))


def test_sizing_with_building_load_hourly_limit(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.sizing_with_building_load_hourly_limit import L3_sizing, L4_sizing

    assert np.allclose(L3_sizing(), 111.9601137626077)
    assert np.allclose(L4_sizing(), (144.1269120380306, 5.016812406022142))


def test_combined_active_and_passive_cooling(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.combined_active_and_passive_cooling import active_above_threshold, default_cooling_in_summer

    assert np.isclose(active_above_threshold(), 7483.480000000002)
    assert np.isclose(default_cooling_in_summer(), 67683.27999999997)


def test_separatus(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.separatus import design_with_single_U, design_with_double_U, design_with_separatus

    design_with_single_U()
    design_with_double_U()
    design_with_separatus()


def test_powerwave_coax(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.powerwave_coax import (
        potsdam,
        potsdam2,
        potsdam3,
        create_graphs,
        realistic_case,
        realistic_case2,
    )

    potsdam()
    potsdam2()
    potsdam3()
    create_graphs()
    realistic_case()
    realistic_case2()


def test_tilted(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.tilted_borefield import tilted

    tilted()


def test_optimise(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.optimise_load_profile import optimise

    optimise()


def test_temperature_dependent_fluid_data(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.temperature_dependent_fluid_data_sizing import size_with_temperature_dependence

    size_with_temperature_dependence()


def test_turbocollector(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.turbocollector import create_graphs

    create_graphs()


def test_muoviEllipse(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.muoviellipse import create_graphs, realistic_case, realistic_case2

    create_graphs()
    realistic_case()
    realistic_case2()


def test_optimal_borehole_config():
    from GHEtool.Examples.optimal_borehole_configuration import (
        borefield_case_1,
        borefield_case_2,
        borefield_case_3,
        borefield_case_4,
        borefield_office,
        borefield_auditorium,
        borefield_swimming_pool,
        borefield_case_1_flow_rate,
    )

    borefield_case_1()
    borefield_case_2()
    borefield_case_3()
    borefield_case_4()
    borefield_office()
    borefield_auditorium()
    borefield_swimming_pool()
    borefield_case_1_flow_rate()


def test_variable_flow(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.variable_flow_rate import sizing

    sizing()


def test_groundwater_filled_borehole(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.groundwater_filled_boreholes import graphs

    graphs()


def test_regeneration(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.regeneration import auditorium, auditorium_variation, residential

    auditorium()
    auditorium_variation()
    office()
    residential()


def test_time_dependent_supply_temperature(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    from GHEtool.Examples.time_dependent_supply_temperature import time_dependent_supply_temperature

    constant, curve = time_dependent_supply_temperature()
    assert np.allclose(constant, (127.91828982707487, 3.418061247669099, 3.2622716364975357))
    assert np.allclose(curve, (132.51007406792604, 3.7403289195035074, 3.3239981877199143))
