"""
This document contains an example on the use of a time-dependent supply temperature for a non-modulating heat pump.
In heating, the condenser temperature follows a heating curve (a higher supply temperature when it is colder outside).
In active cooling, the evaporator temperature follows a cooling curve (a lower supply temperature when it is warmer
outside). Both are compared with a design for a constant supply temperature, equal to the one at design conditions.
It can be seen that the heating curve leads to a higher SCOP and hence a larger heat extraction from the ground and
a longer borefield.
"""

import numpy as np
import pandas as pd

from GHEtool import *
from typing import Tuple

# heat pump data: condenser temperature, evaporator temperature, heating power and COP
temp_cond = np.array([35, 45, 55, 60, 65] * 6)
temp_eva = np.repeat([0, 2, 4, 6, 8, 10], 5)
cop_data = np.array(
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
power = cop_data * 2  # kW


def heating_curve(outside_temperature: np.ndarray, point_1: tuple, point_2: tuple) -> np.ndarray:
    """
    Calculate the supply temperature from the outside temperature using a curve defined by two points
    (outside temperature, supply temperature). Between the two points the supply temperature is linearly interpolated.
    Outside this range it is capped at the supply temperature of the nearest point.

    Parameters
    ----------
    outside_temperature : np.ndarray
        Hourly outside temperatures [°C]
    point_1 : tuple
        (outside temperature, supply temperature) [°C]
    point_2 : tuple
        (outside temperature, supply temperature) [°C]

    Returns
    -------
    np.ndarray
        Hourly supply temperatures [°C]

    Raises
    ------
    ValueError
        If both points have the same outside temperature.
    """
    if point_1[0] == point_2[0]:
        raise ValueError("Both points must have a different outside temperature.")

    # np.interp needs increasing x-values, so sort the points on outside temperature
    (x_low, y_low), (x_high, y_high) = sorted([point_1, point_2])
    return np.interp(np.asarray(outside_temperature, dtype=float), [x_low, x_high], [y_low, y_high])


def time_dependent_supply_temperature() -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """
    Size a borefield for a building with a non-modulating heat pump, both with a constant supply temperature and with
    a supply temperature that depends on the outside temperature.

    Returns
    -------
    (length, SCOP, SEER) for the constant supply temperature, (length, SCOP, SEER) for the heating/cooling curve
    """
    # outside temperature from a weather file (dry bulb temperature)
    weather = pd.read_csv(FOLDER.joinpath('Examples/BEL_Brussels.064510_IWEC.epw'), sep=",", header=None, skiprows=8)
    outside_temperature = weather.iloc[:, 6].to_numpy(dtype=float)

    # heating curve: 35°C at 15°C outside, 50°C at -8°C outside
    supply_temperature_heating = heating_curve(outside_temperature, (15, 35), (-8, 50))
    # cooling curve: 18°C at 20°C outside, 12°C at 30°C outside
    supply_temperature_cooling = heating_curve(outside_temperature, (20, 18), (30, 12))

    results = []
    for heating, cooling in ((50, 12), (supply_temperature_heating, supply_temperature_cooling)):
        # A time-dependent supply temperature can be given for a single year (it is then repeated) or for the whole
        # simulation period. It only works with an hourly simulation (L4 sizing).
        cop = COPNonModulating(
            temp_cond,
            temp_eva,
            power,
            cop_data,
            min_condenser_temperature=25,
            max_condenser_temperature=55,
            default_condenser_temperature=heating,
        )
        eer = cop.convert_to_eer_non_modulating(default_evaporator_temperature=cooling)

        load = HourlyBuildingLoad(efficiency_heating=cop, efficiency_cooling=eer)
        load.load_hourly_profile(
            FOLDER.joinpath('Examples/hourly_load_temperature_corrected.csv'), col_heating=0, col_cooling=1
        )
        load.simulation_period = 20

        borefield = Borefield()
        borefield.set_max_fluid_temperature(25)  # active cooling with the heat pump
        borefield.load = load
        borefield.fluid_data = TemperatureDependentFluidData('MPG', 25, mass_percentage=False)
        borefield.pipe_data = DoubleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
        borefield.flow_data = ConstantDeltaTFlowRate(
            delta_temp_injection=3, delta_temp_extraction=3, min_flow_percentage=30
        )
        borefield.ground_data = GroundFluxTemperature(2, 9.6, 2.4e6, 0.07)
        borefield.create_rectangular_borefield(1, 1, 6, 6, 100, 0.7, 0.075)

        length = borefield.size_L4()
        results.append((length, borefield.load.SCOP_heating, borefield.load.SEER))

    for name, (length, scop, seer) in zip(('a constant supply temperature', 'a heating and cooling curve'), results):
        print(
            f'With {name}, the required borehole length is {length:.2f}m. The SCOP is {scop:.2f} '
            f'and the SEER is {seer:.2f}.'
        )
    return results[0], results[1]


if __name__ == "__main__":  # pragma: no cover
    time_dependent_supply_temperature()
