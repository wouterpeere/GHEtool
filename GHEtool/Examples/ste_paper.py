from GHEtool import *
from numpy import *

import copy
import matplotlib.pyplot as plt

ground_data = GroundFluxTemperature(k_s=3, T_g=10, volumetric_heat_capacity=2.4 * 10 ** 6, flux=0.06)
# ground_data = GroundConstantTemperature(3, 10, 2.4 * 10 ** 6)
fluid_data = TemperatureDependentFluidData('MPG', 0, mass_percentage=False)
fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
pipe_data._cp = 2000 * 1900  # J/m³K
flow_data = ConstantFlowRate(mfr=4, flow_per_borehole=False)
flow_data = ConstantFlowRate(mfr=0.2)
load = HourlyGeothermalLoad()
load.load_hourly_profile('auditorium.csv', col_extraction=1, col_injection=0)

borefield = Borefield(load=load, ground_data=ground_data, fluid_data=fluid_data, flow_data=flow_data,
                      pipe_data=pipe_data)

borefield.set_min_fluid_temperature(3)
borefield.set_max_fluid_temperature(17)
borefield.create_rectangular_borefield(4, 5, 6, 6, 100, 4, 0.075)

import time

start = time.time()

borefield.calculate_temperatures(ste=True, hourly=True, length=2079 / 20)
print(f'Ste simulate took {time.time() - start} seconds')
result_ste = copy.deepcopy(borefield.results)
print(np.sum(borefield.load.hourly_net_resulting_injection_power))
print(np.sum(borefield._temp_results.get('hourly_ground_load')))
start = time.time()
borefield.calculate_temperatures(hourly=True, length=2079 / 20)
print(f'Reg simulate took {time.time() - start} seconds')
result_reg = copy.deepcopy(borefield.results)
print(result_ste.max_temperature, result_ste.min_temperature)

# depths = []
# for l in range(80, 400, 2):
#     borefield.calculate_temperatures(hourly=True, length=l)
#     depths.append(borefield.results.max_temperature)
# plt.figure()
# plt.plot(range(80, 400, 2), depths)
# plt.show()
# start = time.time()
# print(borefield.size_L4(ste=True))
# print(f'Ste depth calc took {time.time() - start} seconds')

start = time.time()
print(20 * borefield.size_L4())
print(f'Reg depth calc took {time.time() - start} seconds')
#
# plt.figure()
# plt.plot(result_reg.Tf, label="reg")
# plt.plot(result_ste.Tf, label="ste")
# plt.legend()
#
# plt.figure()
# plt.plot(result_reg.Tb, label="reg")
# plt.plot(result_ste.Tb, label="ste")
# plt.legend()
# plt.show()
