"""
Tests for the physical heat pump model (model B): the non-modulating classes with efficiency_model 'auto' and
'quadratic', the modulating classes, the conversions between heating and cooling, the interpolation export and the
HeatPumpDataWarning checks.
"""

import warnings

import matplotlib.pyplot as plt
import numpy as np
import pytest

from GHEtool import *
from GHEtool.VariableClasses.Efficiency import (
    COP,
    EER,
    COPModulating,
    COPNonModulating,
    EERModulating,
    EERNonModulating,
    HeatPumpDataWarning,
)
from GHEtool.VariableClasses.Efficiency.COPNonModulating import _cop_carnot
from GHEtool.VariableClasses.Efficiency.EERNonModulating import _eer_carnot
from GHEtool.VariableClasses.Efficiency._ModelB import (
    capacity_plane,
    check_model_b_range,
    check_quadratic_range,
    cooling_to_heating,
    cycling_efficiency,
    fit_capacity_plane,
    heating_to_cooling,
    load_levels_per_pair,
    model_b_cop,
    model_b_eer,
    model_b_electrical_power,
    model_b_heating_power_for_cooling,
    warn_quadratic_fallback,
)

### data
# NIBE S1257PC, modulating: (B, W): powers [min, mid, max]; COPs [min, mid, max]
_NIBE = {
    (0, 35): ([1.51, 3.44, 4.87], [4.43, 4.31, 3.84]),
    (0, 45): ([1.40, 3.20, 4.90], [3.46, 3.53, 3.20]),
    (0, 55): ([1.24, 2.95, 4.59], [2.61, 2.86, 2.73]),
    (10, 35): ([1.91, 4.29, 6.56], [5.54, 5.46, 4.46]),
    (10, 45): ([1.71, 3.89, 6.23], [4.15, 4.20, 3.86]),
    (10, 55): ([1.54, 3.59, 5.69], [3.11, 3.28, 3.22]),
}
_NIBE_EVA = {0: -1.5, 10: 8.5}
_NIBE_COND = {35: 32.5, 45: 42.5, 55: 51.0}
NIBE_TE, NIBE_TC, NIBE_Q, NIBE_COP, NIBE_LEVEL = (
    np.array(values)
    for values in zip(
        *[
            (_NIBE_EVA[b], _NIBE_COND[w], powers[level], cops[level], level)
            for (b, w), (powers, cops) in _NIBE.items()
            for level in range(3)
        ]
    )
)
NIBE_MAX = NIBE_LEVEL == 2

# Kensa Evo K070, fixed speed, MCS SCoP values: inlet: [(flow, kW, SCoP), ...]
_KENSA = {
    0: [(35, 7.72, 4.52), (40, 7.59, 4.27), (45, 7.47, 4.01), (50, 7.34, 3.75), (55, 7.21, 3.49), (64, 6.98, 3.01)],
    2: [(35, 8.23, 4.77), (40, 8.10, 4.50), (45, 7.97, 4.23), (50, 7.83, 3.96), (55, 7.69, 3.68), (64, 7.44, 3.23)],
    4: [(35, 8.84, 5.03), (40, 8.70, 4.75), (45, 8.56, 4.46), (50, 8.41, 4.17), (55, 8.26, 3.88), (64, 7.99, 3.36)],
    6: [(35, 9.45, 5.32), (40, 9.30, 5.03), (45, 9.15, 4.72), (50, 8.99, 4.42), (55, 8.83, 4.11), (64, 8.49, 3.55)],
    8: [(35, 10.10, 5.63), (40, 9.94, 5.32), (45, 9.78, 5.00), (50, 9.61, 4.67), (55, 9.44, 4.35), (64, 9.13, 3.77)],
    10: [
        (35, 10.80, 5.96),
        (40, 10.63, 5.63),
        (45, 10.46, 5.29),
        (50, 10.27, 4.94),
        (55, 10.09, 4.60),
        (64, 9.77, 3.99),
    ],
}
KENSA_TE, KENSA_TC, KENSA_Q, KENSA_COP, KENSA_INLET, KENSA_FLOW = (
    np.array(values, dtype=float)
    for values in zip(
        *[(inlet - 1.5, flow - 2.5, q, cop, inlet, flow) for inlet, points in _KENSA.items() for flow, q, cop in points]
    )
)

# data of the existing tests (the power is equal to the efficiency)
DATA = np.array(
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
)
POWER_2 = np.array(
    [
        3.03,
        2.83,
        2.54,
        2.35,
        2.16,
        3.26,
        3.06,
        2.77,
        2.6,
        2.39,
        3.49,
        3.3,
        3.01,
        2.84,
        2.64,
        2.74,
        2.54,
        3.26,
        3.09,
        2.89,
        3.99,
        3.8,
        3.51,
        3.34,
        3.14,
        4.25,
        4.06,
        3.78,
        3.6,
        3.41,
    ]
)
COND = np.array([35, 45, 55, 60, 65] * 6, dtype=float)
EVA = np.repeat([0, 2, 4, 6, 8, 10], 5).astype(float)

COP_PRIMARY = np.array([-5.0, -2, 0, 3, 7, 10, 15])
COP_SECONDARY = np.array([20.0, 30, 35, 40, 45, 50, 60])
EER_PRIMARY = np.array([15.0, 20, 25, 30, 40, 50, 60])
EER_SECONDARY = np.array([5.0, 7, 10, 12, 15, 18, 20])
LOAD = np.linspace(1, 5, 7)

# outputs of the non-modulating classes before model B was added (GHEtool v2.4.2)
REFERENCE = {
    'cop_1': {
        'cop': [3.8393714221792474, 3.811786483976304, 3.7331440232852326, 3.6971425265875917, 3.7069351462429014, 3.664846758741613, 3.721551799105865],
        'cop_default': [3.4947316376488566, 3.6381110316716154, 3.7331440232852326, 3.87465612745274, 4.060780054318885, 4.197686176843436, 4.359353755250923],
        'cop_scalar': 3.7331440232852326,
        'scop': 3.717316566194906,
        'max_power': [3.52, 3.52, 3.52, 3.61, 3.775, 3.76, 3.57],
        'eer_converted': [3.16075635902592, 3.1834833506421405, 3.2175738380664716, 3.2403008296826927, 3.2168518235774997, 3.0432607015046997, 2.955433046836714],
        'regular_data': [3.8393714221792474, 3.4947316376488566, 3.109502554355397, 2.687840713590285, 4.133734271662328, 3.81193245084655, 3.4426873685682526, 3.03453048779872, 4.265649552870334, 4.121968403710756, 3.772561470643451, 3.3794036228329474, 4.359353755250923, 4.359353755250923, 4.096917719155886, 3.721551799105865],
        'regular_coordinates': [-5.0, 25.0, 3.52, -5.0, 35.0, 3.52, -5.0, 45.0, 3.19, -5.0, 55.0, 2.86, 1.666666666666667, 25.0, 3.69, 1.666666666666667, 35.0, 3.6616666666666666, 1.666666666666667, 45.0, 3.3316666666666666, 1.666666666666667, 55.0, 2.985, 8.333333333333334, 25.0, 4.18, 8.333333333333334, 35.0, 4.205, 8.333333333333334, 45.0, 3.8916666666666666, 8.333333333333334, 55.0, 3.461666666666667, 15.0, 25.0, 4.33, 15.0, 35.0, 4.33, 15.0, 45.0, 3.95, 15.0, 55.0, 3.57],
    },
    'cop_2': {
        'cop': [3.8393714221792474, 3.811786483976304, 3.7331440232852326, 3.6971425265875917, 3.7069351462429014, 3.664846758741613, 3.721551799105865],
        'cop_default': [3.549173472570497, 3.69137590632502, 3.785554634139426, 3.9256433105080135, 4.109478932179579, 4.244202428694972, 4.417674635907989],
        'cop_scalar': 3.7331440232852326,
        'scop': 3.717316566194906,
        'max_power': [3.03, 3.03, 3.03, 3.2750000000000004, 3.17, 3.92, 3.78],
        'eer_converted': [3.182187815857583, 3.2050689074689984, 3.2393905448861218, 3.2622716364975366, 3.2168518235774997, 3.0432607015046997, 2.955433046836714],
        'regular_data': [3.8393714221792474, 3.4947316376488566, 3.109502554355397, 2.687840713590285, 4.133734271662328, 3.81193245084655, 3.4426873685682526, 3.03453048779872, 4.322100518629434, 4.121968403710756, 3.772561470643451, 3.3794036228329474, 4.417674635907989, 4.417674635907989, 4.096917719155886, 3.721551799105865],
        'regular_coordinates': [-5.0, 25.0, 3.03, -5.0, 35.0, 3.03, -5.0, 45.0, 2.83, -5.0, 55.0, 2.54, 1.666666666666667, 25.0, 3.26, 1.666666666666667, 35.0, 3.2216666666666662, 1.666666666666667, 45.0, 3.021666666666667, 1.666666666666667, 55.0, 2.7316666666666665, 8.333333333333334, 25.0, 3.99, 8.333333333333334, 35.0, 4.033333333333333, 8.333333333333334, 45.0, 3.843333333333333, 8.333333333333334, 55.0, 3.555, 15.0, 25.0, 4.25, 15.0, 35.0, 4.25, 15.0, 45.0, 4.06, 15.0, 55.0, 3.78],
    },
    'cop_3': {
        'cop': [3.8393714221792474, 3.8942445516416586, 3.8199249213159354, 3.7873009291547888, 3.799715652475111, 3.760891013898665, 3.721551799105865],
        'cop_default': [3.4947316376488566, 3.6381110316716154, 3.7331440232852326, 3.87465612745274, 4.060780054318885, 4.197686176843436, 4.359353755250923],
        'cop_scalar': 3.8199249213159354,
        'scop': 3.7823432873150624,
        'max_power': [3.52, 3.52, 3.52, 3.6925, 3.8625, 3.8550000000000004, 3.57],
        'eer_converted': [3.16075635902592, 3.1834833506421405, 3.2175738380664716, 3.2403008296826927, 3.2168518235774997, 3.0432607015046997, 2.955433046836714],
        'regular_data': [3.8393714221792474, 3.4947316376488566, 3.109502554355397, 2.687840713590285, 4.133734271662328, 3.81193245084655, 3.4426873685682526, 3.03453048779872, 4.265649552870334, 4.121968403710756, 3.772561470643451, 3.3794036228329474, 4.359353755250923, 4.359353755250923, 4.096917719155886, 3.721551799105865],
        'regular_coordinates': [-5.0, 27.5, 3.52, -5.0, 37.5, 3.52, -5.0, 47.5, 3.19, -5.0, 57.5, 2.86, 1.666666666666667, 27.5, 3.69, 1.666666666666667, 37.5, 3.6616666666666666, 1.666666666666667, 47.5, 3.3316666666666666, 1.666666666666667, 57.5, 2.985, 8.333333333333334, 27.5, 4.18, 8.333333333333334, 37.5, 4.205, 8.333333333333334, 47.5, 3.8916666666666666, 8.333333333333334, 57.5, 3.461666666666667, 15.0, 27.5, 4.33, 15.0, 37.5, 4.33, 15.0, 47.5, 3.95, 15.0, 57.5, 3.57],
    },
    'cop_4': {
        'cop': [3.805289631672886, 3.935096543890961, 3.9999999999999973, 4.064903456109035, 4.129806912218073, 4.19471036832711, 4.324517280545184],
        'cop_default': [3.999999999999996, 3.999999999999997, 3.9999999999999973, 3.9999999999999987, 3.9999999999999996, 3.9999999999999996, 3.9999999999999996],
        'cop_scalar': 3.9999999999999973,
        'scop': 4.129964849938197,
        'max_power': [9.0, 9.0, 9.0, 10.0, 11.0, 11.0, 11.0],
        'eer_converted': [2.90048224166382, 2.9213377673993137, 2.9526210560025548, 2.9734765817380486, 3.053842618443465, 3.162950529077226, 3.279312115573004],
        'regular_data': [3.805289631672886, 3.978365514630317, 4.151441397587748, 4.324517280545177, 3.8269241170425654, 3.978365514630319, 4.1514413975877495, 4.324517280545178, 3.9134620585212825, 3.9783655146303203, 4.151441397587751, 4.324517280545181, 3.9999999999999996, 3.9999999999999996, 4.151441397587753, 4.324517280545184],
        'regular_coordinates': [-5.0, 20.0, 9.0, -5.0, 33.333333333333336, 9.0, -5.0, 46.66666666666667, 9.0, -5.0, 60.0, 9.0, 1.666666666666667, 20.0, 10.0, 1.666666666666667, 33.333333333333336, 10.0, 1.666666666666667, 46.66666666666667, 10.0, 1.666666666666667, 60.0, 10.0, 8.333333333333334, 20.0, 11.0, 8.333333333333334, 33.333333333333336, 11.0, 8.333333333333334, 46.66666666666667, 11.0, 8.333333333333334, 60.0, 11.0, 15.0, 20.0, 11.0, 15.0, 33.333333333333336, 11.0, 15.0, 46.66666666666667, 11.0, 15.0, 60.0, 11.0],
    },
    'eer_1': {
        'eer': [4.168810539606245, 4.198785808630916, 4.243748712167924, 4.273723981192596, 4.2551275947852165, 4.08556602432225, 4.003983015351375],
        'eer_default': [4.198785808630916, 4.198785808630916, 4.198785808630916, 4.180636088215969, 3.897117884913889, 3.5186964265861187, 3.312432768784806],
        'eer_scalar': 4.180636088215969,
        'seer': 4.150430959925467,
        'max_power': [4.33, 4.33, 4.33, 4.33, 4.33, 4.33, 4.33],
        'cop_converted': [4.803834847139662, 4.785301523209422, 4.712699484984504, 4.686269768876932, 4.708762884367565, 4.67634794172595, 4.748703627038127],
        'regular_data': [4.168810539606245, 3.967925453833097, 3.61198118533235, 3.2047828268703835, 4.243748712167924, 4.181292307698886, 3.867398228881944, 3.4739987344669374, 4.318686884729604, 4.318686884729604, 4.110579613597005, 3.7418384992037272, 4.393625057291284, 4.393625057291284, 4.328962881871547, 4.003983015351375],
        'regular_coordinates': [25.0, 5.0, 4.33, 35.0, 5.0, 4.33, 45.0, 5.0, 4.33, 55.0, 5.0, 4.33, 25.0, 10.0, 4.33, 35.0, 10.0, 4.33, 45.0, 10.0, 4.33, 55.0, 10.0, 4.33, 25.0, 15.0, 4.33, 35.0, 15.0, 4.33, 45.0, 15.0, 4.33, 55.0, 15.0, 4.33, 25.0, 20.0, 4.33, 35.0, 20.0, 4.33, 45.0, 20.0, 4.33, 55.0, 20.0, 4.33],
    },
    'eer_2': {
        'eer': [4.195734497430793, 4.225903359537072, 4.271156652696491, 4.3013255148027705, 4.2551275947852165, 4.08556602432225, 4.003983015351375],
        'eer_default': [4.625640782445274, 4.625640782445274, 4.625640782445274, 4.625640782445274, 4.625640782445274, 4.625640782445274, 4.604722740188519],
        'eer_scalar': 4.180636088215969,
        'seer': 4.160396056897525,
        'max_power': [4.25, 4.25, 4.25, 4.25, 4.25, 4.25, 4.25],
        'cop_converted': [4.803834847139662, 4.785301523209422, 4.712699484984504, 4.686269768876932, 4.708762884367565, 4.67634794172595, 4.748703627038127],
        'regular_data': [4.195734497430793, 3.967925453833097, 3.61198118533235, 3.2047828268703835, 4.271156652696491, 4.181292307698886, 3.867398228881944, 3.4739987344669374, 4.34657880796219, 4.34657880796219, 4.110579613597005, 3.7418384992037272, 4.422000963227887, 4.422000963227887, 4.328962881871547, 4.003983015351375],
        'regular_coordinates': [25.0, 5.0, 4.25, 35.0, 5.0, 4.25, 45.0, 5.0, 4.25, 55.0, 5.0, 4.25, 25.0, 10.0, 4.25, 35.0, 10.0, 4.25, 45.0, 10.0, 4.25, 55.0, 10.0, 4.25, 25.0, 15.0, 4.25, 35.0, 15.0, 4.25, 45.0, 15.0, 4.25, 55.0, 15.0, 4.25, 25.0, 20.0, 4.25, 35.0, 20.0, 4.25, 45.0, 20.0, 4.25, 55.0, 20.0, 4.25],
    },
    'eer_3': {
        'eer': [4.191291991374748, 4.22126726039942, 4.266230163936428, 4.2962054329611, 4.3120106389413735, 4.158148577561348, 4.080552055964752],
        'eer_default': [4.198785808630916, 4.198785808630916, 4.198785808630916, 4.180636088215969, 3.897117884913889, 3.5186964265861187, 3.312432768784806],
        'eer_scalar': 4.22126726039942,
        'seer': 4.203000480120795,
        'max_power': [4.33, 4.33, 4.33, 4.33, 4.33, 4.33, 4.33],
        'cop_converted': [4.803834847139662, 4.785301523209422, 4.712699484984504, 4.686269768876932, 4.708762884367565, 4.67634794172595, 4.748703627038127],
        'regular_data': [4.191291991374748, 4.035205770076558, 3.689405674894623, 3.285506639764441, 4.266230163936428, 4.237575792765965, 3.9420639495345893, 3.554653277873859, 4.341168336498107, 4.341168336498107, 4.179500630440461, 3.82133507503389, 4.416106509059788, 4.416106509059788, 4.386445485116781, 4.080552055964752],
        'regular_coordinates': [25.0, 5.0, 4.33, 35.0, 5.0, 4.33, 45.0, 5.0, 4.33, 55.0, 5.0, 4.33, 25.0, 10.0, 4.33, 35.0, 10.0, 4.33, 45.0, 10.0, 4.33, 55.0, 10.0, 4.33, 25.0, 15.0, 4.33, 35.0, 15.0, 4.33, 45.0, 15.0, 4.33, 55.0, 15.0, 4.33, 25.0, 20.0, 4.33, 35.0, 20.0, 4.33, 45.0, 20.0, 4.33, 55.0, 20.0, 4.33],
    },
}  # fmt: skip


### helpers
def _no_data_warnings():
    """Context in which a HeatPumpDataWarning makes the test fail."""
    context = warnings.catch_warnings()
    context.__enter__()
    warnings.simplefilter("error", HeatPumpDataWarning)
    return context


def _rmse(errors: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.asarray(errors) ** 2)))


def _quadratic_errors(cop: COPNonModulating, temp_eva, temp_cond, data) -> np.ndarray:
    return _cop_carnot(temp_eva, temp_cond) * cop.model(temp_cond - temp_eva) / data - 1


def _model_b_errors(cop, temp_eva, temp_cond, power, data) -> np.ndarray:
    return model_b_cop(cop._model_b_parameters, temp_eva, temp_cond, power) / data - 1


def _reference_cops(**kwargs):
    return {
        'cop_1': COPNonModulating(
            COND,
            EVA,
            DATA,
            DATA,
            min_temperature_lift=22,
            min_condenser_temperature=25,
            max_condenser_temperature=55,
            default_condenser_temperature=35,
            **kwargs,
        ),
        'cop_2': COPNonModulating(
            COND, EVA, POWER_2, DATA, min_condenser_temperature=25, max_condenser_temperature=55, **kwargs
        ),
        'cop_3': COPNonModulating(
            COND + 2.5,
            EVA,
            DATA,
            DATA,
            min_temperature_lift=22,
            min_condenser_temperature=27.5,
            max_condenser_temperature=57.5,
            default_condenser_temperature=37.5,
            delta_t_secondary=5,
            **kwargs,
        ),
        'cop_4': COPNonModulating(
            np.array([35.0, 35, 35]),
            np.array([0.0, 2, 4]),
            np.array([9.0, 10, 11]),
            np.array([4.0, 4, 4]),
            default_condenser_temperature=35,
            **kwargs,
        ),
    }


def _reference_eers(**kwargs):
    return {
        'eer_1': EERNonModulating(
            COND,
            EVA,
            DATA,
            DATA,
            min_temperature_lift=22,
            min_condenser_temperature=25,
            max_condenser_temperature=55,
            default_evaporator_temperature=7,
            **kwargs,
        ),
        'eer_2': EERNonModulating(
            COND, EVA, POWER_2, DATA, min_condenser_temperature=25, max_condenser_temperature=55, **kwargs
        ),
        'eer_3': EERNonModulating(
            COND,
            EVA - 1.5,
            DATA,
            DATA,
            min_temperature_lift=22,
            min_condenser_temperature=25,
            max_condenser_temperature=55,
            default_evaporator_temperature=5.5,
            delta_t_secondary=3,
            **kwargs,
        ),
    }


def _nibe_modulating(mask=None, **kwargs) -> COPModulating:
    mask = np.ones(len(NIBE_TE), dtype=bool) if mask is None else mask
    return COPModulating(NIBE_TC[mask], NIBE_TE[mask], NIBE_Q[mask], NIBE_COP[mask], **kwargs)


def _nibe_non_modulating(**kwargs) -> COPNonModulating:
    return COPNonModulating(NIBE_TC[NIBE_MAX], NIBE_TE[NIBE_MAX], NIBE_Q[NIBE_MAX], NIBE_COP[NIBE_MAX], **kwargs)


def _nibe_cooling_data():
    """NIBE data converted into cooling data of the same cycle: (T_ground, T_building, Q_c, EER)."""
    power, eer = heating_to_cooling(NIBE_Q, NIBE_COP)
    return NIBE_TC, NIBE_TE, power, eer


def _kensa(mask=None, **kwargs) -> COPNonModulating:
    mask = np.ones(len(KENSA_TE), dtype=bool) if mask is None else mask
    return COPNonModulating(
        KENSA_TC[mask], KENSA_TE[mask], KENSA_Q[mask], KENSA_COP[mask], max_condenser_temperature=65, **kwargs
    )


@pytest.fixture(autouse=True)
def _ignore_heat_pump_data_warnings():
    # most tests are not about the warnings; tests that are use pytest.warns or turn them into errors
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", HeatPumpDataWarning)
        yield


### backwards compatibility of the quadratic model
@pytest.mark.parametrize('name', ['cop_1', 'cop_2', 'cop_3', 'cop_4'])
def test_quadratic_reproduces_cop_reference(name):
    cop = _reference_cops(efficiency_model='quadratic')[name]
    reference = REFERENCE[name]
    assert cop._efficiency_model == 'quadratic'
    assert np.array_equal(cop.get_COP(COP_PRIMARY, COP_SECONDARY), reference['cop'])
    assert np.array_equal(cop.get_COP(COP_PRIMARY), reference['cop_default'])
    assert cop.get_COP(0, 35) == reference['cop_scalar']
    assert cop.get_SCOP(LOAD, COP_PRIMARY, COP_SECONDARY) == reference['scop']
    assert np.array_equal(cop._get_max_power(COP_PRIMARY, COP_SECONDARY), reference['max_power'])
    assert np.array_equal(
        cop.convert_to_eer_non_modulating(7).get_EER(EER_PRIMARY, EER_SECONDARY), reference['eer_converted']
    )
    regular = cop.convert_to_regular_COP(-5, 15, 4)
    assert np.array_equal(regular._data_, reference['regular_data'])
    assert np.array_equal(np.ravel(regular._coordinates_), reference['regular_coordinates'])


@pytest.mark.parametrize('name', ['eer_1', 'eer_2', 'eer_3'])
def test_quadratic_reproduces_eer_reference(name):
    eer = _reference_eers(efficiency_model='quadratic')[name]
    reference = REFERENCE[name]
    assert eer._efficiency_model == 'quadratic'
    assert np.array_equal(eer.get_EER(EER_PRIMARY, EER_SECONDARY), reference['eer'])
    assert np.array_equal(eer.get_EER(EER_PRIMARY), reference['eer_default'])
    assert eer.get_EER(30, 7) == reference['eer_scalar']
    assert eer.get_SEER(LOAD, EER_PRIMARY, EER_SECONDARY) == reference['seer']
    assert np.array_equal(eer._get_max_power(EER_PRIMARY, EER_SECONDARY), reference['max_power'])
    assert np.array_equal(
        eer.convert_to_cop_non_modulating(35).get_COP(COP_PRIMARY, COP_SECONDARY), reference['cop_converted']
    )
    regular = eer.convert_to_regular_EER(5, 20, 4)
    assert np.array_equal(regular._data_, reference['regular_data'])
    assert np.array_equal(np.ravel(regular._coordinates_), reference['regular_coordinates'])


def test_quadratic_conversions_stay_quadratic():
    cop = _reference_cops(efficiency_model='quadratic')['cop_1']
    assert cop.convert_to_eer_non_modulating(7)._efficiency_model == 'quadratic'
    eer = _reference_eers(efficiency_model='quadratic')['eer_1']
    assert eer.convert_to_cop_non_modulating(35)._efficiency_model == 'quadratic'


@pytest.mark.parametrize('cls', [COPNonModulating, EERNonModulating])
@pytest.mark.parametrize('efficiency_model', ['auto', 'quadratic'])
def test_non_modulating_errors(cls, efficiency_model):
    tc, te, q, eff = _base_points()
    with pytest.raises(ValueError, match='equal lengths'):
        cls(tc, te, q, eff[:-1], efficiency_model=efficiency_model)
    with pytest.raises(ValueError, match='secondary side'):
        cls(tc, te, q, eff, delta_t_secondary=-1, efficiency_model=efficiency_model)
    with pytest.raises(ValueError, match='three different temperature lifts'):
        cls(np.full(6, 40.0), np.zeros(6), q, eff, efficiency_model=efficiency_model)
    with pytest.raises(ValueError, match='above the evaporator'):
        cls(tc, te + 40, q, eff, efficiency_model=efficiency_model)
    with pytest.raises(ValueError, match='larger than 0'):
        cls(tc, te, -q, eff, efficiency_model=efficiency_model)
    with pytest.raises(ValueError, match='larger than 0'):
        cls(tc, te, q, -eff, efficiency_model=efficiency_model)

    # list inputs for the secondary temperature and a wrong length for the seasonal efficiency
    efficiency = cls(tc, te, q, eff, efficiency_model=efficiency_model)
    if cls is COPNonModulating:
        assert np.allclose(
            efficiency.get_COP(np.zeros(2), [35.0, 45.0]), efficiency.get_COP(np.zeros(2), np.array([35.0, 45.0]))
        )
        with pytest.raises(ValueError, match='equal length'):
            efficiency.get_SCOP(np.ones(3), np.zeros(2))
    else:
        assert np.allclose(
            efficiency.get_EER(np.full(2, 35.0), [7.0, 12.0]),
            efficiency.get_EER(np.full(2, 35.0), np.array([7.0, 12.0])),
        )
        with pytest.raises(ValueError, match='equal length'):
            efficiency.get_SEER(np.ones(3), np.full(2, 35.0))


def test_carnot_errors():
    with pytest.raises(ValueError, match='higher than the evaporator'):
        _cop_carnot(np.array([40.0, 50.0]), np.array([30.0, 35.0]))
    with pytest.raises(ValueError, match='higher than the evaporator'):
        _eer_carnot(np.array([40.0, 50.0]), np.array([30.0, 35.0]))
    assert np.isclose(_cop_carnot(0.0, 35.0), 308.15 / 35)
    assert np.isclose(_eer_carnot(7.0, 35.0), 280.15 / 28)


def test_efficiency_model_argument():
    with pytest.raises(ValueError, match='efficiency model'):
        COPNonModulating(COND, EVA, DATA, DATA, efficiency_model='model_b')
    with pytest.raises(ValueError, match='efficiency model'):
        EERNonModulating(COND, EVA, DATA, DATA, efficiency_model='quadratic ')
    # the existing checks remain
    with pytest.raises(ValueError):
        COPNonModulating(np.array([10, 10, 10]), np.array([0, 1, 2]), np.array([5, 5, 5]), np.array([4, 4]))
    # auto uses model B when the data allows it
    assert _reference_cops()['cop_1']._efficiency_model == 'model B'
    assert _reference_eers()['eer_1']._efficiency_model == 'model B'
    assert _reference_cops()['cop_4']._efficiency_model == 'quadratic'


### validation: NIBE S1257PC
def test_nibe_modulating_all_points():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", HeatPumpDataWarning)
        cop = _nibe_modulating()
    assert not [w for w in caught if 'bound' in str(w.message)]

    # the model at the data powers
    errors = _model_b_errors(cop, NIBE_TE, NIBE_TC, NIBE_Q, NIBE_COP)
    assert _rmse(errors) <= 0.055
    assert np.max(np.abs(errors)) <= 0.13
    assert np.isclose(_rmse(errors), 0.0482, atol=5e-4)
    assert np.isclose(np.max(np.abs(errors)), 0.1169, atol=5e-4)
    assert np.allclose(cop._model_b_parameters, [0.103, 2.70, 0.875, -0.0049], rtol=0.05)
    # through get_COP, where the powers are limited to the capacity planes
    errors = cop.get_COP(NIBE_TE, NIBE_TC, NIBE_Q) / NIBE_COP - 1
    assert _rmse(errors) <= 0.055
    assert np.max(np.abs(errors)) <= 0.13


def test_nibe_modulating_is_clean():
    context = _no_data_warnings()
    try:
        _nibe_modulating()
    finally:
        context.__exit__(None, None, None)


def test_nibe_modulating_predicts_mid_load():
    cop = _nibe_modulating(NIBE_LEVEL != 1)
    mid = NIBE_LEVEL == 1
    errors = _model_b_errors(cop, NIBE_TE[mid], NIBE_TC[mid], NIBE_Q[mid], NIBE_COP[mid])
    assert _rmse(errors) <= 0.055
    assert np.max(np.abs(errors)) <= 0.08
    assert np.isclose(_rmse(errors), 0.0448, atol=5e-4)
    assert np.isclose(np.max(np.abs(errors)), 0.0650, atol=5e-4)
    # the mid points lie between the minimum and maximum capacity, so get_COP gives the same
    assert np.allclose(cop.get_COP(NIBE_TE[mid], NIBE_TC[mid], NIBE_Q[mid]) / NIBE_COP[mid] - 1, errors)


def test_nibe_non_modulating():
    cop = _nibe_non_modulating()
    quadratic = _nibe_non_modulating(efficiency_model='quadratic')
    assert cop._efficiency_model == 'model B'
    te, tc, q, data = NIBE_TE[NIBE_MAX], NIBE_TC[NIBE_MAX], NIBE_Q[NIBE_MAX], NIBE_COP[NIBE_MAX]
    rmse_b = _rmse(_model_b_errors(cop, te, tc, q, data))
    rmse_quadratic = _rmse(_quadratic_errors(quadratic, te, tc, data))
    assert rmse_b <= 0.02
    assert np.isclose(rmse_b, 0.0157, atol=5e-4)
    assert np.isclose(rmse_quadratic, 0.0220, atol=5e-4)
    assert rmse_b < rmse_quadratic


def test_nibe_cycling():
    cop = _nibe_modulating()
    for te, tc in ((-1.5, 32.5), (8.5, 42.5), (3, 47)):
        min_power = cop._get_min_power(te, tc)
        cr = 0.5
        expected = cop.get_COP(te, tc, min_power) * cr / (0.9 * cr + 1 - 0.9)
        assert cop.get_COP(te, tc, 0.5 * min_power) == expected
    assert np.isclose(cycling_efficiency(4.0, 1.0, 2.0, 0.9), 4.0 * 0.5 / 0.55, rtol=1e-15)


### validation: Kensa Evo K070
def test_kensa_all_points():
    with pytest.warns(HeatPumpDataWarning, match='bound'):
        cop = _kensa()
    quadratic = _kensa(efficiency_model='quadratic')
    assert cop._efficiency_model == 'model B'
    assert np.isclose(cop._model_b_parameters[2], 1.0)
    rmse_b = _rmse(_model_b_errors(cop, KENSA_TE, KENSA_TC, KENSA_Q, KENSA_COP))
    rmse_quadratic = _rmse(_quadratic_errors(quadratic, KENSA_TE, KENSA_TC, KENSA_COP))
    assert rmse_b <= 0.026
    assert np.isclose(rmse_b, 0.0221, atol=5e-4)
    assert np.isclose(rmse_quadratic, 0.0347, atol=5e-4)
    assert rmse_b < rmse_quadratic


def test_kensa_leave_one_inlet_out():
    errors_b, errors_quadratic = [], []
    for inlet in _KENSA:
        train, test = KENSA_INLET != inlet, KENSA_INLET == inlet
        cop = _kensa(train)
        quadratic = _kensa(train, efficiency_model='quadratic')
        errors_b.append(_model_b_errors(cop, KENSA_TE[test], KENSA_TC[test], KENSA_Q[test], KENSA_COP[test]))
        errors_quadratic.append(_quadratic_errors(quadratic, KENSA_TE[test], KENSA_TC[test], KENSA_COP[test]))
    rmse_b, rmse_quadratic = _rmse(np.concatenate(errors_b)), _rmse(np.concatenate(errors_quadratic))
    assert rmse_b <= 0.028
    assert np.isclose(rmse_b, 0.0235, atol=5e-4)
    assert np.isclose(rmse_quadratic, 0.0419, atol=5e-4)
    assert rmse_b < rmse_quadratic


def test_kensa_four_points():
    subset = np.isin(KENSA_INLET, [0, 10]) & np.isin(KENSA_FLOW, [35, 55])
    cop = _kensa(subset)
    quadratic = _kensa(subset, efficiency_model='quadratic')
    assert cop._efficiency_model == 'model B'
    rmse_b = _rmse(_model_b_errors(cop, KENSA_TE, KENSA_TC, KENSA_Q, KENSA_COP))
    rmse_quadratic = _rmse(_quadratic_errors(quadratic, KENSA_TE, KENSA_TC, KENSA_COP))
    assert rmse_b <= 0.033
    assert np.isclose(rmse_b, 0.0293, atol=5e-4)
    assert np.isclose(rmse_quadratic, 0.0359, atol=5e-4)
    assert rmse_b < rmse_quadratic


def test_kensa_three_points_falls_back():
    subset = (KENSA_INLET == 0) & np.isin(KENSA_FLOW, [35, 45, 55])
    with pytest.warns(HeatPumpDataWarning, match='less than 4 points'):
        cop = _kensa(subset)
    assert cop._efficiency_model == 'quadratic'
    assert cop.__export__() == {'type': 'Non-modulating COP', 'efficiency model': 'quadratic'}


### non-modulating classes with model B
def test_cop_non_modulating_model_b():
    cop = _nibe_non_modulating(default_condenser_temperature=40)
    params = cop._model_b_parameters
    # full capacity from the capacity plane
    capacity = capacity_plane(cop._capacity_max, 0.0, 40.0)
    assert np.isclose(cop._get_max_power(0, 40), capacity)
    assert isinstance(cop._get_max_power(0, 40), float)
    assert np.isclose(cop.get_COP(0, 40), model_b_cop(params, 0.0, 40.0, capacity))
    assert np.isclose(cop.get_COP(0), cop.get_COP(0, 40))
    # the power is not used
    assert cop.get_COP(0, 40, 1) == cop.get_COP(0, 40, 3)
    # minimum lift and condenser range are applied
    assert np.isclose(cop.get_COP(10, 25), cop.get_COP(10, 30))
    assert np.isclose(cop.get_COP(0, 70), cop.get_COP(0, 60))
    assert np.allclose(
        cop._get_max_power(np.array([0.0, 5.0]), np.array([30.0, 40.0])),
        capacity_plane(cop._capacity_max, np.array([0.0, 5.0]), np.array([30.0, 40.0])),
    )
    # time-dependent default secondary temperature
    secondary = np.array([35.0, 40.0, 45.0])
    cop_time = _nibe_non_modulating(default_condenser_temperature=secondary)
    assert np.allclose(cop_time.get_COP(np.zeros(3)), cop.get_COP(np.zeros(3), secondary))
    assert np.allclose(cop_time._get_max_power(np.zeros(3)), cop._get_max_power(np.zeros(3), secondary))
    # SCOP
    primary = np.array([0.0, 2, 4])
    load = np.array([1.0, 2, 3])
    expected = np.sum(load) / np.sum(load / cop.get_COP(primary, secondary))
    assert np.isclose(cop.get_SCOP(load, primary, secondary), expected)
    assert cop.__export__() == {'type': 'Non-modulating COP', 'efficiency model': 'model B'}


def test_eer_non_modulating_model_b():
    t_ground, t_building, power, eer_data = _nibe_cooling_data()
    eer = EERNonModulating(
        t_ground[NIBE_MAX], t_building[NIBE_MAX], power[NIBE_MAX], eer_data[NIBE_MAX], default_evaporator_temperature=7
    )
    assert eer._efficiency_model == 'model B'
    # the equivalent heating model is the model of the COP class
    cop = _nibe_non_modulating()
    assert np.allclose(eer._model_b_parameters, cop._model_b_parameters, rtol=1e-4)
    # full capacity: Q_c,max = Q_h,max - W(Q_h,max)
    power_heating = capacity_plane(eer._capacity_max, 7.0, 35.0)
    w = model_b_electrical_power(eer._model_b_parameters, 7.0, 35.0, power_heating)
    assert np.isclose(eer._get_max_power(35, 7), power_heating - w)
    assert isinstance(eer._get_max_power(35, 7), float)
    assert np.isclose(eer.get_EER(35, 7), (power_heating - w) / w)
    assert np.isclose(eer.get_EER(35), eer.get_EER(35, 7))
    assert eer.get_EER(35, 7, 1) == eer.get_EER(35, 7, 2)
    assert np.allclose(eer._get_max_power(np.array([30.0, 35.0]), np.array([7.0, 7.0])).shape, (2,))
    # time-dependent default secondary temperature
    secondary = np.array([7.0, 10.0, 12.0])
    eer_time = EERNonModulating(
        t_ground[NIBE_MAX],
        t_building[NIBE_MAX],
        power[NIBE_MAX],
        eer_data[NIBE_MAX],
        default_evaporator_temperature=secondary,
    )
    primary = np.array([30.0, 35.0, 40.0])
    assert np.allclose(eer_time.get_EER(primary), eer.get_EER(primary, secondary))
    assert np.allclose(eer_time._get_max_power(primary), eer._get_max_power(primary, secondary))
    load = np.array([1.0, 2.0])
    primary = np.array([30.0, 35.0])
    expected = np.sum(load) / np.sum(load / eer.get_EER(primary, np.array([7.0, 7.0])))
    assert np.isclose(eer.get_SEER(load, primary, np.array([7.0, 7.0])), expected)
    assert eer.__export__() == {'type': 'Non-modulating EER', 'efficiency model': 'model B'}


def test_non_modulating_model_b_delta_t_secondary():
    cop_average = _nibe_non_modulating()
    cop_outlet = COPNonModulating(
        NIBE_TC[NIBE_MAX] + 2.5,
        NIBE_TE[NIBE_MAX],
        NIBE_Q[NIBE_MAX],
        NIBE_COP[NIBE_MAX],
        min_condenser_temperature=22.5,
        max_condenser_temperature=62.5,
        delta_t_secondary=5,
    )
    assert np.allclose(cop_outlet._model_b_parameters, cop_average._model_b_parameters)
    primary = np.linspace(-5, 10, 7)
    secondary = np.linspace(30, 50, 7)
    assert np.allclose(cop_outlet.get_COP(primary, secondary + 2.5), cop_average.get_COP(primary, secondary))
    assert np.allclose(
        cop_outlet._get_max_power(primary, secondary + 2.5), cop_average._get_max_power(primary, secondary)
    )


@pytest.mark.parametrize('cls', [COPNonModulating, EERNonModulating])
def test_non_modulating_plot(cls, monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)
    model_b = cls(COND, EVA, DATA, DATA)
    assert model_b._efficiency_model == 'model B'
    model_b.plot_efficiency_curve()
    cls(COND, EVA, DATA, DATA, efficiency_model='quadratic').plot_efficiency_curve()
    plt.close('all')


### modulating classes
def test_cop_modulating_regimes():
    cop = _nibe_modulating(default_condenser_temperature=42.5)
    params = cop._model_b_parameters
    te, tc = 3.0, 42.5
    min_power, max_power = cop._get_min_power(te, tc), cop._get_max_power(te, tc)
    assert isinstance(min_power, float) and isinstance(max_power, float)
    assert np.isclose(min_power, capacity_plane(cop._capacity_min, te, tc))
    assert np.isclose(max_power, capacity_plane(cop._capacity_max, te, tc))
    load = (min_power + max_power) / 2
    # between minimum and maximum capacity
    assert np.isclose(cop.get_COP(te, tc, load), model_b_cop(params, te, tc, load))
    # above the maximum capacity and without load
    assert cop.get_COP(te, tc, 2 * max_power) == cop.get_COP(te, tc, max_power)
    assert cop.get_COP(te, tc) == cop.get_COP(te, tc, max_power)
    assert cop.get_COP(te) == cop.get_COP(te, tc)
    # no load: no cycling losses
    assert cop.get_COP(te, tc, 0) == cop.get_COP(te, tc, min_power)
    # arrays
    loads = np.array([0, 0.5 * min_power, load, 2 * max_power])
    result = cop.get_COP(np.full(4, te), np.full(4, tc), loads)
    assert result.shape == (4,)
    assert np.allclose(result, [cop.get_COP(te, tc, i) for i in loads])
    assert np.allclose(cop._get_max_power(np.array([0.0, 5.0]), 40), [cop._get_max_power(i, 40) for i in (0, 5)])
    # SCOP with the part-load COP
    primary = np.array([-1.5, 3.0, 8.5])
    loads = np.array([0.5, 3.0, 9.0])
    expected = np.sum(loads) / np.sum(loads / cop.get_COP(primary, np.full(3, tc), loads))
    assert np.isclose(cop.get_SCOP(loads, primary, np.full(3, tc)), expected)
    with pytest.raises(ValueError):
        cop.get_SCOP(loads, primary[:2])
    assert cop.__export__() == {'type': 'Modulating COP', 'efficiency model': 'model B'}


def test_cop_modulating_temperatures():
    cop = _nibe_modulating()
    # minimum lift and the condenser range
    assert cop.get_COP(10, 25, 3) == cop.get_COP(10, 30, 3)
    assert cop.get_COP(0, 70, 3) == cop.get_COP(0, 60, 3)
    # time-dependent default secondary temperature
    secondary = np.array([35.0, 40.0, 45.0])
    cop_time = _nibe_modulating(default_condenser_temperature=secondary)
    primary = np.array([0.0, 2.0, 4.0])
    assert np.allclose(cop_time.get_COP(primary, power=np.full(3, 3.0)), cop.get_COP(primary, secondary, 3.0))
    assert np.allclose(cop_time.get_COP(primary[1:], indices=slice(1, 3)), cop.get_COP(primary[1:], secondary[1:]))
    assert np.allclose(cop_time._get_max_power(primary), cop._get_max_power(primary, secondary))
    assert np.allclose(cop_time._get_min_power(primary), cop._get_min_power(primary, secondary))
    # delta T over the condenser: outlet temperatures
    cop_outlet = COPModulating(
        NIBE_TC + 2.5,
        NIBE_TE,
        NIBE_Q,
        NIBE_COP,
        min_condenser_temperature=22.5,
        max_condenser_temperature=62.5,
        delta_t_secondary=5,
    )
    assert np.allclose(cop_outlet._model_b_parameters, cop._model_b_parameters)
    assert np.isclose(cop_outlet.get_COP(0, 42.5, 3), cop.get_COP(0, 40, 3))
    assert np.isclose(cop_outlet._get_max_power(0, 42.5), cop._get_max_power(0, 40))
    cop_list = _nibe_modulating(default_condenser_temperature=[35.0, 40.0, 45.0])
    assert np.allclose(cop_list.get_COP(primary), cop.get_COP(primary, secondary))
    # a list of secondary temperatures
    assert np.allclose(cop.get_COP(primary, list(secondary), 3.0), cop.get_COP(primary, secondary, 3.0))


def test_eer_modulating():
    t_ground, t_building, power, eer_data = _nibe_cooling_data()
    eer = EERModulating(t_ground, t_building, power, eer_data, default_evaporator_temperature=7)
    params = eer._model_b_parameters
    tg, tb = 35.0, 7.0
    min_power, max_power = eer._get_min_power(tg, tb), eer._get_max_power(tg, tb)
    assert isinstance(min_power, float) and isinstance(max_power, float)
    assert 0 < min_power < max_power
    load = (min_power + max_power) / 2
    assert np.isclose(eer.get_EER(tg, tb, load), model_b_eer(params, tb, tg, load))
    assert eer.get_EER(tg, tb, 2 * max_power) == eer.get_EER(tg, tb, max_power)
    assert eer.get_EER(tg, tb) == eer.get_EER(tg, tb, max_power)
    assert eer.get_EER(tg) == eer.get_EER(tg, tb)
    assert eer.get_EER(tg, tb, 0) == eer.get_EER(tg, tb, min_power)
    cr = 0.4
    assert np.isclose(
        eer.get_EER(tg, tb, cr * min_power), eer.get_EER(tg, tb, min_power) * cr / (0.9 * cr + 1 - 0.9), rtol=1e-12
    )
    # the minimum lift and the condenser range
    assert eer.get_EER(20, 7, 2) == eer.get_EER(27, 7, 2)
    assert eer.get_EER(80, 7, 2) == eer.get_EER(60, 7, 2)
    # arrays and time-dependent default secondary temperature
    secondary = np.array([7.0, 10.0, 12.0])
    eer_time = EERModulating(t_ground, t_building, power, eer_data, default_evaporator_temperature=secondary)
    primary = np.array([30.0, 35.0, 40.0])
    assert np.allclose(eer_time.get_EER(primary, power=np.full(3, 2.0)), eer.get_EER(primary, secondary, 2.0))
    assert np.allclose(eer_time._get_max_power(primary), eer._get_max_power(primary, secondary))
    assert np.allclose(eer_time._get_min_power(primary), eer._get_min_power(primary, secondary))
    # delta T over the evaporator: outlet temperatures
    eer_outlet = EERModulating(t_ground, t_building - 1.5, power, eer_data, delta_t_secondary=3)
    assert np.allclose(eer_outlet._model_b_parameters, params)
    assert np.isclose(eer_outlet.get_EER(35, 5.5, 2), eer.get_EER(35, 7, 2))
    assert np.isclose(eer_outlet._get_max_power(35, [5.5]), eer._get_max_power(35, [7.0]))
    # SEER
    loads = np.array([0.5, 2.0, 9.0])
    expected = np.sum(loads) / np.sum(loads / eer.get_EER(primary, secondary, loads))
    assert np.isclose(eer.get_SEER(loads, primary, secondary), expected)
    with pytest.raises(ValueError):
        eer.get_SEER(loads, primary[:2])
    assert eer.__export__() == {'type': 'Modulating EER', 'efficiency model': 'model B'}


@pytest.mark.parametrize('kind', ['cop', 'eer'])
def test_modulating_plot(kind, monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)
    if kind == 'cop':
        _nibe_modulating().plot_efficiency_curve()
    else:
        EERModulating(*_nibe_cooling_data()).plot_efficiency_curve()
    plt.close('all')


def test_modulating_errors():
    te, tc, q, cop = NIBE_TE, NIBE_TC, NIBE_Q, NIBE_COP
    t_ground, t_building, power, eer = _nibe_cooling_data()
    for cls, args in ((COPModulating, (tc, te, q, cop)), (EERModulating, (t_ground, t_building, power, eer))):
        with pytest.raises(ValueError, match='equal lengths'):
            cls(args[0], args[1], args[2], args[3][:-1])
        with pytest.raises(ValueError, match='secondary side'):
            cls(*args, delta_t_secondary=-1)
        with pytest.raises(ValueError, match='cd'):
            cls(*args, cd=0)
        with pytest.raises(ValueError, match='cd'):
            cls(*args, cd=1.1)
        with pytest.raises(ValueError, match='4 data points'):
            cls(args[0][:3], args[1][:3], args[2][:3], args[3][:3])
        with pytest.raises(ValueError, match='three different'):
            cls(np.full(6, 40.0), np.full(6, 0.0), args[2][:6], args[3][:6])
        with pytest.raises(ValueError, match='above the evaporator'):
            cls(args[0], args[1] + 40, *args[2:])
        with pytest.raises(ValueError, match='larger than 0'):
            cls(args[0], args[1], -args[2], args[3])
        # one power per temperature pair
        with pytest.raises(ValueError, match='two different powers'):
            cls(args[0][NIBE_MAX], args[1][NIBE_MAX], args[2][NIBE_MAX], args[3][NIBE_MAX])
    with pytest.raises(ValueError, match='condenser temperatures'):
        # one condenser temperature, three evaporator temperatures with two load levels
        COPModulating(
            np.full(6, 35.0),
            np.repeat([0.0, 4.0, 8.0], 2),
            np.array([2.0, 5.0, 2.3, 5.6, 2.6, 6.2]),
            np.array([4.4, 4.0, 4.9, 4.5, 5.5, 5.0]),
        )
    with pytest.raises(ValueError, match='evaporator temperatures'):
        single = t_building == -1.5
        EERModulating(t_ground[single], t_building[single], power[single], eer[single])
    # cd = 1 is allowed
    COPModulating(tc, te, q, cop, cd=1)


### conversions
def test_energy_balance_conversion():
    with pytest.warns(HeatPumpDataWarning, match='upper bound'):
        eer = _nibe_modulating().convert_to_eer_modulating(7)
    cop = _nibe_modulating()
    t_ground, t_building = 35.0, 7.0
    for fraction in (0.0, 0.3, 0.7, 1.0):
        q_c = eer._get_min_power(t_ground, t_building) + fraction * (
            eer._get_max_power(t_ground, t_building) - eer._get_min_power(t_ground, t_building)
        )
        value = eer.get_EER(t_ground, t_building, q_c)
        q_h = q_c * (1 + 1 / value)
        assert np.isclose(value, cop.get_COP(t_building, t_ground, q_h) - 1, rtol=1e-9)

    # non-modulating: at full capacity
    with pytest.warns(HeatPumpDataWarning, match='upper bound'):
        eer = _nibe_non_modulating().convert_to_eer_non_modulating(7)
    cop = _nibe_non_modulating()
    value = eer.get_EER(t_ground, t_building)
    q_c = eer._get_max_power(t_ground, t_building)
    assert np.isclose(value, cop.get_COP(t_building, t_ground) - 1, rtol=1e-9)
    assert np.isclose(q_c * (1 + 1 / value), cop._get_max_power(t_building, t_ground), rtol=1e-9)
    assert eer._efficiency_model == 'model B'
    # the converted data is the cooling data of the same cycle
    assert np.allclose(cooling_to_heating(eer._power, eer._efficiency)[0], cop._power)


def test_round_trip_non_modulating():
    cop = _nibe_non_modulating(default_condenser_temperature=40, delta_t_secondary=5)
    back = cop.convert_to_eer_non_modulating(7, 3).convert_to_cop_non_modulating(40, 5)
    assert np.array_equal(back._model_b_parameters, cop._model_b_parameters)
    assert np.array_equal(back._capacity_max, cop._capacity_max)
    primary = np.linspace(-5, 10, 11)
    assert np.allclose(back.get_COP(primary), cop.get_COP(primary), rtol=1e-12)
    assert np.allclose(back._get_max_power(primary), cop._get_max_power(primary), rtol=1e-12)

    t_ground, t_building, power, eer_data = _nibe_cooling_data()
    eer = EERNonModulating(
        t_ground[NIBE_MAX], t_building[NIBE_MAX] - 1.5, power[NIBE_MAX], eer_data[NIBE_MAX], delta_t_secondary=3
    )
    back = eer.convert_to_cop_non_modulating(35, 5).convert_to_eer_non_modulating(eer._secondary_temp, 3)
    assert np.array_equal(back._model_b_parameters, eer._model_b_parameters)
    primary = np.linspace(25, 50, 11)
    assert np.allclose(back.get_EER(primary), eer.get_EER(primary), rtol=1e-12)
    assert np.allclose(back._get_max_power(primary), eer._get_max_power(primary), rtol=1e-12)


def test_round_trip_modulating():
    cop = _nibe_modulating(default_condenser_temperature=40, delta_t_secondary=5, cd=0.8)
    back = cop.convert_to_eer_modulating(7, 3).convert_to_cop_modulating(40, 5)
    assert np.array_equal(back._model_b_parameters, cop._model_b_parameters)
    assert np.array_equal(back._capacity_min, cop._capacity_min)
    assert np.array_equal(back._capacity_max, cop._capacity_max)
    assert back._cd == 0.8
    primary = np.linspace(-5, 10, 11)
    loads = np.linspace(0, 8, 11)
    assert np.allclose(back.get_COP(primary, power=loads), cop.get_COP(primary, power=loads), rtol=1e-12)

    t_ground, t_building, power, eer_data = _nibe_cooling_data()
    eer = EERModulating(t_ground, t_building, power, eer_data, default_evaporator_temperature=7)
    back = eer.convert_to_cop_modulating().convert_to_eer_modulating(7)
    assert np.array_equal(back._model_b_parameters, eer._model_b_parameters)
    primary = np.linspace(25, 50, 11)
    assert np.allclose(back.get_EER(primary, power=loads), eer.get_EER(primary, power=loads), rtol=1e-12)


def _check_regular_cop(source, regular):
    assert isinstance(regular, COP)
    coordinates = np.asarray(regular._coordinates_)
    expected = source.get_COP(coordinates[:, 0], coordinates[:, 1], coordinates[:, 2])
    assert np.allclose(regular._data_, expected, rtol=1e-6)
    assert np.allclose(regular.get_COP(coordinates[:, 0], coordinates[:, 1], coordinates[:, 2]), expected, rtol=1e-6)


def _check_regular_eer(source, regular):
    assert isinstance(regular, EER)
    coordinates = np.asarray(regular._coordinates_)
    expected = source.get_EER(coordinates[:, 0], coordinates[:, 1], coordinates[:, 2])
    assert np.allclose(regular._data_, expected, rtol=1e-6)
    assert np.allclose(regular.get_EER(coordinates[:, 0], coordinates[:, 1], coordinates[:, 2]), expected, rtol=1e-6)


@pytest.mark.parametrize('efficiency_model', ['auto', 'quadratic'])
def test_regular_non_modulating(efficiency_model):
    cop = _nibe_non_modulating(default_condenser_temperature=40, efficiency_model=efficiency_model)
    _check_regular_cop(cop, cop.convert_to_regular_COP(-5, 15, 5))
    _check_regular_eer(cop.convert_to_eer_non_modulating(7), cop.convert_to_regular_EER(5, 20, 5, 7))

    t_ground, t_building, power, eer_data = _nibe_cooling_data()
    eer = EERNonModulating(
        t_ground[NIBE_MAX],
        t_building[NIBE_MAX],
        power[NIBE_MAX],
        eer_data[NIBE_MAX],
        default_evaporator_temperature=7,
        efficiency_model=efficiency_model,
    )
    _check_regular_eer(eer, eer.convert_to_regular_EER(5, 20, 5))
    _check_regular_cop(eer.convert_to_cop_non_modulating(40), eer.convert_to_regular_COP(-5, 15, 5, 40))


def test_regular_modulating():
    cop = _nibe_modulating(default_condenser_temperature=40)
    regular = cop.convert_to_regular_COP(-5, 15, 4, 3)
    assert len(regular._data_) == 4 * 4 * 3
    _check_regular_cop(cop, regular)
    _check_regular_eer(cop.convert_to_eer_modulating(7), cop.convert_to_regular_EER(5, 20, 4, 3, 7))

    eer = EERModulating(*_nibe_cooling_data(), default_evaporator_temperature=7)
    regular = eer.convert_to_regular_EER(5, 20, 4, 3)
    assert len(regular._data_) == 4 * 4 * 3
    _check_regular_eer(eer, regular)
    _check_regular_cop(eer.convert_to_cop_modulating(40), eer.convert_to_regular_COP(-5, 15, 4, 3, 40))


### warnings
def _base_points():
    """6 heating points at 2 evaporator temperatures that do not raise any data warning."""
    return (
        NIBE_TC[NIBE_MAX].copy(),
        NIBE_TE[NIBE_MAX].copy(),
        NIBE_Q[NIBE_MAX].copy(),
        NIBE_COP[NIBE_MAX].copy(),
    )


@pytest.mark.parametrize('cls', [COPNonModulating, EERNonModulating])
def test_warning_duplicate_points(cls):
    tc, te, q, eff = _base_points()
    tc, te, q, eff = np.append(tc, tc[0]), np.append(te, te[0]), np.append(q, q[0]), np.append(eff, eff[0] * 1.02)
    with pytest.warns(HeatPumpDataWarning, match='more than once'):
        cls(tc, te, q, eff)


def test_warning_duplicate_points_modulating():
    with pytest.warns(HeatPumpDataWarning, match='temperature and power point more than once'):
        COPModulating(
            np.append(NIBE_TC, NIBE_TC[0]),
            np.append(NIBE_TE, NIBE_TE[0]),
            np.append(NIBE_Q, NIBE_Q[0]),
            np.append(NIBE_COP, NIBE_COP[0] * 1.02),
        )


@pytest.mark.parametrize('cls', [COPNonModulating, EERNonModulating])
def test_warning_carnot(cls):
    tc, te, q, eff = _base_points()
    eff[0] = 40
    with pytest.warns(HeatPumpDataWarning, match='Carnot'):
        cls(tc, te, q, eff)


@pytest.mark.parametrize('cls', [COPNonModulating, EERNonModulating, COPModulating, EERModulating])
def test_warning_trends(cls):
    if cls in (COPModulating, EERModulating):
        tc, te, q, eff = NIBE_TC.copy(), NIBE_TE.copy(), NIBE_Q.copy(), NIBE_COP.copy()
        rises, falls = (NIBE_TE == -1.5) & (NIBE_TC == 42.5), (NIBE_TE == 8.5) & (NIBE_TC == 32.5)
        level = r' \(and load level\)'
    else:
        tc, te, q, eff = _base_points()
        rises, falls = (te == -1.5) & (tc == 42.5), (te == 8.5) & (tc == 32.5)
        level = ''
    eff_rises = eff.copy()
    eff_rises[rises] *= 1.5  # higher than at the lower condenser temperature
    with pytest.warns(HeatPumpDataWarning, match=f'constant evaporator temperature{level}, the .* rises with the'):
        cls(tc, te, q, eff_rises)
    eff_falls = eff.copy()
    eff_falls[falls] *= 0.6  # lower than at the lower evaporator temperature
    with pytest.warns(HeatPumpDataWarning, match=f'constant condenser temperature{level}, the .* falls with the'):
        cls(tc, te, q, eff_falls)


@pytest.mark.parametrize('cls', [COPNonModulating, EERNonModulating])
def test_warning_single_evaporator_temperature(cls):
    tc, te, q, eff = _base_points()
    single = te == -1.5
    with pytest.warns(HeatPumpDataWarning, match='only one evaporator temperature'):
        with pytest.warns(HeatPumpDataWarning, match='quadratic model is used'):
            efficiency = cls(tc[single], te[single], q[single], eff[single])
    assert efficiency._efficiency_model == 'quadratic'


def test_warning_single_evaporator_temperature_modulating():
    single = NIBE_TE == -1.5
    with pytest.warns(HeatPumpDataWarning, match='only one evaporator temperature'):
        COPModulating(NIBE_TC[single], NIBE_TE[single], NIBE_Q[single], NIBE_COP[single])
    # the EERModulating class needs two evaporator temperatures, so it raises an error instead (test_modulating_errors)


def test_warning_fallback():
    with pytest.warns(HeatPumpDataWarning, match=r'less than 4 points \(3\)'):
        COPNonModulating(
            np.array([35.0, 45, 55]), np.array([0.0, 0, 5]), np.array([8.0, 7, 6]), np.array([4.0, 3, 2.5])
        )
    with pytest.warns(HeatPumpDataWarning, match='only one evaporator temperature, the quadratic'):
        warn_quadratic_fallback(5, 1)
    # no fallback warning for the quadratic model
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", HeatPumpDataWarning)
        COPNonModulating(*_base_points(), efficiency_model='quadratic')
    assert not [w for w in caught if 'quadratic model is used' in str(w.message)]


def test_warning_fit_quality():
    tc, te, q, eff = _base_points()
    eff[3] *= 0.7
    with pytest.warns(HeatPumpDataWarning, match='does not fit the data well'):
        COPNonModulating(tc, te, q, eff)


@pytest.mark.parametrize('cls', [COPNonModulating, EERNonModulating])
def test_warning_capacity_plane(cls):
    tc, te, q, eff = _base_points()
    # a capacity that strongly depends on the evaporator temperature becomes negative at T_e - 5 K
    q = np.where(te < 0, 0.3, 9.0)
    with pytest.warns(HeatPumpDataWarning, match='zero or negative'):
        cls(tc, te, q, eff)


def test_warning_model_b_range():
    eva, cond = np.array([0.0, 5.0]), np.array([35.0, 45.0])
    with pytest.warns(HeatPumpDataWarning, match='outside 0 and 1'):
        check_model_b_range(np.array([0.1, 1.0, 1.2, 0.0]), [np.array([5.0, 0, 0])], eva, cond)
    with pytest.warns(HeatPumpDataWarning, match='outside 0 and 1'):
        check_model_b_range(np.array([0.1, 1.0, 0.5, -0.05]), [np.array([5.0, 0, 0])], eva, cond)
    context = _no_data_warnings()
    try:
        check_model_b_range(np.array([0.1, 1.0, 0.6, 0.0]), [np.array([5.0, 0, 0])], eva, cond)
    finally:
        context.__exit__(None, None, None)


def test_warning_quadratic_range():
    with pytest.warns(HeatPumpDataWarning, match='quadratic efficiency model'):
        check_quadratic_range(np.poly1d([0.01, 0, 0]), 20, 40)
    with pytest.warns(HeatPumpDataWarning, match='quadratic efficiency model'):
        check_quadratic_range(np.poly1d([-0.01, 0.5]), 20, 60)
    # through the class: the quadratic model of the existing test data is negative for large lifts
    with pytest.warns(HeatPumpDataWarning, match='quadratic efficiency model'):
        COPNonModulating(COND, EVA, DATA, DATA, max_condenser_temperature=200, efficiency_model='quadratic')
    context = _no_data_warnings()
    try:
        check_quadratic_range(np.poly1d([0.5]), 20, 40)
    finally:
        context.__exit__(None, None, None)


def test_warning_converted_eer():
    with pytest.warns(HeatPumpDataWarning, match='upper bound'):
        _nibe_non_modulating().convert_to_regular_EER(5, 20, 3)
    with pytest.warns(HeatPumpDataWarning, match='upper bound'):
        _nibe_modulating().convert_to_eer_modulating()
    # no warning for the quadratic model or for EER -> COP
    context = _no_data_warnings()
    try:
        _reference_cops(efficiency_model='quadratic')['cop_1'].convert_to_eer_non_modulating(7)
        EERModulating(*_nibe_cooling_data()).convert_to_cop_modulating()
    finally:
        context.__exit__(None, None, None)


def test_warning_single_power_pairs():
    with pytest.warns(HeatPumpDataWarning, match='single power'):
        COPModulating(
            np.append(NIBE_TC, 42.5), np.append(NIBE_TE, 3.5), np.append(NIBE_Q, 4.0), np.append(NIBE_COP, 3.8)
        )


def test_warning_modulation():
    # minimum capacity rises faster with the evaporator temperature than the maximum capacity
    te = np.repeat([0.0, 8.0], 4)
    tc = np.tile([35.0, 35.0, 45.0, 45.0], 2)
    q = np.array([1.0, 5.0, 1.0, 5.0, 5.0, 5.8, 5.0, 5.8])
    cop = np.array([4.5, 4.0, 3.6, 3.2, 5.6, 5.0, 4.4, 4.0])
    with pytest.warns(HeatPumpDataWarning, match='not below its maximum capacity'):
        COPModulating(tc, te, q, cop)
    # hardly any modulation
    q = np.array([4.5, 5.0, 4.5, 5.0, 5.5, 6.0, 5.5, 6.0])
    with pytest.warns(HeatPumpDataWarning, match='hardly modulates'):
        COPModulating(tc, te, q, cop)


### helper functions of model B
def test_capacity_plane_fallbacks():
    q = np.array([5.0, 6.0, 7.0])
    # both temperatures
    assert np.allclose(
        fit_capacity_plane(np.array([0.0, 5, 0]), np.array([35.0, 35, 45]), q), [5 - 0 * 0.2 + 1 * 0 - 7, 0.2, 0.2]
    )
    # one evaporator temperature
    plane = fit_capacity_plane(np.zeros(3), np.array([35.0, 40, 45]), q)
    assert plane[1] == 0 and np.isclose(plane[2], 0.2)
    # one condenser temperature
    plane = fit_capacity_plane(np.array([0.0, 5, 10]), np.full(3, 35.0), q)
    assert plane[2] == 0 and np.isclose(plane[1], 0.2)
    # collinear temperatures: only the evaporator temperature is used
    plane = fit_capacity_plane(np.array([0.0, 5, 10]), np.array([35.0, 40, 45]), q)
    assert plane[2] == 0 and np.isclose(plane[1], 0.2)
    # a single point
    assert np.allclose(fit_capacity_plane(np.zeros(1), np.full(1, 35.0), np.array([4.0])), [4, 0, 0])


def test_heating_cooling_helpers():
    q_h, cop = np.array([5.0, 8.0]), np.array([4.0, 2.5])
    q_c, eer = heating_to_cooling(q_h, cop)
    assert np.allclose(q_c, [3.75, 4.8]) and np.allclose(eer, [3.0, 1.5])
    assert np.allclose(cooling_to_heating(q_c, eer), (q_h, cop))
    params = np.array([0.1, 1.0, 0.7, -0.002])
    q_h = model_b_heating_power_for_cooling(params, 7.0, 35.0, 4.0)
    assert np.isclose(q_h, 4.0 + model_b_electrical_power(params, 7.0, 35.0, q_h), rtol=1e-12)
    # with one iteration, the fixed point is not reached yet
    q_h_1 = model_b_heating_power_for_cooling(params, 7.0, 35.0, 4.0, max_iterations=1)
    assert not np.isclose(q_h_1, q_h, rtol=1e-12)
    levels = load_levels_per_pair(np.array([0.0, 0, 5]), np.array([35.0, 35, 35]), np.array([1.0, 2.0, 3.0]))
    assert np.allclose(levels[2], [1.0]) and np.allclose(levels[3], [2.0]) and levels[4]


### integration in GHEtool
def test_borefield_with_modulating_heat_pump():
    load = HourlyBuildingLoad(
        efficiency_heating=_nibe_modulating(default_condenser_temperature=35),
        efficiency_cooling=EERModulating(*_nibe_cooling_data(), default_evaporator_temperature=15),
        efficiency_dhw=_nibe_modulating(default_condenser_temperature=50),
        dhw=2400,
    )
    load.load_hourly_profile(
        FOLDER.joinpath('Examples/hourly_load_temperature_corrected.csv'), col_heating=0, col_cooling=1
    )
    load.simulation_period = 2
    load._limit_to_max_heat_pump_power = True
    borefield = Borefield(load=load)
    borefield.set_max_fluid_temperature(25)
    borefield.fluid_data = TemperatureDependentFluidData('MPG', 25, mass_percentage=False)
    borefield.pipe_data = DoubleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    borefield.flow_data = ConstantDeltaTFlowRate(
        delta_temp_injection=3, delta_temp_extraction=3, min_flow_percentage=30
    )
    borefield.ground_data = GroundFluxTemperature(2, 9.6, 2.4e6, 0.07)
    borefield.create_rectangular_borefield(2, 2, 6, 6, 100, 0.7, 0.075)
    borefield.calculate_temperatures(hourly=True)
    assert 3 < borefield.load.SCOP_heating < 6
    assert 2 < borefield.load.SEER < 10
    assert np.all(np.isfinite(borefield.results.Tf))
