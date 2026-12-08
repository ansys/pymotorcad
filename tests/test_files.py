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

from os import path, remove

from RPC_Test_Common import get_dir_path


def test_load_from_file(mc_reset_to_default_on_teardown):
    # This has some differences to the default file so can test it's loaded correctly
    file_path = path.join(get_dir_path(), "test_files", "SaveLoadFiles.mot")
    mc_reset_to_default_on_teardown.set_variable("slot_number", 21)
    mc_reset_to_default_on_teardown.save_to_file(file_path)

    mc_reset_to_default_on_teardown.set_variable("slot_number", 9)
    # make sure slot number has definitely changed
    value = mc_reset_to_default_on_teardown.get_variable("slot_number")
    assert value == 9

    # go back to saved file
    mc_reset_to_default_on_teardown.load_from_file(file_path)

    # make sure slot number has definitely changed
    value = mc_reset_to_default_on_teardown.get_variable("slot_number")
    assert value == 21


def test_save_to_file(mc_reset_to_default_on_teardown):
    file_path = path.join(get_dir_path(), "test_files", "SaveLoadFiles.mot")

    if path.exists(file_path):
        remove(file_path)

    assert path.exists(file_path) is False

    mc_reset_to_default_on_teardown.save_to_file(file_path)

    assert path.exists(file_path) is True
