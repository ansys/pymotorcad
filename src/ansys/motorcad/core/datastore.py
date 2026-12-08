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

"""Contains data classes for getting whole datastore from Motor-CAD."""

from collections.abc import Iterable
from enum import Enum
import math
import sys
from typing import Any

try:
    import numpy as np

    supported_iters = (list, tuple, np.ndarray)
    int_types = (int, np.int8, np.int16, np.int32, np.int64)
    float_types = (float, np.float16, np.float32, np.float64)
except ImportError:
    supported_iters = (list, tuple)
    int_types = (int,)
    float_types = (float,)


class DataTypes(Enum):
    """enumerators of Input/Output category for datastore filtering."""

    input = [0, 1, 6]
    output = 2
    settings = 3
    persistent = 4
    deprecated = 5
    compatibility = [7, 8, 9, 10, 11, 12]
    recommended = [13, 14, 15, 16, 17]
    unsupported = [18, 19, 20, 21, 22, 23]


def _get_base_python_type(var):
    """Get the base Python type of variable.

    Parameters
    ----------
    var : Any
        The variable to check.

    Returns
    -------
    type
        The base Python type of the variable.
    """
    if isinstance(var, str):
        return str
    elif isinstance(var, supported_iters):
        # Must be after str as this is also an iterable and will be caught by the Iterable check.
        if len(var) > 0:
            return _get_base_python_type(var[0])
        else:
            return Any
    else:
        return type(var)


def _convert_var_type_to_python(var_type):
    """Convert the var_type to a native Python representation.

    Parameters
    ----------
    var_type : int
        The var_type value from Motor-CAD.

    Returns
    -------
    type
        The corresponding Python type for the var_type.
    """
    match var_type:
        case 0:  # varEmpty
            return type(None)
        case 1:  # varNull
            return type(None)
        case 3:  # varInteger
            return int
        case 5:  # varDouble
            return float
        case 8:  # varOleStr
            return str
        case 11:  # varBoolean
            return bool
        case 256:  # varString
            return str
    return type(None)


def _convert_var_type_to_motorcad(python_type):
    """Convert the Python type to a Motor-CAD var_type representation.

    Parameters
    ----------
    python_type : type
        The Python type to convert.

    Returns
    -------
    int
        The corresponding Motor-CAD var_type value.
    """
    if python_type is type(None):
        return 0  # varEmpty
    elif python_type in int_types:
        return 3  # varInteger
    elif python_type in float_types:
        return 5  # varDouble
    elif python_type is str:
        return 256  # varString
    elif python_type is bool:
        return 11  # varBoolean
    else:
        return 12  # varVariant (default for unsupported or unknown types)


def _check_serializable_input(value: Any) -> Any:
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

    def ensure_finite(input_var):
        if isinstance(input_var, float) and not math.isfinite(input_var):
            if math.isnan(input_var):
                return 0.0
            return math.copysign(sys.float_info.max, input_var)
        return input_var

    if isinstance(value, supported_iters):
        return [_check_serializable_input(element) for element in value]
    else:
        value = ensure_finite(value)
        if isinstance(value, np.integer):
            return int(value)
        elif isinstance(value, np.floating):
            return float(value)
        else:
            return value


class DataStoreRecord:
    """Object to store data records from Motor-CAD.

    Parameters
    ----------
    parent_datastore : Datastore
        records must belong to a dataStore
    """

    def __init__(self, parent_datastore):
        """Do initialisation."""
        self._parent_datastore = parent_datastore
        self.current_value = None
        self.default_value = None

        self.units = None
        self.var_type = None
        self.input_or_output_type = None

        self.record_name = ""
        self.activex_name = ""
        self.alternative_activex_name = ""
        self.file_section = ""

        self.is_array = False
        self.is_array_2d = False
        self.use_max_value = False
        self.use_min_value = False
        self.max_value = None
        self.min_value = None

    @property
    def value(self):
        """Get value of record."""
        return self.current_value

    def __str__(self):
        """Get string representation of record."""
        return str(self.current_value)

    def update_parent(self, parent_datastore):
        """Update the reference to the parent datastore this DataStoreRecord is contained in.

        Parameters
        ----------
        parent_datastore : Datastore
        """
        self._parent_datastore = parent_datastore

    def file_section_in_list(self, section_list):
        """Check if this record is part of the list of file sections.

        Parameters
        ----------
        section_list : list | None
            list of strings that define the category (e.g. Magnetics, Dimensions, Winding, etc).

        Returns
        -------
        bool
        """
        if section_list is None:
            return True
        else:
            return self.file_section in section_list

    def inout_in_list(self, inout_list):
        """Check if this record is part of the list of input_or_output_type.

        Parameters
        ----------
        inout_list : list[DataTypes] | None
            list of DataType enum that define the data type (e.g. DataTypes.input,
            DataTypes.compatibility, etc).

        Returns
        -------
        bool
        """
        if inout_list is None:
            return True
        else:
            result = False
            for inout_type in inout_list:
                if isinstance(inout_type.value, list):
                    if self.input_or_output_type in inout_type.value:
                        result = True
                        break
                else:
                    if self.input_or_output_type is inout_type.value:
                        result = True
                        break
            return result

    def to_json(self):
        """Convert DatastoreRecord to a serialisable dictionary for JSON export.

        Returns
        -------
        dict
        """
        record_dict = {
            "current_value": _check_serializable_input(self.current_value),
            "default_value": _check_serializable_input(self.default_value),
            "units": self.units,
            "input_or_output_type": self.input_or_output_type,
            "record_name": self.record_name,
            "activex_name": self.activex_name,
            "alternative_activex_name": self.alternative_activex_name,
            "file_section": self.file_section,
            "is_array": self.is_array,
            "is_array_2d": self.is_array_2d,
            "use_max_value": self.use_max_value,
            "use_min_value": self.use_min_value,
            "max_value": self.max_value,
            "min_value": self.min_value,
            "var_type": _convert_var_type_to_motorcad(self.var_type),
        }
        return record_dict

    @classmethod
    def from_json(cls, json, parent_datastore):
        """Create a DataStore object from JSON data.

        Parameters
        ----------
        json : dict
            JSON data returned from Motor-CAD
        parent_datastore : Datastore
            records must belong to a dataStore

        Returns
        -------
        DataStoreRecord or DataStoreRecordArray or DataStoreRecordArray2D
        """
        if json["is_array"]:
            datastore_record = DataStoreRecordArray(parent_datastore)
            datastore_record.dynamic = json["dynamic"]
            if datastore_record.dynamic:
                datastore_record.array_length = json["array_length"]
                datastore_record.array_length_ref_name = json["array_length_ref"]

        elif json["is_array_2d"]:
            datastore_record = DataStoreRecordArray2D(parent_datastore)
            datastore_record.dynamic = json["dynamic"]
            if datastore_record.dynamic:
                datastore_record.array_length_2d = tuple(json["array_length_2d"])
                datastore_record.array_length_ref_2d_name = tuple(json["array_length_ref_2d"])

        else:
            datastore_record = cls(parent_datastore)

        datastore_record.current_value = json["current_value"]
        datastore_record.default_value = json["default_value"]

        datastore_record.units = json["units"]
        datastore_record.input_or_output_type = json["input_or_output_type"]

        datastore_record.record_name = json["record_name"]
        datastore_record.activex_name = json["activex_name"]
        datastore_record.alternative_activex_name = json["alternative_activex_name"]
        datastore_record.file_section = json["file_section"]

        datastore_record.is_array = json["is_array"]
        datastore_record.is_array_2d = json["is_array_2d"]
        datastore_record.use_max_value = json["use_max_value"]
        datastore_record.use_min_value = json["use_min_value"]
        if datastore_record.use_max_value:
            datastore_record.max_value = json["max_value"]
        if datastore_record.use_min_value:
            datastore_record.min_value = json["min_value"]

        # Convert the var_type to a native Python representation for easier use in Python.
        if "var_type" in json:
            datastore_record.var_type = _convert_var_type_to_python(json["var_type"])
        else:
            # Needed if Motor-CAD doesn't include var_type, or loading from a file without it
            datastore_record.var_type = _get_base_python_type(datastore_record.current_value)

        return datastore_record

    @classmethod
    def from_dict(cls, key, value, parent_datastore):
        """Create a DataStore object from dictionary value data.

        Parameters
        ----------
        key : str
            Key of the record. The name of the variable.
        value : Any
            Value of the record. Can be a single value, 1D array, or 2D array.
        parent_datastore : Datastore
            records must belong to a dataStore

        Returns
        -------
        DataStoreRecord or DataStoreRecordArray or DataStoreRecordArray2D
        """
        if isinstance(value, Iterable) and not isinstance(value, (str, *supported_iters)):
            raise ValueError(
                f"Value for key '{key}' is an unsupported iterable type: {type(value)}. "
                "Only str, list, tuple, and np.ndarray are supported."
            )

        if isinstance(value, DataStoreRecord):
            datastore_record = value
            datastore_record.update_parent(parent_datastore)
        elif isinstance(value, str):
            # Check for string first as it will count as an iterable, but should be considered
            # differently.
            datastore_record = cls(parent_datastore)
            datastore_record.current_value = value
            datastore_record.var_type = str
        elif isinstance(value, supported_iters):
            if (
                (len(value) > 0)
                and isinstance(value[0], supported_iters)
                and not isinstance(value[0], str)
            ):
                datastore_record = DataStoreRecordArray2D(parent_datastore)
                datastore_record.current_value = value
                datastore_record.array_length_2d = (len(value), len(value[0]))
                datastore_record.is_array_2d = True
                datastore_record.var_type = _get_base_python_type(value)
            else:
                datastore_record = DataStoreRecordArray(parent_datastore)
                datastore_record.current_value = value
                datastore_record.array_length = len(value)
                datastore_record.is_array = True
                datastore_record.var_type = _get_base_python_type(value)
        else:
            datastore_record = cls(parent_datastore)
            datastore_record.current_value = value
            datastore_record.var_type = type(value)

        datastore_record.record_name = key
        datastore_record.activex_name = key
        datastore_record.alternative_activex_name = "xxx"

        return datastore_record


class DataStoreRecordArray(DataStoreRecord):
    """Array object to store data records from Motor-CAD.

    Parameters
    ---------
    parent_datastore : DataStore
        records must belong to a dataStore
    """

    def __init__(self, parent_datastore):
        """Do initialisation."""
        super().__init__(parent_datastore)
        self.array_length = -1
        self.array_length_ref_name = ""
        self.dynamic = False

    @property
    def array_length_ref(self):
        """Get array length record for current record.

        Returns
        -------
        int
        """
        return self._parent_datastore.get_variable_record(self.array_length_ref_name)

    def to_json(self):
        """Convert 1D array Datastore record to a serialisable dictionary for JSON export.

        Returns
        -------
        dict
        """
        record_dict = super().to_json()
        record_dict["array_length"] = self.array_length
        record_dict["array_length_ref"] = self.array_length_ref_name
        record_dict["dynamic"] = self.dynamic
        return record_dict


class DataStoreRecordArray2D(DataStoreRecord):
    """2D Array object to store data records from Motor-CAD."""

    def __init__(self, parent_datastore):
        """Do initialisation."""
        super().__init__(parent_datastore)
        self.array_length_2d = (-1, -1)
        self.array_length_ref_2d_name = ("", "")
        self.dynamic = False

    @property
    def array_length_ref_2d(self):
        """Get array of array length records for current record.

        Returns
        -------
        int
        """
        array_length_2d_array = []
        for array_length_ref_name in self.array_length_ref_2d_name:
            array_length_2d_array += [
                self._parent_datastore.get_variable_record(array_length_ref_name)
            ]
        return array_length_2d_array

    def to_json(self):
        """Convert 2D array Datastore record to a serialisable dictionary for JSON export.

        Returns
        -------
        dict
        """
        record_dict = super().to_json()
        record_dict["array_length_2d"] = self.array_length_2d
        record_dict["array_length_ref_2d"] = self.array_length_ref_2d_name
        record_dict["dynamic"] = self.dynamic
        return record_dict


class Datastore(dict):
    """Datastore object."""

    def __init__(self):
        """Do initialisation."""
        super().__init__()
        self.__activex_names__ = {}  # Lookup table to allow alternative activex names.

    def get_variable_record(self, variable_name):
        """Get a variable record case-insensitive.

        Parameters
        ----------
        variable_name : str

        Returns
        -------
        DataStoreRecord
        """
        try:
            return self[self.__activex_names__[variable_name.lower()]]
        except KeyError:
            # Variable doesn't exist in the datastore. Return nothing.
            return None

    def get_variable(self, variable_name):
        """Get a variable value case insensitive.

        Parameters
        ----------
        variable_name : str

        Returns
        -------
        DataStoreRecord
        """
        if self.get_variable_record(variable_name) is not None:
            return self.get_variable_record(variable_name).value
        return None

    def filter_variables(self, file_sections=None, inout_types=None):
        """Filter the datastore by file section and input-or-output type.

        Parameters
        ----------
        file_sections : list | None
            variable section (category in automation parameter names)
        inout_types : list | None
            Input/Output type (e.g. input, compatibility, setting).

        Returns
        -------
        DataStore
        """
        result = dict(
            (key, item)
            for key, item in self.items()
            if item.file_section_in_list(file_sections) and item.inout_in_list(inout_types)
        )

        return Datastore.from_dict(result)

    def to_json(self):
        """Return serialised version of the Datastore object to be saved as a JSON.

        Returns
        -------
        dict
        """
        record_list = [value.to_json() for key, value in self.items()]
        return {"data_records": record_list}

    def to_dict(self):
        """Cast Datastore class to a dictionary with the current_value.

        Returns
        -------
        dict
        """
        return dict((key, item.current_value) for key, item in self.items())

    def pop(self, k, d=None):
        """
        Remove specified key and return the corresponding value.

        If the key is not found, return the default if given; otherwise,
        raise a KeyError.

        Parameters
        ----------
        k : _KT
            key parameter.
        d : Any | None
            Default value if key is not in dictionary.

        Returns
        -------
        Any
        """
        if self.get_variable_record(k) is not None:
            # key exists in the dictionary. Need to remove from activex_names.
            record = self.get_variable_record(k)
            if record.alternative_activex_name != "xxx":
                # Remove alternative name as well.
                self.__activex_names__.pop(record.alternative_activex_name.lower())

            # Ensure the actual activex name is being removed, not the alternative.
            self.__activex_names__.pop(record.activex_name.lower())
            return super().pop(record.activex_name, d)
        else:
            # Keep behaviour of returning a KeyError if not in the dict.
            if d is not None:
                return d
            else:
                raise KeyError

    def extend(self, datastore: "Datastore"):
        """Extend the current datastore using data from the provided Datastore.

        Returns
        -------
        Datastore
        """
        for key, value in datastore.items():
            self[key] = value
            self[key].update_parent(self)

            self.__activex_names__[key.lower()] = key
            if value.alternative_activex_name != "xxx":
                # Parameter also has an alternative name. Add it to another dict to search quickly.
                self.__activex_names__[value.alternative_activex_name.lower()] = key
        return self

    @classmethod
    def from_json(cls, datastore_json):
        """Create a Datastore object from JSON data."""
        datastore = cls()

        for datastore_record_json in datastore_json["data_records"]:
            datastore_record_object = DataStoreRecord.from_json(datastore_record_json, datastore)
            datastore[datastore_record_json["activex_name"]] = datastore_record_object

            datastore.__activex_names__[datastore_record_json["activex_name"].lower()] = (
                datastore_record_json["activex_name"]
            )
            if datastore_record_json["alternative_activex_name"] != "xxx":
                # Parameter also has an alternative name. Add it to another dict to search quickly.
                datastore.__activex_names__[
                    datastore_record_json["alternative_activex_name"].lower()
                ] = datastore_record_json["activex_name"]

        return datastore

    @classmethod
    def from_dict(cls, datastore_dict):
        """Create a Datastore object from a dictionary of DataStoreRecords."""
        datastore = cls()

        for key, value in datastore_dict.items():
            datastore[key] = DataStoreRecord.from_dict(key, value, datastore)

            datastore.__activex_names__[key.lower()] = key
            if datastore[key].alternative_activex_name != "xxx":
                # Parameter also has an alternative name. Add it to another dict to search quickly.
                datastore.__activex_names__[value.alternative_activex_name.lower()] = key

        return datastore
