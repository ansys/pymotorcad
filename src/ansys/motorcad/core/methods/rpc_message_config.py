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

"""RPC methods for updating message config."""

from ansys.motorcad.core import MessageDisplayLevel
from ansys.motorcad.core.rpc_client_core import MotorCADWarning


class _RpcMessageConfig:
    def __init__(self, mc_connection):
        self._connection = mc_connection

    def enable_popups(self):
        """Enable the display of popups in Motor-CAD."""
        if not self._connection.check_if_feature_exists("motor_cad_messager"):
            raise MotorCADWarning(
                "Motor-CAD Messager is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "EnablePopups"
        return self._connection.send_and_receive(method)

    def disable_popups(self):
        """Disable the display of popups in Motor-CAD."""
        if not self._connection.check_if_feature_exists("motor_cad_messager"):
            raise MotorCADWarning(
                "Motor-CAD Messager is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "DisablePopups"
        return self._connection.send_and_receive(method)

    def get_popups_enabled(self):
        """Get whether popups are enabled in Motor-CAD.

        Returns
        -------
        bool
            Whether popups are enabled. If ``True``, popups are enabled. If ``False``,
            popups are disabled.
        """
        if not self._connection.check_if_feature_exists("motor_cad_messager"):
            raise MotorCADWarning(
                "Motor-CAD Messager is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "GetPopupsEnabled"
        return self._connection.send_and_receive(method)

    def set_popup_display_level(self, level):
        """Set the display level of popups in Motor-CAD.

        Parameters
        ----------
        level : ansys.motorcad.core.MessageDisplayLevel
            The display level for popups. Values, ``1`` = info, ``2`` = warning, ``3`` = error,
            ``4`` = query.
        """
        if not self._connection.check_if_feature_exists("motor_cad_messager"):
            raise MotorCADWarning(
                "Motor-CAD Messager is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "SetPopupDisplayLevel"
        params = [level]
        return self._connection.send_and_receive(method, params)

    def get_popup_display_level(self):
        """Get the display level of popups in Motor-CAD.

        Returns
        -------
        ansys.motorcad.core.MessageDisplayLevel
            The display level for popups. Values, ``1`` = info, ``2`` = warning, ``3`` = error,
            ``4`` = query.
        """
        if not self._connection.check_if_feature_exists("motor_cad_messager"):
            raise MotorCADWarning(
                "Motor-CAD Messager is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "GetPopupDisplayLevel"
        return MessageDisplayLevel(self._connection.send_and_receive(method))

    def set_console_log_level(self, level):
        """Set the console log level in Motor-CAD.

        Parameters
        ----------
        level : ansys.motorcad.core.MessageDisplayLevel
            The log level for the console. Values, ``1`` = info, ``2`` = warning, ``3`` = error,
            ``4`` = query.
        """
        if not self._connection.check_if_feature_exists("motor_cad_messager"):
            raise MotorCADWarning(
                "Motor-CAD Messager is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "SetConsoleLogLevel"
        params = [level]
        return self._connection.send_and_receive(method, params)

    def get_console_log_level(self):
        """Get the console log level in Motor-CAD.

        Returns
        -------
        ansys.motorcad.core.MessageDisplayLevel
            The log level for the console. Values, ``1`` = info, ``2`` = warning, ``3`` = error,
            ``4`` = query.
        """
        if not self._connection.check_if_feature_exists("motor_cad_messager"):
            raise MotorCADWarning(
                "Motor-CAD Messager is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "GetConsoleLogLevel"
        return MessageDisplayLevel(self._connection.send_and_receive(method))

    def enable_verbose_messages(self):
        """Enable the display of verbose messages in Motor-CAD."""
        if not self._connection.check_if_feature_exists("motor_cad_messager"):
            raise MotorCADWarning(
                "Motor-CAD Messager is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "EnableVerboseMessages"
        return self._connection.send_and_receive(method)

    def disable_verbose_messages(self):
        """Disable the display of verbose messages in Motor-CAD."""
        if not self._connection.check_if_feature_exists("motor_cad_messager"):
            raise MotorCADWarning(
                "Motor-CAD Messager is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "DisableVerboseMessages"
        return self._connection.send_and_receive(method)

    def get_verbose_messages_enabled(self):
        """Get whether verbose messages are enabled in Motor-CAD.

        Returns
        -------
        bool
            Whether verbose messages are enabled. If ``True``, verbose messages are enabled.
            If ``False``, verbose messages are disabled.
        """
        if not self._connection.check_if_feature_exists("motor_cad_messager"):
            raise MotorCADWarning(
                "Motor-CAD Messager is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "GetVerboseMessagesEnabled"
        return self._connection.send_and_receive(method)

    def enable_verbose_fea_messages(self):
        """Enable the display of verbose FEA messages in Motor-CAD."""
        if not self._connection.check_if_feature_exists("motor_cad_messager_fea"):
            raise MotorCADWarning(
                "Motor-CAD Messager FEA config is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "EnableVerboseFEAMessages"
        return self._connection.send_and_receive(method)

    def disable_verbose_fea_messages(self):
        """Disable the display of verbose FEA messages in Motor-CAD."""
        if not self._connection.check_if_feature_exists("motor_cad_messager_fea"):
            raise MotorCADWarning(
                "Motor-CAD Messager FEA config is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "DisableVerboseFEAMessages"
        return self._connection.send_and_receive(method)

    def get_verbose_fea_messages_enabled(self):
        """Get whether verbose FEA messages are enabled in Motor-CAD.

        Returns
        -------
        bool
            Whether verbose FEA messages are enabled. If ``True``, verbose FEA messages are
            enabled. If ``False``, verbose FEA messages are disabled.
        """
        if not self._connection.check_if_feature_exists("motor_cad_messager_fea"):
            raise MotorCADWarning(
                "Motor-CAD Messager FEA config is not available in this version of Motor-CAD."
                " It is available with Motor-CAD 2027.0 or later."
            )
        method = "GetVerboseFEAMessagesEnabled"
        return self._connection.send_and_receive(method)
