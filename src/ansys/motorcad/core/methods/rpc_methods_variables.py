# Copyright (C) 2022 - 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: MIT
#
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""RPC methods for variables."""

from typing import Any
from warnings import warn

import numpy as np

from ansys.motorcad.core.datastore import Datastore


class _RpcMethodsVariables:
    def __init__(self, mc_connection):
        self.connection = mc_connection

    def __cast_to_correct_type(self, value: Any, data_type: str) -> Any:
        """Ensure that value is the correct type.

        Parameters
        ----------
        value: Any
            The value to be cast to the correct type (given by data_type)
        data_type: str
            The type to cast value to. data_type is an item from ["int", "float", "string", "bool"]

        Returns
        -------
        Any
            The parameter 'value' cast to the correct type.
        """
        # Convert all lists of int, float, and bool to numpy arrays.
        if type(value) is list:
            match data_type:
                case "int":
                    value = [int(val) for val in value]
                case "float":
                    value = [float(val) for val in value]
                case "bool":
                    value = [bool(val) for val in value]
        # Cast to int, float, and bool
        elif data_type == "int":
            value = int(value)
        elif data_type == "float":
            value = float(value)
        elif data_type == "bool":
            value = bool(value)
        elif data_type == "string":
            # If a string value represents a boolean, convert this to a boolean.
            if value == "True":
                value = True
            elif value == "False":
                value = False

        return value

    def __check_serializable_input(self, value: Any) -> Any:
        """Convert input value to a serializable type.

        Parameters
        ----------
        value: Any
            The input value to change to a serializable type.

        Returns
        -------
        Any
            The input value as a serializable type.
        """
        if isinstance(value, (np.ndarray, list)):
            return [self.__check_serializable_input(element) for element in value]
        else:
            if isinstance(value, np.integer):
                return int(value)
            elif isinstance(value, np.floating):
                return float(value)
            else:
                return value

    def get_array_variable_2d(self, array_name, array_index1, array_index2):
        """Get a value from a 2D array at element ``[array_index1,array_index2]``.

        Parameters
        ----------
        array_name : str
            Name of the array.
        array_index1 : int
            First index of the array.
        array_index2 : int
            Second index of the array.

        Returns
        -------
        int|float|str|bool
            Value of the Motor-CAD variable.
        """
        method = "GetArrayVariable_2d"
        params = [array_name, array_index1, array_index2]
        return self.connection.send_and_receive(method, params)

    def set_array_variable_2d(self, array_name, array_index1, array_index2, new_value):
        """Set the value of a 2D array at element ``[array_index1,array_index2]``.

        Parameters
        ----------
        array_name : str
            Name of the array.
        array_index1 : int
            First index of the array.
        array_index2 : int
            Second index of the array.
        new_value : int|float|str|bool
            Value to set the Motor-CAD variable to.
        """
        method = "SetArrayVariable_2d"
        params = [array_name, array_index1, array_index2, {"variant": new_value}]
        return self.connection.send_and_receive(method, params)

    def restore_compatibility_settings(self):
        """Restore model compatibility settings to default values to use the latest methods.

        .. deprecated:: 0.9.0
          `restore_compatibility_settings` has been removed in Motor-CAD 2027R1.
          Functionality replaced by `restore_deprecated_settings`.
        """
        warn(
            "restore_compatibility_settings is deprecated. Use restore_deprecated_settings",
            DeprecationWarning,
        )
        method = "RestoreCompatibilitySettings"
        return self.connection.send_and_receive(method)

    def restore_deprecated_settings(self, deprecated=True, recommended=False):
        """Restore model deprecated settings to default values to use the latest methods.

        Parameters
        ----------
        deprecated : bool, optional
            If True, restore deprecated settings to default values. Default is True.
        recommended : bool, optional
            If True, restore recommended settings to default values. Default is False.
        """
        result = None
        if deprecated:
            method = "RestoreCompatibilitySettings"
            result = self.connection.send_and_receive(method)

        if recommended:
            if self.connection.check_if_feature_exists("restore_recommended_settings"):
                result = self.connection.send_and_receive("RestoreRecommendedSettings")
            else:
                warn(
                    "restoring recommended settings not available in Motor-CAD "
                    + self.connection.program_version
                    + ". Please update to a newer version of Motor-CAD to use this feature."
                )

        return result

    def get_variable(self, variable_name):
        """Get a Motor-CAD variable.

        Parameters
        ----------
        variable_name : str
            Name of the variable.

        Returns
        -------
        int|float|str|bool
            Value of the Motor-CAD variable.
        """
        method = "GetVariable"
        params = [variable_name]
        return self.connection.send_and_receive(method, params)

    def get_array_variable(self, array_name, array_index):
        """Get a Motor-CAD array variable.

        Parameters
        ----------
        array_name : str
            Name of the array.
        array_index : int
            Position variable in the array.

        Returns
        -------
        int|float|str|bool
            Value of the Motor-CAD variable
        """
        method = "GetArrayVariable"
        params = [array_name, array_index]
        return self.connection.send_and_receive(method, params)

    def get_full_array_variable(self, array_name):
        """Get the full array of a Motor-CAD array variable as a list.

        Parameters
        ----------
        array_name : str
            Name of the array

        Returns
        -------
        list of int|float|str|bool|list
            Entire list of the Motor-CAD array variable. A 2D array is returned as a list of lists.
        """
        if self.connection.check_if_feature_exists("get_array"):
            method = "GetArray"
            params = [array_name]
            result = self.connection.send_and_receive(method, params)
            # result is a dict comprised of {"value" : list[], "data_type" : str}
            return result["value"]
        else:
            # Get the array variable as a single string, delimited by colon.
            # Split this string into a list.
            value_string = self.get_variable(array_name)
            value_string = value_string.split(":")
            # Get the first variable of the array, and determine the type of the variable.
            value_0 = self.get_array_variable(array_name, 0)
            value_type = str
            if isinstance(value_0, int):
                value_type = int
            if isinstance(value_0, float):
                value_type = float
            if isinstance(value_0, bool):
                value_type = bool
            # Create a list and append each value to the list.
            # Convert the value if the value_type is not string.
            values = []
            if value_type is not None:
                for value in value_string:
                    values.append(value_type(value))
            return values

    def get_dict_of_variables(self, variable_names):
        """Get multiple Motor-CAD variables with a single call.

        Using a list of variable names, get all values from the Motor-CAD datastore with a
        single call. These can be scalar variables or array variables.

        Parameters
        ----------
        variable_names : list of str
            Names of the variables to get.

        Returns
        -------
        dict of int|float|str|bool|list
            Dictionary of the Motor-CAD variables.
        """
        if not self.connection.check_if_feature_exists("get_list_of_variables"):
            return None

        if not isinstance(variable_names, list):
            raise TypeError("variable_names must be a list of variable names.")

        method = "GetListOfVariables"
        params = [variable_names]
        result = self.connection.send_and_receive(method, params)
        return {
            var_name: self.__cast_to_correct_type(
                value_and_data_type["value"], value_and_data_type["data_type"]
            )
            for var_name, value_and_data_type in result.items()
        }

    def set_variable(self, variable_name, variable_value):
        """Set a Motor-CAD variable.

        Parameters
        ----------
        variable_name : str
            Name of the variable.
        variable_value : int|float|str|bool
            Value to set the variable to.
        """
        # Deprication warnings
        # note : stacklevel 2 means it shows what called set_variable, not the warning itself
        if (
            variable_name.lower() in ["messagedisplaystate", "verbomessageoutput"]
            and self.connection.check_if_feature_exists("motor_cad_messager")
        ) or (
            variable_name.lower() in ["verbosefeamessageoutput", "verbosefeaoutput"]
            and self.connection.check_if_feature_exists("motor_cad_messager_fea")
        ):
            warn(
                f"The '{variable_name}' variable is deprecated\n"
                + "Please switch to 'MotorCad.MessageConfig.<method>'.",
                stacklevel=2,
            )

        method = "SetVariable"
        params = [variable_name, {"variant": variable_value}]
        return self.connection.send_and_receive(method, params)

    def set_array_variable(self, array_name, array_index, variable_value):
        """Set a Motor-CAD array variable.

        Parameters
        ----------
        array_name : str
            Name of the array.
        array_index : int
            Index in the array.
        variable_value : int|float|str|bool
            Value to set the variable to.
        """
        method = "SetArrayVariable"
        params = [array_name, array_index, {"variant": variable_value}]
        return self.connection.send_and_receive(method, params)

    def set_full_array_variable(self, array_name, variable_list):
        """Set the full array of a Motor-CAD array variable from a list.

        Parameters
        ----------
        array_name : str
            Name of the array
        variable_list : list of int|float|str|bool|list
            Values to set the variables to.
        """
        new_list = self.__check_serializable_input(variable_list)

        if not isinstance(new_list, list):
            raise TypeError("variable_list must be a list.")

        if self.connection.check_if_feature_exists("set_array"):
            method = "SetArray"
            params = [array_name, new_list]
            return self.connection.send_and_receive(method, params)
        else:
            # Get the original array variable to determine the length of the array
            values_orig = self.get_variable(array_name)
            values_orig = values_orig.split(":")

            # If the provided list of variables is longer than the original array, raise an error.
            if len(new_list) != len(values_orig):
                raise ValueError(
                    f"The array variable {array_name} has length = {len(values_orig)}. The "
                    f"variable_list provided has length = "
                    f"{len(new_list)}. Please provide a list of {len(values_orig)} "
                    f"values."
                )

            # Loop through all elements of the array, setting the value for each index
            for i in range(len(new_list)):
                value = new_list[i]
                self.set_array_variable(array_name, i, value)

    def set_dict_of_variables(self, vars_and_values):
        """Set multiple variables values into Motor-CAD with a single call.

        Using a dictionary, set all values into the Motor-CAD datastore with a single call.
        Values will be converted from numpy arrays or values to JSON serializable versions.

        Parameters
        ----------
        vars_and_values : dict of int|float|str|bool|list
            Values to set the array elements to. Use a list of lists for a 2D array.
        """
        if not self.connection.check_if_feature_exists("set_list_of_variables"):
            return None

        if not isinstance(vars_and_values, dict):
            raise TypeError("vars_and_values must be a dictionary.")

        # Convert values that are not JSON serializable to a type that is
        params = [
            {
                var_name: self.__check_serializable_input(var_value)
                for var_name, var_value in vars_and_values.items()
            }
        ]

        method = "SetListOfVariables"
        return self.connection.send_and_receive(method, params)

    def get_file_name(self):
        """Get current .mot file name and path.

        Returns
        -------
        str
            Current .mot file path and name
        """
        if self.connection.check_version_at_least("2025.0"):
            method = "GetMotorCADFileName"
            if self.connection.send_and_receive(method) == "":
                warn("No file has been loaded in this MotorCAD instance")
                return None
            else:
                return self.connection.send_and_receive(method)
        else:
            warn(
                "GetMotorCADFileName not available in Motor-CAD "
                + self.connection.program_version
                + ". Returning value of CurrentMotFilePath_MotorLAB"
            )
            if self.get_variable("CurrentMotFilePath_MotorLAB") == "":
                warn("No file has been loaded in this MotorCAD instance")
                return None
            else:
                return self.get_variable("CurrentMotFilePath_MotorLAB")

    def get_datastore(self):
        """Get the whole database from Motor-CAD.

        Returns
        -------
        ansys.motorcad.core.datastore.Datastore
        """
        self.connection.ensure_version_at_least("2026.0")
        method = "GetDataStore"
        datastore_json = self.connection.send_and_receive(method)
        return Datastore.from_json(datastore_json)
