# Copyright (C) 2022 - 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: MIT

from unittest.mock import Mock

import pytest

import conftest


@pytest.mark.parametrize("fixture_name", ["mc", "mc_fea_old", "mc_headless"])
@pytest.mark.parametrize("failure", ["none", "configuration", "reset"])
def test_motorcad_fixture_registers_cleanup(monkeypatch, fixture_name, failure):
    instance = Mock()
    instance.connection.check_if_feature_exists.return_value = True
    request = Mock()
    parent = Mock()
    parent.connection.check_version_at_least.return_value = True
    monkeypatch.setattr(conftest, "MotorCAD", Mock(return_value=instance))

    def reset(model):
        request.addfinalizer.assert_called_once_with(instance.quit)
        if failure == "reset":
            raise RuntimeError("reset failed")

    monkeypatch.setattr(conftest, "reset_to_default_file", reset)

    if failure == "configuration":
        if fixture_name == "mc_headless":
            pytest.skip("The headless fixture has no configuration step")
        instance.messageconfig.disable_popups.side_effect = RuntimeError("configuration failed")

    fixture = getattr(conftest, fixture_name).__wrapped__
    args = (parent, request) if fixture_name == "mc_headless" else (request,)
    if failure == "none":
        assert fixture(*args) is instance
    else:
        with pytest.raises(RuntimeError, match=failure):
            fixture(*args)

    request.addfinalizer.assert_called_once_with(instance.quit)
    instance.quit.assert_not_called()
    request.addfinalizer.call_args.args[0]()
    instance.quit.assert_called_once_with()


@pytest.mark.parametrize("fixture_name", ["mc", "mc_fea_old", "mc_headless"])
def test_motorcad_fixture_does_not_register_cleanup_if_construction_fails(
    monkeypatch, fixture_name
):
    monkeypatch.setattr(conftest, "MotorCAD", Mock(side_effect=RuntimeError("construction failed")))
    request = Mock()
    parent = Mock()
    parent.connection.check_version_at_least.return_value = True
    fixture = getattr(conftest, fixture_name).__wrapped__
    args = (parent, request) if fixture_name == "mc_headless" else (request,)

    with pytest.raises(RuntimeError, match="construction failed"):
        fixture(*args)
    request.addfinalizer.assert_not_called()
