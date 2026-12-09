"""
This file contains all the main functionalities of GHEtool being:
    * sizing of the borefield
    * sizing of the borefield for a specific quadrant
    * plotting the temperature evolution
    * plotting the temperature evolution for a specific depth
    * printing the array of the temperature
"""

import numpy as np

# import all the relevant functions
from GHEtool import (
    Borefield,
    ConstantFlowRate,
    ConstantFluidData,
    DoubleUTube,
    GroundConstantTemperature,
    MonthlyGeothermalLoadAbsolute,
)


def main_functionalities():
    # relevant borefield data for the calculations
    data = GroundConstantTemperature(
        3,  # conductivity of the soil (W/mK)
        10,  # Ground temperature at infinity (degrees C)
        2.4 * 10**6,
    )  # ground volumetric heat capacity (J/m3K)

    # monthly loading values
    peak_cooling = np.array(
        [0.0, 0, 34.0, 69.0, 133.0, 187.0, 213.0, 240.0, 160.0, 37.0, 0.0, 0.0]
    )  # Peak cooling in kW
    peak_heating = np.array(
        [160.0, 142, 102.0, 55.0, 0.0, 0.0, 0.0, 0.0, 40.4, 85.0, 119.0, 136.0]
    )  # Peak heating in kW

    # annual heating and cooling load
    annual_heating_load = 300 * 10**3  # kWh
    annual_cooling_load = 160 * 10**3  # kWh

    # percentage of annual load per month (15.5% for January ...)
    monthly_load_heating_percentage = np.array(
        [0.155, 0.148, 0.125, 0.099, 0.064, 0.0, 0.0, 0.0, 0.061, 0.087, 0.117, 0.144]
    )
    monthly_load_cooling_percentage = np.array([0.025, 0.05, 0.05, 0.05, 0.075, 0.1, 0.2, 0.2, 0.1, 0.075, 0.05, 0.025])

    # resulting load per month
    monthly_load_heating = annual_heating_load * monthly_load_heating_percentage  # kWh
    monthly_load_cooling = annual_cooling_load * monthly_load_cooling_percentage  # kWh

    # set the load
    load = MonthlyGeothermalLoadAbsolute(monthly_load_heating, monthly_load_cooling, peak_heating, peak_cooling)

    # create the borefield object
    borefield = Borefield(load=load)

    borefield.ground_data = data
    borefield.create_rectangular_borefield(10, 12, 6, 6, 100, 4, 0.075)

    borefield.Rb = 0.12  # equivalent borehole resistance (K/W)

    # set temperature boundaries
    borefield.set_max_fluid_temperature(16)  # maximum temperature
    borefield.set_min_fluid_temperature(0)  # minimum temperature

    # size borefield
    length = borefield.size()
    print("The borehole length is: ", length, "m")

    # print imbalance
    print(
        "The borefield imbalance is: ",
        borefield._borefield_load.imbalance,
        "kWh/y. (A negative imbalance means the the field is heat extraction dominated so it cools down year after year.)",
    )

    # plot temperature profile for the calculated borehole length
    borefield.print_temperature_profile(legend=True)

    # plot temperature profile for a fixed borehole length
    borefield.print_temperature_profile_fixed_length(length=75, legend=False)

    # print gives the array of monthly temperatures for peak cooling without showing the plot
    borefield.calculate_temperatures(length=90)
    print("Result array for cooling peaks")
    print(borefield.results.peak_injection)
    print("---------------------------------------------")

    # size the borefield for quadrant 3
    # for more information about borefield quadrants, see (Peere et al., 2021)
    depth = borefield.size(quadrant_sizing=3)
    print("The borehole depth is: ", str(round(depth, 2)), "m for a sizing in quadrant 3")
    # plot temperature profile for the calculated depth
    borefield.print_temperature_profile(legend=True)

    # size with a dynamic Rb* value
    # note that the original Rb* value will be overwritten!

    # this requires pipe and fluid data
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    pipe_data = DoubleUTube(1, 0.015, 0.02, 0.4, 0.05)
    borefield.fluid_data = fluid_data
    borefield.pipe_data = pipe_data
    borefield.flow_data = flow_data

    # disable the use of constant_Rb with the setup, in order to plot the profile correctly
    # when it is given as an argument to the size function, it will size correctly, but the plot will be with
    # constant Rb* since it has not been changed in the setup function
    borefield.calculation_setup(use_constant_Rb=False)
    depth = borefield.size()
    print("The borehole depth is: ", str(round(depth, 2)), "m for a sizing with dynamic Rb*.")
    borefield.print_temperature_profile(legend=True)


if __name__ == "__main__":  # pragma: no cover
    main_functionalities()
