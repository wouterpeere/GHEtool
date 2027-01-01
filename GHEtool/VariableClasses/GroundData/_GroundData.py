import abc
import math
import warnings

import numpy as np
from abc import ABC
from GHEtool.VariableClasses.BaseClass import BaseClass
from typing import List, Tuple, Union


class GroundLayer(BaseClass):
    """
    Contains the information about a certain ground layer.
    """

    __slots__ = (
        "k_s",
        "volumetric_heat_capacity",
        "thickness",
        "temperature",
        "darcy_velocity",
        "flow_direction",
    )

    def __init__(
        self,
        k_s: float = None,
        volumetric_heat_capacity: float = 2.4 * 10**6,
        thickness: float = None,
        temperature: float = None,
        darcy_velocity: float = 0.0,
        flow_direction: float = 0.0,
    ):
        """

        Parameters
        ----------
        k_s : float
            Layer thermal conductivity [W/(m·K)]
        volumetric_heat_capacity : float
            Layer volumetric heat capacity [J/(m³·K)]
        thickness : float
            Layer thickness [m]. None is assumed infinite depth
        temperature : float
            Temperature of this ground layer at the beginning [°C]
        darcy_velocity : float
            Darcy flux of the groundwater in this layer [m/s] (not the pore velocity). 0 means no groundwater flow
        flow_direction : float
            Direction the groundwater flows towards [°], counter-clockwise from the x-axis

        Raises
        ------
        ValueError
            When the Darcy flux is negative

        Notes
        -----
        The groundwater flow is only taken into account when the g-function option 'groundwater_flow' is True. In that
        case, the volumetric heat capacity should be that of the saturated ground.
        """
        if not darcy_velocity >= 0:
            raise ValueError(f'The Darcy velocity {darcy_velocity} is smaller than 0.')
        self.k_s: float = self.non_negative(k_s)
        self.volumetric_heat_capacity: float = self.non_negative(volumetric_heat_capacity)
        self.thickness: float = self.non_negative(thickness)
        self.temperature: float = temperature
        self.darcy_velocity: float = darcy_velocity
        self.flow_direction: float = flow_direction

    def non_negative(self, value: float) -> float:
        """
        This function returns the value if the value > 0.
        Otherwise, an error is raised.

        Parameters
        ----------
        value : float
            Value to be checked

        Returns
        -------
        float
            Value

        Raises
        ------
        ValueError
            When the value equals 0 or is smaller
        """
        if value is None or value > 0:
            return value
        raise ValueError(f'The value {value} is smaller or equal to 0.')

    def __eq__(self, other):
        if not isinstance(other, self.__class__):
            return False
        for i in self.__slots__:
            if getattr(self, i) != getattr(other, i):
                return False
        return True

    def __export__(self):
        result = {
            'Thickness [m]': self.thickness,
            'Conductivity [W/(m·K)]': self.k_s,
            'Volumetric heat capacity [MJ/(m³·K)]': self.volumetric_heat_capacity / 10**6,
        }
        if self.temperature is not None:
            result['Temperature [°C]'] = self.temperature
        result.update(self._export_flow())
        return result

    def _export_flow(self) -> dict:
        """
        This function returns the groundwater flow entries for the export.

        Returns
        -------
        dict
            Darcy velocity and flow direction. Empty when there is no groundwater flow in this layer
        """
        if self.darcy_velocity > 0:
            return {
                'Darcy velocity [m/s]': self.darcy_velocity,
                'Groundwater flow direction [°]': self.flow_direction,
            }
        return {}


class _GroundData(BaseClass, ABC):
    """
    Contains information regarding the ground data of the borefield.
    """

    __slots__ = 'layers', 'layer_depths', 'variable_Tg', 'Tg', 'last_layer_infinite'

    RHO_CP_WATER: float = 4.18e6  # volumetric heat capacity of water [J/(m³·K)]
    THRESHOLD_OPPOSING_FLOW: float = 1e-8  # Darcy flux from which there is a warning for opposing flows [m/s]

    def __init__(self, k_s: float = None, volumetric_heat_capacity: float = 2.4 * 10**6):
        """

        Parameters
        ----------
        k_s : float
            Ground thermal conductivity [W/mK]
        volumetric_heat_capacity : float
            The volumetric heat capacity of the ground [J/m3K]
        """

        self.layers: List[GroundLayer] = []
        self.layer_depths: list = []
        self.variable_Tg: bool = False
        self.Tg: float = 10
        self.last_layer_infinite: bool = True  # assumes that the last ground layer is infinite

        if k_s is not None:
            self.add_layer_on_bottom(GroundLayer(k_s, volumetric_heat_capacity, thickness=None))

    def add_layer_on_top(self, layer: Union[GroundLayer, List[GroundLayer]]) -> None:
        """
        This function adds a ground layer on the top of the array. This hence becomes the highest
        ground layer.

        Parameters
        ----------
        layer : GroundLayer or list of ground layers
            GroundLayer object with thermal properties of this layer

        Returns
        -------
        None

        Raises
        ------
        ValueError
            When you add a ground layer with no specified depth and there are already ground layers in the array
        """
        if not isinstance(layer, GroundLayer):
            for i in layer:
                self.add_layer_on_top(i)
            return
        # check if previous layer has a thickness different from None
        if np.any(self.layers):
            if layer.thickness is None:
                raise ValueError('You cannot add a layer on top of another layer if you have an undetermined depth.')

        self.layers.insert(0, layer)
        self._update_layer_depths()

    def add_layer_on_bottom(self, layer: Union[GroundLayer, List[GroundLayer]]) -> None:
        """
        This function adds a ground layer on the bottom of the array. This hence becomes the deepest
        ground layer.

        Parameters
        ----------
        layer : GroundLayer or list of ground layers
            GroundLayer object with thermal properties of this layer

        Returns
        -------
        None

        Raises
        ------
        ValueError
            When you add a ground layer on the bottom of a layer which has no predefined depth
        """
        if not isinstance(layer, GroundLayer):
            for i in layer:
                self.add_layer_on_bottom(i)
            return
        # check if previous layer has a thickness different from None
        if np.any(self.layers):
            if self.layers[-1].thickness is None:
                raise ValueError('You cannot add a layer on bottom of a layer which has un undetermined depth.')

        self.layers.append(layer)
        self._update_layer_depths()

    def _update_layer_depths(self) -> None:
        """
        This function updates the layer depths, i.e. the depth [m] of the top of every ground layer.

        Returns
        -------
        None
        """
        self.layer_depths = [0]
        for layer in self.layers[:-1]:
            self.layer_depths.append(self.layer_depths[-1] + layer.thickness)

    def check_depth(self, depth: float) -> bool:
        """
        Checks if the depth is correct.
        A depth is False when it is lower than 0 or it exceeds the deepest ground layer and
        last_layer_infinite is set to False.

        Parameters
        ----------
        depth : float
            Borehole depth [m]

        Returns
        -------
        bool
            True if the depth is valid

        Raises
        ------
        ValueError
            When a depth is requested that is either smaller than zero or larger than the maximum depth.
        """
        if not np.any(self.layers):
            raise ValueError('There is no ground data available.')

        if self.layers[-1].thickness is None:
            # last layer is unbounded
            return True

        highest_depth = self.layer_depths[-1] + self.layers[-1].thickness
        if depth <= highest_depth:
            return True

        if not self.last_layer_infinite:
            raise ValueError(
                f'The depth of {depth}m exceeds the maximum depth that is provided: {highest_depth}m. '
                f'One can set the last_layer_infinite assumption to True in the ground class.'
            )

        warnings.warn(
            f'The depth of {depth}m exceeds the maximum depth that is provided: {highest_depth}m. '
            f'In order to continue, it is assumed the deepest layer is infinite.'
        )
        return True

    def calculate_value(
        self, thickness_list: list, cumulative_thickness_list: list, y_range: list, depth: float, start_depth: float
    ) -> float:
        """
        This function calculates the average value of a certain y_range of values for a certain depth,
        given the thickness of the ground layers.

        Parameters
        ----------
        thickness_list : list
            List of all the layer thicknesses
        cumulative_thickness_list : list
            Cumulative sum of all the layer thicknesses
        y_range : list
            Range with the values for each layer
        depth : float
            Depth of the borehole [m]
        start_depth : float
            Depth at which the borehole starts [m]

        Returns
        -------
        float
            Calculated value for either k_s or volumetric heat capacity
        """
        if depth <= 0:
            # For negative values, the first conductivity is returned
            return y_range[0]

        # raise error when the start_depth is larger or equal to the end_depth
        if depth - start_depth <= 0:
            raise ValueError('The length of the borehole is 0.')

        result_buried = 0
        result_depth = 0

        if start_depth == 0:
            result_buried = 0
        else:
            idx_of_layer_in_which_H_falls = [i for i, v in enumerate(cumulative_thickness_list) if v <= start_depth][-1]
            for idx, val in enumerate(y_range[:idx_of_layer_in_which_H_falls]):
                result_buried += val * thickness_list[idx + 1] / start_depth

            result_buried += (
                y_range[idx_of_layer_in_which_H_falls]
                * (start_depth - cumulative_thickness_list[idx_of_layer_in_which_H_falls])
                / start_depth
            )

        idx_of_layer_in_which_H_falls = [i for i, v in enumerate(cumulative_thickness_list) if v <= depth][-1]
        for idx, val in enumerate(y_range[:idx_of_layer_in_which_H_falls]):
            result_depth += val * thickness_list[idx + 1] / depth

        result_depth += (
            y_range[idx_of_layer_in_which_H_falls]
            * (depth - cumulative_thickness_list[idx_of_layer_in_which_H_falls])
            / depth
        )

        return (result_depth * depth - result_buried * start_depth) / (depth - start_depth)

    def k_s(self, depth: float = 100, start_depth: float = 0) -> float:
        """
        Returns the ground thermal conductivity in W/mK for a given depth.

        Parameters
        ----------
        depth : float
            Depth of the borehole [m]
        start_depth : float
            Depth at which the borehole starts [m]

        Returns
        -------
        float
            Ground thermal conductivity in W/mK for a given depth.
        """
        self.check_depth(depth)
        if len(self.layers) == 1 and (self.layers[0].thickness is None or self.last_layer_infinite):
            return self.layers[0].k_s
        return self.calculate_value(
            [0] + [layer.thickness for layer in self.layers],
            self.layer_depths,
            [layer.k_s for layer in self.layers],
            depth,
            start_depth,
        )

    def volumetric_heat_capacity(self, depth: float = 100, start_depth: float = 0) -> float:
        """
        Returns the ground volumetric heat capacity in J/m³K for a given depth.

        Parameters
        ----------
        depth : float
            Depth of the borehole [m]
        start_depth : float
            Depth at which the borehole starts [m]

        Returns
        -------
        float
            Ground volumetric heat capacity in J/m³K for a given depth.
        """
        self.check_depth(depth)
        if len(self.layers) == 1 and (self.layers[0].thickness is None or self.last_layer_infinite):
            return self.layers[0].volumetric_heat_capacity
        return self.calculate_value(
            [0] + [layer.thickness for layer in self.layers],
            self.layer_depths,
            [layer.volumetric_heat_capacity for layer in self.layers],
            depth,
            start_depth,
        )

    def alpha(self, depth: float = 100, start_depth: float = 0) -> float:
        """
        Returns the ground thermal diffusivity in m²/s for a given depth.
        If no volumetric heat capacity or conductivity is given, None is returned.

        Parameters
        ----------
        depth : float
            Depth of the borehole [m]
        start_depth : float
            Depth at which the borehole starts [m]

        Returns
        -------
        float
            Ground thermal diffusivity in m²/s for a given depth.
        """

        if not np.any(self.layers):
            return None
        else:
            return self.k_s(depth, start_depth) / self.volumetric_heat_capacity(depth, start_depth)  # m2/s

    def groundwater_flow(self, depth: float = 100, start_depth: float = 0) -> List[Tuple[float, float, float, float]]:
        """
        Returns the groundwater flow per ground layer between start_depth and depth.

        Parameters
        ----------
        depth : float
            Depth of the borehole [m]
        start_depth : float
            Depth at which the borehole starts [m]

        Returns
        -------
        list of tuples
            (depth_top [m], depth_bottom [m], U [m/s], direction [rad]) for every layer that overlaps with the borehole,
            clipped to [start_depth, depth]. The last layer extends to depth. U is the effective heat transport
            velocity and direction is the direction the water flows towards, counter-clockwise from the x-axis.
            Layers without flow are included (with U and direction 0) and adjacent layers with the same U and direction
            are merged. When no layer has groundwater flow, an empty list is returned.

        Notes
        -----
        U = darcy_velocity * RHO_CP_WATER / volumetric_heat_capacity, where the heat capacity is averaged over the
        borehole, just like the thermal diffusivity which is used for the g-functions.

        When the flow differs between the layers, the heat emitted in a layer moves with the velocity of that layer. This
        is a heuristic. When layers flow in opposing directions, heat that is conducted to the other layer is carried back
        towards the borefield, which is not taken into account. The temperature change is then underestimated: compared to
        MODFLOW 6, with up to 30 % after 50 years for a borefield of 5x5. Therefore, there is a warning when the directions
        of two layers are more than 90° apart and both have a Darcy flux of at least THRESHOLD_OPPOSING_FLOW.
        """
        self.check_depth(depth)
        volumetric_heat_capacity = self.volumetric_heat_capacity(depth, start_depth)

        result = []
        directions = []  # of the layers with a relevant flow [°]
        for idx, (layer, layer_top) in enumerate(zip(self.layers, self.layer_depths)):
            is_last_layer = idx == len(self.layers) - 1
            top = max(layer_top, start_depth)
            bottom = depth if is_last_layer else min(layer_top + layer.thickness, depth)
            if bottom <= top:
                # layer is not in contact with the borehole
                continue
            velocity, direction = 0.0, 0.0
            if layer.darcy_velocity > 0:
                velocity = layer.darcy_velocity * self.RHO_CP_WATER / volumetric_heat_capacity
                direction = math.radians(layer.flow_direction)
            if layer.darcy_velocity >= self.THRESHOLD_OPPOSING_FLOW:
                directions.append(layer.flow_direction)
            if result and result[-1][2:] == (velocity, direction):
                result[-1] = (result[-1][0], bottom, velocity, direction)
            else:
                result.append((top, bottom, velocity, direction))

        # smallest angle between the directions of every two layers
        if any(
            abs((first - second + 180) % 360 - 180) > 90 + 1e-6
            for idx, first in enumerate(directions)
            for second in directions[idx + 1 :]
        ):
            warnings.warn(
                'There are ground layers with a groundwater flow in opposing directions (more than 90° apart). '
                'The temperature change of the borefield may be underestimated. A numerical model is advised.'
            )

        return result if any(velocity > 0 for _, _, velocity, _ in result) else []

    def set_groundwater_flow(self, darcy_velocity: float, flow_direction: float = 0.0) -> None:
        """
        This function sets the same groundwater flow for all the ground layers.

        Parameters
        ----------
        darcy_velocity : float
            Darcy flux of the groundwater [m/s] (not the pore velocity)
        flow_direction : float
            Direction the groundwater flows towards [°], counter-clockwise from the x-axis

        Returns
        -------
        None

        Raises
        ------
        ValueError
            When the Darcy flux is negative
        """
        if not darcy_velocity >= 0:
            raise ValueError(f'The Darcy velocity {darcy_velocity} is smaller than 0.')
        for layer in self.layers:
            layer.darcy_velocity = darcy_velocity
            layer.flow_direction = flow_direction

    @abc.abstractmethod
    def calculate_Tg(self, depth: float = 100, start_depth: float = 0) -> float:
        """
        This function gives back the average ground temperature for the borehole.

        Parameters
        ----------
        depth : float
            Depth of the borehole [m]
        start_depth : float
            Depth at which the borehole starts [m]

        Returns
        -------
        Tg : float
            Ground temperature [deg C]
        """

    @abc.abstractmethod
    def calculate_delta_H(self, temperature_diff: float) -> float:
        """
        This function calculates the difference in depth for a given difference in temperature.

        Parameters
        ----------
        temperature_diff : float
            Difference in temperature [deg C]

        Returns
        -------
        Difference in depth [m] : float
        """

    def max_depth(self, max_temp: float) -> float:
        """
        This function returns the maximum borehole depth, based on the maximum temperature.
        The maximum is the depth where the ground temperature equals the maximum temperature limit.

        Parameters
        ----------
        max_temp : float
            Maximum temperature [deg C]

        Returns
        -------
        Depth : float
            Maximum depth [m]
        """
        return self.calculate_delta_H(max_temp - self.Tg)

    def __eq__(self, other):
        if not isinstance(other, self.__class__):
            return False
        for i in self.__slots__:
            if getattr(self, i) != getattr(other, i):
                return False
        return True

    def __export__(self):
        if len(self.layers) == 1:
            return {
                'Conductivity [W/(m·K)]': self.layers[0].k_s,
                'Volumetric heat capacity [MJ/(m³·K)]': self.layers[0].volumetric_heat_capacity / 10**6,
                **self.layers[0]._export_flow(),
            }
        else:
            result = {'layers': dict()}
            for idx, layer in enumerate(self.layers):
                result['layers'][idx + 1] = layer.__export__()
            return result
