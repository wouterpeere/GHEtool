import copy

import numpy as np
import matplotlib.pyplot as plt

from typing import Union

from GHEtool.VariableClasses.Efficiency.COP import COP
from GHEtool.VariableClasses.Efficiency.COPNonModulating import _cop_carnot
from GHEtool.VariableClasses.Efficiency._Efficiency import _is_time_dependent, _get_time_dependent_temperature
from GHEtool.VariableClasses.Efficiency._ModelB import (
    capacity_plane,
    check_data,
    check_model_b_fit,
    check_model_b_range,
    check_modulation,
    cycling_efficiency,
    fit_capacity_plane,
    fit_model_b,
    heating_to_cooling,
    load_levels_per_pair,
    model_b_cop,
    operating_range,
    positive_power,
    warn_converted_eer,
)


class COPModulating:
    """
    Class for COP efficiency for modulating (variable speed) heat pumps, based on the physical model ('model B').

    The electrical input is W = W0 + Q / (eta_i * COP_C_eff), with the effective temperature lift
    lift_eff = (T_c - T_e) + k * Q, the effective Carnot COP COP_C_eff = (T_c + 273.15 + k * Q / 2) / lift_eff and the
    efficiency of the compression eta_i = e0 + e1 * lift_eff, so COP = Q / W. The four parameters (W0, k, e0, e1) are
    fitted to all data points. Per temperature pair, the lowest power in the data is the minimum load and the highest
    power the maximum load; planes Q(T_e, T_c) = a + b * T_e + c * T_c are fitted through these minima and maxima.

    The COP depends on the heating load Q:

    * Q_min <= Q <= Q_max: model B at Q;
    * Q < Q_min: the heat pump cycles on and off, COP = COP(Q_min) * CR / (cd * CR + 1 - cd) with CR = Q / Q_min
      (EN 14825);
    * Q > Q_max: model B at Q_max (the shortfall is handled elsewhere in GHEtool);
    * no load given: model B at Q_max.

    The data needs at least 4 points, at least 2 different condenser temperatures and at least one temperature pair
    with 2 different powers (load levels). For dense manufacturer tables, the interpolation-based COP class can be
    more accurate, since it does not need a model, but it cannot extrapolate.

    All temperatures in the model are average fluid temperatures. When a temperature difference over the secondary
    side (delta_t_secondary) is given, all secondary (condenser) temperatures that are given to or asked from this
    class are condenser outlet temperatures (i.e. supply temperatures), which are converted internally to average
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
        default_condenser_temperature: Union[float, np.ndarray] = 33.5,
        delta_t_secondary: float = 0.0,
        cd: float = 0.9,
    ) -> None:
        """
        Create an efficiency model based on the measuring points.

        Parameters
        ----------
        temp_cond : np.ndarray
            Condenser temperatures [°C]. These are average temperatures when delta_t_secondary is 0, and condenser
            outlet temperatures otherwise.
        temp_eva : np.ndarray
            Average evaporator temperatures [°C]
        power : np.ndarray
            Heating capacities (heat at the condenser) [kW]
        efficiency : np.ndarray
            COP values [-]
        min_temperature_lift : float
            The minimum temperature lift between the average evaporator and average condenser temperature
            of the heat pump [°C]
        min_condenser_temperature : float
            The lowest temperature the heat pump can deliver at the condenser [°C]. This is an average temperature
            when delta_t_secondary is 0, and an outlet temperature otherwise.
        max_condenser_temperature : float
            The highest temperature the heat pump can deliver at the condenser [°C]. This is an average temperature
            when delta_t_secondary is 0, and an outlet temperature otherwise.
        default_condenser_temperature : float or np.ndarray
            The default condenser temperature [°C]. This is an average temperature when delta_t_secondary is 0, and
            an outlet temperature otherwise.
        delta_t_secondary : float
            Temperature difference over the condenser (secondary side) [K]
        cd : float
            Degradation coefficient for on/off cycling below the minimum load (EN 14825), 0 < cd <= 1 [-]

        Raises
        ------
        ValueError
            If the input arrays do not have equal lengths.
            If there are less than 4 points, less than 2 different condenser temperatures, no temperature pair with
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
            default_condenser_temperature,
            delta_t_secondary,
            cd,
        )
        if np.unique(self._temp_cond).size < 2:
            raise ValueError('The modulating COP needs at least two different condenser temperatures.')

        check_data(
            self._temp_eva,
            self._temp_cond,
            self._efficiency,
            _cop_carnot(self._temp_eva, self._temp_cond),
            'COP',
            self._power,
        )

        parameters, relative_errors = fit_model_b(self._temp_eva, self._temp_cond, self._power, self._efficiency)
        pair_eva, pair_cond, pair_min, pair_max, single_power = load_levels_per_pair(
            self._temp_eva, self._temp_cond, self._power
        )
        plane_min = fit_capacity_plane(pair_eva, pair_cond, pair_min)
        plane_max = fit_capacity_plane(pair_eva, pair_cond, pair_max)

        check_model_b_fit(parameters, relative_errors, np.max(self._power))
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
        default_condenser_temperature: Union[float, np.ndarray] = 33.5,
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

        # internally, the model is based on the average condenser temperatures
        temp_cond = self._secondary_to_average(temp_cond)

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
        self._scatter = np.column_stack((temp_cond - temp_eva, efficiency / _cop_carnot(temp_eva, temp_cond)))

        # defaults
        self._min_lift = min_temperature_lift
        self._min_temperature = self._secondary_to_average(min_condenser_temperature)
        self._max_temperature = self._secondary_to_average(max_condenser_temperature)
        self._secondary_temp = default_condenser_temperature

    def _use_model_b(self, parameters: np.ndarray, plane_min: np.ndarray, plane_max: np.ndarray) -> None:
        """
        This function stores the parameters of the physical model.

        Parameters
        ----------
        parameters : np.ndarray
            Model parameters (W0, k, e0, e1)
        plane_min : np.ndarray
            Coefficients of the plane for the minimum heating capacity
        plane_max : np.ndarray
            Coefficients of the plane for the maximum heating capacity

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
    ) -> "COPModulating":
        """
        This function creates the class with a given physical model, without fitting it again. It is used when
        converting an EER class into a COP class.

        Parameters
        ----------
        temp_cond : np.ndarray
            Condenser temperatures [°C] (outlet temperatures when delta_t_secondary > 0)
        temp_eva : np.ndarray
            Average evaporator temperatures [°C]
        power : np.ndarray
            Heating capacities [kW]
        efficiency : np.ndarray
            COP values [-]
        parameters : np.ndarray
            Model parameters (W0, k, e0, e1)
        plane_min : np.ndarray
            Coefficients of the plane for the minimum heating capacity
        plane_max : np.ndarray
            Coefficients of the plane for the maximum heating capacity
        kwargs : dict
            The other arguments of the constructor

        Returns
        -------
        COPModulating
        """
        cop = cls.__new__(cls)
        cop._setup(temp_cond, temp_eva, power, efficiency, check_requirements=False, **kwargs)
        cop._use_model_b(parameters, plane_min, plane_max)
        return cop

    def _secondary_to_average(self, secondary_temperature: Union[float, list, np.ndarray]) -> Union[float, np.ndarray]:
        """
        This function converts a given secondary (condenser) temperature to the average condenser temperature.
        When delta_t_secondary is 0, the given temperature is already an average one.

        Parameters
        ----------
        secondary_temperature : float, list or np.ndarray
            Condenser temperature as given to this class [°C]

        Returns
        -------
        float or np.ndarray
            Average condenser temperature [°C]
        """
        if isinstance(secondary_temperature, (list, tuple)):
            secondary_temperature = np.asarray(secondary_temperature, dtype=float)
        if self._delta_t_secondary == 0:
            return secondary_temperature
        return secondary_temperature - self._delta_t_secondary / 2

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

    def _fit_within_range(self, secondary_temperature: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
        """
        This function makes sure the secondary temperatures are within the minimum and maximum condenser temperatures.

        Parameters
        ----------
        secondary_temperature : float, np.ndarray
            Average fluid temperatures at the condenser side of the heat pump [°C]

        Returns
        -------
        float, np.ndarray
            Average fluid temperatures at the condenser side of the heat pump [°C]
        """
        return np.minimum(np.maximum(secondary_temperature, self._min_temperature), self._max_temperature)

    def _secondary_temperature(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        power: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> Union[float, np.ndarray]:
        """
        This function returns the average condenser temperature as used in the model: the given (or default)
        secondary temperature, converted to an average temperature, with the minimum temperature lift and within the
        working range of the heat pump.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Average evaporator temperature [°C]
        secondary_temperature : np.ndarray or float
            Condenser temperature [°C]. This is an average temperature when delta_t_secondary is 0, and a condenser
            outlet temperature otherwise.
        power : np.ndarray or float
            Load [kW]. Used to determine the number of values of a time-dependent default secondary temperature.

        Returns
        -------
        float or np.ndarray
            Average condenser temperature [°C]
        """
        if secondary_temperature is None:
            secondary_temperature = self._get_default_secondary_temperature(primary_temperature, power, **kwargs)
        secondary_temperature = self._secondary_to_average(copy.copy(secondary_temperature))
        secondary_temperature = np.maximum(secondary_temperature, primary_temperature + self._min_lift)
        return self._fit_within_range(secondary_temperature)

    def _capacity(self, plane: np.ndarray, primary_temperature, secondary_temperature=None, **kwargs):
        """
        This function evaluates a capacity plane for the given primary and secondary temperature, with the secondary
        temperature within the condenser range (as for the non-modulating heat pump).

        Returns
        -------
        float or np.ndarray
            Capacity [kW]
        """
        if secondary_temperature is None:
            secondary_temperature = self._get_default_secondary_temperature(primary_temperature, **kwargs)
        secondary_temperature = self._fit_within_range(self._secondary_to_average(copy.copy(secondary_temperature)))
        primary_arr, secondary_arr = np.broadcast_arrays(
            np.asarray(primary_temperature, dtype=float), np.asarray(secondary_temperature, dtype=float)
        )
        result = np.maximum(capacity_plane(plane, primary_arr, secondary_arr), 0)
        return result.item() if result.ndim == 0 else result

    def _get_max_power(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> Union[float, np.ndarray]:
        """
        This function returns the maximum heating capacity for a certain primary and secondary temperature, from the
        plane through the maximum load of the data.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary (evaporator) temperature of the heat pump.
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary (condenser) temperature of the heat pump. This is an average temperature
            when delta_t_secondary is 0, and an outlet temperature otherwise.

        Returns
        -------
        float or np.ndarray
            Maximum heating capacity [kW]
        """
        return self._capacity(self._capacity_max, primary_temperature, secondary_temperature, **kwargs)

    def _get_min_power(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> Union[float, np.ndarray]:
        """
        This function returns the minimum heating capacity (lowest load before on/off cycling) for a certain primary
        and secondary temperature, from the plane through the minimum load of the data.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary (evaporator) temperature of the heat pump.
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary (condenser) temperature of the heat pump. This is an average temperature
            when delta_t_secondary is 0, and an outlet temperature otherwise.

        Returns
        -------
        float or np.ndarray
            Minimum heating capacity [kW]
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
        This function calculates the COP for the given temperatures and heating load.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary (evaporator) temperature of the heat pump [°C]
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary (condenser) temperature of the heat pump [°C]. This is an average temperature
            when delta_t_secondary is 0, and a condenser outlet temperature otherwise.
        power : np.ndarray or float
            Value(s) for the heating load [kW]. When None, the COP at the maximum capacity is returned.

        Returns
        -------
        float or np.ndarray
            COP [-]
        """
        secondary = self._secondary_temperature(primary_temperature, secondary_temperature, power, **kwargs)
        primary, secondary = np.broadcast_arrays(
            np.asarray(primary_temperature, dtype=float), np.asarray(secondary, dtype=float)
        )
        min_capacity = positive_power(capacity_plane(self._capacity_min, primary, secondary))
        max_capacity = positive_power(capacity_plane(self._capacity_max, primary, secondary))
        min_capacity = np.minimum(min_capacity, max_capacity)

        load = max_capacity if power is None else np.asarray(power, dtype=float)
        load, primary, secondary, min_capacity, max_capacity = np.broadcast_arrays(
            load, primary, secondary, min_capacity, max_capacity
        )
        capacity = np.minimum(np.maximum(load, min_capacity), max_capacity)
        cop = model_b_cop(self._model_b_parameters, primary, secondary, capacity)

        # on/off cycling below the minimum load (no load: no cycling losses)
        cycling = (load < min_capacity) & (load > 0)
        with np.errstate(divide='ignore', invalid='ignore'):
            cop = np.where(cycling, cycling_efficiency(cop, load, min_capacity, self._cd), cop)
        return cop.item() if cop.ndim == 0 else cop

    def get_COP(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        power: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> Union[float, np.ndarray]:
        """
        This function calculates the COP for the given temperatures and heating load. Between the minimum and maximum
        capacity, the physical model is used at the load. Below the minimum capacity, the heat pump cycles on and off:
        COP = COP(Q_min) * CR / (cd * CR + 1 - cd) with CR = Q / Q_min. Above the maximum capacity (or without a load),
        the COP at the maximum capacity is returned.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary (evaporator) temperature of the heat pump [°C]
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary (condenser) temperature of the heat pump [°C]. This is an average temperature
            when delta_t_secondary is 0, and a condenser outlet temperature otherwise.
        power : np.ndarray or float
            Value(s) for the heating load [kW]

        Returns
        -------
        float or np.ndarray
            COP [-]
        """
        return self._get_efficiency(primary_temperature, secondary_temperature, power, **kwargs)

    def get_SCOP(
        self, power: np.ndarray, primary_temperature: np.ndarray, secondary_temperature: np.ndarray = None
    ) -> float:
        """
        This function calculates and returns the SCOP: the sum of the heating load divided by the sum of the
        electrical input, with the part-load COP.

        Parameters
        ----------
        power : np.ndarray
            Array with the hourly heating load of the heat pump [kW]
        primary_temperature : np.ndarray
            Values for the average primary temperature of the heat pump [°C]
        secondary_temperature : np.ndarray
            Values for the secondary temperature of the heat pump [°C]. This is an average temperature when
            delta_t_secondary is 0, and a condenser outlet temperature otherwise.

        Raises
        ------
        ValueError
            When the length of all the arrays are not equal

        Returns
        -------
        SCOP
            float
        """
        if len(primary_temperature) != len(power) and (
            secondary_temperature is None or len(secondary_temperature) == len(power)
        ):
            raise ValueError('The hourly arrays should have equal length!')

        cop_array = self.get_COP(primary_temperature, secondary_temperature, power)
        return np.sum(power) / np.sum(np.array(power) / cop_array)

    def plot_efficiency_curve(self):
        """
        This function plots the efficiency of the data and of the model (at the data points) w.r.t. the Carnot
        efficiency, in function of the temperature lift.
        """
        plt.figure()
        plt.scatter(self._scatter[:, 0], self._scatter[:, 1] * 100, label="Data points")
        cop = model_b_cop(self._model_b_parameters, self._temp_eva, self._temp_cond, self._power)
        plt.scatter(
            self._scatter[:, 0],
            cop / _cop_carnot(self._temp_eva, self._temp_cond) * 100,
            marker='x',
            label="Fit (model B)",
        )
        plt.xlabel('Temperature lift [°C]')
        plt.ylabel('Real efficiency w.r.t. Carnot COP [%]')
        plt.legend()
        plt.show()

    def convert_to_eer_modulating(
        self, default_evaporator_temperature: Union[float, np.ndarray] = 12, delta_t_secondary: float = 0.0
    ):
        """
        This function converts the current class to its equivalent EER class, with the same model parameters. The
        EER follows from the exact energy balance Q_h = Q_c + W. Since a heat pump that runs in reverse is usually
        less efficient, this EER is an upper bound (a HeatPumpDataWarning is given).

        Parameters
        ----------
        default_evaporator_temperature : float or np.ndarray
            Default fluid temperature in the evaporator during cooling [°C]. This is an average temperature when
            delta_t_secondary is 0, and an evaporator outlet temperature otherwise.
        delta_t_secondary : float
            Temperature difference over the evaporator (secondary side during cooling) [K]

        Returns
        -------
        EERModulating
        """
        from GHEtool.VariableClasses.Efficiency.EERModulating import EERModulating

        warn_converted_eer()
        power, efficiency = heating_to_cooling(self._power, self._efficiency)
        return EERModulating._from_model_b(
            temp_cond=self._temp_cond,
            temp_eva=self._temp_eva - delta_t_secondary / 2,
            power=power,
            efficiency=efficiency,
            parameters=self._model_b_parameters,
            plane_min=self._capacity_min,
            plane_max=self._capacity_max,
            min_temperature_lift=self._min_lift,
            max_condenser_temperature=self._max_temperature,
            min_condenser_temperature=self._min_temperature,
            default_evaporator_temperature=default_evaporator_temperature,
            delta_t_secondary=delta_t_secondary,
            cd=self._cd,
        )

    def convert_to_regular_COP(
        self,
        min_evaporator_temperature: float,
        max_evaporator_temperature: float,
        nb_of_elements: int = 10,
        nb_of_power_levels: int = 5,
    ) -> COP:
        """
        This function converts the current class to an equivalent COP class by creating an interpolation grid, with
        nb_of_power_levels heating capacities between the minimum and maximum capacity for every temperature pair.

        Parameters
        ----------
        min_evaporator_temperature : float
            Minimum evaporator temperature to consider [°C]
        max_evaporator_temperature : float
            Maximum evaporator temperature to consider [°C]
        nb_of_elements : int
            Number of elements per temperature in the interpolation grid [-]
        nb_of_power_levels : int
            Number of heating capacities per temperature pair [-]

        Returns
        -------
        COP
            COP object with the efficiency of the heat pump. Its secondary temperatures are condenser outlet
            temperatures when delta_t_secondary > 0, and average temperatures otherwise.
        """
        eva_temperatures = np.linspace(min_evaporator_temperature, max_evaporator_temperature, nb_of_elements)
        # the grid is expressed in the condenser temperatures as given to this class (outlet when delta_t_secondary > 0)
        cond_temperatures = np.linspace(
            self._min_temperature + self._delta_t_secondary / 2,
            self._max_temperature + self._delta_t_secondary / 2,
            nb_of_elements,
        )

        data = []
        eff = []
        for eva_temp in eva_temperatures:
            for cond_temp in cond_temperatures:
                powers = np.linspace(
                    self._get_min_power(eva_temp, cond_temp),
                    self._get_max_power(eva_temp, cond_temp),
                    nb_of_power_levels,
                )
                for power in powers:
                    data.append([eva_temp, cond_temp, power])
                    eff.append(self._get_efficiency(eva_temp, cond_temp, power))

        return COP(np.array(eff), np.array(data), True, True, default_secondary_temperature=self._secondary_temp)

    def convert_to_regular_EER(
        self,
        min_evaporator_temperature: float,
        max_evaporator_temperature: float,
        nb_of_elements: int = 10,
        nb_of_power_levels: int = 5,
        default_evaporator_temperature: Union[float, np.ndarray] = 12,
        delta_t_secondary: float = 0.0,
    ):
        """
        This function converts the current class to an equivalent EER class by creating an interpolation grid. The
        class is first converted to its equivalent EERModulating class (see convert_to_eer_modulating).

        Parameters
        ----------
        min_evaporator_temperature : float
            Minimum evaporator (building side) temperature to consider [°C]
        max_evaporator_temperature : float
            Maximum evaporator (building side) temperature to consider [°C]
        nb_of_elements : int
            Number of elements per temperature in the interpolation grid [-]
        nb_of_power_levels : int
            Number of cooling capacities per temperature pair [-]
        default_evaporator_temperature : float or np.ndarray
            Default fluid temperature in the evaporator during cooling [°C]
        delta_t_secondary : float
            Temperature difference over the evaporator (secondary side during cooling) [K]

        Returns
        -------
        EER
            EER object with the efficiency of the heat pump
        """
        return self.convert_to_eer_modulating(default_evaporator_temperature, delta_t_secondary).convert_to_regular_EER(
            min_evaporator_temperature, max_evaporator_temperature, nb_of_elements, nb_of_power_levels
        )

    def __export__(self):
        return {'type': 'Modulating COP', 'efficiency model': 'model B'}
