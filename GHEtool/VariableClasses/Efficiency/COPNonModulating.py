import copy

import numpy as np
import matplotlib.pyplot as plt

from GHEtool.VariableClasses.Efficiency.COP import COP
from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
from scipy.spatial import QhullError
from typing import Union

from GHEtool.VariableClasses.Efficiency._Efficiency import _is_time_dependent, _get_time_dependent_temperature
from GHEtool.VariableClasses.Efficiency._ModelB import (
    capacity_plane,
    check_data,
    check_model_b_fit,
    check_model_b_range,
    check_quadratic_range,
    fit_capacity_plane,
    fit_model_b,
    heating_to_cooling,
    model_b_cop,
    operating_range,
    positive_power,
    warn_converted_eer,
    warn_quadratic_fallback,
    OPERATING_RANGE_MARGIN,
)

EFFICIENCY_MODELS = ('auto', 'quadratic')


def _cop_carnot(temp_eva: Union[float, np.ndarray], temp_cond: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
    """
    This function calculates the Carnot efficiency.

    Parameters
    ----------
    temp_eva : float, np.ndarray
        Average fluid temperature at the evaporator [°C]
    temp_cond : float, np.ndarray
        Average fluid temperature at the condenser [°C]

    Returns
    -------
    float, np.ndarray
        Carnot efficiency [-]

    Raises
    ------
    ValueError
        When the temperature at the condenser is lower than at the evaporator.
    """
    if np.all(temp_cond < temp_eva):
        raise ValueError('The temperature at the condenser should be higher than the evaporator.')
    return (temp_cond + 273.15) / (temp_cond - temp_eva)


class COPNonModulating:
    """
    Class for COP efficiency for non-modulating heat pumps.

    Two efficiency models are available:

    * the physical model ('model B', default when the data allows it): the electrical input is
      W = W0 + Q / (eta_i * COP_C_eff), with the effective temperature lift lift_eff = (T_c - T_e) + k * Q,
      the effective Carnot COP COP_C_eff = (T_c + 273.15 + k * Q / 2) / lift_eff and the efficiency of the compression
      eta_i = e0 + e1 * lift_eff. The four parameters (W0, k, e0, e1) are fitted to the data. The heating capacity Q
      is a plane Q(T_e, T_c) = a + b * T_e + c * T_c through the data, and since a non-modulating heat pump always runs
      at full capacity, the COP is evaluated at this capacity. This model needs at least 4 points at at least two
      evaporator temperatures.
    * the quadratic model: the ratio of the COP to the Carnot COP is a quadratic function of the temperature lift,
      fitted to at least three measuring points. The capacity is linearly interpolated between the data points.

    The model (Carnot efficiency, temperature lift and power) is always based on the average fluid
    temperatures in the condenser and evaporator. When a temperature difference over the secondary side
    (delta_t_secondary) is given, all secondary (condenser) temperatures that are given to or asked from this class
    are condenser outlet temperatures (i.e. supply temperatures). These are converted internally to average
    temperatures, so the efficiency is the same as when the average condenser temperatures were given directly.

    For dense manufacturer tables, the interpolation-based COP class can be more accurate, since it does not need a
    model, but it cannot extrapolate.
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
        efficiency_model: str = "auto",
    ) -> None:
        """
        Create an efficiency correlation based on the measuring points.

        Parameters
        ----------
        temp_cond : np.ndarray
            Condenser temperatures [°C]. These are average temperatures when delta_t_secondary is 0, and condenser
            outlet temperatures otherwise.
        temp_eva : np.ndarray
            Average evaporator temperatures [°C]
        power : np.ndarray
            Heat pump power values (heating capacity) [kW]
        efficiency : np.ndarray
            Heat pump efficiency values [-]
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
            Temperature difference over the condenser (secondary side) [K]. When this is larger than 0, all condenser
            temperatures are outlet temperatures, which are converted to average temperatures by subtracting
            half of this temperature difference.
        efficiency_model : str
            'auto' (default) uses the physical model (model B) when the data contains at least 4 points and at least
            2 different evaporator temperatures, and the quadratic model otherwise (with a HeatPumpDataWarning).
            'quadratic' always uses the quadratic model (the behaviour of GHEtool before v2.4.3).

        Raises
        ------
        ValueError
            If the efficiency model is not 'auto' or 'quadratic'.
            If the input arrays do not have equal lengths.
            If there are less than 3 different temperatures lifts defined.
            If not all condenser fluid temperatures are above the evaporator ones.
            Not all powers and efficiencies are above 0.
            If the temperature difference over the secondary side is negative.
        """
        if efficiency_model not in EFFICIENCY_MODELS:
            raise ValueError(f'The efficiency model should be one of {EFFICIENCY_MODELS}, not {efficiency_model}.')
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
        )
        check_data(
            self._temp_eva, self._temp_cond, self._efficiency, _cop_carnot(self._temp_eva, self._temp_cond), 'COP'
        )

        nb_of_evaporator_temperatures = np.unique(self._temp_eva).size
        if efficiency_model == 'auto' and self._efficiency.size >= 4 and nb_of_evaporator_temperatures >= 2:
            parameters, relative_errors = fit_model_b(self._temp_eva, self._temp_cond, self._power, self._efficiency)
            plane = fit_capacity_plane(self._temp_eva, self._temp_cond, self._power)
            check_model_b_fit(parameters, relative_errors, np.max(self._power))
            check_model_b_range(
                parameters,
                [plane],
                *operating_range(self._temp_eva, self._min_temperature, self._max_temperature, self._min_lift),
            )
            self._use_model_b(parameters, plane)
            return

        if efficiency_model == 'auto':
            warn_quadratic_fallback(self._efficiency.size, nb_of_evaporator_temperatures)
        check_quadratic_range(
            self.model,
            max(self._min_lift, self._min_temperature - np.max(self._temp_eva) - OPERATING_RANGE_MARGIN),
            self._max_temperature - np.min(self._temp_eva) + OPERATING_RANGE_MARGIN,
        )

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
    ) -> None:
        """
        This function checks and stores the data and creates the quadratic model and the capacity interpolation.
        The parameters are the same as for the constructor.

        Returns
        -------
        None
        """
        if not (temp_cond.size == temp_eva.size == power.size == efficiency.size):
            raise ValueError("All input arrays must have equal lengths.")

        if delta_t_secondary < 0:
            raise ValueError("The temperature difference over the secondary side should be positive.")
        self._delta_t_secondary = delta_t_secondary

        # internally, the model is based on the average condenser temperatures
        temp_cond = self._secondary_to_average(temp_cond)

        if np.unique(temp_cond - temp_eva).size < 3:
            raise ValueError("At least three different temperature lifts should be defined.")

        if not np.all(temp_cond > temp_eva):
            raise ValueError("All condenser fluid temperatures should be above the evaporator ones.")

        if not (np.all(efficiency > 0) and np.all(power > 0)):
            raise ValueError('All efficiencies and powers should be larger than 0.')

        # store variables (all temperatures are average temperatures)
        self._temp_cond = temp_cond
        self._temp_eva = temp_eva
        self._power = power
        self._efficiency = efficiency

        temperature_lift = temp_cond - temp_eva
        carnot_efficiency = _cop_carnot(temp_eva, temp_cond)

        relative_difference = efficiency / carnot_efficiency
        self._scatter = np.column_stack((temperature_lift, relative_difference))

        self.model = np.poly1d(np.polyfit(temperature_lift, relative_difference, deg=2))
        self._r_squared = 1 - np.sum((relative_difference - self.model(temperature_lift)) ** 2) / np.sum(
            (relative_difference - np.mean(relative_difference)) ** 2
        )

        self._power_points = np.column_stack((temp_eva, temp_cond))
        try:
            self._power_linear_interp = LinearNDInterpolator(self._power_points, power)
        except QhullError:  # pragma: no cover
            # degenerate/collinear point set — Delaunay can't triangulate;
            # fall back to nearest-neighbor everywhere
            self._power_linear_interp = None
        self._power_nearest_interp = NearestNDInterpolator(self._power_points, power)

        # defaults
        self._min_lift = min_temperature_lift
        # average condenser temperatures
        self._min_temperature = self._secondary_to_average(min_condenser_temperature)
        self._max_temperature = self._secondary_to_average(max_condenser_temperature)
        # the default secondary temperature is kept as given (outlet temperature when delta_t_secondary > 0)
        self._secondary_temp = default_condenser_temperature

        # quadratic model, unless model B is set
        self._efficiency_model = 'quadratic'
        self._model_b_parameters = None
        self._capacity_max = None

    def _use_model_b(self, parameters: np.ndarray, plane: np.ndarray) -> None:
        """
        This function sets the physical model (model B) as efficiency model.

        Parameters
        ----------
        parameters : np.ndarray
            Model parameters (W0, k, e0, e1)
        plane : np.ndarray
            Coefficients of the plane for the heating capacity (a, b, c)

        Returns
        -------
        None
        """
        self._efficiency_model = 'model B'
        self._model_b_parameters = parameters
        self._capacity_max = plane

    @classmethod
    def _from_model_b(
        cls,
        temp_cond: np.ndarray,
        temp_eva: np.ndarray,
        power: np.ndarray,
        efficiency: np.ndarray,
        parameters: np.ndarray,
        plane: np.ndarray,
        **kwargs,
    ) -> "COPNonModulating":
        """
        This function creates the class with a given physical model (model B), without fitting it again. It is used
        when converting an EER class into a COP class.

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
        plane : np.ndarray
            Coefficients of the plane for the heating capacity
        kwargs : dict
            The other arguments of the constructor (except efficiency_model)

        Returns
        -------
        COPNonModulating
        """
        cop = cls.__new__(cls)
        cop._setup(temp_cond, temp_eva, power, efficiency, **kwargs)
        cop._use_model_b(parameters, plane)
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

    def plot_efficiency_curve(self):
        """
        This function plots the efficiency of the data and of the model w.r.t. the Carnot efficiency, in function of
        the temperature lift. For the physical model, the model is shown at the data points, since it also depends on
        the evaporator temperature and the capacity.
        """
        plt.figure()
        plt.scatter([i[0] for i in self._scatter], [i[1] * 100 for i in self._scatter], label="Data points")

        if self._efficiency_model == 'quadratic':
            polyline = np.linspace(35 - 10, 65, 100)
            plt.plot(polyline, self.model(polyline) * 100, label="Fit")
        else:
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
            Value(s) for the part load. Used to determine the number of values.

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
        This function makes sure the secondary temperatures are within the minimum and maximum condenser temperatures
        and that the minimum lift is also ensured.

        Parameters
        ----------
        secondary_temperature : float, np.ndarray
            Average fluid temperatures at the condenser side of the heat pump [°C]

        Returns
        -------
        secondary_temperatures : float, np.ndarray
            Average fluid temperatures at the condenser side of the heat pump [°C]
        """

        # Make sure the secondary temperature is within the operating range
        secondary_temperature = np.maximum(secondary_temperature, self._min_temperature)
        secondary_temperature = np.minimum(secondary_temperature, self._max_temperature)

        return secondary_temperature

    def _get_efficiency(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        power: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> np.ndarray:
        """
        This function calculates the efficiency, with the help of the correlations it created.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary temperature of the heat pump for the efficiency calculation.
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary temperature of the heat pump for the efficiency calculation. This is an
            average temperature when delta_t_secondary is 0, and an outlet temperature otherwise.
        power : np.ndarray or float
            Value(s) for the part load data of the heat pump for the efficiency calculation.

        Returns
        -------
        Efficiency
            np.ndarray
        """
        _secondary_temperature = copy.copy(secondary_temperature)

        if secondary_temperature is None:
            _secondary_temperature = self._get_default_secondary_temperature(primary_temperature, power, **kwargs)
        _secondary_temperature = self._secondary_to_average(_secondary_temperature)

        # Ensure a minimum temperature lift of x K
        _secondary_temperature = np.maximum(_secondary_temperature, primary_temperature + self._min_lift)

        # Make sure the temperatures are within the working range of the heat pump
        _secondary_temperature = self._fit_within_range(_secondary_temperature)

        # Calculate Carnot efficiency
        cop_carnot = _cop_carnot(primary_temperature, _secondary_temperature)

        if self._efficiency_model == 'quadratic':
            return cop_carnot * self.model(_secondary_temperature - primary_temperature)

        # model B at full capacity
        capacity = positive_power(capacity_plane(self._capacity_max, primary_temperature, _secondary_temperature))
        return model_b_cop(self._model_b_parameters, primary_temperature, _secondary_temperature, capacity)

    def _get_max_power(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> np.ndarray:
        """
        This function returns the maximum available power for a certain primary and secondary temperature.
        For the quadratic model, Delaunay-based linear interpolation over the raw (evaporator, condenser) scatter is
        used, with nearest-neighbor fallback outside the convex hull (no extrapolation). For the physical model, the
        capacity plane is used.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary (evaporator) temperature of the heat pump.
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary (condenser) temperature of the heat pump. This is an average temperature
            when delta_t_secondary is 0, and an outlet temperature otherwise.

        Returns
        -------
        Max power
            np.ndarray or float
        """
        if secondary_temperature is None:
            secondary_temperature = self._get_default_secondary_temperature(primary_temperature, **kwargs)
        secondary_temperature = self._secondary_to_average(copy.copy(secondary_temperature))
        secondary_temperature = self._fit_within_range(secondary_temperature)

        primary_arr, secondary_arr = np.broadcast_arrays(
            np.asarray(primary_temperature, dtype=float), np.asarray(secondary_temperature, dtype=float)
        )
        scalar_input = primary_arr.ndim == 0

        if self._efficiency_model == 'model B':
            result = np.maximum(capacity_plane(self._capacity_max, primary_arr, secondary_arr), 0)
            return result.item() if scalar_input else result

        query = np.column_stack((np.atleast_1d(primary_arr).ravel(), np.atleast_1d(secondary_arr).ravel()))

        if self._power_linear_interp is not None:
            result = self._power_linear_interp(query)
        else:  # pragma: no cover
            result = np.full(len(query), np.nan)

        nan_mask = np.isnan(result)
        if nan_mask.any():  # pragma: no cover
            result[nan_mask] = self._power_nearest_interp(query[nan_mask])

        result = result.reshape(primary_arr.shape)
        return result.item() if scalar_input else result

    def get_COP(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        power: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> np.ndarray:
        """
        This function calculates the COP using the efficiency model (quadratic model and the Carnot efficiency, or
        the physical model at full capacity).

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary temperature of the heat pump for the COP calculation.
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary temperature of the heat pump for the COP calculation. This is an average
            temperature when delta_t_secondary is 0, and a condenser outlet temperature otherwise.
        power : np.ndarray or float
            Value(s) for the part load data of the heat pump for the COP calculation. (Not used)

        Raises
        ------
        ValueError
            When secondary_temperature is in the dataset, and it is not provided. Same for power.

        Returns
        -------
        COP
            np.ndarray
        """
        return self._get_efficiency(primary_temperature, secondary_temperature, power, **kwargs)

    def get_SCOP(
        self, power: np.ndarray, primary_temperature: np.ndarray, secondary_temperature: np.ndarray = None
    ) -> float:
        """
        This function calculates and returns the SCOP.

        Parameters
        ----------
        power : np.ndarray
            Array with the hourly secondary power of the heat pump [kW] (not used)
        primary_temperature : np.ndarray
            Values for the average primary temperature of the heat pump for the COP calculation [°C].
        secondary_temperature : np.ndarray
            Values for the secondary temperature of the heat pump for the COP calculation [°C]. This is an average
            temperature when delta_t_secondary is 0, and a condenser outlet temperature otherwise.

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

        # SCOP = sum(Q)/sum(W)
        w_array = np.array(power) / cop_array

        return np.sum(power) / np.sum(w_array)

    def convert_to_eer_non_modulating(
        self, default_evaporator_temperature: Union[float, np.ndarray] = 12, delta_t_secondary: float = 0.0
    ):
        """
        This function converts the current class to its equivalent EER class.
        During cooling, the condenser is connected to the borefield (primary side) and hence its temperatures are
        average temperatures, whereas the evaporator is connected to the building (secondary side).

        For the quadratic model, the data points are converted (EER = COP - 1 and Q_c = Q_h * (1 - 1/COP)) and a new
        quadratic model is fitted. For the physical model, the same model parameters are used and the EER follows
        from the exact energy balance Q_h = Q_c + W. Since a heat pump that runs in reverse is usually less efficient,
        this EER is an upper bound (a HeatPumpDataWarning is given).

        Parameters
        ----------
        default_evaporator_temperature : float or np.ndarray
            Default fluid temperature in the evaporator during cooling [°C]. This is an average temperature when
            delta_t_secondary is 0, and an evaporator outlet temperature otherwise.
        delta_t_secondary : float
            Temperature difference over the evaporator (secondary side during cooling) [K]

        Returns
        -------
        EERNonModulating
        """
        from GHEtool.VariableClasses.Efficiency.EERNonModulating import EERNonModulating

        if self._efficiency_model == 'model B':
            warn_converted_eer()
            power, efficiency = heating_to_cooling(self._power, self._efficiency)
            return EERNonModulating._from_model_b(
                temp_cond=self._temp_cond,
                # convert the average evaporator temperatures to outlet temperatures
                temp_eva=self._temp_eva - delta_t_secondary / 2,
                power=power,
                efficiency=efficiency,
                parameters=self._model_b_parameters,
                plane=self._capacity_max,
                min_temperature_lift=self._min_lift,
                max_condenser_temperature=self._max_temperature,
                min_condenser_temperature=self._min_temperature,
                default_evaporator_temperature=default_evaporator_temperature,
                delta_t_secondary=delta_t_secondary,
            )

        eer = EERNonModulating(
            temp_cond=self._temp_cond,
            # convert the average evaporator temperatures to outlet temperatures
            temp_eva=self._temp_eva - delta_t_secondary / 2,
            efficiency=self._efficiency - 1,  # EER = COP -1
            power=self._power * (1 - 1 / self._efficiency),  # Ql = Qh(1-1/COP)
            min_temperature_lift=self._min_lift,
            max_condenser_temperature=self._max_temperature,
            min_condenser_temperature=self._min_temperature,
            default_evaporator_temperature=default_evaporator_temperature,
            delta_t_secondary=delta_t_secondary,
            efficiency_model='quadratic',
        )
        return eer

    def convert_to_regular_COP(
        self, min_evaporator_temperature: float, max_evaporator_temperature: float, nb_of_elements: int = 10
    ) -> COP:
        """
        This function converts the current class to an equivalent COP class by creating an interpolation grid.

        Parameters
        ----------
        min_evaporator_temperature : float
            Minimum evaporator temperature to consider [°C]
        max_evaporator_temperature : float
            Maximum evaporator temperature to consider [°C]
        nb_of_elements : int
            Number of elements in the interpolation grid [-]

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
                data.append([eva_temp, cond_temp, self._get_max_power(eva_temp, cond_temp)])
                eff.append(self._get_efficiency(eva_temp, cond_temp))

        return COP(np.array(eff), np.array(data), True, True, default_secondary_temperature=self._secondary_temp)

    def convert_to_regular_EER(
        self,
        min_evaporator_temperature: float,
        max_evaporator_temperature: float,
        nb_of_elements: int = 10,
        default_evaporator_temperature: Union[float, np.ndarray] = 12,
        delta_t_secondary: float = 0.0,
    ):
        """
        This function converts the current class to an equivalent EER class by creating an interpolation grid. The
        class is first converted to its equivalent EERNonModulating class (see convert_to_eer_non_modulating).

        Parameters
        ----------
        min_evaporator_temperature : float
            Minimum evaporator (building side) temperature to consider [°C]. This is an average temperature when
            delta_t_secondary is 0, and an evaporator outlet temperature otherwise.
        max_evaporator_temperature : float
            Maximum evaporator (building side) temperature to consider [°C]. This is an average temperature when
            delta_t_secondary is 0, and an evaporator outlet temperature otherwise.
        nb_of_elements : int
            Number of elements in the interpolation grid [-]
        default_evaporator_temperature : float or np.ndarray
            Default fluid temperature in the evaporator during cooling [°C]
        delta_t_secondary : float
            Temperature difference over the evaporator (secondary side during cooling) [K]

        Returns
        -------
        EER
            EER object with the efficiency of the heat pump
        """
        return self.convert_to_eer_non_modulating(
            default_evaporator_temperature, delta_t_secondary
        ).convert_to_regular_EER(min_evaporator_temperature, max_evaporator_temperature, nb_of_elements)

    def __export__(self):
        return {'type': 'Non-modulating COP', 'efficiency model': self._efficiency_model}
