"""
This module contains a physical model for the efficiency of a heat pump ('model B'), together with its fit, the
capacity maps, the conversion between heating and cooling and the checks on heat pump data. It is used by the
COPNonModulating, EERNonModulating, COPModulating and EERModulating classes.

All temperatures are mean fluid temperatures [°C] and all powers are in kW. The model is always formulated for heating,
with T_e the mean evaporator temperature, T_c the mean condenser temperature and Q the heating capacity (condenser heat):

    lift_eff   = (T_c - T_e) + k * Q
    COP_C_eff  = (T_c + 273.15 + k * Q / 2) / lift_eff
    eta_i      = e0 + e1 * lift_eff
    W          = W0 + Q / (eta_i * COP_C_eff)
    COP        = Q / W

with the parameters W0 (constant electrical consumption, e.g. pumps and controls [kW]), k (temperature penalty of the
heat exchangers per kW of heating capacity [K/kW]) and e0, e1 (the efficiency of the compression w.r.t. the Carnot
cycle, as a linear function of the effective temperature lift).

In cooling, the same refrigerant cycle runs with swapped roles: the evaporator is connected to the building (secondary
side) and the condenser to the ground (primary side). Since the heat at the condenser equals the cooling load plus the
electrical input, the cooling efficiency follows from the heating model without extra data (exact energy balance).
"""

import warnings

import numpy as np

from scipy.optimize import least_squares
from typing import Tuple, Union

KELVIN = 273.15
# names of the model parameters, in the order of the parameter array
PARAMETER_NAMES = ('W0', 'k', 'e0', 'e1')
# relative tolerance to decide that a fitted parameter is at one of its bounds
_BOUND_TOLERANCE = 1e-4
# limits for the quality of the fit (relative COP error)
MAX_RMSE = 0.05
MAX_ERROR = 0.15
# the operating range is the evaporator range of the data, extended with this temperature difference [K]
OPERATING_RANGE_MARGIN = 5
# number of points per dimension to check the operating range
_NB_OF_CHECK_POINTS = 21
# ratio of the minimum and maximum load above which a heat pump hardly modulates
MAX_MODULATION_RATIO = 0.8


class HeatPumpDataWarning(UserWarning):
    """
    Warning for heat pump data that is physically doubtful, too sparse or not well described by the efficiency model.
    """


def model_b_isentropic_efficiency(
    parameters: np.ndarray,
    temp_eva: Union[float, np.ndarray],
    temp_cond: Union[float, np.ndarray],
    power: Union[float, np.ndarray],
) -> Union[float, np.ndarray]:
    """
    This function calculates the efficiency of the compression w.r.t. the Carnot cycle, eta_i = e0 + e1 * lift_eff.

    Parameters
    ----------
    parameters : np.ndarray
        Model parameters (W0, k, e0, e1)
    temp_eva : float or np.ndarray
        Mean evaporator temperature [°C]
    temp_cond : float or np.ndarray
        Mean condenser temperature [°C]
    power : float or np.ndarray
        Heating capacity [kW]

    Returns
    -------
    float or np.ndarray
        Efficiency of the compression w.r.t. the Carnot cycle [-]
    """
    _, k, e0, e1 = parameters
    return e0 + e1 * ((temp_cond - temp_eva) + k * power)


def model_b_electrical_power(
    parameters: np.ndarray,
    temp_eva: Union[float, np.ndarray],
    temp_cond: Union[float, np.ndarray],
    power: Union[float, np.ndarray],
) -> Union[float, np.ndarray]:
    """
    This function calculates the electrical input of the heat pump in heating with model B:

        lift_eff  = (T_c - T_e) + k * Q
        COP_C_eff = (T_c + 273.15 + k * Q / 2) / lift_eff
        eta_i     = e0 + e1 * lift_eff
        W         = W0 + Q / (eta_i * COP_C_eff)

    Parameters
    ----------
    parameters : np.ndarray
        Model parameters (W0, k, e0, e1)
    temp_eva : float or np.ndarray
        Mean evaporator temperature [°C]
    temp_cond : float or np.ndarray
        Mean condenser temperature [°C]
    power : float or np.ndarray
        Heating capacity (heat at the condenser) [kW]

    Returns
    -------
    float or np.ndarray
        Electrical input [kW]
    """
    w0, k, e0, e1 = parameters
    lift = (temp_cond - temp_eva) + k * power
    cop_carnot = (temp_cond + KELVIN + k * power / 2) / lift
    eta = e0 + e1 * lift
    return w0 + power / (eta * cop_carnot)


def model_b_cop(
    parameters: np.ndarray,
    temp_eva: Union[float, np.ndarray],
    temp_cond: Union[float, np.ndarray],
    power: Union[float, np.ndarray],
) -> Union[float, np.ndarray]:
    """
    This function calculates the COP of the heat pump with model B, COP = Q / W.

    Parameters
    ----------
    parameters : np.ndarray
        Model parameters (W0, k, e0, e1)
    temp_eva : float or np.ndarray
        Mean evaporator temperature [°C]
    temp_cond : float or np.ndarray
        Mean condenser temperature [°C]
    power : float or np.ndarray
        Heating capacity (heat at the condenser) [kW]

    Returns
    -------
    float or np.ndarray
        COP [-]
    """
    return power / model_b_electrical_power(parameters, temp_eva, temp_cond, power)


def model_b_bounds(max_power: float) -> Tuple[np.ndarray, np.ndarray]:
    """
    This function returns the lower and upper bounds of the model parameters (W0, k, e0, e1).

    Parameters
    ----------
    max_power : float
        Highest heating capacity in the data [kW]

    Returns
    -------
    np.ndarray, np.ndarray
        Lower and upper bounds
    """
    return (
        np.array([0, 0, 0.05, -0.05]),
        np.array([0.2 * max_power, 60 / max_power, 1.0, 0.05]),
    )


def fit_model_b(
    temp_eva: np.ndarray, temp_cond: np.ndarray, power: np.ndarray, cop: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """
    This function fits the parameters of model B to heating data, by minimising the relative COP error
    COP_model / COP_data - 1 with scipy.optimize.least_squares.

    Parameters
    ----------
    temp_eva : np.ndarray
        Mean evaporator temperatures [°C]
    temp_cond : np.ndarray
        Mean condenser temperatures [°C]
    power : np.ndarray
        Heating capacities (heat at the condenser) [kW]
    cop : np.ndarray
        COP values [-]

    Returns
    -------
    np.ndarray, np.ndarray
        Fitted parameters (W0, k, e0, e1) and the relative COP error at every data point [-]
    """
    max_power = np.max(power)
    lower, upper = model_b_bounds(max_power)
    start = np.array([0.02 * max_power, 5 / max_power, 0.6, 0])

    def residuals(parameters):
        return model_b_cop(parameters, temp_eva, temp_cond, power) / cop - 1

    result = least_squares(residuals, start, bounds=(lower, upper))
    return result.x, residuals(result.x)


def fit_capacity_plane(temp_eva: np.ndarray, temp_cond: np.ndarray, power: np.ndarray) -> np.ndarray:
    """
    This function fits a plane Q(T_e, T_c) = a + b * T_e + c * T_c through the capacity data with least squares.
    When the data does not span both temperatures, the terms that cannot be determined are left out (and set to 0).

    Parameters
    ----------
    temp_eva : np.ndarray
        Mean evaporator temperatures [°C]
    temp_cond : np.ndarray
        Mean condenser temperatures [°C]
    power : np.ndarray
        Heating capacities [kW]

    Returns
    -------
    np.ndarray
        Coefficients (a, b, c) of the plane
    """
    columns = [np.ones(len(power))]
    terms = [0]
    if np.unique(temp_eva).size > 1:
        columns.append(temp_eva)
        terms.append(1)
    if np.unique(temp_cond).size > 1:
        columns.append(temp_cond)
        terms.append(2)
    design = np.column_stack(columns)
    if np.linalg.matrix_rank(design) < design.shape[1]:
        # both temperatures change together, so only one of them can be used
        design = design[:, :-1]
        terms = terms[:-1]
    coefficients = np.zeros(3)
    coefficients[terms] = np.linalg.lstsq(design, power, rcond=None)[0]
    return coefficients


def capacity_plane(
    coefficients: np.ndarray, temp_eva: Union[float, np.ndarray], temp_cond: Union[float, np.ndarray]
) -> Union[float, np.ndarray]:
    """
    This function evaluates a capacity plane Q(T_e, T_c) = a + b * T_e + c * T_c.

    Parameters
    ----------
    coefficients : np.ndarray
        Coefficients (a, b, c) of the plane
    temp_eva : float or np.ndarray
        Mean evaporator temperature [°C]
    temp_cond : float or np.ndarray
        Mean condenser temperature [°C]

    Returns
    -------
    float or np.ndarray
        Heating capacity [kW]
    """
    return coefficients[0] + coefficients[1] * temp_eva + coefficients[2] * temp_cond


def cooling_to_heating(power_cooling: np.ndarray, eer: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    This function converts cooling data into the equivalent heating data of the same refrigerant cycle:
    Q_h = Q_c * (1 + 1 / EER) and COP = EER + 1.

    Parameters
    ----------
    power_cooling : np.ndarray
        Cooling capacities (heat at the evaporator) [kW]
    eer : np.ndarray
        EER values [-]

    Returns
    -------
    np.ndarray, np.ndarray
        Heating capacities (heat at the condenser) [kW] and COP values [-]
    """
    return power_cooling * (1 + 1 / eer), eer + 1


def heating_to_cooling(power_heating: np.ndarray, cop: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    This function converts heating data into the equivalent cooling data of the same refrigerant cycle:
    Q_c = Q_h * (1 - 1 / COP) and EER = COP - 1.

    Parameters
    ----------
    power_heating : np.ndarray
        Heating capacities (heat at the condenser) [kW]
    cop : np.ndarray
        COP values [-]

    Returns
    -------
    np.ndarray, np.ndarray
        Cooling capacities (heat at the evaporator) [kW] and EER values [-]
    """
    return power_heating * (1 - 1 / cop), cop - 1


def model_b_heating_power_for_cooling(
    parameters: np.ndarray,
    temp_eva: Union[float, np.ndarray],
    temp_cond: Union[float, np.ndarray],
    power_cooling: Union[float, np.ndarray],
    tolerance: float = 1e-13,
    max_iterations: int = 200,
) -> Union[float, np.ndarray]:
    """
    This function calculates the heat at the condenser for a given cooling load, by solving
    Q_h = Q_c + W(T_e, T_c, Q_h) with a fixed-point iteration. This converges since dW/dQ_h < 1.

    Parameters
    ----------
    parameters : np.ndarray
        Model parameters (W0, k, e0, e1)
    temp_eva : float or np.ndarray
        Mean evaporator temperature, i.e. the building side in cooling [°C]
    temp_cond : float or np.ndarray
        Mean condenser temperature, i.e. the ground side in cooling [°C]
    power_cooling : float or np.ndarray
        Cooling load (heat at the evaporator) [kW]
    tolerance : float
        Relative tolerance on the heat at the condenser [-]
    max_iterations : int
        Maximum number of iterations [-]

    Returns
    -------
    float or np.ndarray
        Heat at the condenser [kW]
    """
    power_heating = power_cooling + model_b_electrical_power(parameters, temp_eva, temp_cond, power_cooling)
    for _ in range(max_iterations):
        new_power_heating = power_cooling + model_b_electrical_power(parameters, temp_eva, temp_cond, power_heating)
        converged = np.all(np.abs(new_power_heating - power_heating) <= tolerance * np.maximum(1, new_power_heating))
        power_heating = new_power_heating
        if converged:
            break
    return power_heating


def model_b_eer(
    parameters: np.ndarray,
    temp_eva: Union[float, np.ndarray],
    temp_cond: Union[float, np.ndarray],
    power_cooling: Union[float, np.ndarray],
) -> Union[float, np.ndarray]:
    """
    This function calculates the EER for a cooling load with the (heating) model B parameters, using the energy
    balance Q_h = Q_c + W. EER = Q_c / W.

    Parameters
    ----------
    parameters : np.ndarray
        Model parameters (W0, k, e0, e1)
    temp_eva : float or np.ndarray
        Mean evaporator temperature, i.e. the building side in cooling [°C]
    temp_cond : float or np.ndarray
        Mean condenser temperature, i.e. the ground side in cooling [°C]
    power_cooling : float or np.ndarray
        Cooling load (heat at the evaporator) [kW]

    Returns
    -------
    float or np.ndarray
        EER [-]
    """
    power_heating = model_b_heating_power_for_cooling(parameters, temp_eva, temp_cond, power_cooling)
    return power_cooling / model_b_electrical_power(parameters, temp_eva, temp_cond, power_heating)


def cooling_capacity(
    parameters: np.ndarray,
    plane: np.ndarray,
    temp_eva: Union[float, np.ndarray],
    temp_cond: Union[float, np.ndarray],
) -> Union[float, np.ndarray]:
    """
    This function calculates the cooling capacity that corresponds to a heating capacity plane:
    Q_c = Q_h(T_e, T_c) - W(T_e, T_c, Q_h).

    Parameters
    ----------
    parameters : np.ndarray
        Model parameters (W0, k, e0, e1)
    plane : np.ndarray
        Coefficients of the heating capacity plane
    temp_eva : float or np.ndarray
        Mean evaporator temperature, i.e. the building side in cooling [°C]
    temp_cond : float or np.ndarray
        Mean condenser temperature, i.e. the ground side in cooling [°C]

    Returns
    -------
    float or np.ndarray
        Cooling capacity [kW]
    """
    power_heating = positive_power(capacity_plane(plane, temp_eva, temp_cond))
    return power_heating - model_b_electrical_power(parameters, temp_eva, temp_cond, power_heating)


def positive_power(power: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
    """
    This function limits a capacity to a small positive value, so that the efficiency can always be calculated.
    A capacity plane that becomes negative on the operating range is reported when the efficiency class is created.

    Parameters
    ----------
    power : float or np.ndarray
        Capacity [kW]

    Returns
    -------
    float or np.ndarray
        Capacity of at least 1e-6 kW
    """
    return np.maximum(power, 1e-6)


def cycling_efficiency(
    efficiency_at_min: Union[float, np.ndarray],
    power: Union[float, np.ndarray],
    min_power: Union[float, np.ndarray],
    cd: float,
) -> Union[float, np.ndarray]:
    """
    This function calculates the efficiency of an on/off cycling heat pump below its minimum load, according to
    EN 14825: efficiency = efficiency(Q_min) * CR / (cd * CR + 1 - cd), with CR = Q / Q_min the capacity ratio.

    Parameters
    ----------
    efficiency_at_min : float or np.ndarray
        Efficiency at the minimum load [-]
    power : float or np.ndarray
        Load [kW]
    min_power : float or np.ndarray
        Minimum load of the heat pump [kW]
    cd : float
        Degradation coefficient [-]

    Returns
    -------
    float or np.ndarray
        Efficiency [-]
    """
    capacity_ratio = power / min_power
    return efficiency_at_min * capacity_ratio / (cd * capacity_ratio + 1 - cd)


def _load_levels(temp_eva: np.ndarray, temp_cond: np.ndarray, power: np.ndarray) -> np.ndarray:
    """
    This function returns the rank of every power within its temperature pair (0 for the lowest power).

    Parameters
    ----------
    temp_eva : np.ndarray
        Evaporator temperatures [°C]
    temp_cond : np.ndarray
        Condenser temperatures [°C]
    power : np.ndarray
        Powers [kW]

    Returns
    -------
    np.ndarray
        Load level of every point [-]
    """
    levels = np.zeros(len(power), dtype=int)
    for pair in set(zip(temp_eva, temp_cond)):
        mask = (temp_eva == pair[0]) & (temp_cond == pair[1])
        levels[mask] = np.searchsorted(np.unique(power[mask]), power[mask])
    return levels


def _has_trend(group: np.ndarray, temperature: np.ndarray, efficiency: np.ndarray, sign: int) -> bool:
    """
    This function checks, within groups of points, if the efficiency of neighbouring points changes with the
    temperature in the given direction (sign = 1: rises with the temperature, sign = -1: falls with the temperature).

    Parameters
    ----------
    group : np.ndarray
        Group label of every point
    temperature : np.ndarray
        Temperature along which the neighbours are compared [°C]
    efficiency : np.ndarray
        Efficiencies [-]
    sign : int
        Direction of the trend to detect

    Returns
    -------
    bool
        True if the trend occurs somewhere
    """
    for label in np.unique(group, axis=0):
        mask = np.all(group == label, axis=1)
        order = np.argsort(temperature[mask], kind='stable')
        temperatures, efficiencies = temperature[mask][order], efficiency[mask][order]
        steps = np.diff(temperatures) > 0
        if np.any(sign * np.diff(efficiencies)[steps] > 0):
            return True
    return False


def check_data(
    temp_eva: np.ndarray,
    temp_cond: np.ndarray,
    efficiency: np.ndarray,
    carnot_efficiency: np.ndarray,
    efficiency_name: str,
    power: np.ndarray = None,
) -> None:
    """
    This function checks heat pump data for physically doubtful values and warns with a HeatPumpDataWarning for:
    duplicate points with different efficiencies, efficiencies at or above the Carnot efficiency, efficiencies that
    rise with the condenser temperature or fall with the evaporator temperature, and data with only one evaporator
    temperature.

    Parameters
    ----------
    temp_eva : np.ndarray
        Mean evaporator temperatures [°C]
    temp_cond : np.ndarray
        Mean condenser temperatures [°C]
    efficiency : np.ndarray
        Efficiencies [-]
    carnot_efficiency : np.ndarray
        Carnot efficiencies at the data points [-]
    efficiency_name : str
        Name of the efficiency (COP or EER), used in the messages
    power : np.ndarray
        Powers [kW]. Only given for modulating heat pumps, for which the power is part of the data point.

    Returns
    -------
    None
    """
    temp_eva = np.asarray(temp_eva, dtype=float)
    temp_cond = np.asarray(temp_cond, dtype=float)
    efficiency = np.asarray(efficiency, dtype=float)
    points = [temp_eva, temp_cond] if power is None else [temp_eva, temp_cond, np.asarray(power, dtype=float)]
    points = np.column_stack(points)

    _, inverse = np.unique(points, axis=0, return_inverse=True)
    inverse = np.ravel(inverse)
    if any(np.unique(efficiency[inverse == label]).size > 1 for label in np.unique(inverse)):
        warnings.warn(
            f'The heat pump data contains the same {"temperature and power " if power is not None else "temperature "}'
            f'point more than once, with a different {efficiency_name}. Please remove the duplicate points or check '
            f'whether they were measured under different conditions.',
            HeatPumpDataWarning,
        )

    if np.any(efficiency >= carnot_efficiency):
        warnings.warn(
            f'The {efficiency_name} of {np.sum(efficiency >= carnot_efficiency)} data point(s) is equal to or higher '
            f'than the Carnot {efficiency_name}, which is physically impossible. Please check whether the temperatures '
            f'are mean fluid temperatures in °C and whether the efficiency belongs to the right temperatures.',
            HeatPumpDataWarning,
        )

    levels = np.zeros(len(efficiency)) if power is None else _load_levels(temp_eva, temp_cond, np.asarray(power))
    level_text = ' (and load level)' if power is not None else ''
    if _has_trend(np.column_stack((temp_eva, levels)), temp_cond, efficiency, 1):
        warnings.warn(
            f'At a constant evaporator temperature{level_text}, the {efficiency_name} rises with the condenser '
            f'temperature for some neighbouring data points. This is not physical. Please check the data for typing '
            f'errors or points that were measured under different conditions.',
            HeatPumpDataWarning,
        )
    if _has_trend(np.column_stack((temp_cond, levels)), temp_eva, efficiency, -1):
        warnings.warn(
            f'At a constant condenser temperature{level_text}, the {efficiency_name} falls with the evaporator '
            f'temperature for some neighbouring data points. This is not physical. Please check the data for typing '
            f'errors or points that were measured under different conditions.',
            HeatPumpDataWarning,
        )

    if np.unique(temp_eva).size == 1:
        warnings.warn(
            'The heat pump data contains only one evaporator temperature, so the efficiency at other source '
            'temperatures is an extrapolation and uncertain. Please add data at a second evaporator temperature, '
            'if available.',
            HeatPumpDataWarning,
        )


def check_model_b_fit(parameters: np.ndarray, relative_errors: np.ndarray, max_power: float) -> None:
    """
    This function checks the fit of model B and warns with a HeatPumpDataWarning when a parameter ends at one of its
    bounds or when the fit quality is poor (relative COP RMSE > 5 % or a single point > 15 %).

    Parameters
    ----------
    parameters : np.ndarray
        Fitted model parameters (W0, k, e0, e1)
    relative_errors : np.ndarray
        Relative COP error at every data point [-]
    max_power : float
        Highest heating capacity in the data [kW]

    Returns
    -------
    None
    """
    lower, upper = model_b_bounds(max_power)
    tolerance = _BOUND_TOLERANCE * (upper - lower)
    at_bound = [
        f'{name} = {value:.4g}'
        for name, value, low, high, tol in zip(PARAMETER_NAMES, parameters, lower, upper, tolerance)
        if value <= low + tol or value >= high - tol
    ]
    if at_bound:
        warnings.warn(
            f'The fitted heat pump model has parameters at their bound ({", ".join(at_bound)}). This is typical for '
            f'seasonal values (e.g. SCOP or MCS data) instead of steady-state values measured according to EN 14511. '
            f'The efficiency can be less accurate outside the data. Please use steady-state data, if available.',
            HeatPumpDataWarning,
        )

    rmse = np.sqrt(np.mean(relative_errors**2))
    max_error = np.max(np.abs(relative_errors))
    if rmse > MAX_RMSE or max_error > MAX_ERROR:
        warnings.warn(
            f'The heat pump model does not fit the data well (relative RMSE of {rmse * 100:.1f} %, largest error '
            f'{max_error * 100:.1f} %). Please check the data for errors or points that were measured under different '
            f'conditions. For dense manufacturer tables, the interpolation-based COP or EER class can be used instead.',
            HeatPumpDataWarning,
        )


def operating_range(
    temp_eva: np.ndarray, min_condenser_temperature: float, max_condenser_temperature: float, min_lift: float
) -> Tuple[np.ndarray, np.ndarray]:
    """
    This function returns a grid over the operating range of the heat pump: the evaporator range of the data,
    extended with 5 K on both sides, combined with the condenser range. The condenser temperatures are limited in the
    same way as when the efficiency is calculated (minimum temperature lift and the condenser range).

    Parameters
    ----------
    temp_eva : np.ndarray
        Mean evaporator temperatures of the data [°C]
    min_condenser_temperature : float
        Minimum mean condenser temperature [°C]
    max_condenser_temperature : float
        Maximum mean condenser temperature [°C]
    min_lift : float
        Minimum temperature lift [K]

    Returns
    -------
    np.ndarray, np.ndarray
        Mean evaporator and condenser temperatures of the grid points [°C]
    """
    eva, cond = np.meshgrid(
        np.linspace(
            np.min(temp_eva) - OPERATING_RANGE_MARGIN, np.max(temp_eva) + OPERATING_RANGE_MARGIN, _NB_OF_CHECK_POINTS
        ),
        np.linspace(min_condenser_temperature, max_condenser_temperature, _NB_OF_CHECK_POINTS),
    )
    eva, cond = eva.ravel(), cond.ravel()
    cond = np.minimum(
        np.maximum(np.maximum(cond, eva + min_lift), min_condenser_temperature), max_condenser_temperature
    )
    mask = cond > eva
    return eva[mask], cond[mask]


def check_model_b_range(
    parameters: np.ndarray,
    planes: list,
    temp_eva: np.ndarray,
    temp_cond: np.ndarray,
) -> None:
    """
    This function checks model B on the operating range and warns with a HeatPumpDataWarning when the efficiency
    w.r.t. the Carnot cycle is not between 0 and 1, or when a capacity plane is not positive.

    Parameters
    ----------
    parameters : np.ndarray
        Model parameters (W0, k, e0, e1)
    planes : list
        Coefficients of the capacity planes (maximum and, for modulating heat pumps, minimum capacity)
    temp_eva : np.ndarray
        Mean evaporator temperatures of the operating range [°C]
    temp_cond : np.ndarray
        Mean condenser temperatures of the operating range [°C]

    Returns
    -------
    None
    """
    capacities = [capacity_plane(plane, temp_eva, temp_cond) for plane in planes]
    if any(np.any(capacity <= 0) for capacity in capacities):
        warnings.warn(
            'The capacity map of the heat pump becomes zero or negative on its operating range (evaporator range of '
            'the data ± 5 K and the condenser range). Please add data that covers the operating range, or limit the '
            'minimum and maximum condenser temperature.',
            HeatPumpDataWarning,
        )
    eta = np.concatenate(
        [
            model_b_isentropic_efficiency(parameters, temp_eva, temp_cond, positive_power(capacity))
            for capacity in capacities
        ]
    )
    if np.any(eta <= 0) or np.any(eta >= 1):
        warnings.warn(
            f'The efficiency of the heat pump w.r.t. the Carnot cycle lies outside 0 and 1 on its operating range '
            f'(between {np.min(eta):.3f} and {np.max(eta):.3f}), which is not physical. The model is extrapolated too '
            f'far: please add data that covers the operating range, or limit the minimum and maximum condenser '
            f'temperature.',
            HeatPumpDataWarning,
        )


def check_quadratic_range(model: np.poly1d, min_lift: float, max_lift: float) -> None:
    """
    This function checks the quadratic model (efficiency w.r.t. Carnot as a function of the temperature lift) on the
    operating range and warns with a HeatPumpDataWarning when this efficiency is not between 0 and 1.

    Parameters
    ----------
    model : np.poly1d
        Quadratic model
    min_lift : float
        Minimum temperature lift of the operating range [K]
    max_lift : float
        Maximum temperature lift of the operating range [K]

    Returns
    -------
    None
    """
    eta = model(np.linspace(min_lift, max(min_lift, max_lift), _NB_OF_CHECK_POINTS))
    if np.any(eta <= 0) or np.any(eta >= 1):
        warnings.warn(
            f'The quadratic efficiency model gives an efficiency w.r.t. the Carnot cycle outside 0 and 1 on the '
            f'operating range (between {np.min(eta):.3f} and {np.max(eta):.3f}), which is not physical. Please add '
            f'data that covers the operating range (temperature lifts between {min_lift:.1f} and {max_lift:.1f} K).',
            HeatPumpDataWarning,
        )


def warn_quadratic_fallback(nb_of_points: int, nb_of_evaporator_temperatures: int) -> None:
    """
    This function warns that the quadratic model is used instead of model B, and why.

    Parameters
    ----------
    nb_of_points : int
        Number of data points
    nb_of_evaporator_temperatures : int
        Number of distinct evaporator temperatures in the data

    Returns
    -------
    None
    """
    reason = (
        f'the data contains less than 4 points ({nb_of_points})'
        if nb_of_points < 4
        else 'the data contains only one evaporator temperature'
    )
    warnings.warn(
        f'The physical heat pump model needs at least 4 data points at at least 2 evaporator temperatures. Since '
        f'{reason}, the quadratic model is used instead. Please add data to use the physical model, or set '
        f'efficiency_model="quadratic" to use the quadratic model without this warning.',
        HeatPumpDataWarning,
    )


def warn_converted_eer() -> None:
    """
    This function warns that an EER that is converted from heating data is an upper bound.

    Returns
    -------
    None
    """
    warnings.warn(
        'The EER is converted from heating data with an exact energy balance. This is an upper bound, since a heat '
        'pump that runs in reverse is usually less efficient. When cooling data is available, please give it to '
        'the EER class directly.',
        HeatPumpDataWarning,
    )


def check_modulation(
    temp_eva: np.ndarray,
    temp_cond: np.ndarray,
    min_power: np.ndarray,
    max_power: np.ndarray,
    single_power: bool,
    plane_min: np.ndarray,
    plane_max: np.ndarray,
    range_eva: np.ndarray,
    range_cond: np.ndarray,
) -> None:
    """
    This function checks the load levels of a modulating heat pump and warns with a HeatPumpDataWarning for
    temperature pairs with a single power, a minimum capacity plane that is not below the maximum capacity plane on
    the operating range, and a heat pump that hardly modulates (Q_min / Q_max > 0.8 at all pairs).

    Parameters
    ----------
    temp_eva : np.ndarray
        Mean evaporator temperature of every temperature pair [°C]
    temp_cond : np.ndarray
        Mean condenser temperature of every temperature pair [°C]
    min_power : np.ndarray
        Lowest power of every temperature pair [kW]
    max_power : np.ndarray
        Highest power of every temperature pair [kW]
    single_power : bool
        True if there are temperature pairs with a single power
    plane_min : np.ndarray
        Coefficients of the minimum capacity plane
    plane_max : np.ndarray
        Coefficients of the maximum capacity plane
    range_eva : np.ndarray
        Mean evaporator temperatures of the operating range [°C]
    range_cond : np.ndarray
        Mean condenser temperatures of the operating range [°C]

    Returns
    -------
    None
    """
    if single_power:
        warnings.warn(
            'Some temperature pairs of the modulating heat pump have a single power. These points are used for the '
            'efficiency model, but not for the minimum and maximum capacity. Please add the minimum and maximum load '
            'at these temperatures, if available.',
            HeatPumpDataWarning,
        )
    if np.any(capacity_plane(plane_min, range_eva, range_cond) >= capacity_plane(plane_max, range_eva, range_cond)):
        warnings.warn(
            'The minimum capacity of the modulating heat pump is not below its maximum capacity everywhere on the '
            'operating range. Please check the powers of the minimum and maximum load in the data.',
            HeatPumpDataWarning,
        )
    if np.all(min_power / max_power > MAX_MODULATION_RATIO):
        warnings.warn(
            f'The minimum load of the heat pump is more than {MAX_MODULATION_RATIO * 100:.0f} % of its maximum load '
            f'at all temperatures, so it hardly modulates. Please consider the non-modulating efficiency class.',
            HeatPumpDataWarning,
        )


def load_levels_per_pair(
    temp_eva: np.ndarray, temp_cond: np.ndarray, power: np.ndarray
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, bool]:
    """
    This function determines the minimum and maximum load of every temperature pair: the lowest and highest power.

    Parameters
    ----------
    temp_eva : np.ndarray
        Mean evaporator temperatures [°C]
    temp_cond : np.ndarray
        Mean condenser temperatures [°C]
    power : np.ndarray
        Powers [kW]

    Returns
    -------
    np.ndarray, np.ndarray, np.ndarray, np.ndarray, bool
        Evaporator and condenser temperature of the pairs with at least two different powers, their minimum and
        maximum power, and whether there are pairs with a single power.
    """
    pairs = np.unique(np.column_stack((temp_eva, temp_cond)), axis=0)
    result = []
    single_power = False
    for eva, cond in pairs:
        powers = power[(temp_eva == eva) & (temp_cond == cond)]
        if np.unique(powers).size < 2:
            single_power = True
            continue
        result.append((eva, cond, np.min(powers), np.max(powers)))
    result = np.array(result).reshape(-1, 4)
    return result[:, 0], result[:, 1], result[:, 2], result[:, 3], single_power
