# Copyright (C) 2022 - 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: MIT
#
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

"""
Round Rotor Lamination and Magnet Corners
=========================================
This script applies the adaptive templates functionality to modify IPM rotor lamination and magnet
regions from having sharp corners to round corners.
"""

# %%
# .. note::
#    This adaptive templates example uses the geometry tree functionality introduced in Motor-CAD
#    v2026R1. The example is compatible with Motor-CAD v2026R1 and later.

# %%
# With Motor-CAD standard template geometry, we can define corner rounding for Rotor Lamination and
# Magnet regions, however the same radius is used for all magnet corners, and the same radius is
# used for all rotor lamination corners.
#
# With the Motor-CAD Adaptive Templates functionality, we can use the ``Region.round_corners``
# method to separately round regions. For example, for an IPM motor, we can define a one corner
# radius for layer 1 magnets, and a different corner radius for layer 2 magnets.
#
# This Adaptive Templates script sets up corner rounding for the e10 Motor-CAD template file,
# defining separate corner radii for magnets in layers 1 and 2, and separate corner radii for the
# rotor lamination pocket regions for the two magnet layers.

# %%
# .. image:: ../../images/adaptive_templates/IPM_rounded_3.png
#     :width: 600pt

# %%
# This script is designed to be run from Motor-CAD template "e10". If no Motor-CAD file is open, the
# e10 template will be loaded.
#
# This script uses the following adaptive parameters:
#
# * L1 Rotor Lam Corner Radius (0.9 mm)
#
# * L1 Magnet Corner Radius (1.5 mm)
#
# * L2 Rotor Lam Corner Radius (0.5 mm)
#
# * L2 Magnet Corner Radius (1 mm)
#
# If these parameters are not already set up in the Motor-CAD file, the parameters will be
# automatically set, with the default values shown in brackets. For a model with more than two
# layers of magnets, additional adaptive parameters would be required to control the corner rounding
# for the additional layers.

# %%
# Perform required imports
# ------------------------
# Import ``pymotorcad`` to access Motor-CAD.
# Import ``deepcopy`` to define the adaptive template geometry.
# Import ``os``, ``shutil``, ``sys``, and ``tempfile``
# to open and save a temporary .mot file if none is open.

# sphinx_gallery_thumbnail_path = 'images/adaptive_templates/IPM_rounded.png'
import os
import shutil
import sys
import tempfile

import ansys.motorcad.core as pymotorcad
from ansys.motorcad.core.geometry import RegionType
from ansys.motorcad.core.geometry_drawing import draw_objects

# %%
# Connect to Motor-CAD
# --------------------
# If this script is loaded into the Adaptive Templates file in Motor-CAD, the current Motor-CAD
# instance is used.
#
# If the script is run externally, these actions occur: a new Motor-CAD instance is opened, the e10
# IPM motor template is loaded, the default **Corner Rounding (Rotor Lamination)** and
# **Corner Rounding (Magnets)** is set to **None (default)** and the file is saved to a temporary
# folder. To keep a new Motor-CAD instance open after executing the script, use the
# ``MotorCAD(keep_instance_open=True)`` option when opening the new instance. Alternatively, use the
# ``MotorCAD()`` method, which closes the Motor-CAD instance after the script is executed.
if pymotorcad.is_running_in_internal_scripting():
    # Use existing Motor-CAD instance if possible
    mc = pymotorcad.MotorCAD(open_new_instance=False)
else:
    mc = pymotorcad.MotorCAD(keep_instance_open=True)
    # Disable popup messages
    if mc.connection.check_if_feature_exists("motor_cad_messager"):
        mc.messageconfig.disable_popups()
    else:
        mc.set_variable("MessageDisplayState", 2)
    mc.set_visible(True)
    mc.load_template("e10")
    mc.set_variable("CornerRounding_Rotor", 0)
    mc.set_variable("CornerRounding_Magnets", 0)

    # Open relevant file
    working_folder = os.path.join(tempfile.gettempdir(), "adaptive_library")
    try:
        shutil.rmtree(working_folder)
    except:
        pass
    os.mkdir(working_folder)
    mot_name = "e10_IPM_Round_Rotor_Lam_and_Magnets"
    mc.save_to_file(working_folder + "/" + mot_name + ".mot")

# Reset geometry to default
mc.reset_adaptive_geometry()

# %%
# Define required functions
# -------------------------
# This example works by modifying the geometry tree. By default, both magnet and rotor pocket
# regions are children of the rotor lamination region (unless the rotor pocket completely surrounds
# the magnet). In this example, the geometry tree if modified so that the magnet regions are
# children of the rotor pocket regions. This simplifies the process of rounding the corners of
# regions in Motor-CAD.

# Define a function to make the rotor pocket regions parent of the magnet regions in the geometry
# tree.
#
# Get the magnet and the rotor pocket regions from the geometry tree based on the ``RegionType``,
# then identify which magnet regions sit in each rotor pocket by trying to unite the regions. If
# a magnet is in contact with the rotor pocket, then they can be successfully united.
#
# Replace the rotor pocket region entities with those of the united rotor pocket and magnet region,
# which is the region that is cut out of the rotor lamination.
#
# Set each magnet region's parent to the rotor pocket region.
#
# If the regions do not touch, then the magnet does not sit in this rotor pocket. Continue on to the
# next iteration of the magnet loop. Raise any other errors that may occur when trying to unite the
# regions.


def make_pockets_parents_of_magnet_regions(geometry_tree, mc_i):
    """Make pockets parents of magnet regions.

    Parameters
    ----------
    geometry_tree : ansys.motorcad.core.geometry.geometry_tree object

    mc_i : ansys.motorcad.core.MotorCAD object"""
    magnet_regions = geometry_tree.get_regions_of_type(region_type=RegionType.magnet)
    pocket_regions = geometry_tree.get_regions_of_type(region_type=RegionType.rotor_pocket)

    for pocket_region in pocket_regions:
        for magnet_region in magnet_regions:
            # Try to unite the rotor pocket and magnet regions
            try:
                united_region = mc.unite_regions(pocket_region, [magnet_region])

                # Unite the pocket and magnet to form full cut-out region by replacing the pocket's
                # entities with those of the united region.
                pocket_region.replace(united_region)

                # Set magnet region's parent to the rotor pocket region
                # print(f"Make {pocket.name} parent of {magnet.name}.")
                magnet_region.parent = pocket_region

            except pymotorcad.MotorCADError as e:
                if "regions do not touch" in str(e):
                    pass
                else:
                    raise e


# %%
# Define a function to return the magnet regions that are children of a rotor pocket region.
def child_magnet_regions(rotor_pocket_region):
    """Return magnet regions that are child regions of a rotor pocket region.

    Parameters
    ----------
    rotor_pocket_region : ansys.motorcad.core.geometry.geometry_tree object

    Returns
    -------
    list of ansys.motorcad.core.geometry.geometry_tree object
    """
    child_magnet_regions = []
    # identify the magnet regions that sit in this rotor pocket
    for child in rotor_pocket_region.children:
        if child.region_type == RegionType.magnet:
            child_magnet_regions.append(child)
    return child_magnet_regions


# %%
# Get required parameters and objects
# -----------------------------------
# From Motor-CAD, get the adaptive parameters and their values.
#
# Use the ``set_adaptive_parameter_default`` method to set the required
# ``L1 Rotor Lam Corner Radius``, ``L1 Magnet Corner Radius``, ``L2 Rotor Lam Corner Radius`` and
# ``L2 Magnet Corner Radius`` parameters if undefined.

mc.set_adaptive_parameter_default("L1 Rotor Lam Corner Radius", 0.9)
mc.set_adaptive_parameter_default("L1 Magnet Corner Radius", 1.5)
mc.set_adaptive_parameter_default("L2 Rotor Lam Corner Radius", 0.5)
mc.set_adaptive_parameter_default("L2 Magnet Corner Radius", 1)


# %%
# Get the corner radius adaptive parameter values.
L1_rotor_lam_corner_radius = mc.get_adaptive_parameter_value("L1 Rotor Lam Corner Radius")
L1_magnet_corner_radius = mc.get_adaptive_parameter_value("L1 Magnet Corner Radius")
L2_rotor_lam_corner_radius = mc.get_adaptive_parameter_value("L2 Rotor Lam Corner Radius")
L2_magnet_corner_radius = mc.get_adaptive_parameter_value("L2 Magnet Corner Radius")

# %%
# Get the standard template geometry tree. This can be used to get the magnet regions with
# corners to be rounded. Rotor pocket regions that correspond to the magnets will be
# obtained from the tree. The regions can be drawn for debugging if required.

gt = mc.get_geometry_tree()

# %%
# Use the ``make_pockets_parents_of_magnet_regions`` function to make the rotor pocket regions
# parents of the magnet regions, then get the rotor pocket regions from the geometry tree.
make_pockets_parents_of_magnet_regions(gt, mc)
rotor_pockets = gt.get_regions_of_type(RegionType.rotor_pocket)

# %%
# Create the Adaptive Templates geometry
# --------------------------------------
# Loop through the rotor pocket regions and round the corners of regions using the ``round_corners``
# Region method. Check the magnet region name to determine which rotor lamination corner radius to
# use. Identify the magnet regions that are children of the rotor pockets using the
# ``child_magnet_regions`` function and round the corners.
for pocket in rotor_pockets:
    magnets = child_magnet_regions(pocket)
    if "L1" in magnets[0].name:
        lam_radius = L1_rotor_lam_corner_radius
        mag_radius = L1_magnet_corner_radius
    else:
        lam_radius = L2_rotor_lam_corner_radius
        mag_radius = L2_magnet_corner_radius

    # round the rotor pocket region
    pocket.round_corners(pocket.points, lam_radius)

    # round the magnet regions
    for magnet in magnets:
        magnet.round_corners(magnet.points, mag_radius)

# %%
# Set the updated geometry tree in Motor-CAD.
mc.set_geometry_tree(gt)

# %%
# Draw the modified rotor geometry.
to_draw = [gt["Rotor"], gt["Shaft"]]
to_draw.extend(gt["Rotor"].children)
for pocket in rotor_pockets:
    to_draw.extend(pocket.children)
draw_objects(to_draw, axes=False)

# %%
# Load in Adaptive Templates script if required
# ---------------------------------------------
# When this script is run externally, the script executes the following:
#
# * Set **Geometry type** to **Adaptive**.
#
# * Load the script into the **Adaptive Templates** tab.
#
# * Go to the **Geometry -> Radial** tab to run the Adaptive Templates script and display the new
#   geometry.

# %%
# .. note::
#    When running in a Jupyter Notebook, you must provide the path for the Adaptive Templates script
#    (PY file) instead of ``sys.argv[0]`` when using the ``load_adaptive_script()`` method.
if not pymotorcad.is_running_in_internal_scripting():
    mc.set_variable("GeometryTemplateType", 1)
    mc.load_adaptive_script(sys.argv[0])
    mc.display_screen("Geometry;Radial")
