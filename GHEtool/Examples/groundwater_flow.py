"""
This example shows the influence of groundwater flow on the required borehole length.
A borefield of 10x3 boreholes is sized without groundwater flow, with a flow parallel to the long side of the borefield
and with a flow perpendicular to it. Finally, there is only groundwater flow in the bottom ground layer.
"""

import numpy as np

from GHEtool import Borefield, GroundConstantTemperature, GroundLayer, MonthlyGeothermalLoadAbsolute


def groundwater_flow():
    # monthly loading values (heating dominated)
    peak_injection = np.array([0, 0, 4.25, 8.6, 16.6, 23.4, 26.6, 30, 20, 4.6, 0, 0])  # kW
    peak_extraction = np.array([40, 35.5, 25.5, 13.75, 0, 0, 0, 0, 10.1, 21.25, 29.75, 34])  # kW
    monthly_load_extraction = 80 * 10**3 * np.array([0.155, 0.148, 0.125, 0.099, 0.064, 0, 0, 0, 0.061, 0.087, 0.117, 0.144])  # fmt: skip
    monthly_load_injection = 20 * 10**3 * np.array([0.025, 0.05, 0.05, 0.05, 0.075, 0.1, 0.2, 0.2, 0.1, 0.075, 0.05, 0.025])  # fmt: skip
    load = MonthlyGeothermalLoadAbsolute(
        monthly_load_extraction, monthly_load_injection, peak_extraction, peak_injection
    )

    # the volumetric heat capacity should be the one of the saturated ground
    ground = GroundConstantTemperature(2, 10, 2.4 * 10**6)

    # create the borefield, with its long side along the x-axis
    borefield = Borefield(load=load)
    borefield.ground_data = ground
    borefield.create_rectangular_borefield(10, 3, 6, 6, 100, 4, 0.075)
    borefield.Rb = 0.12
    borefield.set_max_fluid_temperature(25)
    borefield.set_min_fluid_temperature(0)

    # size without groundwater flow
    no_flow = borefield.size()
    print(f'Without groundwater flow, the required borehole length is {no_flow:.2f}m.')

    # by default, the groundwater flow is not taken into account
    borefield.set_options_gfunction_calculation({'groundwater_flow': True})

    # Darcy flux of 1e-7 m/s (3.2 m/year), direction (towards which the water flows) counter-clockwise from the x-axis
    ground.set_groundwater_flow(1e-7, 0)
    parallel = borefield.size()
    print(f'With groundwater flow parallel to the long side, the required borehole length is {parallel:.2f}m.')

    ground.set_groundwater_flow(1e-7, 90)
    perpendicular = borefield.size()
    print(
        f'With groundwater flow perpendicular to the long side, the required borehole length is {perpendicular:.2f}m.'
    )

    # groundwater flow in one ground layer
    layered_ground = GroundConstantTemperature(T_g=10)
    layered_ground.add_layer_on_bottom(
        [
            GroundLayer(2, 2.4 * 10**6, thickness=40),
            GroundLayer(2, 2.4 * 10**6, thickness=None, darcy_velocity=1e-7, flow_direction=90),
        ]
    )
    borefield.ground_data = layered_ground
    layered = borefield.size()
    print(f'With groundwater flow only below 40m, the required borehole length is {layered:.2f}m.')

    assert perpendicular < parallel < no_flow
    assert perpendicular < layered < no_flow


if __name__ == '__main__':  # pragma: no cover
    groundwater_flow()
