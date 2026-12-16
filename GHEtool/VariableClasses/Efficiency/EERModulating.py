import copy

import numpy as np
import matplotlib.pyplot as plt

from typing import Union

from GHEtool.VariableClasses.Efficiency.EER import EER
from GHEtool.VariableClasses.Efficiency.EERNonModulating import _eer_carnot
from GHEtool.VariableClasses.Efficiency._Efficiency import _is_time_dependent, _get_time_dependent_temperature
from GHEtool.VariableClasses.Efficiency._ModelB import (
    check_data,
    check_model_b_fit,
    check_model_b_range,
    check_modulation,
    cooling_capacity,
    cooling_to_heating,
    cycling_efficiency,
    fit_capacity_plane,
    fit_model_b,
    load_levels_per_pair,
    model_b_eer,
    operating_range,
    positive_power,
)


class EERModulating:
    """
    Class for EER efficiency for modulating (variable speed) heat pumps in active cooling, based on the physical model
    ('model B').

    In cooling, the evaporator is connected to the building (secondary side) and the condenser to the ground (primary
    side). The cooling data is converted into the equivalent heating data of the same refrigerant cycle
    (Q_h = Q_c * (1 + 1/EER), COP = EER + 1) and the heating model is fitted to it:
    W = W0 + Q_h / (eta_i * COP_C_eff), with lift_eff = (T_c - T_e) + k * Q_h,
    COP_C_eff = (T_c + 273.15 + k * Q_h / 2) / lift_eff and eta_i = e0 + e1 * lift_eff. For a cooling load Q_c, the heat
    at the condenser follows from the energy balance Q_h = Q_c + W(Q_h) and EER = Q_c / W. Per temperature pair, the
    lowest power in the data is the minimum load and the highest power the maximum load; planes for the minimum and
    maximum (equivalent heating) capacity are fitted through them, and the cooling capacity is Q_c = Q_h - W(Q_h).

    The EER depends on the cooling load Q_c:

    * Q_c,min <= Q_c <= Q_c,max: model B at Q_c;
    * Q_c < Q_c,min: the heat pump cycles on and off, EER = EER(Q_c,min) * CR / (cd * CR + 1 - cd) with
      CR = Q_c / Q_c,min (EN 14825);
    * Q_c > Q_c,max: model B at Q_c,max (the shortfall is handled elsewhere in GHEtool);
    * no load given: model B at Q_c,max.

    The data needs at least 4 points, at least 2 different evaporator temperatures and at least one temperature pair
    with 2 different powers (load levels). For dense manufacturer tables, the interpolation-based EER class can be
    more accurate, since it does not need a model, but it cannot extrapolate.

    All temperatures in the model are average fluid temperatures. When a temperature difference over the secondary
    side (delta_t_secondary) is given, all secondary (evaporator) temperatures that are given to or asked from this
    class are evaporator outlet temperatures (i.e. supply temperatures), which are converted internally to average
    temperatures.
    """

    def __init__(
        self,
        temp_cond: np.ndarray,
        temp_eva: np.ndarray,
        power: np.ndarray,
        efficiency: np.ndarray,
        min_temperature_lift: float = 20,
        min_condenser_temperature: float = 20,
        max_condenser_temperature: float = 60,
        default_evaporator_temperature: Union[float, np.ndarray] = 33.5,
        delta_t_secondary: float = 0.0,
        cd: float = 0.9,
    ) -> None:
        """
        Create an efficiency model based on the measuring points.

        Parameters
        ----------
        temp_cond : np.ndarray
            Average condenser temperatures [°C]
        temp_eva : np.ndarray
            Evaporator temperatures [°C]. These are average temperatures when delta_t_secondary is 0, and evaporator
            outlet temperatures otherwise.
        power : np.ndarray
            Cooling capacities (heat at the evaporator) [kW]
        efficiency : np.ndarray
            EER values [-]
        min_temperature_lift : float
            The minimum temperature lift between the average evaporator and average condenser temperature
            of the heat pump [°C]
        min_condenser_temperature : float
            The lowest (average) temperature the heat pump can have at the condenser [°C]
        max_condenser_temperature : float
            The highest (average) temperature the heat pump can have at the condenser [°C]
        default_evaporator_temperature : float or np.ndarray
            The default evaporator temperature [°C]. This is an average temperature when delta_t_secondary is 0, and
            an outlet temperature otherwise.
        delta_t_secondary : float
            Temperature difference over the evaporator (secondary side) [K]
        cd : float
            Degradation coefficient for on/off cycling below the minimum load (EN 14825), 0 < cd <= 1 [-]

        Raises
        ------
        ValueError
            If the input arrays do not have equal lengths.
            If there are less than 4 points, less than 2 different evaporator temperatures, no temperature pair with
            2 different powers or less than 3 different temperature lifts.
            If not all condenser fluid temperatures are above the evaporator ones.
            Not all powers and efficiencies are above 0.
            If the temperature difference over the secondary side is negative.
            If cd is not between 0 (excluded) and 1.
        """
        self._setup(
            temp_cond,
            temp_eva,
            power,
            efficiency,
            min_temperature_lift,
            min_condenser_temperature,
            max_condenser_temperature,
            default_evaporator_temperature,
            delta_t_secondary,
            cd,
        )
        if np.unique(self._temp_eva).size < 2:
            raise ValueError('The modulating EER needs at least two different evaporator temperatures.')

        check_data(
            self._temp_eva,
            self._temp_cond,
            self._efficiency,
            _eer_carnot(self._temp_eva, self._temp_cond),
            'EER',
            self._power,
        )

        # fit the model to the equivalent heating data
        power_heating, cop = cooling_to_heating(self._power, self._efficiency)
        parameters, relative_errors = fit_model_b(self._temp_eva, self._temp_cond, power_heating, cop)
        pair_eva, pair_cond, pair_min, pair_max, single_power = load_levels_per_pair(
            self._temp_eva, self._temp_cond, power_heating
        )
        plane_min = fit_capacity_plane(pair_eva, pair_cond, pair_min)
        plane_max = fit_capacity_plane(pair_eva, pair_cond, pair_max)

        check_model_b_fit(parameters, relative_errors, np.max(power_heating))
        range_eva, range_cond = operating_range(
            self._temp_eva, self._min_temperature, self._max_temperature, self._min_lift
        )
        check_model_b_range(parameters, [plane_min, plane_max], range_eva, range_cond)
        check_modulation(
            pair_eva, pair_cond, pair_min, pair_max, single_power, plane_min, plane_max, range_eva, range_cond
        )
        self._use_model_b(parameters, plane_min, plane_max)

    def _setup(
        self,
        temp_cond: np.ndarray,
        temp_eva: np.ndarray,
        power: np.ndarray,
        efficiency: np.ndarray,
        min_temperature_lift: float = 20,
        min_condenser_temperature: float = 20,
        max_condenser_temperature: float = 60,
        default_evaporator_temperature: Union[float, np.ndarray] = 33.5,
        delta_t_secondary: float = 0.0,
        cd: float = 0.9,
        check_requirements: bool = True,
    ) -> None:
        """
        This function checks and stores the data. The parameters are the same as for the constructor.

        Parameters
        ----------
        check_requirements : bool
            True if the data requirements for fitting the model (number of points and load levels) are checked.

        Returns
        -------
        None
        """
        if not (temp_cond.size == temp_eva.size == power.size == efficiency.size):
            raise ValueError("All input arrays must have equal lengths.")

        if delta_t_secondary < 0:
            raise ValueError("The temperature difference over the secondary side should be positive.")
        self._delta_t_secondary = delta_t_secondary

        if not 0 < cd <= 1:
            raise ValueError(f'The degradation coefficient cd should be larger than 0 and at most 1, not {cd}.')
        self._cd = cd

        # internally, the model is based on the average evaporator temperatures
        temp_eva = self._secondary_to_average(temp_eva)

        if check_requirements and efficiency.size < 4:
            raise ValueError('The modulating heat pump model needs at least 4 data points.')

        if np.unique(temp_cond - temp_eva).size < 3:
            raise ValueError("At least three different temperatures lifts should be defined.")

        if not np.all(temp_cond > temp_eva):
            raise ValueError("All condenser fluid temperatures should be above the evaporator ones.")

        if not (np.all(efficiency > 0) and np.all(power > 0)):
            raise ValueError('All efficiencies and powers should be larger than 0.')

        if check_requirements and load_levels_per_pair(temp_eva, temp_cond, power)[0].size == 0:
            raise ValueError(
                'The modulating heat pump model needs at least one temperature pair with two different powers '
                '(load levels).'
            )

        # store variables (all temperatures are average temperatures)
        self._temp_cond = temp_cond
        self._temp_eva = temp_eva
        self._power = power
        self._efficiency = efficiency
        self._scatter = np.column_stack((temp_cond - temp_eva, efficiency / _eer_carnot(temp_eva, temp_cond)))

        # defaults
        self._min_lift = min_temperature_lift
        self._min_temperature = min_condenser_temperature
        self._max_temperature = max_condenser_temperature
        self._secondary_temp = default_evaporator_temperature

    def _use_model_b(self, parameters: np.ndarray, plane_min: np.ndarray, plane_max: np.ndarray) -> None:
        """
        This function stores the parameters of the physical model.

        Parameters
        ----------
        parameters : np.ndarray
            Model parameters (W0, k, e0, e1) of the equivalent heating model
        plane_min : np.ndarray
            Coefficients of the plane for the minimum (equivalent heating) capacity
        plane_max : np.ndarray
            Coefficients of the plane for the maximum (equivalent heating) capacity

        Returns
        -------
        None
        """
        self._model_b_parameters = parameters
        self._capacity_min = plane_min
        self._capacity_max = plane_max

    @classmethod
    def _from_model_b(
        cls,
        temp_cond: np.ndarray,
        temp_eva: np.ndarray,
        power: np.ndarray,
        efficiency: np.ndarray,
        parameters: np.ndarray,
        plane_min: np.ndarray,
        plane_max: np.ndarray,
        **kwargs,
    ) -> "EERModulating":
        """
        This function creates the class with a given physical model, without fitting it again. It is used when
        converting a COP class into an EER class.

        Parameters
        ----------
        temp_cond : np.ndarray
            Average condenser temperatures [°C]
        temp_eva : np.ndarray
            Evaporator temperatures [°C] (outlet temperatures when delta_t_secondary > 0)
        power : np.ndarray
            Cooling capacities [kW]
        efficiency : np.ndarray
            EER values [-]
        parameters : np.ndarray
            Model parameters (W0, k, e0, e1) of the equivalent heating model
        plane_min : np.ndarray
            Coefficients of the plane for the minimum (equivalent heating) capacity
        plane_max : np.ndarray
            Coefficients of the plane for the maximum (equivalent heating) capacity
        kwargs : dict
            The other arguments of the constructor

        Returns
        -------
        EERModulating
        """
        eer = cls.__new__(cls)
        eer._setup(temp_cond, temp_eva, power, efficiency, check_requirements=False, **kwargs)
        eer._use_model_b(parameters, plane_min, plane_max)
        return eer

    def _secondary_to_average(self, secondary_temperature: Union[float, list, np.ndarray]) -> Union[float, np.ndarray]:
        """
        This function converts a given secondary (evaporator) temperature to the average evaporator temperature.
        When delta_t_secondary is 0, the given temperature is already an average one.

        Parameters
        ----------
        secondary_temperature : float, list or np.ndarray
            Evaporator temperature as given to this class [°C]

        Returns
        -------
        float or np.ndarray
            Average evaporator temperature [°C]
        """
        if isinstance(secondary_temperature, (list, tuple)):
            secondary_temperature = np.asarray(secondary_temperature, dtype=float)
        if self._delta_t_secondary == 0:
            return secondary_temperature
        return secondary_temperature + self._delta_t_secondary / 2

    def _get_default_secondary_temperature(
        self, primary_temperature: Union[float, np.ndarray], power: Union[float, np.ndarray] = None, **kwargs
    ) -> Union[float, np.ndarray]:
        """
        This function returns the default secondary temperature. When this is time-dependent, only the values for
        the requested hours (keyword argument 'indices') are returned.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary temperature of the heat pump. Used to determine the number of values.
        power : np.ndarray or float
            Value(s) for the load. Used to determine the number of values.

        Returns
        -------
        float or np.ndarray
            Default secondary temperature [°C]
        """
        if _is_time_dependent(self._secondary_temp):
            length = max(np.size(primary_temperature), 1 if power is None else np.size(power))
            return _get_time_dependent_temperature(self._secondary_temp, length, kwargs.get('indices'))
        return self._secondary_temp

    def _fit_within_range(self, primary_temperature: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
        """
        This function makes sure the primary temperatures are within the minimum and maximum condenser temperatures.

        Parameters
        ----------
        primary_temperature : float, np.ndarray
            Average fluid temperatures at the condenser side of the heat pump [°C]

        Returns
        -------
        float, np.ndarray
            Average fluid temperatures at the condenser side of the heat pump [°C]
        """
        return np.minimum(np.maximum(primary_temperature, self._min_temperature), self._max_temperature)

    def _capacity(self, plane: np.ndarray, primary_temperature, secondary_temperature=None, **kwargs):
        """
        This function calculates the cooling capacity that corresponds to a (heating) capacity plane for the given
        primary and secondary temperature, with the primary temperature within the condenser range (as for the
        non-modulating heat pump).

        Returns
        -------
        float or np.ndarray
            Cooling capacity [kW]
        """
        if secondary_temperature is None:
            secondary_temperature = self._get_default_secondary_temperature(primary_temperature, **kwargs)
        secondary_temperature = self._secondary_to_average(copy.copy(secondary_temperature))
        primary_temperature = self._fit_within_range(copy.copy(primary_temperature))
        primary_arr, secondary_arr = np.broadcast_arrays(
            np.asarray(primary_temperature, dtype=float), np.asarray(secondary_temperature, dtype=float)
        )
        result = np.maximum(cooling_capacity(self._model_b_parameters, plane, secondary_arr, primary_arr), 0)
        return result.item() if result.ndim == 0 else result

    def _get_max_power(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> Union[float, np.ndarray]:
        """
        This function returns the maximum cooling capacity for a certain primary and secondary temperature:
        Q_c,max = Q_h,max - W(Q_h,max).

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary (condenser) temperature of the heat pump.
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary (evaporator) temperature of the heat pump. This is an average temperature
            when delta_t_secondary is 0, and an evaporator outlet temperature otherwise.

        Returns
        -------
        float or np.ndarray
            Maximum cooling capacity [kW]
        """
        return self._capacity(self._capacity_max, primary_temperature, secondary_temperature, **kwargs)

    def _get_min_power(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> Union[float, np.ndarray]:
        """
        This function returns the minimum cooling capacity (lowest load before on/off cycling) for a certain primary
        and secondary temperature: Q_c,min = Q_h,min - W(Q_h,min).

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary (condenser) temperature of the heat pump.
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary (evaporator) temperature of the heat pump. This is an average temperature
            when delta_t_secondary is 0, and an evaporator outlet temperature otherwise.

        Returns
        -------
        float or np.ndarray
            Minimum cooling capacity [kW]
        """
        return self._capacity(self._capacity_min, primary_temperature, secondary_temperature, **kwargs)

    def _get_efficiency(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        power: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> Union[float, np.ndarray]:
        """
        This function calculates the EER for the given temperatures and cooling load.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary (condenser) temperature of the heat pump [°C]
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary (evaporator) temperature of the heat pump [°C]. This is an average temperature
            when delta_t_secondary is 0, and an evaporator outlet temperature otherwise.
        power : np.ndarray or float
            Value(s) for the cooling load [kW]. When None, the EER at the maximum capacity is returned.

        Returns
        -------
        float or np.ndarray
            EER [-]
        """
        if secondary_temperature is None:
            secondary_temperature = self._get_default_secondary_temperature(primary_temperature, power, **kwargs)
        secondary = self._secondary_to_average(copy.copy(secondary_temperature))
        primary = np.maximum(primary_temperature, secondary + self._min_lift)
        primary = self._fit_within_range(primary)
        primary, secondary = np.broadcast_arrays(np.asarray(primary, dtype=float), np.asarray(secondary, dtype=float))

        parameters = self._model_b_parameters
        min_capacity = positive_power(cooling_capacity(parameters, self._capacity_min, secondary, primary))
        max_capacity = positive_power(cooling_capacity(parameters, self._capacity_max, secondary, primary))
        min_capacity = np.minimum(min_capacity, max_capacity)

        load = max_capacity if power is None else np.asarray(power, dtype=float)
        load, primary, secondary, min_capacity, max_capacity = np.broadcast_arrays(
            load, primary, secondary, min_capacity, max_capacity
        )
        capacity = np.minimum(np.maximum(load, min_capacity), max_capacity)
        eer = model_b_eer(parameters, secondary, primary, capacity)

        # on/off cycling below the minimum load (no load: no cycling losses)
        cycling = (load < min_capacity) & (load > 0)
        with np.errstate(divide='ignore', invalid='ignore'):
            eer = np.where(cycling, cycling_efficiency(eer, load, min_capacity, self._cd), eer)
        return eer.item() if eer.ndim == 0 else eer

    def get_EER(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        power: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> Union[float, np.ndarray]:
        """
        This function calculates the EER for the given temperatures and cooling load. Between the minimum and maximum
        capacity, the physical model is used at the load. Below the minimum capacity, the heat pump cycles on and off:
        EER = EER(Q_c,min) * CR / (cd * CR + 1 - cd) with CR = Q_c / Q_c,min. Above the maximum capacity (or without a
        load), the EER at the maximum capacity is returned.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary (condenser) temperature of the heat pump [°C]
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary (evaporator) temperature of the heat pump [°C]. This is an average temperature
            when delta_t_secondary is 0, and an evaporator outlet temperature otherwise.
        power : np.ndarray or float
            Value(s) for the cooling load [kW]

        Returns
        -------
        float or np.ndarray
            EER [-]
        """
        return self._get_efficiency(primary_temperature, secondary_temperature, power, **kwargs)

    def get_SEER(
        self, power: np.ndarray, primary_temperature: np.ndarray, secondary_temperature: np.ndarray = None, **kwargs
    ) -> float:
        """
        This function calculates and returns the SEER: the sum of the cooling load divided by the sum of the
        electrical input, with the part-load EER.

        Parameters
        ----------
        power : np.ndarray
            Array with the hourly cooling load of the heat pump [kW]
        primary_temperature : np.ndarray
            Values for the average primary temperature of the heat pump [°C]
        secondary_temperature : np.ndarray
            Values for the secondary temperature of the heat pump [°C]. This is an average temperature when
            delta_t_secondary is 0, and an evaporator outlet temperature otherwise.

        Raises
        ------
        ValueError
            When the length of all the arrays are not equal

        Returns
        -------
        SEER
            float
        """
        if len(primary_temperature) != len(power) and (
            secondary_temperature is None or len(secondary_temperature) == len(power)
        ):
            raise ValueError('The hourly arrays should have equal length!')

        eer_array = self.get_EER(primary_temperature, secondary_temperature, power)
        return np.sum(power) / np.sum(np.array(power) / eer_array)

    def plot_efficiency_curve(self):
        """
        This function plots the efficiency of the data and of the model (at the data points) w.r.t. the Carnot
        efficiency, in function of the temperature lift.
        """
        plt.figure()
        plt.scatter(self._scatter[:, 0], self._scatter[:, 1] * 100, label="Data points")
        eer = model_b_eer(self._model_b_parameters, self._temp_eva, self._temp_cond, self._power)
        plt.scatter(
            self._scatter[:, 0],
            eer / _eer_carnot(self._temp_eva, self._temp_cond) * 100,
            marker='x',
            label="Fit (model B)",
        )
        plt.xlabel('Temperature lift [°C]')
        plt.ylabel('Real efficiency w.r.t. Carnot EER [%]')
        plt.legend()
        plt.show()

    def convert_to_cop_modulating(
        self, default_condenser_temperature: Union[float, np.ndarray] = 35, delta_t_secondary: float = 0.0
    ):
        """
        This function converts the current class to its equivalent COP class, with the same (heating) model
        parameters.

        Parameters
        ----------
        default_condenser_temperature : float or np.ndarray
            Default fluid temperature in the condenser during heating [°C]. This is an average temperature when
            delta_t_secondary is 0, and a condenser outlet temperature otherwise.
        delta_t_secondary : float
            Temperature difference over the condenser (secondary side during heating) [K]

        Returns
        -------
        COPModulating
        """
        from GHEtool.VariableClasses.Efficiency.COPModulating import COPModulating

        power, efficiency = cooling_to_heating(self._power, self._efficiency)
        return COPModulating._from_model_b(
            temp_cond=self._temp_cond + delta_t_secondary / 2,
            temp_eva=self._temp_eva,
            power=power,
            efficiency=efficiency,
            parameters=self._model_b_parameters,
            plane_min=self._capacity_min,
            plane_max=self._capacity_max,
            min_temperature_lift=self._min_lift,
            max_condenser_temperature=self._max_temperature + delta_t_secondary / 2,
            min_condenser_temperature=self._min_temperature + delta_t_secondary / 2,
            default_condenser_temperature=default_condenser_temperature,
            delta_t_secondary=delta_t_secondary,
            cd=self._cd,
        )

    def convert_to_regular_EER(
        self,
        min_evaporator_temperature: float,
        max_evaporator_temperature: float,
        nb_of_elements: int = 10,
        nb_of_power_levels: int = 5,
    ) -> EER:
        """
        This function converts the current class to an equivalent EER class by creating an interpolation grid, with
        nb_of_power_levels cooling capacities between the minimum and maximum capacity for every temperature pair.

        Parameters
        ----------
        min_evaporator_temperature : float
            Minimum evaporator temperature to consider [°C]. This is an average temperature when delta_t_secondary
            is 0, and an evaporator outlet temperature otherwise.
        max_evaporator_temperature : float
            Maximum evaporator temperature to consider [°C]. This is an average temperature when delta_t_secondary
            is 0, and an evaporator outlet temperature otherwise.
        nb_of_elements : int
            Number of elements per temperature in the interpolation grid [-]
        nb_of_power_levels : int
            Number of cooling capacities per temperature pair [-]

        Returns
        -------
        EER
            EER object with the efficiency of the heat pump
        """
        eva_temperatures = np.linspace(min_evaporator_temperature, max_evaporator_temperature, nb_of_elements)
        cond_temperatures = np.linspace(self._min_temperature, self._max_temperature, nb_of_elements)

        data = []
        eff = []
        for eva_temp in eva_temperatures:
            for cond_temp in cond_temperatures:
                powers = np.linspace(
                    self._get_min_power(cond_temp, eva_temp),
                    self._get_max_power(cond_temp, eva_temp),
                    nb_of_power_levels,
                )
                for power in powers:
                    data.append([cond_temp, eva_temp, power])
                    eff.append(self._get_efficiency(cond_temp, eva_temp, power))

        return EER(np.array(eff), np.array(data), True, True, default_secondary_temperature=self._secondary_temp)

    def convert_to_regular_COP(
        self,
        min_evaporator_temperature: float,
        max_evaporator_temperature: float,
        nb_of_elements: int = 10,
        nb_of_power_levels: int = 5,
        default_condenser_temperature: Union[float, np.ndarray] = 35,
        delta_t_secondary: float = 0.0,
    ):
        """
        This function converts the current class to an equivalent COP class by creating an interpolation grid. The
        class is first converted to its equivalent COPModulating class (see convert_to_cop_modulating).

        Parameters
        ----------
        min_evaporator_temperature : float
            Minimum (average) evaporator temperature to consider in heating, i.e. the ground side [°C]
        max_evaporator_temperature : float
            Maximum (average) evaporator temperature to consider in heating, i.e. the ground side [°C]
        nb_of_elements : int
            Number of elements per temperature in the interpolation grid [-]
        nb_of_power_levels : int
            Number of heating capacities per temperature pair [-]
        default_condenser_temperature : float or np.ndarray
            Default fluid temperature in the condenser during heating [°C]
        delta_t_secondary : float
            Temperature difference over the condenser (secondary side during heating) [K]

        Returns
        -------
        COP
            COP object with the efficiency of the heat pump
        """
        return self.convert_to_cop_modulating(default_condenser_temperature, delta_t_secondary).convert_to_regular_COP(
            min_evaporator_temperature, max_evaporator_temperature, nb_of_elements, nb_of_power_levels
        )

    def __export__(self):
        return {'type': 'Modulating EER', 'efficiency model': 'model B'}
