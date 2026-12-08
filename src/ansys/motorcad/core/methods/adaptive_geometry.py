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

"""Methods for adaptive geometry."""

from warnings import warn

from ansys.motorcad.core.geometry import (
    COMPONENTOWNER_GEOMETRYENGINE,
    MagnetisationDirection,
    Region,
    RegionMagnet,
    RegionType,
)
from ansys.motorcad.core.geometry_tree import GeometryTree
from ansys.motorcad.core.rpc_client_core import (
    MotorCADError,
    MotorCADWarning,
    is_running_in_internal_scripting,
)


class _RpcMethodsAdaptiveGeometry:
    def __init__(self, mc_connection):
        self.connection = mc_connection

    def set_adaptive_parameter_value(self, name, value):
        """Set adaptive parameter, if parameter does not exist then add it.

        Parameters
        ----------
        name : string
            name of parameter.
        value : float
            value of parameter.
        """
        self.connection.ensure_version_at_least("2024.0")
        method = "SetAdaptiveParameterValue"
        params = [name, value]
        return self.connection.send_and_receive(method, params)

    def get_adaptive_parameter_value(self, name):
        """Get adaptive parameter.

        Parameters
        ----------
        name : string
            name of parameter.

        Returns
        -------
        float
            value of parameter.
        """
        self.connection.ensure_version_at_least("2024.0")
        method = "GetAdaptiveParameterValue"
        params = [name]
        return self.connection.send_and_receive(method, params)

    def set_adaptive_parameter_default(self, name, value):
        """Set default value for an adaptive parameter, if the parameter does not already exist.

        Parameters
        ----------
        name : string
            name of parameter.
        value : float
            value of parameter.
        """
        self.connection.ensure_version_at_least("2024.0")
        try:
            self.get_adaptive_parameter_value(name)
        except MotorCADError:
            self.set_adaptive_parameter_value(name, value)

    def get_region(self, name, get_linked=False):
        """Get Motor-CAD geometry region.

        Parameters
        ----------
        name : string
            name of region.
        get_linked : boolean
            if linked regions should also be returned

        Returns
        -------
        ansys.motorcad.core.geometry.Region or ansys.motorcad.core.geometry.RegionMagnet
            Motor-CAD region object.

        """
        self.connection.ensure_version_at_least("2024.0")
        method = "GetRegion"
        params = [name]
        raw_region = self.connection.send_and_receive(method, params)

        region = Region._from_json(raw_region, motorcad_instance=self)
        if get_linked:
            self.connection.ensure_version_at_least("2026.0")
            for linked_region in raw_region["linked_regions"]:
                region.linked_regions.append(self.get_region(linked_region, get_linked=False))
        return region

    def get_region_dxf(self, name):
        """Get Motor-CAD dxf geometry region.

        Parameters
        ----------
        name : string
            Name of the region.

        Returns
        -------
        ansys.motorcad.core.geometry.Region or ansys.motorcad.core.geometry.RegionMagnet
            Motor-CAD region object.

        """
        self.connection.ensure_version_at_least("2024.2.0")
        method = "GetRegion_DXF"
        params = [name]
        raw_region = self.connection.send_and_receive(method, params)

        region = Region._from_json(raw_region)
        region.motorcad_instance = self

        return region

    def set_region(self, region):
        """Set Motor-CAD geometry region.

        Parameters
        ----------
        region : ansys.motorcad.core.geometry.Region
            Motor-CAD region object.
        """
        self.connection.ensure_version_at_least("2024.0")

        if isinstance(region, RegionMagnet):
            if (region._br_multiplier != 0.0) or (region._magnet_angle != 0.0):
                # User has changed magnet properties that do not exist in older Motor-CAD API
                if not self.connection.check_version_at_least("2024.2"):
                    warn("Setting magnet properties is only available in Motor-CAD 2024R2 or later")

        if region.mesh_length != 0:
            if not self.connection.check_version_at_least("2025"):
                warn("Setting region mesh length is only available in Motor-CAD 2025R1 or later")

        raw_region = region._to_json()

        method = "SetRegion"
        params = [raw_region]
        return self.connection.send_and_receive(method, params)

    def set_region_dxf(self, region):
        """Set Motor-CAD dxf geometry region.

        Parameters
        ----------
        region : ansys.motorcad.core.geometry.Region
            Motor-CAD region object.
        """
        self.connection.check_if_feature_exists("set_region_dxf")

        raw_region = region._to_json()

        method = "SetRegion_DXF"
        params = [raw_region]
        return self.connection.send_and_receive(method, params)

    def check_collisions(self, region, regions_to_check):
        """Check region does not collide with other geometry regions.

        Parameters
        ----------
        region : ansys.motorcad.core.geometry.Region
            Motor-CAD region object.

        regions_to_check : list of ansys.motorcad.core.geometry.Region
            list of Motor-CAD region object
        """
        self.connection.ensure_version_at_least("2024.0")
        raw_region = region._to_json()
        raw_regions = [region_to_check._to_json() for region_to_check in regions_to_check]

        method = "Check_Collisions"
        params = [raw_region, raw_regions]

        raw_collision_regions = self.connection.send_and_receive(method, params)

        collision_regions = []

        for raw_collision_region in raw_collision_regions:
            collision_region = Region._from_json(raw_collision_region, motorcad_instance=self)
            collision_regions.append(collision_region)

        return collision_regions

    def save_adaptive_script(self, filepath):
        """Save adaptive templates script from Motor-CAD to file.

        Parameters
        ----------
        filepath : string
            full file path of script
        """
        self.connection.ensure_version_at_least("2024.0")
        method = "SaveAdaptiveScript"
        params = [filepath]
        return self.connection.send_and_receive(method, params)

    def load_adaptive_script(self, filepath):
        """Load adaptive templates script file to Motor-CAD.

        Parameters
        ----------
        filepath : string or pathlib.Path
            full file path of script
        """
        self.connection.ensure_version_at_least("2024.0")
        method = "LoadAdaptiveScript"
        params = [str(filepath)]
        return self.connection.send_and_receive(method, params)

    def unite_regions(self, region, regions):
        """Unite region with two or more other regions.

        Parameters
        ----------
        region : ansys.motorcad.core.geometry.Region
            Motor-CAD region object

        regions : list of ansys.motorcad.core.geometry.Region
            Motor-CAD region objects to united with region

        Returns
        -------
        ansys.motorcad.core.geometry.Region
            United Motor-CAD region object.
        """
        self.connection.ensure_version_at_least("2024.0")

        raw_region = region._to_json()
        raw_regions = [region_internal._to_json() for region_internal in regions]

        method = "UniteRegions"
        params = [raw_region, raw_regions]
        united_raw = self.connection.send_and_receive(method, params)

        region = Region._from_json(united_raw, motorcad_instance=self)

        return region

    def delete_region(self, region, remove_children=False):
        """Delete region from Motor-CAD geometry engine.

        Parameters
        ----------
        region : ansys.motorcad.core.geometry.Region
            Motor-CAD region object

        remove_children : boolean
            Whether to remove regions children
        """
        self.connection.ensure_version_at_least("2024.0")

        raw_region = region._to_json()

        method = "DeleteRegion"
        params = [raw_region, remove_children]
        self.connection.send_and_receive(method, params)

    def subtract_region(self, region, region_subtract):
        """Subtract Motor-CAD region (region_subtract) from another Motor-CAD region (region).

        Parameters
        ----------
        region : ansys.motorcad.core.geometry.Region
            Motor-CAD region object

        region_subtract : ansys.motorcad.core.geometry.Region
            Motor-CAD region object

        Returns
        -------
        list of ansys.motorcad.core.geometry.Region
            Motor-CAD region objects
        """
        self.connection.ensure_version_at_least("2024.0")

        raw_region = region._to_json()
        raw_region_subtract = region_subtract._to_json()

        method = "SubtractRegion"
        params = [raw_region, raw_region_subtract]
        subtracted_raw_regions = self.connection.send_and_receive(method, params)

        regions = []
        for subtracted_raw in subtracted_raw_regions:
            returned_region = Region._from_json(subtracted_raw, motorcad_instance=self)
            regions.append(returned_region)

        return regions

    def offset_region(self, region, offset):
        """Offset Motor-CAD region to increase or decrease region size.

        Parameters
        ----------
        region : ansys.motorcad.core.geometry.Region
            Motor-CAD region object

        offset : float
            Distance to offset by. Positive will increase region size.

        Returns
        -------
        list of ansys.motorcad.core.geometry.Region
            Motor-CAD region objects. Offset region,
            and any additional regions generated by the offset.
        """
        if not self.connection.check_if_feature_exists("offset_region"):
            raise MotorCADWarning(
                "offset_region is not available in Motor-CAD version '"
                + self.connection.program_version
                + "'. Please update to the latest Motor-CAD release."
            )

        raw_region = region._to_json()

        method = "OffsetRegion"
        params = [raw_region, offset]
        offset_raw_regions = self.connection.send_and_receive(method, params)

        regions = []
        for offset_raw in offset_raw_regions:
            returned_region = Region._from_json(offset_raw, motorcad_instance=self)
            regions.append(returned_region)

        return regions

    def reset_adaptive_geometry(self):
        """Reset geometry to default."""
        method = "ResetGeometry"
        # No need to do this if running internally
        if not is_running_in_internal_scripting():
            return self.connection.send_and_receive(method)

    def get_geometry_tree(self):
        """Fetch a GeometryTree object containing all the defining geometry of the loaded motor.

        Returns
        -------
        ansys.motorcad.core.geometry_tree.GeometryTree
            Motor-CAD geometry tree
        """
        self.connection.ensure_version_at_least("2026.0")
        method = "GetGeometryTree"
        json = self.connection.send_and_receive(method)
        return GeometryTree._from_json(json, self)

    def set_geometry_tree(self, tree: GeometryTree):
        """Use a GeometryTree object to set the defining geometry of the loaded motor."""
        self.connection.ensure_version_at_least("2026.0")
        params = [tree._to_json()]
        method = "SetGeometryTree"
        return self.connection.send_and_receive(method, params)

    def get_geometry_tree_dxf(self):
        """Fetch a GeometryTree object containing all the defining DXF geometry of the loaded motor.

        Returns
        -------
        ansys.motorcad.core.geometry_tree.GeometryTree
            Motor-CAD DXF geometry tree
        """
        self.connection.check_if_feature_exists("get_geometry_tree_dxf")
        method = "GetGeometryTree_DXF"
        json = self.connection.send_and_receive(method)
        return GeometryTree._from_json(json, self)

    def set_geometry_tree_dxf(self, tree: GeometryTree):
        """Use a GeometryTree object to set the defining DXF geometry of the loaded motor.

        Parameters
        ----------
        tree : ansys.motorcad.core.geometry_tree.GeometryTree
             GeometryTree object containing the DXF geometry to set in Motor-CAD.
        """
        self.connection.check_if_feature_exists("set_geometry_tree_dxf")
        params = [tree._to_json()]
        method = "SetGeometryTree_DXF"
        return self.connection.send_and_receive(method, params)

    def get_maxwell_udm_geometry_json(self):
        """Fetch a dict defining Maxwell UDM geometry."""
        self.connection.ensure_version_at_least("2026.0")
        method = "GetGeometryTree_Maxwell_UDM"
        return self.connection.send_and_receive(method)

    def split_region_about_entity(self, targetRegion, entity):
        """Split a region about a given entity.

        Parameters
        ----------
        targetRegion : ansys.motorcad.core.geometry.Region
            Motor-CAD region object to split

        entity : ansys.motorcad.core.geometry.Entity
            Motor-CAD entity object about which to split targetRegion

        Returns
        -------
        list of ansys.motorcad.core.geometry.Region
            Split Motor-CAD region objects
        """
        method = "SplitRegionAboutEntity"
        params = [targetRegion._to_json(), entity._to_json()]
        split_raw_regions = self.connection.send_and_receive(method, params)

        if len(split_raw_regions) == 0:
            raise MotorCADError(f"Failed to split region '{targetRegion.name}' about entity.")

        regions = []
        for split_raw in split_raw_regions:
            returned_region = Region._from_json(split_raw, motorcad_instance=self)
            regions.append(returned_region)

        return regions

    def check_region_inside_region(self, region_a, region_b, include_entity_overlap):
        """Check if one Motor-CAD region is inside another.

        Parameters
        ----------
        region_a : ansys.motorcad.core.geometry.Region
            Motor-CAD region object.

        region_b : ansys.motorcad.core.geometry.Region
            Motor-CAD region object.

        include_entity_overlap : boolean
            Whether to consider regions that overlap to be inside each other. If False, then
            only regions that are fully contained will be considered inside.

        Returns
        -------
        boolean
            True if region_A is inside region_B, False otherwise.
        """
        self.connection.check_if_feature_exists("check_region_inside_region")
        method = "CheckRegionInsideRegion"
        params = [region_a._to_json(), region_b._to_json(), include_entity_overlap]
        is_inside = self.connection.send_and_receive(method, params)

        return is_inside

    def edit_region(
        self,
        region_name,
        material=None,
        colour=None,
        mesh_length=None,
        region_type=None,
        lamination_type=None,
    ):
        """Edit a region by providing a set of optional parameters."""
        if self.connection.check_if_feature_exists("edit_region_improved"):
            method = "EditRegion"

            parameter_dict = {
                key: value
                for key, value in {
                    "material": material,
                    "mesh_length": mesh_length,
                    "region_type": (
                        region_type.value if isinstance(region_type, RegionType) else region_type
                    ),
                    "lamination_type": lamination_type,
                }.items()
                if value is not None
            }

            # Special handling for material parameter to set material component type
            # This is required as the API cannot assume the material type from the
            # user provided material name
            if material is not None:
                parameter_dict["material_weight_component_type"] = COMPONENTOWNER_GEOMETRYENGINE
                # Unable to assume material type from user material name, set to default of "Any"
                parameter_dict["material_weight_material_type"] = "Any"

            # Colour requires a composite JSON object
            if colour is not None:
                parameter_dict["colour"] = {"r": colour[0], "g": colour[1], "b": colour[2]}

            params = [region_name, parameter_dict]
            return self.connection.send_and_receive(method, params)
        else:
            raise MotorCADWarning(
                "edit_region is not available in Motor-CAD version '"
                + self.connection.program_version
                + "'. Please update to the latest Motor-CAD release."
            )

    def edit_region_magnet(
        self,
        region_name,
        material=None,
        colour=None,
        mesh_length=None,
        br_multiplier=None,
        magnet_angle=None,
        magnet_polarity=None,
        magnetisation_direction=None,
    ):
        """Edit a magnet region by providing a set of optional parameters.

        Parameters
        ----------
        region_name : str
            Name of the magnet region to edit.
        material : str, optional
            Material name.
        colour : tuple, optional
            RGB colour tuple.
        mesh_length : float, optional
            Mesh length.
        br_multiplier : float, optional
            Br multiplier applied to the magnet.
        magnet_angle : float, optional
            Angle of the magnet in degrees.
        magnet_polarity : str, optional
            Polarity of the magnet, e.g. ``"N"`` or ``"S"``.
        magnetisation_direction : MagnetisationDirection, optional
            Magnetisation direction of the magnet.
        """
        if self.connection.check_if_feature_exists("edit_region_improved"):
            method = "EditRegion"

            parameter_dict = {
                key: value
                for key, value in {
                    "material": material,
                    "mesh_length": mesh_length,
                    "magnet_magfactor": br_multiplier,
                    "magnet_angle": magnet_angle,
                    "magnet_polarity": magnet_polarity,
                    "magnetisation_direction": (
                        magnetisation_direction.value
                        if isinstance(magnetisation_direction, MagnetisationDirection)
                        else magnetisation_direction
                    ),
                }.items()
                if value is not None
            }

            if material is not None:
                parameter_dict["material_weight_component_type"] = COMPONENTOWNER_GEOMETRYENGINE
                # Unable to assume material type from user material name, set to default of "Any"
                parameter_dict["material_weight_material_type"] = "Any"

            # Colour requires a composite JSON object
            if colour is not None:
                parameter_dict["colour"] = {"r": colour[0], "g": colour[1], "b": colour[2]}

            # enforce region to become a magnet region
            parameter_dict["region_type"] = RegionType.magnet.value

            params = [region_name, parameter_dict]
            return self.connection.send_and_receive(method, params)
        else:
            raise MotorCADWarning(
                "edit_region_magnet is not available in Motor-CAD version '"
                + self.connection.program_version
                + "'. Please update to the latest Motor-CAD release."
            )
