"""
This file contains the code for the optimisation function of the borefield configuration.
"""

import copy

import numpy as np

from GHEtool import Borefield
from GHEtool.VariableClasses.BaseClass import UnsolvableOptimalFieldError
from GHEtool.VariableClasses.FlowData import *
import pygfunction as gt
import optuna

optuna.logging.disable_default_handler()


def _find_borefield(borefield, n_1, n_2, b_1, b_2, shape, **kwargs) -> gt.borefield.Borefield:
    if shape < 1:
        return gt.borefield.Borefield.L_shaped_field(n_1, n_2, b_1, b_2, 100, borefield.D, borefield.r_b)
    elif shape < 2:
        return gt.borefield.Borefield.U_shaped_field(n_1, n_2, b_1, b_2, 100, borefield.D, borefield.r_b)
    elif shape < 3:
        return gt.borefield.Borefield.box_shaped_field(n_1, n_2, b_1, b_2, 100, borefield.D, borefield.r_b)
    elif shape < 4:
        return gt.borefield.Borefield.rectangle_field(n_1, n_2, b_1, b_2, 100, borefield.D, borefield.r_b)
    else:
        return gt.borefield.Borefield.staggered_rectangle_field(
            n_1, n_2, b_1, b_2, 100, borefield.D, borefield.r_b, False
        )


def _check_identical_field(new_params: dict, seen_params: set) -> bool:
    if tuple(sorted(new_params.items())) in seen_params:
        return False
    for param in seen_params:
        temp = {'shape': param[-1][1], 'n_1': param[2][1], 'b_1': param[0][1], 'n_2': param[3][1], 'b_2': param[1][1]}

        # check for line
        if (new_params.get('n_1') == 1 or new_params.get('n_2') == 1) and (
            temp.get('n_1') == 1 or temp.get('n_2') == 1
        ):
            nb_new = max(new_params.get('n_1'), new_params.get('n_2'))
            distance = new_params.get('b_1') if nb_new == new_params.get('n_1') else new_params.get('b_2')
            if nb_new == max(temp.get('n_1'), temp.get('n_2')) and distance == (
                temp.get('b_1') if nb_new == temp.get('n_1') else temp.get('b_2')
            ):
                return False

        # check for symmetrical solution in case of dense, rectangle, box or L
        if new_params.get('shape') in (0, 2, 3, 4):
            if new_params.get('shape') == temp.get('shape') and (
                (
                    new_params.get('n_1') == temp.get('n_1')
                    and new_params.get('n_2') == temp.get('n_2')
                    and new_params.get('b_1') == temp.get('b_1')
                    and new_params.get('b_2') == temp.get('b_2')
                )
                or (
                    new_params.get('n_1') == temp.get('n_2')
                    and new_params.get('n_2') == temp.get('n_1')
                    and new_params.get('b_1') == temp.get('b_2')
                    and new_params.get('b_2') == temp.get('b_1')
                )
            ):
                return False
    return True


def optimise_borefield_configuration(
    borefield: Borefield,
    l_1_max: float,
    l_2_max: float,
    b_min: float,
    b_max: float,
    b_step: float,
    h_min: float,
    h_max: float,
    nb_min: int = 1,
    nb_max: int = 999,
    nb_of_trials: int = 100,
    types: list = [0, 1, 2, 3, 4],
    size_L3: bool = True,
    optimise: str = 'length',
    dense: bool = False,
    max_dp: float = 1e10,
    **kwargs,
) -> list:
    """
    This function calculates the optimal borefield configuration within a certain area.
    This is done using the hyperparameter optimization framework optuna.

    Parameters
    ----------
    borefield
    l_1_max : float
        Maximum size in the length direction [m]
    l_2_max : float
        Maximum size in the width direction [m]
    b_min : float
        Minimum borehole spacing [m]
    b_max : float
        Maximum borehole spacing [m]
    b_step : float
        Step size borehole spacing [m]
    h_min : float
        Minimum borehole depth [m]
    h_max : float
        Maximum borehole depth [m]
    nb_min : int
        Minimum number of boreholes [-]
    nb_max : int
        Maximum number of boreholes [-]
    nb_of_trials : int
        Number of trials [-]
    types : list
        List with the shapes of the borefields that should be investigated, where type 0: L, type 1: U,
                type 2: box, type 3: rectangle, type 4: staggered
    size_L3 : bool
        True if L3 sizing should be used.
    optimise : str
        'Length' if the borefield should be optimised for the minimum borehole length, 'number' when the
        minimum number of boreholes should be selected.
    dense : bool
        True if the staggered configuration is dense.
    max_dp : float
        Maximum pressure drop of the probe [kPa]

    Returns
    -------
    List
        List with found solutions, from optimal to less optimal. Each element in the list is a tuple which consists of
        the total borehole length, borefield configuration, number of boreholes and pygfunction borefield object.

    Raises
    ------
    UnsolvableOptimalFieldError
        When it is infeasible to find an optimal borefield size given the parameters
    """

    if 'flow_field' in kwargs:
        raise AttributeError(
            'flow_field is no longer an option to this function. Please define your borefield with a flow rate '
            'per borefield to achieve the same result.'
        )

    # set a theoretical maximum value of the total borehole length
    max_value = int(l_1_max / b_min) * int(l_2_max / b_min) * h_max

    # copy borefield
    borefield_temp = copy.deepcopy(borefield)

    def f(n_1: int, n_2: int, b_1: float, b_2: float, h_min: float, h_max: float, shape: int) -> tuple:
        """
        This function calculates the required borehole depth for a certain set of input parameters.

        Parameters
        ----------
        n_1 : int
            Number of boreholes in the length direction [-]
        n_2 : int
            Number of boreholes in the width direction [-]
        b_1 : float
            Borehole spacing in the length direction [-]
        b_2 : float
            Borehole spacing in the width direction [-]
        h_min : float
            Minimum borehole depth [m]
        h_max : float
            Maximum borehole depth [m]
        shape : int
            Shape of the borefield, where type 0: L, type 1: U, type 2: box, type 3: rectangle, type 4: staggered

        Returns
        -------
        tuple
            Total borehole length [m], number of boreholes [-]
        """
        borefield_temp.borefield = _find_borefield(borefield, n_1, n_2, b_1, b_2, shape)
        # set description
        borefield_temp._borefield_description = {'B_1': b_1, 'B_2': b_2, 'N_1': n_1, 'N_2': n_2, 'type': shape}

        try:
            if borefield_temp.number_of_boreholes < nb_min or borefield_temp.number_of_boreholes > nb_max:
                return max_value * 2, max_value * 2
            if h_min == h_max:
                # only the number of boreholes can vary, no need for the simulation
                length = 0
            else:
                if size_L3:
                    length = borefield_temp.size_L3(optimise=True)
                else:
                    length = borefield_temp.size_L4(optimise=True)
            if (
                not borefield_temp.borehole.use_constant_Rb
                and borefield_temp.borehole.pipe_data.pressure_drop(
                    borefield_temp.fluid_data,
                    borefield_temp.flow_data,
                    length,
                    power=max(borefield_temp.load.max_peak_extraction, borefield_temp.load.max_peak_injection),
                    temperature=borefield_temp.Tf_min,
                    nb_of_boreholes=borefield_temp.number_of_boreholes,
                )
                > max_dp
            ):
                return max_value * 2, max_value * 2
            if h_min <= length + borefield_temp.D <= h_max:
                return length * borefield_temp.number_of_boreholes, borefield_temp.number_of_boreholes
            elif length + borefield_temp.D <= h_min:
                # check min length
                borefield_temp._calculate_temperature_profile(h_min - borefield_temp.D, hourly=not size_L3, sizing=True)
                if (
                    borefield_temp.results.min_temperature + borefield_temp._calculation_setup.atol
                    > borefield_temp.Tf_min
                    and borefield_temp.results.max_temperature - borefield_temp._calculation_setup.atol
                    < borefield_temp.Tf_max
                ):
                    return (
                        h_min - borefield_temp.D
                    ) * borefield_temp.number_of_boreholes, borefield_temp.number_of_boreholes
            return max_value * 2, max_value * 2
        except:
            return max_value * 2, max_value * 2

    def objective(trial: optuna.Trial):
        # Suggest shape first because b_2 depends on it
        shape = trial.suggest_categorical('shape', types)

        # Suggest b_1 and n_1
        b_1 = trial.suggest_float('b_1', b_min, b_max, step=b_step)
        max_n_1 = int(l_1_max / b_1) + 1
        n_1 = trial.suggest_int('n_1', 1, max_n_1)

        # For shape 4 and dense, enforce b_2 = b_1
        if shape == 4 and dense:
            b_2 = b_1
        else:
            b_2 = trial.suggest_float('b_2', b_min, b_max, step=b_step)

        max_n_2 = int(l_2_max / b_2) + 1
        n_2 = trial.suggest_int('n_2', 1, max_n_2)

        # Evaluate
        total_length, number = f(n_1, n_2, b_1, b_2, h_min, h_max, shape)

        trial.set_user_attr("n_boreholes", number)
        trial.set_user_attr("total_length", total_length)

        return total_length if optimise == 'length' else number

    sampler = optuna.samplers.TPESampler(seed=42)
    study = optuna.create_study(sampler=sampler)
    study.optimize(objective, n_trials=nb_of_trials)
    results = []

    seen_params = set()
    seen_values = set()

    for trial in study.trials:
        if trial.values is None:
            continue  # pragma: no cover

        params = trial.params
        total_length = trial.user_attrs.get('total_length')
        n_boreholes = trial.user_attrs.get('n_boreholes')

        # box with a length/width of 2 should be rectangle
        if params.get('shape') == 2 and (params.get('n_1') == 2 or params.get('n_2') == 2):
            params['shape'] = 3  # pragma: no cover

        # make hashable, order independent
        params_key = tuple(sorted(params.items()))

        # keep only if both value and params are new
        if (
            _check_identical_field(params, seen_params)
            and (n_boreholes, total_length) not in seen_values
            and total_length != max_value * 2
        ):
            seen_params.add(params_key)
            seen_values.add((n_boreholes, total_length))
            results.append((total_length, params, n_boreholes if n_boreholes is not None else n_boreholes))

    if optimise == 'length':
        # x = (objective_value, params, total_length, n_boreholes)
        results.sort(key=lambda x: (x[0], x[2]))
    else:
        results.sort(key=lambda x: (x[2], x[0]))

    def find_borefield(params: dict, total_borehole_length: float) -> gt.borefield.Borefield:
        """
        This function returns the pygfunction borefield objects for the given parameters.
        Parameters
        ----------
        params : dict
            Dictionary with the required borehole parameters (shape, n_1, n_2, b_1, b_2)
        total_borehole_length : float
            Total borehole length [m]

        Returns
        -------
        gt.borefield.Borefield
            pygfunction borefield object
        """
        # return optimised field
        if params['shape'] < 1:
            temp = gt.borefield.Borefield.L_shaped_field(
                params['n_1'],
                params['n_2'],
                params['b_1'],
                params['b_2'],
                total_borehole_length,
                borefield.D,
                borefield.r_b,
            )
            temp.H = total_borehole_length / temp.nBoreholes
            return temp
        elif params['shape'] < 2:
            temp = gt.borefield.Borefield.U_shaped_field(
                params['n_1'],
                params['n_2'],
                params['b_1'],
                params['b_2'],
                total_borehole_length,
                borefield.D,
                borefield.r_b,
            )
            temp.H = total_borehole_length / temp.nBoreholes
            return temp
        elif params['shape'] < 3:
            temp = gt.borefield.Borefield.box_shaped_field(
                params['n_1'],
                params['n_2'],
                params['b_1'],
                params['b_2'],
                total_borehole_length,
                borefield.D,
                borefield.r_b,
            )
            temp.H = total_borehole_length / temp.nBoreholes
            return temp
        elif params['shape'] < 4:
            temp = gt.borefield.Borefield.rectangle_field(
                params['n_1'],
                params['n_2'],
                params['b_1'],
                params['b_2'],
                total_borehole_length,
                borefield.D,
                borefield.r_b,
            )
            temp.H = total_borehole_length / temp.nBoreholes
            return temp
        else:
            if dense:
                temp = gt.borefield.Borefield.staggered_rectangle_field(
                    params['n_1'],
                    params['n_2'],
                    params['b_1'],
                    params['b_1'],
                    total_borehole_length,
                    borefield.D,
                    borefield.r_b,
                    False,
                )
            else:
                temp = gt.borefield.Borefield.staggered_rectangle_field(
                    params['n_1'],
                    params['n_2'],
                    params['b_1'],
                    params['b_2'],
                    total_borehole_length,
                    borefield.D,
                    borefield.r_b,
                    False,
                )
            temp.H = total_borehole_length / temp.nBoreholes
            return temp

    if len(results) == 0:
        # no solution is found
        raise UnsolvableOptimalFieldError

    # (total borehole length, configuration, number of boreholes, pygfunction borefield)
    return [(i[0], i[1], i[2], find_borefield(i[1], i[0])) for i in results]


def brute_force_config(
    borefield: Borefield,
    l_1_max: float,
    l_2_max: float,
    b_min: float,
    b_max: float,
    b_step: float,
    h_min: float,
    h_max: float,
    types: list = [0, 1, 2, 3, 4],
    size_L3: bool = True,
    optimise: str = 'length',
):
    borefield_temp = copy.deepcopy(borefield)

    # set vars
    nb_of_boreholes = 999
    total_length = 1e9
    params = None

    for shape in types:
        for b_1 in np.arange(b_min, b_max + 0.1, b_step):
            for b_2 in np.arange(b_min, b_max + 0.1, b_step):
                for n_1 in range(1, int(l_1_max / b_1) + 1):
                    for n_2 in range(1, int(l_2_max / b_2) + 1):
                        borefield_temp.borefield = _find_borefield(borefield, n_1, n_2, b_1, b_2, shape)
                        # set description
                        borefield_temp._borefield_description = {
                            'B_1': b_1,
                            'B_2': b_2,
                            'N_1': n_1,
                            'N_2': n_2,
                            'type': shape,
                        }
                        try:
                            if size_L3:
                                length = borefield_temp.size_L3(optimise=True)
                            else:  # pragma: no cover
                                length = borefield_temp.size_L4(optimise=True)
                            if h_min <= length + borefield_temp.D <= h_max:
                                if optimise == 'length':
                                    if length * borefield_temp.number_of_boreholes < total_length:
                                        total_length = length * borefield_temp.number_of_boreholes
                                        nb_of_boreholes = borefield_temp.number_of_boreholes
                                        params = [n_1, n_2, b_1, b_2, shape]
                                else:
                                    if borefield_temp.number_of_boreholes < nb_of_boreholes:
                                        total_length = length * borefield_temp.number_of_boreholes
                                        nb_of_boreholes = borefield_temp.number_of_boreholes
                                        params = [n_1, n_2, b_1, b_2, shape]
                        except:
                            pass
    borefield = _find_borefield(borefield, *params)
    borefield.H = total_length / nb_of_boreholes
    return (total_length, params, nb_of_boreholes, borefield)
