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

import json
from os import path, remove
from pathlib import Path

import numpy as np
import pytest

from RPC_Test_Common import get_dir_path, reset_to_default_file
from ansys.motorcad.core import MotorCAD, MotorCADError
from ansys.motorcad.core.datastore import Datastore, DataTypes


def test_get_variable(mc):
    # normal call and checks result isn't wild
    var = mc.get_variable("tooth_width")
    assert var > 0
    assert var < 10000

    # wrong var name
    with pytest.raises(MotorCADError):
        var = mc.get_variable("not_a_real_variable")

    # check int
    var = mc.get_variable("Duty_Cycle_Number_Points")
    assert isinstance(var, int)

    # check bool
    var = mc.get_variable("TorqueSpeedCalculation")
    assert isinstance(var, bool)

    # check string
    var = mc.get_variable("Discovery_FileName")
    assert isinstance(var, str)


def test_set_variable(mc):
    # Standard call and check var has been set
    # Might be better to move this to some longer test sequences
    # Can specify order of tests so can run sequences after short tests
    mc.set_variable("tooth_width", 10)
    tooth_width = mc.get_variable("tooth_width")
    assert tooth_width == 10

    # wrong variable name
    with pytest.raises(Exception):
        mc.set_variable("Not_a_real_variable", 10)

    # bool type
    mc.set_variable("TorqueSpeedCalculation", True)
    assert mc.get_variable("TorqueSpeedCalculation") == True

    mc.set_variable("Discovery_FileName", "test")
    assert mc.get_variable("Discovery_FileName") == "test"


def test_get_array_variable(mc):
    reset_to_default_file(mc)

    var = mc.get_array_variable("Duty_Cycle_Time", 2)

    # if mc.connection.check_version_at_least("2027.0"):
    #     # This is the correct type - fixed in 27R1
    #     # Needs another Motor-CAD PR to go in first
    #     # assert isinstance(var, float)
    #     assert isinstance(var, int)
    # else:
    #     assert isinstance(var, int)

    var = mc.get_array_variable("CustomOutputName_Python", 2)
    assert isinstance(var, str)

    var = mc.get_array_variable("CustomOutputEnabled_Python", 2)
    assert isinstance(var, bool)


def test_get_full_array_variable(mc):
    reset_to_default_file(mc)
    mc.set_variable("AxialSliceDefinition", 4)
    mc.set_variable("ThroughVentilation", 1)
    var = mc.get_full_array_variable("h_Adjust_TVent_Airgap_Stator")
    assert isinstance(var, list)
    assert len(var) == 9
    assert isinstance(var[0], float)


def test_set_array_variable(mc):
    # Float
    mc.set_array_variable("Duty_Cycle_Time", 2, 30)
    var = mc.get_array_variable("Duty_Cycle_Time", 2)
    assert var == 30

    # String
    mc.set_array_variable("CustomOutputName_Python", 2, "test_name")
    var = mc.get_array_variable("CustomOutputName_Python", 2)
    assert var == "test_name"

    # Boolean
    mc.set_array_variable("CustomOutputEnabled_Python", 2, True)
    var = mc.get_array_variable("CustomOutputEnabled_Python", 2)
    assert var is True


def test_set_full_array_variable(mc):
    reset_to_default_file(mc)
    mc.set_variable("AxialSliceDefinition", 4)
    mc.set_variable("ThroughVentilation", 1)
    # set based on a single value
    mc.set_full_array_variable("Calc_Input_h_TVent_Airgap_Stator", [1] * 9)
    var = mc.get_full_array_variable("Calc_Input_h_TVent_Airgap_Stator")
    assert isinstance(var, list)
    assert len(var) == 9
    assert isinstance(var[0], int)
    for value in var:
        assert value == 1
    # set multiple values
    new_values = [1, 2, 3, 4, 5, 6, 7, 8, 9]
    mc.set_full_array_variable("h_Input_TVent_Airgap_Stator", new_values)
    var = mc.get_full_array_variable("h_Input_TVent_Airgap_Stator")
    assert isinstance(var, list)
    assert len(var) == 9
    assert isinstance(var[0], int)
    for i in range(len(var)):
        assert var[i] == new_values[i]

    print("hello")


def test_get_dict_of_variables(mc):
    if not mc.connection.check_if_feature_exists("get_list_of_variables"):
        pytest.skip("Function is not available to test.")

    reset_to_default_file(mc)

    values_to_get = [
        "Duty_Cycle_Points",  # array of ints
        "Duty_Cycle_Elapsed_Time",  # array of floats
        "ConductorCentre_L_x",  # 2D array of floats
        "Python_Script",  # array of string
        "DisableSleep",  # bool
        "ScriptAutoRun",  # int
        "TVent_Flow_Rate",  # float
        "Material_Copper_Active_Aux",  # string
    ]

    dict_of_vars = mc.get_dict_of_variables(values_to_get)

    assert isinstance(dict_of_vars, dict)
    assert "Duty_Cycle_Points" in dict_of_vars
    assert "Material_Copper_Active_Aux" in dict_of_vars


def test_set_dict_of_variables(mc):
    if not mc.connection.check_if_feature_exists("set_list_of_variables"):
        pytest.skip("Function is not available to test.")

    reset_to_default_file(mc)
    values_to_set = {
        "Duty_Cycle_Points": [1, 2, 3],  # array of ints
        "Duty_Cycle_Elapsed_Time": [0.1, 0.2, 0.3],  # array of floats
        "ConductorCentre_L_x": [[0.1, 0.2], [0.3, 0.4]],  # 2D array of floats
        "Python_Script": ["demo script", "print('hello')"],  # array of string
        "DisableSleep": True,  # bool
        "ScriptAutoRun": 1,  # int
        "TVent_Flow_Rate": 0.2,  # float
        "Material_Copper_Active_Aux": "Copper (Annealed)",  # string
    }
    mc.set_dict_of_variables(values_to_set)


def test_get_set_array_variable_2d(mc):
    test_value = 10
    # Set up the 2D array dimensions
    mc.set_variable("ConductorCols_Left", 4)
    mc.set_variable("MaxConductorRows_L", 4)

    save_value = mc.get_array_variable_2d("ConductorCentre_L_x", 2, 2)

    mc.set_array_variable_2d("ConductorCentre_L_x", 2, 2, test_value)

    var = mc.get_array_variable_2d("ConductorCentre_L_x", 2, 2)

    assert var == test_value

    mc.set_array_variable_2d("ConductorCentre_L_x", 2, 2, save_value)


def test_restore_deprecated_settings(mc):
    test_deprecated_setting = "IMSinglePointTotalLossMethod"
    original_method = 0
    improved_method = 1

    mc.set_variable(test_deprecated_setting, original_method)
    assert mc.get_variable(test_deprecated_setting) == original_method

    mc.restore_deprecated_settings()
    assert mc.get_variable(test_deprecated_setting) == improved_method

    if mc.connection.check_if_feature_exists("restore_recommended_settings"):
        test_recommended_setting = "ShaftAxleHoleGeometryMethod"
        mc.set_variable(test_recommended_setting, original_method)
        assert mc.get_variable(test_recommended_setting) == original_method

        mc.restore_deprecated_settings(deprecated=False, recommended=True)
        assert mc.get_variable(test_recommended_setting) == improved_method


@pytest.mark.flaky(reruns=2, reruns_delay=10)
def test_get_file_name():
    mc = MotorCAD()
    try:
        file_path = path.join(get_dir_path(), "test_files", "temp_files", "Get_File_Name.mot")

        if path.exists(file_path):
            remove(file_path)

        assert path.exists(file_path) is False

        with pytest.warns():
            mc.get_file_name()

        mc.save_to_file(file_path)
        assert mc.get_file_name() == file_path
        remove(file_path)
    finally:
        mc.quit()


@pytest.mark.flaky(reruns=2, reruns_delay=10)
def test_get_file_name_fallback(monkeypatch):
    mc = MotorCAD()
    try:
        # Pretend to be an older version
        mc.connection.program_version = "2024.2.3.1"

        file_path = path.join(get_dir_path(), "test_files", "temp_files", "Get_File_Name.mot")

        if path.exists(file_path):
            remove(file_path)

        assert path.exists(file_path) is False

        with pytest.warns():
            mc.get_file_name()

        mc.save_to_file(file_path)
        assert mc.get_file_name() == file_path
        remove(file_path)
    finally:
        mc.quit()


def test_get_datastore(mc):
    datastore = mc.get_datastore()

    test = datastore.get_variable("slot_width")
    test_rec = datastore.get_variable_record("test_int")

    test_array = datastore.get_variable("IMInductance_CurrentProp")
    test_array_2d = datastore.get_variable("ConductorCentre_L_x")

    test_array_ref = datastore.get_variable_record("IMInductance_CurrentProp").array_length_ref
    test_array_2d_ref = datastore.get_variable_record("ConductorCentre_L_x").array_length_ref_2d

    arrays = [
        datastore[item]
        for item in datastore
        if (datastore[item].is_array) and (datastore[item].dynamic)
    ]
    arrays_2d = [datastore[item] for item in datastore if datastore[item].is_array_2d]

    datastore.pop("slot_width")
    datastore.pop("LitzWireSubConductors")
    filtered_output = datastore.filter_variables(
        file_sections=["SaturationMap"], inout_types=[DataTypes.input]
    )
    datastore_json = datastore.to_json()

    assert datastore_json is not None

    # Check that the variable types in the JSON match the expected types
    params_to_check = {
        "TVent_Shaft_Speed": 5,
        "Python_Script": 256,
        "NoMushConductorsDrawn": 3,
        "IncludeWJDuctWallFriction": 11,
    }
    for param, expected_type in params_to_check.items():
        # datastore_json is a dictionary with a "data_records" key that
        # contains a list of variable records
        for value in datastore_json["data_records"]:
            if value["record_name"] == param:
                assert value["var_type"] == expected_type
                break

    datastore_dict = datastore.to_dict()

    param = datastore["TVent_Shaft_Speed"]
    test_dict = {
        "TVent_Shaft_Speed": param,  # scalar
        "TVent_Shaft_Speed_Scalar": param.current_value,
        "String_Test": "string_test",  # string
        "Flow_Resistance_Airgap_Duct": datastore["Flow_Resistance_Airgap_Duct"],  # DataStoreRecord
        "EWdgLayerLength_F": datastore["EWdgLayerLength_F"],  # DataStoreRecordArray
        "ConductorCentre_L_x": datastore["ConductorCentre_L_x"],  # DataStoreRecordArray2D
        "EWdgLayerLength_R": datastore_dict["EWdgLayerLength_F"],  # 1D list
        "ConductorCentre_L_y": datastore_dict["ConductorCentre_L_y"],  # 2D list
        "empty_array": [],  # empty array
    }

    new_datastore = Datastore.from_dict(test_dict)


@pytest.mark.parametrize(
    ("value", "is_array", "is_array_2d"),
    [
        ("text", False, False),
        ([1, 2], True, False),
        ((1, 2), True, False),
        ([[1, 2], [3, 4]], False, True),
        (((1, 2), (3, 4)), False, True),
    ],
)
def test_datastore_from_dict_supported_iterables(value, is_array, is_array_2d):
    datastore = Datastore.from_dict({"value": value})
    record = datastore["value"]

    assert type(record.current_value) is type(value)
    if isinstance(value, np.ndarray):
        np.testing.assert_array_equal(record.current_value, value)
    else:
        assert record.current_value == value
    assert record.is_array is is_array
    assert record.is_array_2d is is_array_2d

    datastore_json = datastore.to_json()


def test_get_datastore_from_json():
    json_path = Path(__file__).parent / "test_files" / "datastore_var_types.json"
    with json_path.open(encoding="utf-8") as json_file:
        datastore = Datastore.from_json(json.load(json_file))

    assert datastore.get_variable_record("var_empty").var_type is type(None)
    assert datastore.get_variable_record("var_null").var_type is type(None)
    assert datastore.get_variable_record("var_string").var_type is str
    assert datastore.get_variable("var_string") == "test string"

    filtered = datastore.filter_variables(inout_types=[DataTypes.settings, DataTypes.input])
    assert set(filtered) == {"var_empty", "var_null", "var_string", "var_no_var_type"}
    settings = datastore.filter_variables(inout_types=[DataTypes.settings])
    assert set(settings) == {"var_string", "var_no_var_type"}

    datastore_json = datastore.to_json()
