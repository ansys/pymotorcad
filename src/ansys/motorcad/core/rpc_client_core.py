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

"""Contains the JSON-RPC client for connecting to an instance of Motor-CAD."""

from os import environ, getenv, path
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import time
import warnings

from packaging import version
import psutil
import requests

try:
    import ansys.platform.instancemanagement as pypim

    _HAS_PIM = True
except ModuleNotFoundError:
    _HAS_PIM = False


DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200

DEFAULT_INSTANCE = -1

if DEFAULT_INSTANCE == -1:
    if "MOTORCAD_DEFAULT_INSTANCE" in environ:
        default_instance_environment_variable = environ["MOTORCAD_DEFAULT_INSTANCE"]
        if default_instance_environment_variable != "":
            try:
                DEFAULT_INSTANCE = int(default_instance_environment_variable)
            except ValueError:
                raise Exception(
                    "Failed to convert MOTORCAD_DEFAULT_INSTANCE environment variable to int."
                )


LOCALHOST_ADDRESS = "http://localhost"
TRY_RESOLVE_LOCALHOST = True
SERVER_IP = LOCALHOST_ADDRESS

_METHOD_SUCCESS = 0

MOTORCAD_EXE_GLOBAL = ""

if MOTORCAD_EXE_GLOBAL == "":
    if "PYMOTORCAD_EXE" in environ:
        pymotorcad_exe_environment_variable = environ["PYMOTORCAD_EXE"]
        if pymotorcad_exe_environment_variable != "":
            MOTORCAD_EXE_GLOBAL = pymotorcad_exe_environment_variable

MOTORCAD_PROC_NAMES = ["MotorCAD", "Motor-CAD", "MotorCAD_Console", "Motor-CAD_Console"]

# Useful for debugging new functions when using debug Motor-CAD
DONT_CHECK_MOTORCAD_VERSION = False

USE_SESSION = True

DEBUG_LOG_FILE = getenv("PYMOTORCAD_DEBUG_LOG")


def log_if_enabled(msg):
    """Append one timestamped line to ``PYMOTORCAD_DEBUG_LOG`` (no-op if unset)."""
    if DEBUG_LOG_FILE:
        with open(DEBUG_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")


if DEBUG_LOG_FILE:
    # Log every request with info about sockets
    # For Motor-CAD team debugging only - a bit hacky to monkeypatch _HTTPConnection
    from urllib3.connection import HTTPConnection as _HTTPConnection

    _orig_connect = _HTTPConnection.connect

    def _patched_connect(self):
        _orig_connect(self)
        log_if_enabled(f"connect {self.sock.getsockname()[:2]} -> {self.host}:{self.port}")

    _HTTPConnection.connect = _patched_connect


def is_running_in_internal_scripting():
    """Whether the script is running internally in Motor-CAD."""
    return DEFAULT_INSTANCE != -1


def set_server_ip(ip):
    """Set the IP address of the machine that Motor-CAD is running on.

    Parameters
    ----------
    ip : str
        IP address of the machine that Motor-CAD is running on.
    """
    global SERVER_IP
    SERVER_IP = ip


def set_default_instance(port):
    """Set the Motor-CAD instance to use as the default when running scripts from MotorCAD.

    For Motor-CAD internal use only. Do not use this function.

        Parameters
        ----------
        port : int
            Port number of the Motor-CAD instance to set as the default.
    """
    global DEFAULT_INSTANCE
    DEFAULT_INSTANCE = port


def set_motorcad_exe(exe_location):
    """Set the path of the Motor-CAD executable file to launch.

    Parameters
    ----------
    exe_location : str
        Path of the Motor-CAD executable file to launch.
    """
    global MOTORCAD_EXE_GLOBAL
    MOTORCAD_EXE_GLOBAL = exe_location


class MotorCADError(Exception):
    """Provides the errors to display when issues are raised by the Motor-CAD executable file."""

    pass


class MotorCADWarning(Warning):
    """Provides the warnings to display when issues are raised by the Motor-CAD executable file."""

    pass


def _get_port_from_motorcad_process(process):
    try:
        connection_list = process.connections()
    except psutil.AccessDenied:
        return -1
    for connect in connection_list:
        if platform.system() == "Windows":
            # Take the IPv6 port.
            if connect.family == socket.AddressFamily.AF_INET6:
                port = connect.laddr.port
                return port
        else:
            # Only consider the RPC listening socket, not outbound connections
            # (e.g. to the licence server) which appear in the list during startup.
            if connect.status == psutil.CONN_LISTEN:
                return connect.laddr.port
    # Failed to get port from process
    return -1


def _find_motor_cad_exe():
    """Find Motor-CAD exe from batch file. Does not apply any overrides."""
    str_alt_method = (
        "Try setting the Motor-CAD executable file manually before creating "
        "the MotorCAD() object with the set_motorcad_exe(location) "
        "method. "
    )

    # Find Motor-CAD exe
    # By default, we try to find ACTIVEX first, this ensures that if
    # a user has a release pre-27R1 (when the environment variable
    # was renamed to MOTORCAD_AUTOMATION) installed, as well as a version post 27R1
    # then the behaviour of the Motor-CAD connection is consistent (both use ACTIVEX)
    # If a user has only ever installed 27R1 or later, then it is safe to always
    # use MotorCAD_AUTOMATION instead
    if platform.system() == "Windows":
        motor_batch_file_path = environ.get("MOTORCAD_ACTIVEX")
        # If MOTORCAD_ACTIVEX does not exist, try MOTORCAD_AUTOMATION
        if motor_batch_file_path is None:
            motor_batch_file_path = environ.get("MOTORCAD_AUTOMATION")

        if motor_batch_file_path is None:
            raise MotorCADError(
                "Failed to retrieve MOTORCAD_AUTOMATION environment variable. " + str_alt_method
            )

        try:
            motor_batch_file_path = path.normpath(motor_batch_file_path)
            # Get rid of quotations from environ.get
            motor_batch_file_path = motor_batch_file_path.replace('"', "")
        except Exception as e:
            raise MotorCADError("Failed to get file path. " + str(e) + str_alt_method)

        try:
            # Grab MotorCAD exe from automation batch file
            motor_batch_file = open(motor_batch_file_path, "r")

            motor_batch_file_lines = motor_batch_file.readlines()

            for MotorBatchFileLine in motor_batch_file_lines:
                motor_exe_list = re.split('"', MotorBatchFileLine)
                if "call" in motor_exe_list[0]:
                    # Check we're on the right line
                    motor_exe = motor_exe_list[1]
                    if path.isfile(motor_exe):
                        return motor_exe
                    else:
                        # Not a valid path
                        raise MotorCADError(
                            "File does not exist: "
                            + motor_exe
                            + "\nTry updating batch file location in "
                            + "Defaults->Automation->Update to Current Version."
                            + "\nAlternative Method: "
                            + str_alt_method
                        )
            else:
                # Couldn't find line containing call
                raise
        except MotorCADError:
            # Raise our custom Error Message
            raise
        except Exception:
            raise MotorCADError("Error reading Motor-CAD batch file. " + str_alt_method)
    elif platform.system() == "Linux":
        # If wanting an explicit version of MotorCAD, set the PYMOTORCAD_EXE environment variable.
        # But if not set, then see if the Motor-CAD executable file is in the PATH environment
        # variable.
        for proc_name in MOTORCAD_PROC_NAMES:
            motor_exe = shutil.which(proc_name)
            if motor_exe is not None:
                if path.isfile(motor_exe):
                    # MotorCAD exists on the path. Return this one.
                    return motor_exe

        # Use the PYMOTORCAD_EXE environment variable to find the Motor-CAD executable file.
        # This will set MOTORCAD_EXE_GLOBAL on startup, so if it is not already set, then the user
        # has not set the environment variable. Raise an error to inform the user to set the
        # environment variable.
        raise MotorCADError(
            "Could not find MotorCAD on the system PATH.\n"
            "To specify a version, set using set_motorcad_exe():\n"
            "    set_motorcad_exe('/path/to/MotorCAD')\n"
            "or by setting the PYMOTORCAD_EXE environment variable.\n"
            "    export PYMOTORCAD_EXE=/path/to/MotorCAD\n"
            "To make this persistent, add the line to ~/.bashrc or ~/.profile."
        )
    else:
        raise MotorCADError("Unsupported platform: " + platform.system() + ".")


class _MotorCADConnection:
    """Provides the Motor-CAD instance attached to each MotorCAD object."""

    def __init__(
        self,
        port,
        open_new_instance,
        enable_exceptions,
        enable_success_variable,
        reuse_parallel_instances,
        keep_instance_open,
        url="",
        timeout=2,
        compatibility_mode=False,
        use_blackbox_licence=None,
        use_new_license_type=None,
        show_gui=None,
        full_headless=False,
    ):
        """Create a MotorCAD object for communication.

        Parameters
        ----------
        port : int
            Port to use for communication.
        open_new_instance: Boolean
            Open a new Motor-CAD instance or try to connect to an existing instance.
        enable_exceptions : Boolean
            Whether to show Motor-CAD communication errors as Python exceptions.
        enable_success_variable: Boolean
            Whether Motor-CAD methods are to return a success variable (first object in tuple).
        reuse_parallel_instances: Boolean
            Whether to reuse MotorCAD instances when running in parallel. You must free
            instances after use.
        keep_instance_open : Boolean, default: False
            Whether to keep the Motor-CAD instance open after the instance becomes free.
        compatibility_mode: Boolean, default: False
            Whether to try to run an old script written for ActiveX.
        url: string, default = ""
            Full url for Motor-CAD connection. Assumes we are connecting to existing instance.
        timeout : int, default: 2
            Timeout in seconds for waiting for Motor-CAD server to respond.
        use_blackbox_licence : bool, default: None
            Ask Motor-CAD to consume blackbox licence. If set to None, existing Motor-CAD
            behaviour will be used. True enables the blackbox licence, False disables it.
        use_new_license_type : bool, default: None
            Select the licence type for Motor-CAD. True uses the new licence type, False uses the
            original. If None, the Motor-CAD default behaviour is used.
        show_gui : bool, default: None
            Whether to show the Motor-CAD GUI. True shows the GUI, False hides it.
            If None, the Motor-CAD default behaviour is used.
        full_headless : bool, default: False
            Launch Motor-CAD using the MotorCAD_Console executable instead of the standard one.

        Returns
        -------
        MotorCAD object.
        """
        self._port = -1
        self._connected = False
        self._last_error_message = ""
        self.program_version = ""
        self.pid = -1
        self._startup_process = None
        self._failed_local_startup = False

        # Beta feature: reuse a single connection for all RPC calls.
        self._session = None

        if USE_SESSION:
            self._session = requests.Session()
            self._post = self._session.post
        else:
            self._post = requests.post

        self.enable_exceptions = enable_exceptions
        self.reuse_parallel_instances = reuse_parallel_instances

        self.keep_instance_open = keep_instance_open

        self._open_new_instance = open_new_instance

        self.enable_success_variable = enable_success_variable

        self._compatibility_mode = compatibility_mode

        self.pim_instance = None

        self._url = url
        self._timeout = timeout

        if use_new_license_type and use_blackbox_licence:
            warnings.warn(
                "use_new_license_type and use_blackbox_licence are mutually exclusive."
                + " Ignoring use_blackbox_licence.",
                UserWarning,
            )
            use_blackbox_licence = False

        if use_blackbox_licence is not None:
            environ["MOTORDES_BLACKBOX"] = "1" if use_blackbox_licence else "0"

        if use_new_license_type is not None:
            environ["MOTORCAD_LICENCE_TYPE"] = "1" if use_new_license_type else "0"

        if show_gui is not None:
            environ["MOTORCAD_SHOWGUI"] = "1" if show_gui else "0"

        if full_headless:
            warnings.warn(
                "full_headless is a beta setting. This will be incorporated into the "
                "show_gui parameter in a future release.",
                UserWarning,
            )
        self._full_headless = full_headless

        # Launch options have no effect when connecting to an existing instance
        if not open_new_instance:
            if use_new_license_type is not None:
                warnings.warn(
                    "use_new_license_type has no effect when open_new_instance is False.",
                    UserWarning,
                )
            if show_gui is not None:
                warnings.warn(
                    "show_gui has no effect when open_new_instance is False.",
                    UserWarning,
                )
            if full_headless:
                warnings.warn(
                    "full_headless has no effect when open_new_instance is False.",
                    UserWarning,
                )

        if environ.get("PYMOTORCAD_PORT") is not None:
            # Port environment variable has been set
            port = environ.get("PYMOTORCAD_PORT")
            self._open_new_instance = False

        elif DEFAULT_INSTANCE != -1:
            # Getting called from MotorCAD internal scripting so port is known
            port = DEFAULT_INSTANCE
            self._open_new_instance = False

        if self.reuse_parallel_instances is True:
            self._open_new_instance = False

        initialized = False
        try:
            self._initialize_connection(port)
            initialized = True
        finally:
            if not initialized:
                self._cleanup_failed_local_startup()
            self._startup_process = None

    def _initialize_connection(self, port):
        """Launch or connect to Motor-CAD and initialize the RPC connection."""
        if self._url != "":
            # Don't want to start a Motor-CAD instance
            # Already have full url in _get_url()
            # Also don't want to exit Motor-CAD upon script ending
            self._open_new_instance = False
        elif _HAS_PIM and pypim.is_configured():
            # Start with PyPIM if the environment is configured for it
            self._launch_motorcad_remote()
        else:
            # run/connect to motor-cad on local machine
            self._launch_motorcad_local(port)

        if (SERVER_IP == LOCALHOST_ADDRESS) and TRY_RESOLVE_LOCALHOST:
            # Try to resolve localhost at same time as checking for connection
            # to decrease connection _start_times
            self._connected = self._try_resolve_wait_for_response(self._timeout)
        else:
            # Check for response
            self._connected = self._wait_for_response(self._timeout)

        if self._connected:
            # Store Motor-CAD version number for any required backwards compatibility
            self.program_version = self._get_program_version()

            self.pid = self.get_process_id()
        else:
            raise MotorCADError(
                "Failed to connect to Motor-CAD instance: port="
                + str(self._port)
                + ", Url="
                + str(self._get_url())
            )

    def _resolve_localhost(self):
        """Try to resolve localhost so that we don't have to do this for every api method.

        Replace the address http://localhost with the corresponding IP address.
        On some configurations this was increasing each api method time to 1/2 seconds.
        """
        global SERVER_IP

        ipv6_localhost = "http://[::1]"
        ipv4_localhost = "http://127.0.0.1"

        if self._check_address_for_response(ipv6_localhost):
            SERVER_IP = ipv6_localhost
            return True
        elif self._check_address_for_response(ipv4_localhost):
            SERVER_IP = ipv4_localhost
            return True
        else:
            return self._check_address_for_response(LOCALHOST_ADDRESS)

    def _check_address_for_response(self, address):
        """Try to communicate with Motor-CAD with specific url, returns True if response received.

        Uses handshake method. Used to resolve localhost.
        """
        # This function is only called from _resolve_localhost so SERVER_IP will be localhost
        # address
        # If connecting to remote machine then SERVER_IP is deprecated - should use url class
        # parameter instead
        global SERVER_IP

        save_SERVER_IP = SERVER_IP

        try:
            SERVER_IP = address
            address_responds = self._wait_for_response(1)
        finally:
            # Reset global SERVER_IP to original
            # Calling function can set SERVER_IP depending on address_responds return value
            SERVER_IP = save_SERVER_IP

        return address_responds

    def __del__(self):
        """Close Motor-CAD when MotorCAD object leaves memory."""
        try:
            if self._close_motorcad_on_exit():
                self._quit()
        except Exception:
            # Don't raise exceptions during object or interpreter teardown.
            pass

        # Close the persistent requests session if the beta reuse-connection
        # feature was enabled. This releases the pooled TCP socket promptly
        # instead of waiting for garbage collection of the Session.
        try:
            session = getattr(self, "_session", None)
            if session:
                session.close()
        except Exception:
            pass

    def _close_motorcad_on_exit(self):
        """Check whether to close Motor-CAD when MotorCAD object __del__ is called."""
        if self._failed_local_startup:
            # Motor-CAD failed to start up, so don't try to close it.
            return False
        elif (
            (self.reuse_parallel_instances is False)
            and (self._open_new_instance is True)
            and (self._compatibility_mode is False)
        ):
            # Local Motor-CAD has been launched by Python
            if self.keep_instance_open:
                if "PYMOTORCAD_DOCS_BUILD" in environ:
                    # Building PyMotorCAD docs so don't keep open
                    return True
                else:
                    return False
            else:
                return True
                # keep the instance open if specified
        elif _HAS_PIM and pypim.is_configured():
            # Always try to close Ansys Lab instance
            return True
        else:
            return False

    # Close Motor-CAD if not asked to keep open
    def _launch_motorcad_local(self, port):
        """Launch local Motor-CAD instance."""
        if self._open_new_instance is True:
            if port != -1:
                self._port = int(port)

            self._open_motor_cad_local()

        else:  # (self._open_new_instance == False)
            if port != -1:
                self._port = int(port)

            else:  # port is not defined
                self._find_free_motor_cad()

    def _launch_motorcad_remote(self):
        """Launch Motor-CAD in Ansys Lab."""
        pim = pypim.connect()

        self.pim_instance = pim.create_instance(product_name="motorcad")
        self.pim_instance.wait_for_ready()
        # get ip and port for motorcad
        address = self.pim_instance.services["http"].uri

        ip = address.split(":")[0] + ":" + address.split(":")[1]
        set_server_ip(ip)

        self._port = address.split(":")[2]

        # Wait for Motor-CAD RPC server to start on remote machine - this might take a few minutes
        if self._wait_for_response(300) is False:
            raise MotorCADError("Failed to connect to Motor-CAD instance on: " + address)

    def _raise_if_allowed(self, error_message):
        if self.enable_exceptions is True:
            raise MotorCADError(error_message)

    def _get_url(self):
        """Get url for RPC communication."""
        if self._url != "":
            # Already have full url from launch params
            return self._url + "/jsonrpc"
        else:
            # Create url from server ip and port
            return SERVER_IP + ":" + str(self._port) + "/jsonrpc"

    def _resolve_motor_cad_exe(self):
        """Resolve the exe to launch, respecting manual override and full_headless."""
        if MOTORCAD_EXE_GLOBAL != "":
            if self._full_headless:
                warnings.warn(
                    "full_headless is ignored when the Motor-CAD executable is set manually.",
                    UserWarning,
                )
            return MOTORCAD_EXE_GLOBAL

        standard_exe = _find_motor_cad_exe()

        if self._full_headless:
            # On Linux, the batch file already points to MotorCAD_Console - use it directly
            if Path(standard_exe).name == "MotorCAD_Console.exe":
                return standard_exe
            console_exe = Path(standard_exe).parent.parent / "headless" / "MotorCAD_Console.exe"
            if not console_exe.exists():
                raise MotorCADError(
                    "MotorCAD_Console.exe was not found. full_headless requires "
                    "Motor-CAD 2027R1 or later."
                )
            return str(console_exe)

        return standard_exe

    def _open_motor_cad_local(self):
        def get_arg(arg):
            if platform.system() == "Windows":
                return "/" + arg
            else:
                return "--" + arg

        self.__MotorExe = self._resolve_motor_cad_exe()

        if self.__MotorExe == "":
            self._raise_if_allowed(
                "Failed to find instance of Motor-CAD to open."
                + str(self._port)
                + ", Url="
                + str(self._get_url())
            )

        motor_process = subprocess.Popen(
            [self.__MotorExe, get_arg("PORT=" + str(self._port)), get_arg("SCRIPTING")]
        )
        self._startup_process = motor_process
        started = False
        try:
            motor_util = psutil.Process(motor_process.pid)
            self._wait_for_server_to_start_local(motor_util)
            started = True
        except psutil.NoSuchProcess:
            try:
                exit_code = motor_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                raise MotorCADError("Motor-CAD failed to start. Failed to retrieve exit code.")

            # Error messages for Motor-CAD startup exit codes.
            startup_exit_code_errors = {
                1: "Motor-CAD licensing failed to initialise",
                2: "Motor-CAD failed to read the command line arguments",
                3: "Motor-CAD failed to get a license",
                4: "Motor-CAD failed during initialisation",
            }

            error_message = startup_exit_code_errors.get(int(exit_code))
            if error_message is None:
                error_message = "Motor-CAD failed to start up. Exit code: " + str(exit_code)
            raise MotorCADError(error_message)
        finally:
            if not started:
                self._cleanup_failed_local_startup()
                self._startup_process = None

    def _cleanup_failed_local_startup(self):
        """Stop the local process launched by an unsuccessful initialization."""
        process = self._startup_process
        if process is None:
            return

        self._failed_local_startup = True
        try:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired) as error:
            warnings.warn(
                f"Failed to clean up Motor-CAD process {process.pid} after startup failed: {error}",
                MotorCADWarning,
            )

    def _find_free_motor_cad(self):
        found_free_instance = False
        for proc in psutil.process_iter():
            try:
                # Use exe() on Linux to avoid 15-char truncation of comm field
                # Fall back to name() for compatibility
                if platform.system() == "Linux":
                    proc_name = str(Path(proc.exe()).name)
                else:
                    proc_name = proc.name()
            except (psutil.AccessDenied, psutil.NoSuchProcess):
                continue
            if any(motor_proc_name in proc_name for motor_proc_name in MOTORCAD_PROC_NAMES):
                port = _get_port_from_motorcad_process(proc)

                # If Motor-CAD has RPC server running
                if port != -1:
                    self._port = port
                    if self.reuse_parallel_instances is True:
                        try:
                            success = self._set_busy()
                            if success == 0:
                                found_free_instance = True
                                break
                        except Exception:
                            pass
                            # SetBusy failed because thread was already busy
                            # Means other python exe is trying to connect to this instance
                            # Happens when you try to launch multiple at same time
                    else:
                        # If we are not reusing instances then no need to check if busy
                        found_free_instance = True

        if found_free_instance is False:
            if (self.reuse_parallel_instances is True) or (self._compatibility_mode is True):
                # reset port to default otherwise it will try to use port set in the above for loop
                self._port = -1
                self._open_motor_cad_local()
            else:
                raise MotorCADError(
                    "Could not find a Motor-CAD instance to connect to."
                    + "\n Ensure that Motor-CAD RPC server is enabled."
                )

    def ensure_version_at_least(self, required_version):
        """Ensure if the Motor-CAD version is later or equal to required version."""
        if not self.check_version_at_least(required_version):
            raise MotorCADError(
                "This function requires Motor-CAD version: " + required_version + " or later"
            )

    def check_version_at_least(self, required_version):
        """Check if the Motor-CAD version is later or equal to required version."""
        if DONT_CHECK_MOTORCAD_VERSION:
            return True
        else:
            return version.parse(self.program_version) >= version.parse(required_version)

    def check_if_feature_exists(self, feature_name):
        """Check if the Motor-CAD feature is present.

        Useful for development versions where PyMotorCAD and Motor-CAD have circular
        dependencies for testing.
        Parameters
        ----------
        feature_name : str
            Name of the feature to check.
        """
        if self.check_version_at_least("2027.0"):
            return self.send_and_receive("CheckIfFeatureExists", [feature_name])
        else:
            # Version of Motor-CAD is definitely too old for this feature
            return False

    def ensure_feature_exists(self, feature_name: str):
        """Raise MotorCADError if the Motor-CAD feature is not present.

        Parameters
        ----------
        feature_name : str
            Name of the feature to check.
        """
        if not self.check_if_feature_exists(feature_name):
            raise MotorCADError(
                "This function requires a later version of Motor-CAD: " + feature_name
            )

    def _wait_for_server_to_start_local(self, process):
        number_of_tries = 0
        timeout = 300  # in seconds
        # Don't poll this too much
        pause_time = 0.5

        while pause_time * number_of_tries < timeout:
            port = _get_port_from_motorcad_process(process)

            if port != -1:
                self._port = port

                # Check port has active RPC connection
                if self._wait_for_response(1) is True:
                    break

            time.sleep(pause_time)
            number_of_tries = number_of_tries + 1
        else:
            raise MotorCADError("Failed to find Motor-CAD port.")

        self._wait_for_response(20)

    def send_and_receive(self, method, params=None, success_var=None):
        if params is None:
            params = []

        payload = {
            "method": method,
            "params": params,
            "jsonrpc": "2.0",
            "id": self._port,  # Can be any number not just linked to port
        }

        try:
            # Special case as there won't be a response
            if method == "Quit":
                log_if_enabled(f">>> {method} {payload}")
                self._post(self._get_url(), json=payload).json()
                return
            else:
                log_if_enabled(f">>> {method} {payload}")
                response = self._post(self._get_url(), json=payload).json()
                log_if_enabled(f"<<< {method} {response}")

        except Exception as e:
            # This can occur when an assert fails in Motor-CAD debug
            log_if_enabled(f"!!! {method} {type(e).__name__}: {e}")
            success = -1
            self._raise_if_allowed("RPC Communication failed: " + str(e))

        else:  # No exceptions in RPC communication
            if "error" in response:
                error_string = "RPC Communication Error: " + response["error"]["message"]

                if "Invalid params" in error_string:
                    try:
                        # common error - give a better error message
                        new_error_string = error_string.split("hint")
                        # Get last part
                        new_error_string = new_error_string[-1]

                        new_error_string = (
                            method
                            + ": One or more parameter types were invalid. HINT ["
                            + new_error_string
                        )
                        error_string = new_error_string
                    except Exception:
                        # use old error string if that failed
                        pass

                success = -99
                self._last_error_message = error_string

                self._raise_if_allowed(error_string)
                return

            else:
                success = response["result"]["success"]

            is_geometry_check = method in (
                "CheckIfGeometryIsValid",
                "CheckIfGeometryIsValidWithContext",
            )
            if is_geometry_check:
                # This doesn't have the normal success var
                success_value = 1
            else:
                success_value = _METHOD_SUCCESS

            # Post 2027R1 - When supported is False, the server skipped
            # the call because it is not available on the current Motor-CAD
            # platform (headless or Linux).
            if "supported" in response["result"] and response["result"]["supported"] is False:
                # functionScope enum: 0=ftUndefined, 1=ftAllPlatforms, 2=ftGuiOnly,
                # 3=ftWindowsOnly
                scope = response["result"]["functionscope"]
                if scope == 2:
                    scope_available = "This function is only available in Motor-CAD with a GUI."
                elif scope == 3:
                    scope_available = "This function is only available in Motor-CAD on Windows."
                else:
                    # Server should only set supported=False for the scopes above.
                    self._raise_if_allowed(
                        f"'{method}' returned supported=False with unexpected "
                        f"functionScope={scope!r}."
                    )
                    return
                warnings.warn(
                    f"'{method}' was skipped. {scope_available}",
                    MotorCADWarning,
                )
                # Server forces success=kSuccess when skipping the call.
                if success != success_value:
                    self._raise_if_allowed(
                        f"'{method}' was skipped but caused an unexpected failure."
                    )

            if success != success_value:
                # This is an error caused by bad user code
                # Exception is enabled by default
                # Can get error message (get_last_error_message) instead
                if response["result"]["errorMessage"] != "":
                    error_message = response["result"]["errorMessage"]
                else:
                    error_message = (
                        "An error occurred in Motor-CAD."  # put some generic error message
                    )

                self._last_error_message = error_message

                if is_geometry_check:
                    # An invalid geometry is a result to report, not a failure
                    warnings.warn(error_message, MotorCADWarning)
                else:
                    self._raise_if_allowed(error_message)

            # Warning message only exists in response from Motor-CAD version >= 24R1
            if "warningMessage" in response["result"]:
                warning_message = response["result"]["warningMessage"]
                if warning_message != "":
                    # Code in Motor-CAD wants to raise a warning in Python
                    warnings.warn(response["result"]["warningMessage"], MotorCADWarning)

            result_list = []

            if success_var is None:
                success_var = self.enable_success_variable

            if success_var is True:
                result_list.append(success)

            if len(response["result"]["output"]) > 0:
                if len(response["result"]["output"]) == 1:
                    result_list.append(response["result"]["output"][0])
                else:
                    result_list.extend(list(response["result"]["output"]))

            if len(result_list) > 1:
                return tuple(result_list)
            elif len(result_list) == 1:
                return result_list[0]

    def _wait_for_response(self, max_retries):
        method = "Handshake"

        delay = 1

        for _ in range(max_retries):
            try:
                response = self.send_and_receive(method, success_var=True)
                if response != "":
                    return True
            except Exception:
                time.sleep(delay)

        return False

    def _try_resolve_wait_for_response(self, max_retries):
        delay = 1

        for _ in range(max_retries):
            try:
                response = self._resolve_localhost()
                if response:
                    return True
            except Exception:
                time.sleep(delay)

        return False

    def _get_program_version(self):
        method = "GetVariable"
        params = ["program_version"]
        return self.send_and_receive(method, params, success_var=False)

    def get_process_id(self):
        method = "GetVariable"
        params = ["MotorCADprocessID"]
        return int(self.send_and_receive(method, params, success_var=False))

    def _set_busy(self):
        method = "SetBusy"
        return self.send_and_receive(method, success_var=True)

    def _set_free(self):
        method = "SetFree"
        return self.send_and_receive(method)

    def get_last_error_message(self):
        """Get the most recent error message.

        Returns
        -------
        error_message : str
            Most recent error message.
        """
        return self._last_error_message

    def _quit(self, max_wait=200):
        """Quit MotorCAD.

        Parameters
        ----------
        max_wait : int, optional
            Maximum number of seconds to wait for the Motor-CAD process to exit before force
            killing it (Note: This argument only has an effect on Linux). Default is 200.
        """
        if self.pim_instance is not None:
            self.pim_instance.delete()
            return None
        else:
            # local machine
            if not psutil.pid_exists(self.pid):
                # The process has already exited, so send_and_recieve will fail.
                # Possible that another MotorCAD object has already sent the Quit command,
                # or the user has closed Motor-CAD.
                warnings.warn("Motor-CAD process has already exited. Cannot send Quit command.")
                return None

            method = "Quit"
            result = self.send_and_receive(method)

            # Wait for the process to exit before returning from quit() and then kill the process
            # if it doesn't exit within max_wait seconds.
            # The Motor-CAD process becomes a zombie process if it doesn't exit before the Python
            # script exits.
            if (platform.system() == "Linux") and (self.pid != -1):
                # ping every second for up to max_wait seconds to force kill.
                for step in range(max_wait):
                    try:
                        proc = psutil.Process(self.pid)
                        proc.wait(timeout=1)
                        # Process exited correctly after waiting.
                        # If it didn't exceptions will be caught and the loop will continue to ping.
                        return result
                    except psutil.TimeoutExpired:
                        # Process still exists, so wait for next ping
                        continue
                    except psutil.AccessDenied:
                        return result
                    except psutil.NoSuchProcess:
                        # process exited correctly
                        return result

                # Process still exists after max_wait seconds, so force kill it.
                try:
                    proc = psutil.Process(self.pid)
                    proc.kill()
                    proc.wait()

                    warnings.warn("Motor-CAD process did not exit in time and was force killed.")
                except psutil.NoSuchProcess:
                    return result
            return result
