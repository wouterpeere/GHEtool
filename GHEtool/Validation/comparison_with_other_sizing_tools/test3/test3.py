"""
The work of (Ahmadfard and Bernier, 2019) provides a set of test cases that can be used to compare
software tools with the ultimate goal of improving the reliability of design methods for sizing
vertical ground heat exchangers. This document delivers the results on the test file using the GHEtool
L2-, L3- and L4-sizing methods.

Test 3 – Required length during the first year

References:
-----------
    - Ahmadfard, M., and M. Bernier. 2019. A review of vertical ground heat exchanger sizing tools including an inter-model
comparison [in eng]. Renewable sustainable energy reviews (OXFORD) 110:247–265.
"""

import os
import time

import numpy as np

from GHEtool import *


def test_3_6h():
    # initiate ground, fluid and pipe data
    ground_data = GroundFluxTemperature(k_s=2.25, T_g=10, volumetric_heat_capacity=2592000, flux=0)
    fluid_data = ConstantFluidData(rho=1026, cp=4019, mu=0.003377, k_f=0.468)
    flow_data = ConstantFlowRate(mfr=33.1 / 49)
    pipe_data = MultipleUTube(r_in=0.013, r_out=0.0167, D_s=0.075 / 2, k_g=1.73, k_p=0.4, number_of_pipes=1)

    # start test with dynamic Rb*
    # initiate borefield
    borefield = Borefield()

    # set ground data in borefield
    borefield.ground_data = ground_data
    borefield.fluid_data = fluid_data
    borefield.pipe_data = pipe_data
    borefield.flow_data = flow_data
    borefield.create_rectangular_borefield(7, 7, 5, 5, 110, 2.5, 0.075)

    # load the hourly profile
    load = HourlyGeothermalLoad(simulation_period=10)
    load.load_hourly_profile(
        os.path.join(os.path.dirname(__file__), 'test3.csv'),
        header=True,
        separator=",",
        col_extraction=1,
        col_injection=0,
    )
    borefield.load = load

    delta_t = max(load.max_peak_extraction, load.max_peak_injection) * 1000 / (fluid_data.cp() * flow_data.mfr()) / 49

    # set temperature bounds
    borefield.set_max_fluid_temperature(35 + delta_t / 2)
    borefield.set_min_fluid_temperature(0 - delta_t / 2)

    # Sizing with dynamic Rb
    # according to L2
    L2_start = time.time()
    depth_L2 = borefield.size(100, L2_sizing=True)
    Rb_L2 = borefield.Rb
    L2_stop = time.time()

    # according to L3
    L3_start = time.time()
    depth_L3 = borefield.size(100, L3_sizing=True)
    Rb_L3 = borefield.Rb
    L3_stop = time.time()

    # according to L4
    L4_start = time.time()
    depth_L4 = borefield.size(100, L4_sizing=True)
    Rb_L4 = borefield.Rb
    L4_stop = time.time()

    spacing = [3, 5, 7]
    simulation_period = [1, 10]
    results = np.array([])

    for s in simulation_period:
        for B in spacing:
            # start test with constant Rb*
            # initiate borefield
            borefield = Borefield()

            # set ground data in borefield
            borefield.ground_data = ground_data
            borefield.fluid_data = fluid_data
            borefield.pipe_data = pipe_data
            borefield.flow_data = flow_data
            borefield.create_rectangular_borefield(7, 7, B, B, 110, 2.5, 0.075)
            Rb_static = 0.1
            borefield.set_Rb(Rb_static)

            # set temperature bounds
            borefield.set_max_fluid_temperature(35 + delta_t / 2)
            borefield.set_min_fluid_temperature(0 - delta_t / 2)

            # load the hourly profile
            borefield.load = load

            # Sizing with constant Rb
            L2s_start = time.time()
            depth_L2s = borefield.size(100, L2_sizing=True)
            results = np.append(results, depth_L2s)
            L2s_stop = time.time()

            # according to L3
            L3s_start = time.time()
            depth_L3s = borefield.size(100, L3_sizing=True)
            results = np.append(results, depth_L3s)
            L3s_stop = time.time()

            # according to L4
            L4s_start = time.time()
            depth_L4s = borefield.size(100, L4_sizing=True)
            results = np.append(results, depth_L4s)
            L4s_stop = time.time()

    # peak load duration of 6 hours
    print("Results for peak load duration of 6 hours:")
    print(
        f"The sizing according to L2 has a depth of {depth_L2:.2f}m (using dynamic Rb* of {Rb_L2:.3f}) and {results[12]:.2f}m (using constant Rb*)"
    )
    print(
        f"The sizing according to L3 has a depth of {depth_L3:.2f}m (using dynamic Rb* of {Rb_L3:.3f}) and {results[13]:.2f}m (using constant Rb*)"
    )
    print(
        f"The sizing according to L4 has a depth of {depth_L4:.2f}m (using dynamic Rb* of {Rb_L4:.3f}) and {results[14]:.2f}m (using constant Rb*)"
    )

    # effects of spacing and design period
    print("Effects of spacing and desing period:")
    print(
        f"The sizing according to L2 using constant Rb* has a depth of {results[0]:.2f}m (B=3m), {results[3]:.2f}m (B=5m), {results[6]:.2f}m (B=7m) for a simulation period of 1 year and {results[9]:.2f}m (B=3m), {results[12]:.2f}m (B=5m), {results[15]:.2f}m (B=7m) for a simulation period of 10 years "
    )
    print(
        f"The sizing according to L2 using constant Rb* has a depth of {results[1]:.2f}m (B=3m), {results[4]:.2f}m (B=5m), {results[7]:.2f}m (B=7m) for a simulation period of 1 year and {results[10]:.2f}m (B=3m), {results[13]:.2f}m (B=5m), {results[16]:.2f}m (B=7m) for a simulation period of 10 years "
    )
    print(
        f"The sizing according to L2 using constant Rb* has a depth of {results[2]:.2f}m (B=3m), {results[5]:.2f}m (B=5m), {results[8]:.2f}m (B=7m) for a simulation period of 1 year and {results[11]:.2f}m (B=3m), {results[14]:.2f}m (B=5m), {results[17]:.2f}m (B=7m) for a simulation period of 10 years "
    )

    assert np.isclose(depth_L2, 117.35213883286215)
    assert np.isclose(depth_L3, 117.17029373234558)
    assert np.isclose(depth_L4, 117.14042495601043)
    assert np.isclose(results[12], 107.52272928881723)
    assert np.isclose(results[13], 107.34311737737472)
    assert np.isclose(results[14], 107.36958044500128)
    assert np.isclose(Rb_L2, 0.12263789084907926)
    assert np.isclose(Rb_L3, 0.12263384262101856)
    assert np.isclose(Rb_L4, 0.12263317827867384)


if __name__ == "__main__":  # pragma: no cover
    test_3_6h()
