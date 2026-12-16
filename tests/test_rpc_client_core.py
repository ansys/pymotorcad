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

from os import environ
import subprocess
from time import sleep
from unittest.mock import create_autospec
import warnings

import ansys.platform.instancemanagement as pypim
import grpc
import psutil
from psutil import pid_exists
import pytest

import ansys.motorcad.core as pymotorcad
from ansys.motorcad.core import MotorCAD, MotorCADError, MotorCADWarning
from ansys.motorcad.core.rpc_client_core import MOTORCAD_EXE_GLOBAL, _MotorCADConnection


def test_connection_destructor_ignores_interpreter_teardown_errors(monkeypatch):
    connection = object.__new__(_MotorCADConnection)
    connection.reuse_parallel_instances = False
    connection._open_new_instance = False
    connection._compatibility_mode = False
    connection._session = None
    monkeypatch.setattr(pypim, "is_configured", None)

    connection.__del__()


@pytest.mark.flaky(reruns=2, reruns_delay=10)
def test__find_free_motor_cad(mc):
    # Test if we can find open Motor-CAD instance
    mc2 = MotorCAD(open_new_instance=False)


def test_set_server_ip():
    def_address = pymotorcad.rpc_client_core.SERVER_IP

    # Use loopback address
    test_ip = "http://127.0.0.1"

    pymotorcad.set_server_ip(test_ip)

    assert pymotorcad.rpc_client_core.SERVER_IP == test_ip

    # Reset address to default
    pymotorcad.set_server_ip(def_address)
    assert pymotorcad.rpc_client_core.SERVER_IP == def_address


@pytest.mark.headless_incompatible
def test_set_motorcad_exe():
    save_global_exe = MOTORCAD_EXE_GLOBAL
    test_path = r"test_path/test"

    pymotorcad.set_motorcad_exe(test_path)

    try:
        mock_conn = create_autospec(_MotorCADConnection, instance=True)
        mock_conn._full_headless = False
        assert _MotorCADConnection._resolve_motor_cad_exe(mock_conn) == test_path
    finally:
        pymotorcad.set_motorcad_exe(save_global_exe)


# Test the method used to connect to Motor-CAD from internal scripting
@pytest.mark.flaky(reruns=2, reruns_delay=10)
def test_internal_connection(mc):
    port = mc.connection._port

    pymotorcad.rpc_client_core.set_default_instance(port)

    mc2 = MotorCAD()

    assert mc2.connection._port == port

    # reset default instance flag
    pymotorcad.rpc_client_core.DEFAULT_INSTANCE = -1


# Test opening Motor-CAD with port defined
@pytest.mark.flaky(reruns=2, reruns_delay=10)
def test_open_new_with_port():
    test_port = 36020

    try:
        mc2 = MotorCAD(open_new_instance=True, port=test_port)
    except:
        # This might not be able to connect if running tests in parallel.
        # Can't think of a way to test this on a server with multiple Motor-CADs without
        # race condition
        warnings.warn("unable to test opening with specific port. Port already in use")
        return

    try:
        assert mc2.connection._port == test_port
    except Exception as e:
        raise e
    finally:
        mc2.quit()


@pytest.mark.parametrize(
    "exit_code, expected_exception, expected_message",
    [
        (1, MotorCADError, "Motor-CAD licensing failed to initialise"),
        (2, MotorCADError, "Motor-CAD failed to read the command line arguments"),
        (3, MotorCADError, "Motor-CAD failed to get a license"),
        (4, MotorCADError, "Motor-CAD failed during initialisation"),
        # Exit code that PyMotorCAD doesn't have a specific error message for
        (99, MotorCADError, "Motor-CAD failed to start up. Exit code: 99"),
    ],
)
def test_open_motor_cad_local_startup_errors(
    monkeypatch, exit_code, expected_exception, expected_message
):
    """Check that a Motor-CAD instance which exits during startup gives a useful error."""

    class FakeProcess:
        pid = 1234

        def wait(self, timeout=None):
            return exit_code

    def raise_no_such_process(self, process):
        raise psutil.NoSuchProcess(FakeProcess.pid)

    monkeypatch.setattr(_MotorCADConnection, "_resolve_motor_cad_exe", lambda self: "MotorCAD.exe")
    monkeypatch.setattr(
        _MotorCADConnection, "_wait_for_server_to_start_local", raise_no_such_process
    )
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: FakeProcess())
    monkeypatch.setattr(psutil, "Process", lambda pid: object())

    connection = object.__new__(_MotorCADConnection)
    connection._port = 36000

    with pytest.raises(expected_exception, match=expected_message):
        connection._open_motor_cad_local()


# Test connecting to known Motor-CAD instance
@pytest.mark.flaky(reruns=2, reruns_delay=10)
def test_connect_existing_with_port(mc):
    test_port = mc.connection._port

    mc2 = MotorCAD(open_new_instance=False, port=test_port)

    assert mc2.connection._port == test_port


@pytest.mark.flaky(reruns=2, reruns_delay=10)
def test_reusing_parallel_instances(mc, monkeypatch):
    # This should connect to mc test instance
    mc2 = MotorCAD(reuse_parallel_instances=True, port=mc.connection._port)
    try:
        original_port = mc2.connection._port

        # Force open another Motor-CAD to avoid hijacking existing instance
        mock_set_busy = create_autospec(_MotorCADConnection._set_busy, return_value=1)
        monkeypatch.setattr(_MotorCADConnection, "_set_busy", mock_set_busy)

        mc3 = MotorCAD(reuse_parallel_instances=True)
        try:
            # Ensure connected to different instances
            assert mc3.connection._port != original_port
        except Exception as e:
            raise e
        finally:
            # close second instance
            mc3.quit()
    except Exception as e:
        raise e
    finally:
        # close second instance
        mc2.set_free()

    # Check that original python object deleting doesn't close Motor-CAD
    del mc2

    assert mc.is_open()


@pytest.mark.flaky(reruns=2, reruns_delay=10)
def test_set_busy(mc):
    mc2 = MotorCAD(open_new_instance=False, port=mc.connection._port)
    mc2.set_free()
    mc2.connection._set_busy()

    mc3 = MotorCAD(open_new_instance=False, port=mc.connection._port)
    with pytest.raises(MotorCADError):
        mc3.connection._set_busy()


# test keeping an instance open
@pytest.mark.flaky(reruns=2, reruns_delay=10)
def test_keeping_instance_open(monkeypatch):
    # This should connect to mc test instance
    mc2 = MotorCAD(keep_instance_open=True)

    original_port = mc2.connection._port

    # finished with this instance - instance should stay open
    del mc2

    # connect to the same instance (if it is still open)
    mc3 = pymotorcad.MotorCAD(open_new_instance=False, port=original_port)

    # check the instance is the same as before
    assert mc3.connection._port == original_port

    mc3.quit()

    del mc3

    # Check keep_instance_open ignored when building docs
    # (del will call to quit MotorCAD and close the connection).
    monkeypatch.setenv("PYMOTORCAD_DOCS_BUILD", "True")

    mc2 = MotorCAD(keep_instance_open=True)

    original_port = mc2.connection._port
    del mc2

    # Quitting MotorCAD can take a moment to close the RPC server.
    # Sleep for half a second to ensure the connection is closed.
    sleep(0.5)

    with pytest.raises(Exception):
        _ = pymotorcad.MotorCAD(open_new_instance=False, port=original_port)


# Check that Motor-CAD closes when Motor-CAD object is freed
@pytest.mark.flaky(reruns=2, reruns_delay=10)
def test_deleting_object():
    mc3 = MotorCAD(open_new_instance=True)

    proc_id = mc3.connection.pid

    del mc3

    # give process some time to fully close
    sleep(5)

    assert pid_exists(proc_id) is False


def test_rpc_communication_error(mc):
    # raise error by calling method with incorrect params
    with pytest.raises(Exception) as e_info:
        mc.connection.send_and_receive("GetVariable", ["var", "extra params", 1])
        assert "One or more parameter types were invalid" in str(e_info.value)


def test_ensure_version_later_than():
    mock_motorcad_connection = _MotorCADConnection.__new__(_MotorCADConnection)
    mock_motorcad_connection._connected = True

    # Tests will fail if ensure_version_at_least() raises MotorCADError
    mock_motorcad_connection.program_version = "2023.2.0"
    mock_motorcad_connection.ensure_version_at_least("2023.1.2")

    mock_motorcad_connection.program_version = "2023.2.0"
    mock_motorcad_connection.ensure_version_at_least("2022.1.2")

    mock_motorcad_connection.program_version = "2023.1.2"
    mock_motorcad_connection.ensure_version_at_least("2023.1.2")

    mock_motorcad_connection.program_version = "2023.1.2.0"
    mock_motorcad_connection.ensure_version_at_least("2023.1.2")

    mock_motorcad_connection.program_version = "2025.0.0.0"
    mock_motorcad_connection.ensure_version_at_least("2025")

    with pytest.raises(MotorCADError):
        mock_motorcad_connection.program_version = "2023.1.2"
        mock_motorcad_connection.ensure_version_at_least("2023.2.0")


def test_ansys_labs_connection(mc, monkeypatch):
    # Use existing Motor-CAD (mc.connection._port)
    mock_instance = pypim.Instance(
        definition_name="definitions/fake-motorcad",
        name="instances/fake-motorcad",
        ready=True,
        status_message="",
        services={
            "http": pypim.Service(uri="http://localhost:" + str(mc.connection._port), headers={})
        },
    )

    mock_instance.wait_for_ready = create_autospec(mock_instance.wait_for_ready)

    mock_instance.delete = create_autospec(mock_instance.delete)

    mock_client = pypim.Client(channel=grpc.insecure_channel("localhost:12345"))

    mock_client.create_instance = create_autospec(
        mock_client.create_instance, return_value=mock_instance
    )

    mock_connect = create_autospec(pypim.connect, return_value=mock_client)

    mock_is_configured = create_autospec(pypim.is_configured, return_value=True)
    monkeypatch.setattr(pypim, "connect", mock_connect)
    monkeypatch.setattr(pypim, "is_configured", mock_is_configured)

    # Try to connect to Motor-CAD
    mc2 = MotorCAD()

    # Check that PIM workflow was followed when creating mc2
    assert mc2.connection.pim_instance is not None
    assert mock_is_configured.called
    assert mock_connect.called
    assert mock_instance.wait_for_ready.called


# Fake requests post class for testing functionality without involving Motor-CAD instance
class FakeRequestsPostWithWarning:
    def __init__(self, *args, **kwargs):
        pass

    def json(self):
        result = {"success": 0, "output": [], "errorMessage": "", "warningMessage": "test_warning"}
        response = {"jsonrpc": "2.0", "id": 347289, "result": result}
        return response


def test_warnings(mc, monkeypatch):
    # Create fake request result so we can test this before Motor-CAD 24R1
    # TODO - replace with actual call with warnings e.g. set_region
    monkeypatch.setattr(mc.connection, "_post", FakeRequestsPostWithWarning)

    with pytest.warns(MotorCADWarning):
        # Call something which triggers send_and_receive
        mc.get_variable("n/a")


def test_using_url_to_connect(mc):
    port = mc.connection._port
    url = "http://localhost:" + str(port)
    full_url = url + "/jsonrpc"
    mc2 = MotorCAD(url=url)

    assert mc2.connection._get_url() == full_url


def test__resolve_localhost():
    mc2 = MotorCAD()
    try:
        # Reset SERVER_IP since this will have been resolved on initial Motor-CAD connection
        pymotorcad.set_server_ip(pymotorcad.rpc_client_core.LOCALHOST_ADDRESS)

        full_url = (
            pymotorcad.rpc_client_core.LOCALHOST_ADDRESS
            + ":"
            + str(mc2.connection._port)
            + "/jsonrpc"
        )

        assert mc2.connection._get_url() == full_url

        ipv6_localhost = "http://[::1]" + ":" + str(mc2.connection._port) + "/jsonrpc"
        ipv4_localhost = "http://127.0.0.1" + ":" + str(mc2.connection._port) + "/jsonrpc"

        mc2.connection._resolve_localhost()

        current_url = mc2.connection._get_url()
        assert current_url in [ipv4_localhost, ipv6_localhost]
    except Exception as e:
        raise e
    finally:
        mc2.quit()


@pytest.mark.licensing
def test_blackbox_licencing(has_27r1):
    # get_licence() is deprecated in 27R1 as MotorCAD checks out the license on startup,
    # so an exception will be raised on startup to give test failure.
    # Don't need to check the licence explicitly.
    if has_27r1:
        # blackbox license is not available on the licence server.
        # For 27R1 and later, this will fail to start MotorCAD.
        with pytest.raises(MotorCADError, match="Motor-CAD failed to get a license"):
            mc1 = MotorCAD(use_blackbox_licence=True)
            mc1.quit()
    else:
        mc1 = MotorCAD(use_blackbox_licence=True)
        try:
            # Not sure it's possible to assert that only a blackbox licence was consumed
            # Just check it works for now
            if not has_27r1:
                mc1.get_licence()
        finally:
            mc1.quit()

    mc2 = MotorCAD(use_blackbox_licence=False)
    try:
        # Not sure it's possible to assert that only a non-blackbox licence was consumed
        # Just check it works for now
        if not has_27r1:
            mc2.get_licence()
    finally:
        mc2.quit()

    mc3 = MotorCAD()
    try:
        # Not sure it's possible to check which licence type has been used, and whether this
        # matches the default setting
        # Just check it works for now
        if not has_27r1:
            mc3.get_licence()
    finally:
        mc3.quit()


def test_feature_exists_check(mc, has_27r1):
    if has_27r1:
        geo_check_context = mc.connection.check_if_feature_exists(
            "check_if_geometry_is_valid_with_context"
        )

        assert geo_check_context is True
        assert mc.connection.check_if_feature_exists("not_a_real_feature") is False


@pytest.mark.headless_incompatible
def test_show_gui(mc, has_27r1):
    if not has_27r1:
        pytest.skip("show_gui requires Motor-CAD 2027.0 or later")

    try:
        # Ensure MOTORCAD_LICENCE_TYPE is set to new licence type for this test.
        # Old license type will attempt to check out a 'motorcad' licence and fail.
        # This case is already tested in test_oldmotorcad_nogui.
        environ["MOTORCAD_LICENCE_TYPE"] = "1"
        mc1 = MotorCAD(show_gui=False)
        try:
            assert environ.get("MOTORCAD_SHOWGUI") == "0"
        finally:
            mc1.quit()

        mc2 = MotorCAD(show_gui=True)
        try:
            assert environ.get("MOTORCAD_SHOWGUI") == "1"
        finally:
            mc2.quit()
            del environ["MOTORCAD_SHOWGUI"]

        mc3 = MotorCAD()
        try:
            assert "MOTORCAD_SHOWGUI" not in environ
        finally:
            mc3.quit()

        with pytest.warns(UserWarning, match="show_gui has no effect"):
            MotorCAD(open_new_instance=False, port=mc.connection._port, show_gui=True)
    finally:
        environ.pop("MOTORCAD_LICENCE_TYPE", None)


@pytest.mark.licensing
def test_use_new_license_type(mc, has_27r1):
    if not has_27r1:
        pytest.skip("use_new_license_type requires Motor-CAD 2027.0 or later")

    mc1 = MotorCAD(use_new_license_type=True)
    try:
        assert environ.get("MOTORCAD_LICENCE_TYPE") == "1"
    finally:
        mc1.quit()

    mc2 = MotorCAD(use_new_license_type=False)
    try:
        assert environ.get("MOTORCAD_LICENCE_TYPE") == "0"
    finally:
        mc2.quit()

    del environ["MOTORCAD_LICENCE_TYPE"]
    mc3 = MotorCAD()

    try:
        assert "MOTORCAD_LICENCE_TYPE" not in environ
    finally:
        mc3.quit()

    with pytest.warns(UserWarning, match="use_new_license_type has no effect"):
        MotorCAD(open_new_instance=False, port=mc.connection._port, use_new_license_type=True)
