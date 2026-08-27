"""
This file contains the reasoning behind the sizing method when the field is limited by injection (i.e. cooling)
and there is a non-constant ground temperature. This is based on the assumption that the difference between the
maximum peak temperature in injection and the average, undistrubed ground temperature scales like 1/borehole length.

This can be understood since the main contributor to the peak temperature is the peak load, which, in the sizing,
is expressed as a load per meter (W/m), so it scales like 1/borehole length.
"""
import copy

from GHEtool import *
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import curve_fit


def validate():
    ground_data = GroundFluxTemperature(3, 10)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    pipe_data = DoubleUTube(1, 0.015, 0.02, 0.4, 0.05)
    borefield = Borefield()
    borefield.create_rectangular_borefield(5, 4, 6, 6, 110, 4, 0.075)
    borefield.ground_data = ground_data
    borefield.fluid_data = fluid_data
    borefield.flow_data = flow_data
    borefield.pipe_data = pipe_data
    borefield.calculation_setup(use_constant_Rb=False)
    borefield.set_max_fluid_temperature(17)
    borefield.set_min_fluid_temperature(3)
    hourly_load = HourlyGeothermalLoad()
    hourly_load.load_hourly_profile(FOLDER.joinpath("test\methods\hourly_data\\auditorium.csv"), header=True,
                                    separator=";",
                                    col_injection=0, col_extraction=1)
    borefield.load = hourly_load
    borefield.load.simulation_period = 1

    borefield_ct = copy.deepcopy(borefield)
    borefield_ct.ground_data = GroundConstantTemperature(3, ground_data.calculate_Tg(20))

    # initiate lists
    Tg_list = []
    Tg_list_ct = []
    max_Tf_list_const = []
    max_Tf_list_gradient = []
    length_list = range(20, 450, 20)

    # graph Rb*
    # rb = []
    # for length in range(20, 1000, 20):
    #     rb.append(borefield.borehole.get_Rb(length, 0, 0.075, 2))
    # plt.figure()
    # plt.plot(range(20, 1000, 20), rb)
    # plt.plot(range(20, 1000, 20), borefield.load.max_peak_injection / np.array(range(20, 1000, 20)))
    # plt.plot(range(20, 1000, 20), borefield.load.max_peak_injection / np.array(range(20, 1000, 20) * np.array(rb)))
    # plt.show()

    def fluid_temp(borefield, length, power: float):
        print(borefield.borehole.get_Rb(length, 0, 0.075, 2), power / 2 / 2 / np.pi * 1000 / 20 / length)
        return borefield.borehole.get_Rb(length, 0, 0.075, 2) * power / 2 / 2 / np.pi * 1000 / 20 / length

    for length in length_list:
        print(f'The current borehole length is {length} m.')
        borefield.calculate_temperatures(length)
        borefield_ct.calculate_temperatures(length)
        Tg_list.append(
            borefield.ground_data.calculate_Tg(length + borefield.D, borefield.D))  # assume vertical boreholes
        Tg_list_ct.append(ground_data.calculate_Tg(20))
        max_Tf_list_gradient.append(np.max(borefield.results.peak_injection))
        max_Tf_list_const.append(np.max(borefield_ct.results.peak_injection))

    def f(x, a, b):
        return a / x + b

    # determine temperature difference between peak cooling temperature and ground temperature
    diff = np.array(max_Tf_list_gradient) - np.array(Tg_list)

    # fit to curve
    popt, pcov = curve_fit(f, length_list, diff)

    plt.figure()
    plt.plot(length_list, Tg_list, label='Ground')
    plt.plot(length_list, max_Tf_list_const, label='Fluid')
    plt.plot(length_list, max_Tf_list_gradient, label='Combined effect')
    plt.xlabel('Borehole depth [m]')
    plt.ylabel('Temperature [deg C]')
    plt.title('Ground temperature gradient (variable Rb*)')
    plt.legend()

    plt.figure()
    plt.plot(length_list, Tg_list_ct, label='Ground')
    plt.plot(length_list, max_Tf_list_const, label='Fluid')
    # plt.plot(length_list, max_Tf_list_const, label='Combined effect')
    plt.xlabel('Borehole depth [m]')
    plt.ylabel('Temperature [deg C]')
    plt.title('Constant ground temperature (variable Rb*)')
    plt.legend()
    # plt.show()

    plt.figure()
    plt.plot(length_list, diff, label='Actual calculated difference')
    plt.plot(length_list, f(np.array(length_list), *popt), label='Fitted difference')
    plt.xlabel('Borehole length [m]')
    plt.ylabel('Temperature difference [deg C]')
    plt.title(
        'Temperature difference between maximum peak cooling fluid\ntemperature and undistrubed ground temperature')
    plt.legend()
    plt.show()


if __name__ == "__main__":  # pragma: no cover
    validate()
