import numpy as np
import pygfunction as gt
import math

from math import pi

import scipy

from GHEtool.utils.calculate_friction_factor import *
from GHEtool.VariableClasses.PipeData.SingleUTube import MultipleUTube
from GHEtool.VariableClasses.FluidData import _FluidData
from GHEtool.VariableClasses.FlowData import _FlowData
from scipy.integrate import quad_vec


def _simpson_weights(z):
    h = np.diff(z)
    # for uniform spacing this reduces to the classic 1-4-2-4-...-4-1 pattern * h/3
    w = np.ones(len(z))
    w[1:-1:2] = 4
    w[2:-1:2] = 2
    return w * h[0] / 3  # only valid if spacing is uniform


class ConicalPipe(MultipleUTube):
    """
    This class contains the data for a conical pipe, where the wall thickness varies over the length of the pipe.

    More information on this technology and its advantages can be found here: https://www.hakagerodur.ch/de/gerotherm-vario/.
    """

    def __init__(self, k_g: float = None, r_in_start: float = None, r_in_stop: float = None,
                 begin_conical: float = None, end_conical: float = None, r_out: float = None,
                 k_p: float = None, D_s: float = None, number_of_pipes: int = None, epsilon: float = 1e-6,
                 cv_grout: float = 0.):
        """

        Parameters
        ----------
        k_g : float
            Grout thermal conductivity [W/(mK)]
        r_in_start : float
            Inner pipe radius before the conical part [m]
        r_in_stop : float
            Inner pipe radius after the conical part [m]
        begin_conical : float
            Position at which the conical part starts [m]
        end_conical : float
            Position at which the conical part ends [m]
        r_out : float
            Outer pipe radius [m]
        k_p : float
            Pipe thermal conductivity [W/(mK)]
        D_s : float
            Distance of the pipe until center [m]
        number_of_pipes : int
            Number of pipes [#] (single U-tube: 1, double U-tube:2)
        epsilon : float
            Pipe roughness [m]
        cv_grout
            Volumetric heat capacity of the grout (required for the short-term effects) [J/(m³K)]
        """
        super().__init__(k_g=k_g, r_in=r_in_start, r_out=r_out, k_p=k_p, D_s=D_s, number_of_pipes=number_of_pipes,
                         epsilon=epsilon, cv_grout=cv_grout)

        self.r_in_start = r_in_start
        self.r_in_stop = r_in_stop
        self.begin_conical = begin_conical
        self.end_conical = end_conical

        # initiate pipes
        self._top_pipe = MultipleUTube(k_g, r_in_start, r_out, k_p, D_s, number_of_pipes, epsilon)
        self._end_pipe = MultipleUTube(k_g, r_in_stop, r_out, k_p, D_s, number_of_pipes, epsilon)

        self.use_approx: bool = False

    def _get_pipe_radius(self, y: float) -> tuple:
        """
        This function returns average pipe radius at position y as well as the pipe radius at the end.

        Parameters
        ----------
        y : float
            Depth at which the pipe radii should be given.

        Returns
        -------
        Pipe radius: float
            Average pipe radius at position y as well as the pipe radius at the end.

        Raises
        ------
        ValueError
            When y is not in the conical range.
        """
        if y < self.begin_conical or y > self.end_conical:
            raise ValueError(
                f'The value of {y} is not within the conical range of {self.begin_conical}m and {self.end_conical}m.')
        r_end = (self.r_in_stop - self.r_in_start) / (self.end_conical - self.begin_conical) * (
                y - self.begin_conical) + self.r_in_start
        r_avg = (r_end + self.r_in_start) / 2
        return r_avg, r_end

    def _get_pipe_model(self, y: float) -> tuple:
        """
        This function returns average pipe model at position y as well as the pipe model at the end.

        Parameters
        ----------
        y : float
            Depth at which the pipe model should be given.

        Returns
        -------
        Pipe Model: MultipleUTube
            Pipe model for the average inner diameter and Pipe model for the end inner diameter.

        Raises
        ------
        ValueError
            When y is not in the conical range.
        """
        r_avg, r_end = self._get_pipe_radius(y)
        return MultipleUTube(self.k_g, r_avg, self.r_out, self.k_p, self.D_s, self.number_of_pipes, self.epsilon), \
            MultipleUTube(self.k_g, r_end, self.r_out, self.k_p, self.D_s, self.number_of_pipes, self.epsilon)

    def calculate_convective_resistance(self, flow_data: _FlowData, fluid_data: _FluidData, borehole_length: float,
                                        **kwargs):
        """
        This function calculates the convective resistance for a conical pipe based on the work of (Peere et al., 2025)
        [#Peere2025]_.
        For the laminar flow, a fixed Nusselt number of 3.66 is used, for the turbulent flow, the Gnielinski
        equation is used. Linear interpolation is used over the range 2300 < Re < 4000 for the evaluation of the Nusselt number,
        as proposed by Gnielinski (2013) [#Gnielinksi2013]_.

        Parameters
        ----------
        flow_data : _FlowData
            Flow data object
        fluid_data : _FluidData
            Fluid data object
        borehole_length : float
            Borehole length [m]

        Returns
        -------
        float or np.ndarray
            Convective resistances

        References
        ----------
        .. [#Gnielinksi2013] Gnielinski, V. (2013). On heat transfer in tubes.
            International Journal of Heat and Mass Transfer, 63, 134–140.
            https://doi.org/10.1016/j.ijheatmasstransfer.2013.04.015
        .. [#Peere2025] Peere, W., Steinbock, G., Niklaus, E. (2025). Thermo-hydraulische Modellenentwicklung einer
            konischen Erdwärmesonde und ein Praxisbeispiel in Sachsen. In Proceedings of Geothermie Symposium. Salzburg
            (Austria), 5-7 November 2025.
        """
        if not self.use_approx:
            # rate increase in wall thickness of conical part
            a = (self.r_in_start - self.r_in_stop) / (self.end_conical - self.begin_conical)

            def calc_r_in(length):
                if length <= self.begin_conical:
                    return self.r_in_start
                elif self.begin_conical < length <= self.end_conical:
                    return self.r_in_start - a * (length - self.begin_conical)
                else:
                    return self.r_in_stop

            def r_f_func(length, haaland=False):
                # Film thermal resistance [m.K/W]
                return calculate_convective_resistance(flow_data, fluid_data, r_in=calc_r_in(length),
                                                       epsilon=self.epsilon, nb_of_pipes=self.number_of_pipes,
                                                       haaland=haaland, **kwargs)

            # Lengths of the three regions
            L1 = max(0.0, min(self.begin_conical, borehole_length))
            L2 = max(0.0, min(self.end_conical, borehole_length) - self.begin_conical)
            L3 = max(0.0, borehole_length - max(self.end_conical, 0.0))

            # Contribution before conical section
            R1 = 0.0
            if L1 > 0:
                rf_start = r_f_func(0)
                R1 = rf_start * L1

            # Contribution in conical section
            R2 = 0.0
            if L2 > 0:
                z_cone = np.linspace(self.begin_conical, min(self.end_conical, borehole_length), 3)
                rf_cone = np.array([r_f_func(z, True) for z in z_cone])

                weights = _simpson_weights(z_cone)
                R2 = weights @ rf_cone

                # Contribution after conical section
            R3 = 0.0
            if L3 > 0:
                rf_stop = r_f_func(borehole_length)
                R3 = rf_stop * L3

            result = (R1 + R2 + R3) / borehole_length
            return result

        R_f_top = calculate_convective_resistance(flow_data, fluid_data, r_in=self.r_in_start, epsilon=self.epsilon,
                                                  nb_of_pipes=self.number_of_pipes, **kwargs)

        if borehole_length <= self.begin_conical:
            return R_f_top

        first_fraction = self.begin_conical / borehole_length

        if borehole_length <= self.end_conical:
            # work with the cross-section at the borehole length
            R_f_conical_end = calculate_convective_resistance(
                flow_data, fluid_data, r_in=self._get_pipe_radius(borehole_length)[1], epsilon=self.epsilon,
                nb_of_pipes=self.number_of_pipes, **kwargs)
            # average the R_f values for the conical part
            conical_R_f_avg = (R_f_conical_end + R_f_top) / 2

            # weigh the R_f for both the first part and the conical part based on the ratio of their lengths
            return R_f_top * first_fraction + conical_R_f_avg * (1 - first_fraction)

        conical_fraction = (self.end_conical - self.begin_conical) / borehole_length

        # work with the cross-section at the borehole length
        R_f_conical_end = calculate_convective_resistance(
            flow_data, fluid_data, r_in=self._get_pipe_radius(self.end_conical)[1], epsilon=self.epsilon,
            nb_of_pipes=self.number_of_pipes, **kwargs)
        # average the R_f values for the conical part
        conical_R_f_avg = (R_f_conical_end + R_f_top) / 2

        # calculate R_f for the final pipe
        R_f_end = calculate_convective_resistance(
            flow_data, fluid_data, r_in=self.r_in_stop, epsilon=self.epsilon,
            nb_of_pipes=self.number_of_pipes, **kwargs)

        # weigh the R_f for both the first, conical and last part based on the ratio of their lengths
        return R_f_top * first_fraction + \
            conical_R_f_avg * conical_fraction + \
            R_f_end * (1 - first_fraction - conical_fraction)

    def calculate_conductive_resistance(self, borehole_length: float, **kwargs) -> float:
        """
        This function calculates the pipe thermal conductive resistance.

        Parameters
        ----------
        borehole_length : float
            Borehole length [m]

        Returns
        -------
        float
            Conductive resistance [mK/W]
        """
        if not self.use_approx:
            # rate increase in wall thickness of conical part
            a = (self.r_in_start - self.r_in_stop) / (self.end_conical - self.begin_conical)

            def calc_r_in(length):
                if length <= self.begin_conical:
                    return self.r_in_start
                elif self.begin_conical < length <= self.end_conical:
                    return self.r_in_start - a * (length - self.begin_conical)
                else:
                    return self.r_in_stop

            def r_p_func(length):
                return math.log(self.r_out / calc_r_in(length)) / (2 * pi * self.k_p)

            return quad_vec(r_p_func, 0, borehole_length)[0] / borehole_length

        R_p_top = gt.pipes.conduction_thermal_resistance_circular_pipe(self.r_in_start, self.r_out, self.k_p)
        if borehole_length <= self.begin_conical:
            return R_p_top

        first_fraction = self.begin_conical / borehole_length

        if borehole_length <= self.end_conical:
            # work with the cross-section at the borehole length
            conical_part_R_p_end = gt.pipes.conduction_thermal_resistance_circular_pipe(
                self._get_pipe_radius(borehole_length)[1], self.r_out, self.k_p)

            # average the R_p values for the conical part
            conical_R_p_avg = (conical_part_R_p_end + R_p_top) / 2

            # weigh the R_p for both the first part and the conical part based on the ratio of their lengths
            return R_p_top * first_fraction + conical_R_p_avg * (1 - first_fraction)

        conical_fraction = (self.end_conical - self.begin_conical) / borehole_length

        # work with the cross-section at the borehole length
        conical_part_R_p_end = gt.pipes.conduction_thermal_resistance_circular_pipe(
            self._get_pipe_radius(self.end_conical)[1], self.r_out, self.k_p)

        # average the R_p values for the conical part
        conical_R_p_avg = (conical_part_R_p_end + R_p_top) / 2

        # calculate R_p for the final pipe
        R_p_end = gt.pipes.conduction_thermal_resistance_circular_pipe(self.r_in_stop, self.r_out, self.k_p)

        # weigh the R_f and R_f for both the first, conical and last part based on the ratio of their lengths
        return R_p_top * first_fraction + \
            conical_R_p_avg * conical_fraction + \
            R_p_end * (1 - first_fraction - conical_fraction)

    def calculate_resistances(self, fluid_data: _FluidData, flow_rate_data: _FlowData, borehole_length: float,
                              **kwargs) -> None:
        """
        This function calculates the resistances for a conical pipe based on the work of (Peere et al., 2025)
        [#Peere2025]_.
        This function calculates the conductive and convective resistances, which are constant.

        Parameters
        ----------
        fluid_data : FluidData
            Fluid data
        flow_rate_data : FlowData
            Flow rate data
        borehole_length : float
            Borehole length [m]

        Returns
        -------
        None

        References
        ----------
        .. [#Peere2025] Peere, W., Steinbock, G., Niklaus, E. (2025). Thermo-hydraulische Modellenentwicklung einer
            konischen Erdwärmesonde und ein Praxisbeispiel in Sachsen. In Proceedings of Geothermie Symposium. Salzburg
            (Austria), 5-7 November 2025.
        """
        self.R_f = self.calculate_convective_resistance(flow_rate_data, fluid_data, borehole_length, **kwargs)
        self.R_p = self.calculate_conductive_resistance(borehole_length, **kwargs)

    def Re(self, fluid_data: _FluidData, flow_rate_data: _FlowData, borehole_length: float, **kwargs) -> float:
        """
        Average Reynolds number over the total borehole length using the average integral theorem.

        Parameters
        ----------
        fluid_data: FluidData
            Fluid data
        flow_rate_data : FlowData
            Flow rate data
        borehole_length : float
            Borehole length [m]

        Returns
        -------
        Reynolds number : float
        """

        # rate increase in wall thickness of conical part
        a = (self.r_in_start - self.r_in_stop) / (self.end_conical - self.begin_conical)
        scaling = 1 / borehole_length * 4 * flow_rate_data.mfr_borehole(fluid_data=fluid_data,
                                                                        **kwargs) / self.number_of_pipes / (
                          pi * fluid_data.mu(**kwargs))
        if borehole_length <= self.begin_conical:
            return self._top_pipe.Re(fluid_data, flow_rate_data, **kwargs)
        elif self.begin_conical < borehole_length <= self.end_conical:
            return scaling * (self.begin_conical / (2 * self.r_in_start) - 1 / (2 * a) * (
                    math.log(self.r_in_start * 2 - 2 * a * (borehole_length - self.begin_conical)) -
                    math.log(2 * self.r_in_start)))
        else:
            return scaling * (self.begin_conical / (2 * self.r_in_start) - 1 / (2 * a) * (
                    math.log(self.r_in_start * 2 - 2 * a * (self.end_conical - self.begin_conical)) -
                    math.log(2 * self.r_in_start)) + (borehole_length - self.end_conical) / (2 * self.r_in_stop))

    def _pressure_conical(self, fluid_data: _FluidData, flow_rate_data: _FlowData, end, **kwargs) -> float:
        """
        Calculates the pressure drop of the conical part of the pipe.
        It takes an average of the friction factor between the beginning of the conical part and the friction factor
        at the end location. The average flow rate is calculated as the square of average of the quadratic flow rates.

        Parameters
        ----------
        fluid_data: FluidData
            Fluid data
        flow_rate_data : FlowData
            Flow rate data
        borehole_length : float
            Borehole length [m]

        Returns
        -------
        Pressure drop : float
            Pressure drop [kPa]
        """
        A = pi * self.r_in_start ** 2
        v_begin = (flow_rate_data.vfr_borehole(fluid_data=fluid_data, **kwargs) / 1000) / A / self.number_of_pipes
        f_begin = gt.pipes.fluid_friction_factor_circular_pipe(
            flow_rate_data.mfr_borehole(fluid_data=fluid_data, **kwargs) / self.number_of_pipes,
            self.r_in_start,
            fluid_data.mu(**kwargs),
            fluid_data.rho(**kwargs),
            self.epsilon)

        # work with diameter at the borehole length
        _, pipe_end = self._get_pipe_model(end)
        A = pi * pipe_end.r_in ** 2
        v_end = (flow_rate_data.vfr_borehole(fluid_data=fluid_data, **kwargs) / 1000) / A / self.number_of_pipes
        f_end = gt.pipes.fluid_friction_factor_circular_pipe(
            flow_rate_data.mfr_borehole(fluid_data=fluid_data, **kwargs) / self.number_of_pipes,
            pipe_end.r_in,
            fluid_data.mu(**kwargs),
            fluid_data.rho(**kwargs),
            self.epsilon)

        # take the average of the squares of the velocities
        v_avg_quadratic = (v_begin ** 2 + v_end ** 2) / 2
        # take the regular average for the inner radius and friction factor
        f_avg = (f_begin + f_end) / 2
        r_in_avg = (self.r_in_start + pipe_end.r_in) / 2

        return ((f_avg * (end - self.begin_conical) * 2 / (2 * r_in_avg)) * fluid_data.rho(
            **kwargs) * v_avg_quadratic / 2) / 1000

    def pressure_drop(self, fluid_data: _FluidData, flow_rate_data: _FlowData, borehole_length: float,
                      **kwargs) -> float:
        """
        Calculates the pressure drop across the entire borehole.

        Parameters
        ----------
        fluid_data: FluidData
            Fluid data
        flow_rate_data : FlowData
            Flow rate data
        borehole_length : float
            Borehole length [m]

        Returns
        -------
        Pressure drop : float
            Pressure drop [kPa]
        """

        # use the average integral theorem
        if not self.use_approx:
            a = (self.r_in_start - self.r_in_stop) / (self.end_conical - self.begin_conical)

            def calc_r_in(length):
                if length <= self.begin_conical:
                    return self.r_in_start
                elif self.begin_conical < length <= self.end_conical:
                    return self.r_in_start - a * (length - self.begin_conical)
                else:
                    return self.r_in_stop

            # hoist length-independent quantities out of the integrand
            rho = fluid_data.rho(**kwargs)
            mu = fluid_data.mu(**kwargs)
            vfr = flow_rate_data.vfr_borehole(fluid_data=fluid_data, **kwargs) / 1000 / self.number_of_pipes
            haaland = kwargs.get('haaland', False)

            def calc_pressure(r_in):
                A = pi * r_in ** 2
                V = vfr / A
                Re = rho * V * r_in * 2 / mu
                if haaland:
                    fd = friction_factor_Haaland(Re, r_in, self.epsilon, **kwargs)
                else:
                    fd = friction_factor_darcy_weisbach(Re, r_in, self.epsilon, **kwargs)
                return ((fd / (r_in * 2)) * rho * V ** 2 / 2) / 1000

            # same L1 / L2 / L3 split as calculate_convective_resistance
            L1 = max(0.0, min(self.begin_conical, borehole_length))
            L2 = max(0.0, min(self.end_conical, borehole_length) - self.begin_conical)
            L3 = max(0.0, borehole_length - max(self.end_conical, 0.0))

            result = 0.0

            # straight section before cone: r_in constant -> integrand constant
            if L1 > 0:
                result += calc_pressure(self.r_in_start) * L1

            # conical section: only region that actually needs quadrature
            if L2 > 0:
                z = np.linspace(self.begin_conical, min(self.end_conical, borehole_length), 3)
                r_in_z = self.r_in_start - a * (z - self.begin_conical)
                p_z = [calc_pressure(i) for i in
                       r_in_z]  # only works if calc_pressure's body broadcasts over r_in as an array

                result += _simpson_weights(z) @ p_z

            # straight section after cone
            if L3 > 0:
                result += calc_pressure(self.r_in_stop) * L3

            A = pi * calc_r_in(borehole_length) ** 2
            V = vfr / A
            bend = 0.2
            return result * 2 + bend * V ** 2 * rho / 2 / 1000

        if borehole_length <= self.begin_conical:
            # only the first part
            return self._top_pipe.pressure_drop(fluid_data, flow_rate_data, borehole_length, **kwargs)

        first_part = self._top_pipe.pressure_drop(fluid_data, flow_rate_data, self.begin_conical, include_bend=False,
                                                  **kwargs)

        if self.begin_conical < borehole_length < self.end_conical:
            _, pipe_end = self._get_pipe_model(borehole_length)
            conical_part = self._pressure_conical(fluid_data, flow_rate_data, borehole_length, **kwargs)
            pressure_bend = pipe_end.pressure_drop(fluid_data, flow_rate_data, 0, **kwargs)  # only bend
            return first_part + conical_part + pressure_bend

        _, pipe_end = self._get_pipe_model(self.end_conical)
        conical_part = self._pressure_conical(fluid_data, flow_rate_data, self.end_conical, **kwargs)

        last_part = self._end_pipe.pressure_drop(fluid_data, flow_rate_data, borehole_length - self.end_conical,
                                                 **kwargs)
        return first_part + conical_part + last_part

    def _get_volume_in(self, depth=None):
        """
        This function calculates the volume of fluid in one meter of borehole.
        """
        return self._volume_in

    def _get_volume_out(self, depth=None):
        """
        This function calculates the volume of taken in by the pipes in one meter of borehole.
        """
        return self.r_out ** 2 * np.pi * self.number_of_pipes * 2

    def __export__(self):
        return {'type': 'Conical',
                'nb_of_tubes': self.number_of_pipes,
                'start thickness [mm]': (self.r_out * 1000 - self.r_in_start * 1000),
                'end thickness [mm]': (self.r_out * 1000 - self.r_in_stop * 1000),
                'begin conical [m]': self.begin_conical,
                'end conical [m]': self.end_conical,
                'diameter [mm]': self.r_out * 2 * 1000,
                'spacing [mm]': math.sqrt(self.pos[0][0] ** 2 + self.pos[0][1] ** 2) * 1000,
                'k_g [W/(m·K)]': self.k_g,
                'k_p [W/(m·K)]': self.k_p,
                'epsilon [mm]': self.epsilon * 1000
                }
