# Copyright (C) 2022 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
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

import os
import platform

import pytest

from RPC_Test_Common import (
    almost_equal,
    get_base_test_file_path,
    get_dir_path,
    get_temp_files_dir_path,
    get_test_files_dir_path,
    reset_to_default_file,
)
from ansys.motorcad.core import MessageDisplayLevel, MotorCAD, MotorCADError


def kh_to_ms(kh):
    return kh * 0.2777778


def test_save_load_clear_duty_cycle(mc_reset_to_default_on_teardown):
    # thermal transient calc
    mc_reset_to_default_on_teardown.set_variable("ThermalCalcType", 1)

    # transient calc type - duty cycle
    mc_reset_to_default_on_teardown.set_variable("TransientCalculationType", 1)

    assert almost_equal(
        mc_reset_to_default_on_teardown.get_array_variable("Duty_Cycle_Vehicle_Speed_Start", 20),
        kh_to_ms(64.21),
    )

    save_path = os.path.join(get_temp_files_dir_path(), "duty_cycle.dat")
    mc_reset_to_default_on_teardown.save_duty_cycle(save_path)

    mc_reset_to_default_on_teardown.clear_duty_cycle()
    assert mc_reset_to_default_on_teardown.get_variable("Duty_Cycle_Num_Periods") < 2

    mc_reset_to_default_on_teardown.load_duty_cycle(save_path)
    assert almost_equal(
        mc_reset_to_default_on_teardown.get_array_variable("Duty_Cycle_Vehicle_Speed_Start", 20),
        kh_to_ms(64.21),
    )


def test_export_matrices(mc):
    mc.do_steady_state_analysis()

    mc.export_matrices(get_temp_files_dir_path())

    assert os.path.exists(os.path.join(get_temp_files_dir_path(), "temp_test_file.nmf"))
    assert os.path.exists(os.path.join(get_temp_files_dir_path(), "temp_test_file.pmf"))
    assert os.path.exists(os.path.join(get_temp_files_dir_path(), "temp_test_file.rmf"))
    assert os.path.exists(os.path.join(get_temp_files_dir_path(), "temp_test_file.tmf"))


def test_load_reduced_nodes(mc):
    if not mc.connection.check_version_at_least("2027.0"):
        pytest.skip("load_reduced_nodes API not available in this version of Motor-CAD")

    mc.load_reduced_nodes(os.path.join(get_test_files_dir_path(), "ReducedNodes.rnm"))

    node_selection = mc.get_variable("ReducedNodeSelection")
    reduced_nodes_len = mc.get_variable("ReducedNodeNumber")
    reduced_nodes = [
        mc.get_array_variable("ReducedNode_NodesToKeep", node) for node in range(reduced_nodes_len)
    ]

    assert node_selection == 2
    assert reduced_nodes_len == 8
    assert reduced_nodes == [0, 1, 2, 3, 6, 7, 126, 127]


def test_load_fea_result(mc):
    mc.show_magnetic_context()

    mc.load_fea_result(os.path.join(get_test_files_dir_path(), "TorqueSpeed_result_1_5.mes"), 0)

    value, unit = mc.get_point_value("B", 61, -16)
    assert almost_equal(value, 1.505, 3)
    assert unit == "T"


def test_get_region_max_min_avg(mc):
    if not mc.connection.check_if_feature_exists("get_region_max_min_avg"):
        pytest.skip("get_region_max_min_avg API not available in this version of Motor-CAD")

    mc.show_magnetic_context()

    mc.load_fea_result(get_dir_path() + r"\test_files\TorqueSpeed_result_1_5.mes", 0)

    [b_max, b_min, b_avg] = mc.get_region_max_min_avg("B", "Rotor")
    assert almost_equal(b_max, 2.402)
    assert almost_equal(b_min, 0.036)
    assert almost_equal(b_avg, 0.970)


@pytest.mark.skipif(
    platform.system() != "Windows", reason="export results is only supported with Windows UI"
)
@pytest.mark.headless_incompatible(reason="export results is only supported with Windows UI")
def test_export_results(mc):
    mc.do_steady_state_analysis()

    file_path = os.path.join(get_temp_files_dir_path(), "steady_state_result.csv")

    mc.export_results("SteadyState", file_path)

    assert os.path.exists(file_path)


@pytest.mark.headless_incompatible
def test_message_config(mc):
    if not mc.connection.check_if_feature_exists("motor_cad_messager"):
        pytest.skip("Motor-CAD Messager is not enabled, skipping test_message_config")

    popup_level = mc.messageconfig.get_popup_display_level()
    console_level = mc.messageconfig.get_console_log_level()

    try:
        mc.messageconfig.disable_popups()
        assert mc.messageconfig.get_popups_enabled() is False
        mc.messageconfig.enable_popups()
        assert mc.messageconfig.get_popups_enabled() is True

        mc.messageconfig.set_popup_display_level(MessageDisplayLevel.info)
        assert mc.messageconfig.get_popup_display_level() == MessageDisplayLevel.info
        mc.messageconfig.set_popup_display_level(MessageDisplayLevel.error)
        assert mc.messageconfig.get_popup_display_level() == MessageDisplayLevel.error
        mc.messageconfig.set_popup_display_level(MessageDisplayLevel.warning)
        assert mc.messageconfig.get_popup_display_level() == MessageDisplayLevel.warning
        mc.messageconfig.set_popup_display_level(MessageDisplayLevel.query)
        assert mc.messageconfig.get_popup_display_level() == MessageDisplayLevel.query

        mc.messageconfig.set_console_log_level(MessageDisplayLevel.info)
        assert mc.messageconfig.get_console_log_level() == MessageDisplayLevel.info
        mc.messageconfig.set_console_log_level(MessageDisplayLevel.warning)
        assert mc.messageconfig.get_console_log_level() == MessageDisplayLevel.warning
        mc.messageconfig.set_console_log_level(MessageDisplayLevel.error)
        assert mc.messageconfig.get_console_log_level() == MessageDisplayLevel.error
        mc.messageconfig.set_console_log_level(MessageDisplayLevel.query)
        assert mc.messageconfig.get_console_log_level() == MessageDisplayLevel.query
    finally:
        mc.messageconfig.disable_popups()
        mc.messageconfig.set_popup_display_level(popup_level)
        mc.messageconfig.set_console_log_level(console_level)


def test_verbose_message_config(mc):
    if not mc.connection.check_if_feature_exists("motor_cad_messager"):
        pytest.skip("Motor-CAD Messager is not enabled, skipping test_verbose_message_config")

    if not mc.connection.check_if_feature_exists("motor_cad_messager_fea"):
        pytest.skip("Motor-CAD Messager FEA is not enabled, skipping test_verbose_message_config")

    try:
        mc.messageconfig.disable_verbose_messages()
        assert mc.messageconfig.get_verbose_messages_enabled() is False
        mc.messageconfig.enable_verbose_messages()
        assert mc.messageconfig.get_verbose_messages_enabled() is True

        mc.messageconfig.disable_verbose_fea_messages()
        assert mc.messageconfig.get_verbose_fea_messages_enabled() is False
        mc.messageconfig.enable_verbose_fea_messages()
        assert mc.messageconfig.get_verbose_fea_messages_enabled() is True
    finally:
        mc.messageconfig.disable_verbose_messages()
        mc.messageconfig.disable_verbose_fea_messages()


def test_load_dxf_file():
    # Must currently open new Motor-CAD to ensure
    # this test will work
    # see issue #41
    mc2 = MotorCAD()
    try:
        mc2.set_variable("MessageDisplayState", 2)

        x = 53
        y = 19

        reset_to_default_file(mc2)
        mc2.show_magnetic_context()

        # mc2.clear_all_data()
        # mc2.initiate_geometry_from_script()

        dxf_file = os.path.join(get_dir_path(), "test_files", "dxf_import.dxf")
        if mc2.connection.check_if_feature_exists("load_dxf_file_with_context"):
            mc2.load_dxf_file(dxf_file, "Magnetic")
            with pytest.raises(MotorCADError):
                mc2.load_dxf_file(dxf_file)
        else:
            mc2.load_dxf_file(dxf_file)

        # mc2.create_optimised_mesh()

        # Not currently working - needs fixing in Motor-CAD

        # region = mc2._get_region_properties_xy(x, y)
        #
        # # Can't currently access magnet properties except for material name
        # # This needs improving in the future
        # assert almost_equal(region["Area"], 129.3)

    except Exception as e:
        raise e
    finally:
        mc2.quit()


@pytest.mark.skipif(
    platform.system() != "Windows", reason="Animations are only supported on Windows"
)
def test_export_force_animation(mc):
    mc.do_multi_force_calculation()

    file_path = os.path.join(get_temp_files_dir_path(), "test_animation.gif")
    mc.export_force_animation("Radial", file_path)


def test_load_template(mc_reset_to_default_on_teardown):
    mc_reset_to_default_on_teardown.load_template("e5")

    # Check we have loaded IM motor
    assert mc_reset_to_default_on_teardown.get_variable("Motor_Type") == 1


def test_export_multi_force_data(mc):
    mc.do_multi_force_calculation()

    file_path = os.path.join(get_temp_files_dir_path(), "force_data.json")
    mc.export_multi_force_data(file_path)

    assert os.path.exists(file_path)


def test_geometry_export(mc):
    file_path = os.path.join(get_temp_files_dir_path(), "dxf_export_file.dxf")
    mc.set_variable("DXFFileName", file_path)

    if mc.connection.check_if_feature_exists("geometry_export_with_context"):
        mc.geometry_export("Magnetic")
    else:
        mc.geometry_export()

    assert os.path.exists(file_path)


def test_save_load_magnetisation_curves(mc_reset_to_default_on_teardown):
    mc_reset_to_default_on_teardown.load_from_file(
        os.path.join(get_dir_path(), "test_files", "SRM_test_file.mot")
    )
    mc_reset_to_default_on_teardown.do_magnetic_calculation()

    file_path = os.path.join(get_temp_files_dir_path(), "mag_curves.txt")

    mc_reset_to_default_on_teardown.save_magnetisation_curves(file_path)
    assert os.path.exists(file_path)

    mc_reset_to_default_on_teardown.set_variable("MaxCurrent_MagnetisationCurves", 20)
    mc_reset_to_default_on_teardown.do_magnetic_calculation()
    assert (
        mc_reset_to_default_on_teardown.get_variable("MaxCurrent_Calculated_MagnetisationCurves")
        == 20
    )

    mc_reset_to_default_on_teardown.load_magnetisation_curves(file_path)
    assert (
        mc_reset_to_default_on_teardown.get_variable("MaxCurrent_Calculated_MagnetisationCurves")
        == 5
    )


def test_save_load_results(mc_reset_to_default_on_teardown):
    # Currently not working as part of full tests
    # Works individually - need to look into this

    # EMag test
    mc_reset_to_default_on_teardown.do_magnetic_calculation()
    mc_reset_to_default_on_teardown.save_results("EMagnetic")
    assert os.path.exists(
        os.path.join(get_temp_files_dir_path(), "temp_test_file", "EMag", "outputResults.mot")
    )
    assert os.path.exists(
        os.path.join(get_temp_files_dir_path(), "temp_test_file", "EMag", "GraphResults.ini")
    )

    mc_reset_to_default_on_teardown.load_from_file(
        os.path.join(get_temp_files_dir_path(), "temp_test_file.mot")
    )

    mc_reset_to_default_on_teardown.load_results("EMagnetic")
    assert mc_reset_to_default_on_teardown.get_variable("MaxTorque") != 0

    reset_to_default_file(mc_reset_to_default_on_teardown)

    # Thermal test - transient graphs only
    mc_reset_to_default_on_teardown.do_transient_analysis()
    mc_reset_to_default_on_teardown.save_results("Thermal")
    assert os.path.exists(
        os.path.join(get_temp_files_dir_path(), "temp_test_file", "Thermal", "GraphResults.ini")
    )

    mc_reset_to_default_on_teardown.load_from_file(
        os.path.join(get_temp_files_dir_path(), "temp_test_file.mot")
    )

    mc_reset_to_default_on_teardown.load_results("TheRmal")
    assert mc_reset_to_default_on_teardown.get_power_graph_point("Armature Copper(Total)", 5) != 0

    with pytest.raises(MotorCADError):
        mc_reset_to_default_on_teardown.load_results("wrong_type")

    with pytest.raises(MotorCADError):
        mc_reset_to_default_on_teardown.save_results("wrong_type")


def test_get_message(mc):
    mc.show_message("test1")
    mc.show_message("test2")
    mc.show_message("test3")

    messages = mc.get_messages(3)
    assert ("test1" in message for message in messages)
    assert ("test3" in message for message in messages)


def file_contents_equal(file_1, file_2):
    with open(file_1) as f1:
        with open(file_2) as f2:
            return f1.read() == f2.read()


def file_line_differences(file_1, file_2):
    number_differences = 0
    with open(file_1) as f1:
        with open(file_2) as f2:
            f1_contents = f1.readlines()
            f2_contents = f2.readlines()

            max_line = min(len(f1_contents), len(f2_contents))

            for line_number in range(max_line):
                if f1_contents[line_number] != f2_contents[line_number]:
                    number_differences += 1

    return number_differences


def test_download_mot_file(mc_reset_to_default_on_teardown):
    # Load and save base file so that contents are updated for this version of Motor-CAD
    mc_reset_to_default_on_teardown.load_from_file(get_base_test_file_path())
    save_file_path = os.path.join(get_temp_files_dir_path(), "base_test_file_copy.mot")
    mc_reset_to_default_on_teardown.save_to_file(save_file_path)

    download_mot_file_path = os.path.join(get_temp_files_dir_path(), "download_test_file.mot")
    mc_reset_to_default_on_teardown.download_mot_file(download_mot_file_path)

    # File contents should be identical since downloading file without modifying
    assert file_contents_equal(save_file_path, download_mot_file_path)


def test_upload_mot_file(mc_reset_to_default_on_teardown):
    # Load and save base file so that contents are updated for this version of Motor-CAD
    mc_reset_to_default_on_teardown.load_from_file(
        os.path.join(get_test_files_dir_path(), "IM_test_file.mot")
    )
    save_file_path = os.path.join(get_temp_files_dir_path(), "IM_test_file_copy.mot")
    mc_reset_to_default_on_teardown.save_to_file(save_file_path)

    IM_test_file_path = os.path.join(get_test_files_dir_path(), "IM_test_file.mot")
    mc_reset_to_default_on_teardown.upload_mot_file(IM_test_file_path)

    upload_mot_file_path = os.path.join(get_temp_files_dir_path(), "upload_test_file.mot")
    mc_reset_to_default_on_teardown.save_to_file(upload_mot_file_path)

    # File might have slight differences (paths etc.) since we are uploading and
    # saving as a new file
    # 30 line differences is not enough if running on self-hosted runner.
    # materials database sometimes saves copies of materials so we can get many more lines.
    # files are ~14000 lines long so 200 is still a small amount of changes
    assert file_line_differences(upload_mot_file_path, save_file_path) < 200


def test_save_load_custom_response(mc_reset_to_default_on_teardown):
    # set data
    mc_reset_to_default_on_teardown.set_variable("CustomNVHFRFOrders", 2)
    mc_reset_to_default_on_teardown.set_variable("CustomNVHFRFPoints", 3)

    mc_reset_to_default_on_teardown.set_array_variable("CustomNVHFRFModeShape", 0, 0)
    mc_reset_to_default_on_teardown.set_array_variable("CustomNVHFRFModeExcitation", 0, "R")

    mc_reset_to_default_on_teardown.set_array_variable("CustomNVHFRFModeShape", 1, 0)
    mc_reset_to_default_on_teardown.set_array_variable("CustomNVHFRFModeExcitation", 1, "T")

    # Frequencies
    mc_reset_to_default_on_teardown.set_array_variable("CustomNVHFRFFrequencies", 0, 20)
    mc_reset_to_default_on_teardown.set_array_variable("CustomNVHFRFFrequencies", 1, 100)
    mc_reset_to_default_on_teardown.set_array_variable("CustomNVHFRFFrequencies", 2, 500)

    # FRF 0 Radial
    mc_reset_to_default_on_teardown.set_array_variable_2d("CustomNVHFRFResponse", 0, 0, 0)
    mc_reset_to_default_on_teardown.set_array_variable_2d("CustomNVHFRFResponse", 1, 0, 10)
    mc_reset_to_default_on_teardown.set_array_variable_2d("CustomNVHFRFResponse", 2, 0, 20)

    # FRF 0 Tangential
    mc_reset_to_default_on_teardown.set_array_variable_2d("CustomNVHFRFResponse", 0, 1, 40)
    mc_reset_to_default_on_teardown.set_array_variable_2d("CustomNVHFRFResponse", 1, 1, 60)
    mc_reset_to_default_on_teardown.set_array_variable_2d("CustomNVHFRFResponse", 2, 1, 80)

    file_path = os.path.join(get_dir_path(), "test_files", "SaveLoadNVHResponse.txt")
    if os.path.exists(file_path):
        os.remove(file_path)

    # save to file, clear and re-load
    mc_reset_to_default_on_teardown.save_nvh_custom_response(file_path)
    reset_to_default_file(mc_reset_to_default_on_teardown)
    mc_reset_to_default_on_teardown.load_nvh_custom_response(file_path)

    assert mc_reset_to_default_on_teardown.get_array_variable_2d("CustomNVHFRFResponse", 2, 1) == 80
    assert mc_reset_to_default_on_teardown.get_array_variable("CustomNVHFRFModeShape", 1) == 0
    assert (
        mc_reset_to_default_on_teardown.get_array_variable("CustomNVHFRFModeExcitation", 1) == "T"
    )
