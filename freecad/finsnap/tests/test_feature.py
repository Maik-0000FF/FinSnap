# SPDX-FileCopyrightText: 2026 Maik-0000FF
# SPDX-License-Identifier: GPL-3.0-or-later

"""The parametric object and the 3MF export, without the GUI.

Run in FreeCAD, with this checkout installed as an addon (see CONTRIBUTING.md):
    freecad --console freecad/finsnap/tests/test_feature.py
"""

import dataclasses
import os
import reprlib
import sys
import tempfile
# Audited: Parses package.xml and files the tests wrote.
import xml.etree.ElementTree as ET  # nosec B405
import zipfile

import FreeCAD as App
import Part
from freecad.finsnap.tests.support import (BEYOND_FLOAT, STANDARD_THICKNESS, expect, lower_left_face, run, slot_on_end,
                                           split_cylinder, tilted_cube)
from freecad.finsnap import defaults as d
from freecad.finsnap import (analysis, check, export_3mf, export_step, face_frame, feature, geometry, orient, overhang,
                             quick_stands, stability, tine_rows)
from freecad.finsnap import limits, presets
from freecad.finsnap.params import PARAMETER_INT_MAX, PARAMETER_INT_MIN, FinParams, ParamError
from freecad.finsnap.paths import PACKAGE_XML
from freecad.finsnap.shapes import KEPT, bounds, global_placement, global_shape, moved, outermost

V = App.Vector
# The version as package.xml states it, read independently of the workbench.
# Audited: package.xml of this repository.
PACKAGE_ROOT = ET.parse(PACKAGE_XML).getroot()  # nosec B314
PACKAGE_VERSION = PACKAGE_ROOT.findtext("{https://wiki.freecad.org/Package_Metadata}version")
BOX = (40.0, 20.0, 20.0)
SHARED_PIERS = 4  # a slab on two piers: each pier this fraction of its length wide, the slab of its height thick
WIDER_ANGLE = 1.0  # degrees past the tipping angle a part stands at, so it is at risk of tipping
TIPPED_ANGLE = -5.0  # degrees, the tipping angle of a part that tips
# Beads tried past the bridges kept for a part, this much wider each (mm).
BEADS_PAST_KEPT = 3
BEAD_STEP = 0.01
XY_PLANE = 3  # index in the origin features of a Body
FIN_SHIFT = 1.5  # how far a fin is moved along the face by hand, in mm
MANY_FIN_WIDTHS = 3  # far enough to run a fin into its neighbour
XZ_PLANE = 4  # index in the origin features of a Body
# A T standing on its stem, in sketch coordinates: stem 10 wide and 20 high,
# arms reaching 10 to each side.
T_PROFILE = [V(10, 0, 0), V(20, 0, 0), V(20, 20, 0), V(30, 20, 0), V(30, 30, 0), V(0, 30, 0),
             V(0, 20, 0), V(10, 20, 0)]
T_DEPTH = 10.0
# Flatter than the overhang limit: the stem of the T overhangs too, and of a
# box stood on an edge one face overhangs.
FLAT_TILT = 30.0
TAPER_SQUARE = 20.0
TAPER_HEIGHT = 15.0
TAPER_ANGLE = -20.0  # negative: the Pad widens
SHORT_TINE_GAP = 0.2  # tines shorter than TINE_MIN_LENGTH_BEADS beads
# A block with a pocket offset around an ellipse (major and minor radius).
BLOCK = (30.0, 20.0, 10.0)
POCKET_ELLIPSE = (8.0, 4.0)
POCKET_OFFSET = 1.5
POCKET_DEPTH = 4.0
STEP_VOLUME_TOLERANCE = 1e-3  # mm3, what reading the file back may differ by
TUBE_RADIUS = 10.0
TUBE_BORE = 6.0
HOLE_RADIUS = 2.0     # a hole through the tilted cube, moved sideways to keep its measures
HOLE_LENGTH = 200.0
HOLE_SHIFT = 3.0
DRAG_STEPS = 3        # builds of the fins while one is dragged
RAISED_BY = 10.0      # how far a part stands above z 0, its bed with it
TUBE_HEIGHT = 40.0
TUBE_TURN = 5.0  # how far the fin under the side of a tube is moved by hand, in mm round it
FINE_TURN = 1.23456789  # a turn finer than the shift is kept, in mm round the side
COUNTER_HEIGHT = 6.0  # a height of its own for a counter fin, in mm
THIN_BORE = 9.8  # a bore that leaves the end ring of the test tube too narrow for a counter fin, in mm
WIDE_BORE = 9.0  # a bore under the middle of the end ring of the test tube, the ring beside it wide enough, in mm
BRIDGE_TINES = 2  # tines a counter fin has at least below and above a bore it bridges
CENTRE_TOLERANCE = 0.5  # how far from the middle of a face a fin planned in its middle may stand, in mm
FILLET_RADIUS = 2.0  # a fillet on a corner of a test part, in mm
EXACT_DISTANCE = 1e-9  # how far a point of the tube may move and it still stands alike, in mm
FILLED_WITH = 20  # objects put into a container one at a time, to see what that looks at
LINK_ASIDE = 60.0  # how far a link stands from the part it links to, clear of its fins, in mm


def face_name(shape, face):
    for i, candidate in enumerate(shape.Faces, 1):
        if candidate.isSame(face):
            return "Face%d" % i
    raise AssertionError("face not found")


def padded_box_in_body(doc):
    """A Pad in a Body keeps local coordinates; the fins must follow the tilted Body."""
    body = doc.addObject("PartDesign::Body", "Body")
    sketch = body.newObject("Sketcher::SketchObject", "Sketch")
    sketch.AttachmentSupport = [(body.Origin.OriginFeatures[XY_PLANE], "")]
    sketch.MapMode = "FlatFace"
    length, width, height = BOX
    corners = [V(0, 0, 0), V(length, 0, 0), V(length, width, 0), V(0, width, 0)]
    for i, corner in enumerate(corners):
        sketch.addGeometry(Part.LineSegment(corner, corners[(i + 1) % len(corners)]))
    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile = sketch
    pad.Length = height
    doc.recompute()

    shape = global_shape(pad)
    edge = [e for e in shape.Edges if e.BoundBox.ZMax < d.TOLERANCE and e.Length == length][0]
    owner = outermost(pad)
    owner.Placement = orient.tilt(shape, edge, d.TILT_ANGLE).multiply(owner.Placement)
    doc.recompute()
    expect(owner is body, "tilting a Pad moves its Body")

    tilted = global_shape(pad)
    leaning = [i for i, f in enumerate(tilted.Faces, 1) if f.normalAt(0, 0).z < -d.TOLERANCE
               and abs(f.normalAt(0, 0).y) > d.TOLERANCE]
    fins = feature.create(pad, "Face%d" % leaning[0])
    doc.recompute()
    expect(fins.Shape.Solids and fins.Shape.common(tilted).Volume < d.TOLERANCE,
           "fins on a Pad face follow the tilted Body")

    moved = body.Placement
    moved.Base = moved.Base + V(0, 0, 5)
    body.Placement = moved
    doc.recompute()
    expect(abs(fins.Shape.BoundBox.ZMin - 5) < d.TOLERANCE,
           "moving the Body rebuilds the fins (lowest point %.3f)" % fins.Shape.BoundBox.ZMin)


def t_profile_in_part(doc):
    """A nested part: a Pad with a T profile in a Body in a Part container.

    The arms of the T overhang flat; fins under one arm carry it, the other
    stays reported. Stand on edge moves the outermost container.
    """
    container = doc.addObject("App::Part", "Assembly")
    body = doc.addObject("PartDesign::Body", "TBody")
    container.addObject(body)
    sketch = body.newObject("Sketcher::SketchObject", "TSketch")
    sketch.AttachmentSupport = [(body.Origin.OriginFeatures[XZ_PLANE], "")]
    sketch.MapMode = "FlatFace"
    for i, corner in enumerate(T_PROFILE):
        sketch.addGeometry(Part.LineSegment(corner, T_PROFILE[(i + 1) % len(T_PROFILE)]))
    pad = body.newObject("PartDesign::Pad", "TPad")
    pad.Profile = sketch
    pad.Length = T_DEPTH
    doc.recompute()

    shape = global_shape(pad)
    arms = [i for i, f in enumerate(shape.Faces, 1) if f.normalAt(0, 0).z < -1 + d.TOLERANCE
            and f.BoundBox.ZMin > shape.BoundBox.ZMin + d.TOLERANCE]
    expect(len(arms) == 2, "the T has two arms facing down")
    rated = feature.overhangs_of(pad, doc, FinParams())
    expect(rated == [("Face%d" % i, limits.UNPRINTABLE) for i in arms],
           "both arms, lying flat over the bed, are reported as too flat to print: %s" % rated)

    edge = [e for e in shape.Edges if e.BoundBox.ZMax < d.TOLERANCE and abs(e.Length - T_DEPTH) < d.TOLERANCE][0]
    owner = outermost(pad)
    owner.Placement = orient.stand(shape, edge, FLAT_TILT).multiply(owner.Placement)
    doc.recompute()
    expect(owner is container, "tilting a nested Pad moves the outermost container")
    tilted = global_shape(pad)
    expect(abs(tilted.BoundBox.ZMin) < d.TOLERANCE, "the nested part rests on the bed after the tilt")

    hanging = [name for name, _ in feature.overhangs_of(pad, doc, FinParams())]
    expect(len(hanging) == 3, "tilted by %.0f degrees the stem and both arms overhang: %s" % (FLAT_TILT, hanging))
    stem = min(hanging, key=lambda name: tilted.getElement(name).BoundBox.ZMin)
    fins = feature.create(pad, stem)
    doc.recompute()
    expect(fins.Shape.Solids, "fins stand under the stem of the nested part")
    expect(sorted(fins.Overhangs) == sorted(n for n in hanging if n != stem),
           "the stem with fins is no longer reported, the arms still are: %s" % fins.Overhangs)
    expect(any("overhang" in w for w in fins.Warnings), "the fins warn about the arms")


def tapered_pad(doc):
    """A frustum made with Pad and a taper angle: its sides are flat B-spline
    faces that narrow towards one end. Stood on any edge, every face that leans
    over the bed takes fins; tines where a face is too narrow are left out."""
    body = doc.addObject("PartDesign::Body", "TaperBody")
    sketch = body.newObject("Sketcher::SketchObject", "TaperSketch")
    sketch.AttachmentSupport = [(body.Origin.OriginFeatures[XY_PLANE], "")]
    sketch.MapMode = "FlatFace"
    side = TAPER_SQUARE
    corners = [V(0, 0, 0), V(side, 0, 0), V(side, side, 0), V(0, side, 0)]
    for i, corner in enumerate(corners):
        sketch.addGeometry(Part.LineSegment(corner, corners[(i + 1) % len(corners)]))
    pad = body.newObject("PartDesign::Pad", "TaperPad")
    pad.Profile = sketch
    pad.Length = TAPER_HEIGHT
    pad.TaperAngle = TAPER_ANGLE
    doc.recompute()

    shape = global_shape(pad)
    failures, left_out, fixed_checked = [], 0, False
    for face in shape.Faces:
        for edge in face.Edges:
            stood = shape.copy()
            stood.Placement = orient.stand(shape, edge, d.TILT_ANGLE, face).multiply(stood.Placement)
            for leaning in stood.Faces:
                if leaning.normalAt(0, 0).z > -d.MIN_NORMAL_COMPONENT or leaning.BoundBox.ZMax < d.TOLERANCE:
                    continue
                try:
                    result = geometry.build(stood, leaning, FinParams())
                except face_frame.FinError as error:
                    failures.append(str(error))
                else:
                    narrow = any("narrower" in w for w in result.warnings)
                    left_out += narrow
                    if narrow and not fixed_checked:
                        # The same face with every tine asked for by number: still built, with the warning.
                        frame = face_frame.frame_of(stood, leaning)
                        asked = len(tine_rows.tine_heights(FinParams(), frame, 0)[0])
                        fixed = geometry.build(stood, leaning, FinParams(tine_count=asked))
                        fixed_checked = any("narrower" in w for w in fixed.warnings)
    expect(not failures, "a tapered Pad takes fins under every leaning face, on any edge: %s" % failures[:3])
    expect(left_out, "tines under the narrow end of a face are left out with a warning")
    expect(fixed_checked, "with a fixed tine count the narrow face is built as well, with the warning")


def lost_face(doc):
    """Fins whose face the part has lost do not stop the other fins of that part."""
    part = doc.addObject("Part::Feature", "LostFacePart")
    part.Shape = tilted_cube()
    name = face_name(part.Shape, lower_left_face(part.Shape))
    kept = feature.create(part, name)
    lost = feature.create(part, name)
    lost.Base = (part, ["Face%d" % (len(part.Shape.Faces) + 1)])
    # And no plane to find it by: the face is gone.
    lost.BasePlane = []
    doc.recompute()
    expect(kept.isValid() and kept.Shape.Solids and not lost.isValid(),
           "fins on a face the part no longer has fail alone, the others are still built")
    for obj in (lost, kept, part):
        doc.removeObject(obj.Name)


def marks_without_face(doc):
    """Fins that lose their face still mark the overhangs of the part as it is now."""
    part = doc.addObject("Part::Feature", "MarkedPart")
    box = Part.makeBox(*BOX)
    edge = [e for e in box.Edges if e.BoundBox.ZMax < d.TOLERANCE and e.Length == BOX[0]][0]

    def standing(angle):
        shape = box.copy()
        shape.Placement = orient.tilt(box, edge, angle).multiply(shape.Placement)
        return shape

    part.Shape = standing(FLAT_TILT)
    steep = [i for i, f in enumerate(part.Shape.Faces, 1) if -0.6 < f.normalAt(0, 0).z < -0.4][0]
    fins = feature.create(part, "Face%d" % steep)
    doc.recompute()
    expect(fins.Overhangs, "tilted flat, the other face overhangs: %s" % fins.Overhangs)
    part.Shape = standing(d.TILT_ANGLE)
    fins.Base = (part, ["Face%d" % (len(part.Shape.Faces) + 1)])
    # And no plane to find it by: the face is gone.
    fins.BasePlane = []
    doc.recompute()
    expect(not fins.isValid() and fins.Overhangs == [],
           "with its face lost the fins fail, and the marks follow the part: %s" % fins.Overhangs)
    for obj in (fins, part):
        doc.removeObject(obj.Name)


def edit_fins(doc):
    """Single fins are picked by a face, removed, brought back; the counter fin
    is added and removed."""
    part = doc.addObject("Part::Feature", "EditedPart")
    part.Shape = tilted_cube()
    fins = feature.create(part, face_name(part.Shape, lower_left_face(part.Shape)))
    fins.FinPlacement = d.PLACEMENT_DISTRIBUTED
    fins.FinCount = 3
    doc.recompute()
    expect(list(fins.FinTags) == ["main:1", "main:2", "main:3"], "each fin solid knows its fin: %s" % fins.FinTags)
    middle = fins.Shape.Solids[1].Faces[0]
    picked = [i for i, f in enumerate(fins.Shape.Faces, 1) if f.isSame(middle)][0]
    expect(feature.fin_at(fins, "Face%d" % picked) == (feature.MAIN, 2), "a face picked on the middle fin finds it")
    feature.remove_fin(fins, feature.MAIN, 2)
    doc.recompute()
    expect(fins.ResultFinCount == 2 and list(fins.FinTags) == ["main:1", "main:3"],
           "the removed fin is gone, the others stay")
    feature.reset_fins(fins)
    doc.recompute()
    expect(fins.ResultFinCount == 3, "removed fins come back")
    from freecad.finsnap.i18n import translate
    feature.remove_fin(fins, feature.MAIN, 2)
    fins.FinCount = 2
    doc.recompute()
    expect(fins.ResultFinCount == 2 and not feature.removed(fins, feature.MAIN)
           and translate("FinSnap", feature.NOTE_EDITS_DROPPED) in fins.Warnings,
           "with another number of fins the removed ones come back, and a note says so")
    fins.FinCount = 3
    doc.recompute()
    before = fins.Shape.Solids[0].BoundBox
    feature.shift_fin(fins, feature.MAIN, 1, FIN_SHIFT)
    feature.set_fin_height(fins, feature.MAIN, 3, fins.Shape.Solids[2].BoundBox.ZLength / 2)
    doc.recompute()
    after = fins.Shape.Solids[0].BoundBox
    expect(fins.ResultFinCount == 3 and abs(after.Center.sub(before.Center).Length - FIN_SHIFT) < d.TOLERANCE,
           "a fin moved by hand stands that far along the face")
    expect(feature.edits(fins, feature.MAIN)[2].keys() == {3}, "a fin keeps a height of its own: %s"
           % (feature.edits(fins, feature.MAIN),))
    feature.shift_fin(fins, feature.MAIN, 1, -FIN_SHIFT)
    expect(not feature.edits(fins, feature.MAIN)[1], "moved back to where it was planned, the shift is gone")
    # A shift that no longer fits once the count changes is dropped with the others, not refused.
    feature.shift_fin(fins, feature.MAIN, 2, fins.ResultThickness.Value * MANY_FIN_WIDTHS)
    fins.FinCount = 2
    doc.recompute()
    expect(fins.ResultFinCount == 2 and feature.edits(fins, feature.MAIN) == ([], {}, {})
           and translate("FinSnap", feature.NOTE_EDITS_DROPPED) in fins.Warnings,
           "a fin moved onto its neighbour is dropped with the count, as the other changes are")
    fins.FinCount = 3
    doc.recompute()
    fins.FinCount = 2
    doc.recompute()
    expect(feature.edits(fins, feature.MAIN) == ([], {}, {}),
           "with another number of fins the heights of their own are dropped as well")
    fins.FinCount = 3
    doc.recompute()
    feature.shift_fin(fins, feature.MAIN, 1, FIN_SHIFT)
    feature.set_fin_height(fins, feature.MAIN, 3, fins.Shape.Solids[2].BoundBox.ZLength / 2)
    doc.recompute()
    fins.TineSpacing = fins.TineSpacing.Value + fins.LayerHeight.Value
    doc.recompute()
    left, shifts, heights = feature.edits(fins, feature.MAIN)
    expect(not heights and shifts.keys() == {1}
           and translate("FinSnap", feature.NOTE_HEIGHTS_DROPPED) in fins.Warnings,
           "with the tines at other heights the heights of their own are undone, moves kept, a note says so")
    feature.reset_fins(fins)
    fins.TineSpacing = d.TINE_SPACING
    feature.add_counter(fins)
    doc.recompute()
    expect(any(tag.startswith(feature.COUNTER) for tag in fins.FinTags), "a counter fin is added and tagged")
    feature.remove_counter(fins)
    doc.recompute()
    expect(not fins.CounterFace and not any(tag.startswith(feature.COUNTER) for tag in fins.FinTags),
           "the counter fin is removed")
    # A counter fin moved to another face loses its changes by hand there.
    feature.add_counter(fins)
    feature.shift_fin(fins, feature.COUNTER, 1, FIN_SHIFT)
    feature.add_counter(fins, part, fins.Base[1][0])
    expect(feature.edits(fins, feature.COUNTER) == ([], {}, {}),
           "a counter fin moved to another face starts without changes by hand")
    feature.remove_counter(fins)
    doc.recompute()
    for obj in (fins, part):
        doc.removeObject(obj.Name)


def saved_standard(doc):
    """The standard for new fins: saved values, built-in ones, and what does not fit."""
    expect(presets.standard() == FinParams(), "without a saved standard new fins start with the built-in values")
    thin = FinParams(fin_thickness=STANDARD_THICKNESS, placement=d.PLACEMENT_CORNERS)
    presets.save(thin)
    expect(presets.standard() == thin, "a saved standard comes back as it was saved")
    box = doc.addObject("Part::Feature", "StandardBox")
    box.Shape = tilted_cube()
    fins = feature.create(box, face_name(box.Shape, lower_left_face(box.Shape)))
    expect(abs(fins.FinThickness.Value - STANDARD_THICKNESS) < d.TOLERANCE
           and fins.FinPlacement == d.PLACEMENT_CORNERS, "new fins start with the saved standard")
    doc.removeObject(fins.Name)
    doc.removeObject(box.Name)

    group = App.ParamGet("%s/%s" % (presets.PREFERENCES, presets.STANDARD_GROUP))
    group.RemFloat("fin_thickness")
    group.SetString("fin_thickness", "thin")
    expect(presets.standard().fin_thickness == FinParams().fin_thickness
           and presets.standard().placement == d.PLACEMENT_CORNERS,
           "a field saved with another type falls back to its built-in value, the rest stays")
    group.SetString("placement", "nowhere")
    expect(presets.standard() == FinParams(), "saved values that do not validate give the built-in standard")
    try:
        presets.save(FinParams(gap=0.0))
    except ParamError:
        pass
    else:
        raise AssertionError("an invalid standard was saved")
    presets.save(thin)
    for wrong in (dict(tine_count=2.5), dict(tine_count=True), dict(tine_count=PARAMETER_INT_MAX + 1),
                  dict(tine_count=PARAMETER_INT_MIN - 1), dict(follow_contour=1),
                  dict(placement=None), dict(gap="1"), dict(contour_bridge=BEYOND_FLOAT)):
        try:
            presets.save(dataclasses.replace(thin, **wrong))
        except ParamError:
            expect(presets.standard() == thin, "%s is refused, the saved standard stays" % reprlib.repr(wrong))
        else:
            raise AssertionError("%s was saved" % reprlib.repr(wrong))
    whole = dataclasses.replace(thin, gap=1)
    presets.save(whole)
    expect(presets.standard() == whole and isinstance(presets.standard().gap, float),
           "a whole number in a field of numbers with a fraction is saved as one")
    presets.reset()
    expect(presets.standard() == FinParams(), "factory settings bring back the built-in standard")
    named_profiles()


def named_profiles():
    """Profiles under names of their own: each holds its values, the active one is the standard."""
    thin = FinParams(fin_thickness=STANDARD_THICKNESS)
    wide = FinParams(bead_width=0.68, nozzle_diameter=0.6)
    presets.save(thin)
    expect(presets.active_profile() is None and not presets.profile_names(), "at first only the standard profile")
    expect(presets.add_profile("  0.6 mm & PETG, Düse ", wide) == "0.6 mm & PETG, Düse",
           "a name is taken without the spaces round it")
    name = "0.6 mm & PETG, Düse"
    expect(presets.active_profile() == name and presets.standard() == wide, "a new profile is active, and the standard")
    presets.activate(None)
    expect(presets.standard() == thin, "the standard profile keeps its values")
    presets.activate(name)

    joined = "a\u200db\u00a0c\u3000d"
    expect(presets.add_profile(joined, wide) == joined and joined in presets.profile_names(),
           "a joiner or a space of another kind inside a name is taken")
    presets.activate(name)
    presets.delete_profile(joined)
    for bad in ("", "   ", "a/b", "tab\there", "line\nbreak", "para\u2029graph", "x" * (presets.PROFILE_NAME_MAX + 1),
                name.upper(), "standard"):
        try:
            presets.add_profile(bad, thin)
        except presets.ProfileError:
            pass
        else:
            raise AssertionError("the name %r was taken for a profile" % bad)
    expect(presets.profile_names() == [name] and presets.standard() == wide, "a name refused changes nothing")
    try:
        presets.add_profile("invalid", FinParams(gap=0.0))
    except ParamError:
        pass
    else:
        raise AssertionError("a profile of invalid values was made")
    expect(presets.profile_names() == [name], "invalid values make no profile")

    presets.add_profile("another", thin)
    expect(presets.profile_names() == [name, "another"], "the profiles are listed by the alphabet")
    presets.activate(name)
    expect(presets.rename_profile(name, name.upper()) == name.upper() and presets.active_profile() == name.upper(),
           "a profile takes its own name in another case, and stays active")
    expect(presets.rename_profile(name.upper(), "wide") == "wide" and presets.standard() == wide
           and presets.profile_names() == ["another", "wide"], "renamed, it holds its values")
    try:
        presets.rename_profile("wide", "another")
    except presets.ProfileError:
        pass
    else:
        raise AssertionError("a profile was renamed to a name in use")
    for call in (presets.activate, presets.delete_profile, lambda gone: presets.rename_profile(gone, "new")):
        try:
            call("gone")
        except presets.ProfileError:
            pass
        else:
            raise AssertionError("a profile that is none was taken")
    presets.delete_profile("another")
    expect(presets.active_profile() == "wide", "deleting another profile leaves the active one")
    presets.reset()
    expect(presets.standard() == FinParams() and presets.profile_names() == ["wide"],
           "factory settings empty the active profile only")
    presets.save(wide)
    App.ParamGet("%s/%s" % (presets.PREFERENCES, presets.PROFILES_GROUP)).SetString(presets.ACTIVE_PROFILE, "gone")
    expect(presets.active_profile() is None, "an active name whose profile is gone: the standard profile")
    presets.activate("wide")
    presets.delete_profile("wide")
    expect(presets.active_profile() is None and presets.standard() == thin and not presets.profile_names(),
           "deleting the active profile makes the standard profile active")
    presets.reset()


def warnings_and_old_files(doc):
    """Each warning names the fin it is about; a file from before a parameter
    existed gets it with its built-in value."""
    from freecad.finsnap.i18n import translate
    cube = doc.addObject("Part::Feature", "WarnedCube")
    cube.Shape = tilted_cube()
    main_face = lower_left_face(cube.Shape)
    fins = feature.create(cube, face_name(cube.Shape, main_face))
    # Removing several fins at once, as the Delete key does.
    feature.add_counter(fins)
    doc.recompute()
    every_main = [(feature.MAIN, n) for n in (1, 2, 3)]
    expect(feature.remove_fins(fins, every_main + [(feature.COUNTER, 1)]) == feature.FINS_ALL_GONE
           and feature.edits(fins, feature.MAIN) == ([], {}, {}) and fins.CounterFace,
           "removing every fin changes nothing and asks for the object to be deleted")
    expect(feature.remove_fins(fins, [(feature.MAIN, 2), (feature.MAIN, 2), (feature.COUNTER, 1)])
           == feature.FINS_LEFT_OUT and feature.removed(fins, feature.MAIN) == [2] and not fins.CounterFace,
           "one main fin and the only counter fin: that fin left out, the counter fin dropped")
    expect(feature.remove_fins(fins, []) == feature.FINS_LEFT_OUT and feature.removed(fins, feature.MAIN) == [2],
           "nothing picked changes nothing")
    feature.reset_fins(fins)
    doc.recompute()
    # The last main fins removed, the counter fin left: it becomes the main
    # fin, as high as it was, and the object stays.
    feature.add_counter(fins)
    doc.recompute()
    counter_link = (fins.CounterFace[0], list(fins.CounterFace[1]))
    main_link = (fins.Base[0], list(fins.Base[1]))
    counter_solids = [solid for solid, tag in zip(fins.Shape.Solids, fins.FinTags)
                      if feature.tag_fin(tag)[0] == feature.COUNTER]
    feature.set_fin_height(fins, feature.COUNTER, 1, counter_solids[0].BoundBox.ZLength / 2)
    doc.recompute()
    lowered = [solid for solid, tag in zip(fins.Shape.Solids, fins.FinTags)
               if feature.tag_fin(tag)[0] == feature.COUNTER][0]
    feature.note_turn(fins, TUBE_TURN)
    done = feature.remove_fins(fins, every_main)
    doc.recompute()
    expect(not feature.round_shift(fins), "the counter fin made the main fin, no turn of the part is left noted")
    expect(done == feature.COUNTER_PROMOTED and not fins.CounterFace
           and (fins.Base[0], list(fins.Base[1])) == counter_link and fins.isValid()
           and len(fins.Shape.Solids) == 1 and abs(fins.Shape.Volume - lowered.Volume) < d.TOLERANCE
           and feature.edits(fins, feature.MAIN)[2],
           "the last main fins removed: the counter fin is the main fin, with its height of its own")
    fins.Base = main_link
    feature.reset_fins(fins)
    doc.recompute()
    # Every main fin and one of two counter fins: the other one is left, as
    # the main fin, and what Quick fins started from is forgotten.
    placement = fins.FinPlacement
    fins.FinPlacement = d.PLACEMENT_ENDS
    feature.add_counter(fins)
    doc.recompute()
    feature.keep_quick_start(fins, cube, orient.snapshot(cube), [], list(main_link[1]))
    counters = [tag for tag in fins.FinTags if feature.tag_fin(tag)[0] == feature.COUNTER]
    ends = [(feature.MAIN, feature.tag_fin(tag)[1]) for tag in fins.FinTags
            if feature.tag_fin(tag)[0] == feature.MAIN]
    done = feature.remove_fins(fins, ends + [(feature.COUNTER, 1)])
    doc.recompute()
    expect(len(counters) == 2 and done == feature.COUNTER_PROMOTED and len(fins.Shape.Solids) == 1
           and feature.removed(fins, feature.MAIN) == [1] and feature.quick_start(fins) is None,
           "every main fin and counter fin 1 removed: counter fin 2 is left as the main fin, Quick fins forgotten")
    fins.Base = main_link
    fins.FinPlacement = placement
    feature.reset_fins(fins)
    doc.recompute()
    # Saved before the count was kept: changes stay, and a failing build says why.
    feature.remove_fin(fins, feature.MAIN, 2)
    fins.removeProperty(feature.EDITED_OF[feature.MAIN])
    fins.FinCount = 2
    doc.recompute()
    expect(feature.removed(fins, feature.MAIN) == [2] and fins.ResultFinCount == 1,
           "without the count they were made for, changes by hand stay")
    feature.remove_fin(fins, feature.MAIN, 1)
    fins.removeProperty(feature.EDITED_OF[feature.MAIN])
    doc.recompute()
    expect("every fin is removed" in fins.getStatusString() or
           translate("FinSnap", "every fin is removed; delete the fins instead, or bring them back")
           in fins.getStatusString(),
           "without the count, a build that fails says why: %s" % fins.getStatusString())
    fins.FinCount = 3
    feature.reset_fins(fins)
    feature.remove_fin(fins, feature.MAIN, 1)
    fins.removeProperty(feature.EDITED_OF[feature.MAIN])
    fins.addProperty("App::PropertyInteger", feature.REMOVED_OF[feature.MAIN])
    setattr(fins, feature.REMOVED_OF[feature.MAIN], 3)
    fins.Proxy.onDocumentRestored(fins)
    expect(getattr(fins, feature.EDITED_OF[feature.MAIN], None) == 3
           and feature.REMOVED_OF[feature.MAIN] not in fins.PropertiesList,
           "a file from when fins could only be removed keeps the count they were removed from")
    feature.reset_fins(fins)
    doc.recompute()
    feature.add_counter(fins)
    # A gap this narrow makes the tines of both fins short, so both warn.
    fins.Gap = SHORT_TINE_GAP
    doc.recompute()
    main_prefix = translate("FinSnap", "Main fin: %s") % ""
    counter_prefix = translate("FinSnap", "Counter fin: %s") % ""
    expect(any(w.startswith(main_prefix) for w in fins.Warnings)
           and any(w.startswith(counter_prefix) for w in fins.Warnings),
           "warnings say whether they are about the main or the counter fin: %s" % list(fins.Warnings))

    fins.removeProperty("TineClearance")
    fins.Proxy.onDocumentRestored(fins)
    expect("TineClearance" in fins.PropertiesList and fins.TineClearance.Value == d.TINE_CLEARANCE,
           "fins saved before the tine clearance existed get the built-in one")
    fins.removeProperty("TineRestart")
    fins.Proxy.onDocumentRestored(fins)
    expect("TineRestart" in fins.PropertiesList and fins.TineRestart is False and FinParams().tine_restart,
           "fins saved before the tine restart existed get it off, built as before; new fins get it on")
    fins.removeProperty("FollowContour")
    fins.removeProperty("ContourBridge")
    fins.removeProperty("ContourGap")
    fins.Proxy.onDocumentRestored(fins)
    expect(fins.FollowContour is False and FinParams().follow_contour
           and fins.ContourBridge.Value == d.CONTOUR_BRIDGE and fins.ContourGap.Value == d.CONTOUR_GAP,
           "fins saved before the contour existed get it off, built as before; new fins follow it")
    fins.removeProperty("RoundFins")
    fins.removeProperty("RoundFinAngle")
    fins.Proxy.onDocumentRestored(fins)
    expect(fins.RoundFins == d.ROUND_FINS_ONE and fins.RoundFinAngle == d.ROUND_FIN_ANGLE,
           "fins saved before three fins under a round side get one, built as before")
    feature.set_fin_height(fins, feature.MAIN, 1, fins.ResultHeight.Value / 2)
    fins.removeProperty(feature.HEIGHTS_GRID[feature.MAIN])
    fins.Proxy.onDocumentRestored(fins)
    expect(getattr(fins, feature.HEIGHTS_GRID[feature.MAIN], None) == repr(feature.params_of(fins).tine_grid),
           "fin heights saved before the tine grid was noted for them count as set on the grid restored")
    feature.reset_fins(fins)


def step_with_offset_curves():
    """A pocket whose outline runs at a distance around an ellipse has edges on
    offset curves. Written plainly, those faces do not come back from the STEP
    file and the slicer drops the whole part; the export has to bring it back."""
    rim = Part.Face(Part.Wire(Part.Ellipse(V(0, 0, 0), *POCKET_ELLIPSE).toShape())).makeOffset2D(POCKET_OFFSET)
    block = Part.makeBox(*BLOCK, V(-BLOCK[0] / 2, -BLOCK[1] / 2, 0))
    pocketed = block.cut(rim.extrude(V(0, 0, BLOCK[2])).translated(V(0, 0, BLOCK[2] - POCKET_DEPTH)))
    expect(pocketed.isValid() and any(isinstance(e.Curve, Part.OffsetCurve) for e in pocketed.Edges),
           "the pocketed block is a valid solid with edges on offset curves")
    folder = tempfile.mkdtemp()
    for meshed in (False, True):
        if meshed:
            # The 3MF export meshes the same shape first. On a PartDesign part
            # with pockets through a chamfer that broke the STEP export; this
            # block does not show it, so the case only guards the order.
            export_3mf.write(os.path.join(folder, "pocketed.3mf"), [("pocketed", pocketed)])
        path = os.path.join(folder, "pocketed.step")
        export_step.write(path, [("pocketed", pocketed)])
        back = Part.read(path)
        after = ", also after a 3MF export" if meshed else ""
        expect(len(back.Solids) == 1 and abs(back.Volume - pocketed.Volume) < STEP_VOLUME_TOLERANCE,
               "the STEP export brings the pocketed block back whole%s" % after)


def step_without_import():
    """A FreeCAD built without the module Import: the STEP export says so with
    the error its command shows, and leaves no document or file behind."""
    path = os.path.join(tempfile.mkdtemp(), "box.step")
    documents = set(App.listDocuments())
    loaded = sys.modules.get("Import")
    sys.modules["Import"] = None  # makes the import fail as if the module were missing
    try:
        export_step.write(path, [("box", Part.makeBox(*BOX))])
        refused = None
    except ValueError as error:
        refused = error
    finally:
        del sys.modules["Import"]
        if loaded is not None:
            sys.modules["Import"] = loaded
    expect(refused is not None and isinstance(refused.__cause__, ImportError),
           "without the module Import the STEP export is refused: %s" % refused)
    expect(set(App.listDocuments()) == documents and not os.path.exists(path),
           "the refused STEP export leaves no document and no file")


def counter_bridges_bore(doc):
    """With the tine grid restarted after a gap, the counter fin under the
    end ring of a tube stands where it was planned, over the bore, with tines
    below and above it, and none of them over the bore."""
    shape = Part.makeCylinder(TUBE_RADIUS, TUBE_HEIGHT).cut(Part.makeCylinder(TUBE_BORE, TUBE_HEIGHT))
    tube = doc.addObject("Part::Feature", "BridgedTube")
    tube.Shape = shape
    rim = next(i for i, e in enumerate(shape.Edges, 1) if isinstance(e.Curve, Part.Circle)
               and abs(e.Curve.Radius - TUBE_RADIUS) < d.TOLERANCE)
    joined, (edge,), name_of = feature.whole_elements(tube, ["Edge%d" % rim])
    plan = quick_stands.quick_plan(joined, [(edge, None)], [], FinParams(), d.TILT_ANGLE)
    tube.Placement = plan.change
    fins = feature.create(tube, name_of(plan.number))
    doc.recompute()
    named = feature.add_counter(fins)
    doc.recompute()
    part, ring = feature._face(fins.CounterFace)
    p = feature.params_of(fins)
    counter = geometry.build(part, ring, p, tine_count=p.counter_tine_count or None)
    one_grid = geometry.build(part, ring, dataclasses.replace(p, tine_restart=False),
                              tine_count=p.counter_tine_count or None)
    expect(named is not None and fins.isValid() and not any("moved along the face" in w for w in fins.Warnings)
           and len(counter.tines) >= BRIDGE_TINES and not counter.dropped
           and len(counter.tines) > len(one_grid.tines) and counter.height > one_grid.height,
           "the counter fin bridges the bore with more tines and taller than on one grid: %d tines, %s"
           % (len(counter.tines), list(fins.Warnings)))
    doc.removeObject(fins.Name)
    doc.removeObject(tube.Name)
    doc.recompute()


def counter_beside_bore(doc):
    """A tube whose bore lies under the middle of its end ring: the counter
    fin planned there moves along the ring to where its tines rest."""
    shape = Part.makeCylinder(TUBE_RADIUS, TUBE_HEIGHT).cut(Part.makeCylinder(WIDE_BORE, TUBE_HEIGHT))
    tube = doc.addObject("Part::Feature", "BoredTube")
    tube.Shape = shape
    rim = next(i for i, e in enumerate(shape.Edges, 1) if isinstance(e.Curve, Part.Circle)
               and abs(e.Curve.Radius - TUBE_RADIUS) < d.TOLERANCE)
    joined, (edge,), name_of = feature.whole_elements(tube, ["Edge%d" % rim])
    plan = quick_stands.quick_plan(joined, [(edge, None)], [], FinParams(), d.TILT_ANGLE)
    tube.Placement = plan.change
    fins = feature.create(tube, name_of(plan.number))
    # With one grid for every fin, as the restart below the bore would bridge it.
    fins.TineRestart = False
    doc.recompute()
    named = feature.add_counter(fins)
    doc.recompute()
    expect(named is not None and fins.isValid() and any("moved along the face" in w for w in fins.Warnings),
           "the counter fin over the bore of a tube moves beside it: %s" % list(fins.Warnings))
    doc.removeObject(fins.Name)
    doc.removeObject(tube.Name)
    doc.recompute()


def counter_under_slot_end(doc):
    """A slot standing on the edge of its end face: fins under the end face
    find their counter fin under the half round end leaning the other way, and
    fins under the half round end find theirs under the end face."""
    slot = doc.addObject("Part::Feature", "Slot")
    slot.Shape = slot_on_end()
    half = next(i for i, f in enumerate(slot.Shape.Faces, 1) if orient.is_curved_side(f)
                and f.normalAt(*f.Surface.parameter(f.CenterOfMass)).z < 0)
    end = face_name(slot.Shape, geometry.opposite_faces(slot.Shape, slot.Shape.Faces[half - 1])[0])
    for main, other in ((end, "Face%d" % half), ("Face%d" % half, end)):
        fins = feature.create(slot, main)
        doc.recompute()
        named = feature.add_counter(fins)
        doc.recompute()
        expect(named == other and fins.isValid() and len(fins.Shape.Solids) == 2
               and not any("rim" in w for w in fins.Warnings),
               "fins under %s of a slot take their counter fin under %s: %s" % (main, named, list(fins.Warnings)))
        doc.removeObject(fins.Name)
    doc.removeObject(slot.Name)
    doc.recompute()


def counter_on_thin_tube(doc):
    """A tube whose wall leaves its end ring too narrow for a counter fin:
    found by itself none is set, chosen by hand the ring is refused, and the
    main fin stays either way."""
    shape = Part.makeCylinder(TUBE_RADIUS, TUBE_HEIGHT).cut(Part.makeCylinder(THIN_BORE, TUBE_HEIGHT))
    tube = doc.addObject("Part::Feature", "ThinTube")
    tube.Shape = shape
    rim = next(i for i, e in enumerate(shape.Edges, 1) if isinstance(e.Curve, Part.Circle)
               and abs(e.Curve.Radius - TUBE_RADIUS) < d.TOLERANCE)
    joined, (edge,), name_of = feature.whole_elements(tube, ["Edge%d" % rim])
    plan = quick_stands.quick_plan(joined, [(edge, None)], [], FinParams(), d.TILT_ANGLE)
    tube.Placement = plan.change
    fins = feature.create(tube, name_of(plan.number))
    doc.recompute()
    expect(feature.add_counter(fins) is None and not fins.CounterFace and fins.isValid()
           and fins.ResultFinCount == 1,
           "no face that takes a counter fin: none is set, the main fin stays")
    stood, side = feature._face(fins.Base)
    ring = feature.names_on(global_shape(tube), geometry.opposite_faces(stood, side)[:1])[0]
    try:
        feature.add_counter(fins, tube, ring)
    except face_frame.FinError as error:
        expect(not fins.CounterFace and fins.isValid(),
               "a face too narrow for a counter fin chosen by hand is refused, nothing changed: %s" % error)
    else:
        raise AssertionError("a counter fin was set under a face too narrow for it")
    doc.removeObject(fins.Name)
    doc.removeObject(tube.Name)
    doc.recompute()


def halves_kept_beside_fillet(doc):
    """A part with a fillet and a face in two halves, whose side and rims no
    STEP file split: its halves stay faces of their own, as before."""
    halves = Part.makeBox(TUBE_HEIGHT, TUBE_RADIUS, TUBE_RADIUS).fuse(
        Part.makeBox(TUBE_HEIGHT, TUBE_RADIUS, TUBE_RADIUS, App.Vector(0, TUBE_RADIUS, 0)))
    corner = next(e for e in halves.Edges if e.BoundBox.XMax < d.TOLERANCE and e.BoundBox.YMax < d.TOLERANCE)
    shape = halves.makeFillet(FILLET_RADIUS, [corner])
    part = doc.addObject("Part::Feature", "FilletedHalves")
    part.Shape = shape
    half = next(i for i, f in enumerate(shape.Faces, 1) if orient.is_flat_piece(shape, f))
    _, (kept,), _ = feature.whole_elements(part, ["Face%d" % half])
    expect(abs(kept.Area - shape.Faces[half - 1].Area) < d.TOLERANCE,
           "beside a fillet, half of a face split by a design step stays a face of its own")
    doc.removeObject(part.Name)
    doc.recompute()


def counter_under_disc(doc):
    """A cylinder stood on its rim, whole or split in halves by a STEP file,
    takes its counter fin under its lower end face as it stands, unturned:
    the disc is measured along its rim, not at its one corner, and half of
    it not by its straight side alone."""
    for name, shape in (("whole", Part.makeCylinder(TUBE_RADIUS, TUBE_HEIGHT)),
                        ("split", split_cylinder(TUBE_RADIUS, TUBE_HEIGHT))):
        rod = doc.addObject("Part::Feature", "Disc_%s" % name)
        rod.Shape = shape
        rim = next(i for i, e in enumerate(shape.Edges, 1) if isinstance(e.Curve, Part.Circle))
        joined, (edge,), name_of = feature.whole_elements(rod, ["Edge%d" % rim])
        plan = quick_stands.quick_plan(joined, [(edge, None)], [], FinParams(), d.TILT_ANGLE)
        rod.Placement = plan.change
        fins = feature.create(rod, name_of(plan.number))
        doc.recompute()
        named = feature.add_counter(fins)
        doc.recompute()
        expect(named is not None and fins.isValid() and fins.CounterFace,
               "a %s cylinder unturned takes a counter fin under its end face" % name)
        # Under the whole end face, its halves joined: both carry it, and the
        # fin stands in the middle of it, opposite the main fin.
        sides = feature.names_on(global_shape(rod), [feature.round_side(fins)])
        ends = [n for n in fins.CarriedFaces if n not in sides]
        part, end = feature._face(fins.CounterFace)
        middle = face_frame.frame_of(part, end)
        centre = (middle.along_min + middle.along_max) / 2
        built = geometry.build(part, end, feature.params_of(fins))
        expect(len(ends) == (2 if name == "split" else 1)
               and abs(built.positions[0] + built.thickness / 2 - centre) < CENTRE_TOLERANCE,
               "the %s end face carries the counter fin in its middle: %s" % (name, ends))
        doc.removeObject(fins.Name)
        doc.removeObject(rod.Name)
        doc.recompute()


def split_tube(doc):
    """A tube whose side and rims a STEP file split in halves: its rim stands
    it, and fins under half its side are built under the whole side, named on
    the tube by both halves."""
    shape = split_cylinder(TUBE_RADIUS, TUBE_HEIGHT, TUBE_BORE)
    tube = doc.addObject("Part::Feature", "SplitTube")
    tube.Shape = shape
    arc = next(i for i, e in enumerate(shape.Edges, 1) if orient.is_piece(e)
               and abs(e.Curve.Radius - TUBE_RADIUS) < d.TOLERANCE)
    joined, (rim,), name_of = feature.whole_elements(tube, ["Edge%d" % arc])
    # Asked again with nothing changed, the joined shape is kept; moved, the
    # part is joined anew where it stands now.
    again = feature.whole_elements(tube, ["Edge%d" % arc])[0]
    tube.Placement = App.Placement(App.Vector(1, 0, 0), App.Rotation())
    moved_on = feature.whole_elements(tube, ["Edge%d" % arc])[0]
    tube.Placement = App.Placement()
    expect(again is joined and moved_on is not joined
           and abs(moved_on.BoundBox.XMin - joined.BoundBox.XMin - 1) < d.TOLERANCE,
           "a split part is joined once while it stays, anew once it moves")
    plan = quick_stands.quick_plan(joined, [(rim, None)], [], FinParams(), d.TILT_ANGLE)
    tube.Placement = plan.change
    fins = feature.create(tube, name_of(plan.number))
    doc.recompute()
    halves = [i for i, f in enumerate(tube.Shape.Faces, 1) if isinstance(f.Surface, Part.Cylinder)
              and abs(f.Surface.Radius - TUBE_RADIUS) < d.TOLERANCE]
    expect(orient.is_rim(rim) and fins.ResultFinCount == 1 and fins.isValid() and feature.on_round_side(fins)
           and sorted(fins.CarriedFaces) == sorted("Face%d" % i for i in halves),
           "a split tube stands on its rim, one fin under its side, carried by both halves: %s" % fins.CarriedFaces)
    feature.set_round_shift(fins, TUBE_TURN)
    doc.recompute()
    expect(abs(feature.round_shift(fins) - TUBE_TURN) < d.TOLERANCE and fins.isValid(),
           "the fin under the split side turns the tube as under a whole one")
    # A half ring named beside the half rim is found whole, by a point on it
    # rather than in its hole; the seam between the halves is gone.
    pieces = tube.Shape.Faces
    ring = next(i for i, f in enumerate(pieces, 1) if f.findPlane() is not None)
    _, (_, whole_ring), _ = feature.whole_elements(tube, ["Edge%d" % arc, "Face%d" % ring])
    rings = feature.names_on(global_shape(tube), [whole_ring])
    expect(whole_ring.findPlane() is not None and whole_ring.Area > pieces[ring - 1].Area and len(rings) == 2,
           "a half ring of a split tube stands for the whole ring, named by both halves: %s" % rings)
    seam = next(i for i, e in enumerate(tube.Shape.Edges, 1) if isinstance(e.Curve, Part.Line)
                and not any(orient.lies_on(e, f) for f in pieces if f.findPlane() is not None))
    try:
        feature.whole_elements(tube, ["Edge%d" % arc, "Edge%d" % seam])
    except face_frame.FinError as error:
        expect("seam" in str(error), "the seam between the halves named is refused with a reason: %s" % error)
    else:
        raise AssertionError("the seam between the halves of a split tube was taken")
    # The counter fin found by itself goes under the end ring leaning the
    # other way, which the tube brings in two halves: named by one half, it
    # stands under both, as under any face with others in its plane.
    named = feature.add_counter(fins)
    doc.recompute()
    sides = ["Face%d" % i for i in halves]
    carried = [name for name in fins.CarriedFaces if name not in sides]
    expect(named is not None and fins.isValid() and len(carried) == 2,
           "the counter fin under the end ring of a split tube stands under both halves of it: %s" % carried)
    # Chosen again, the face of the counter fin keeps its changes by hand.
    feature.set_fin_height(fins, feature.COUNTER, 1, COUNTER_HEIGHT)
    feature.add_counter(fins, tube, named)
    expect(feature.edits(fins, feature.COUNTER)[2].get(1) == COUNTER_HEIGHT,
           "the face of the counter fin chosen again keeps its changes by hand")
    feature.remove_counter(fins)
    doc.recompute()
    doc.removeObject(fins.Name)
    doc.removeObject(tube.Name)
    doc.recompute()


def three_fins_on_tube(doc):
    """Three fins under the side of a tube in a document: each a solid of its
    own to pick and remove, each holding from its own lowest tine, and the
    turn of the part kept when the number of fins changes."""
    tube = Part.makeCylinder(TUBE_RADIUS, TUBE_HEIGHT).cut(Part.makeCylinder(TUBE_BORE, TUBE_HEIGHT))
    side = [i for i, f in enumerate(tube.Faces)
            if orient.is_round_side(f) and abs(f.Surface.Radius - TUBE_RADIUS) < d.TOLERANCE][0]
    plan = quick_stands.quick_plan(tube, [], [(tube.Faces[side], side)], FinParams(), d.TILT_ANGLE)
    part = doc.addObject("Part::Feature", "ThreeFinsTube")
    part.Shape = tube
    part.Placement = plan.change
    fins = feature.create(part, "Face%d" % (side + 1))
    fins.RoundFins = d.ROUND_FINS_THREE
    doc.recompute()
    expect(fins.ResultFinCount == 3 and len(fins.Shape.Solids) == 3
           and len(fins.getPropertyByName(feature.FIN_TAGS)) == 3,
           "three fins under a round side in a document: three solids, each to be picked")
    supports, _ = feature.supports_of(part, doc)
    lowest = sorted(height for _, height in supports)
    expect(len(supports) == 3 and lowest[0] < lowest[1],
           "each of the three fins holds the part from its own lowest tine: %s" % lowest)
    feature.remove_fin(fins, feature.MAIN, 1)
    doc.recompute()
    expect(len(fins.Shape.Solids) == 2 and fins.ResultFinCount == 2, "a side fin removed, two fins stand")
    feature.reset_fins(fins)

    standing = App.Placement(part.Placement)
    fins.RoundFins = d.ROUND_FINS_ONE
    doc.recompute()
    feature.set_round_shift(fins, TUBE_TURN)
    doc.recompute()
    fins.RoundFins = d.ROUND_FINS_THREE
    doc.recompute()
    expect(fins.ResultFinCount == 3 and abs(feature.round_shift(fins) - TUBE_TURN) < d.TOLERANCE
           and not any("number of fins changed" in w for w in fins.Warnings),
           "the part turned, three fins asked for: the turn stays known, nothing is said to be undone")
    feature.remove_fin(fins, feature.MAIN, 1)
    fins.RoundFins = d.ROUND_FINS_ONE
    doc.recompute()
    expect(fins.ResultFinCount == 1 and abs(feature.round_shift(fins) - TUBE_TURN) < d.TOLERANCE
           and not feature.removed(fins, feature.MAIN),
           "a fin removed and the part turned, back to one fin: the fin is back, the turn stays known")
    feature.set_round_shift(fins, 0.0)
    doc.recompute()
    expect(part.Placement.isSame(standing, d.TOLERANCE), "turned back, the part stands where it stood")
    # Saved when the turn was noted as the shift of the one fin.
    fins.removeProperty(feature.ROUND_TURN)
    feature.set_fin_shift(fins, feature.MAIN, 1, TUBE_TURN)
    fins.Proxy.onDocumentRestored(fins)
    expect(feature.round_shift(fins) == TUBE_TURN and not feature.edits(fins, feature.MAIN)[1],
           "a turn saved as the shift of the fin is taken over as the turn")
    feature.note_turn(fins, 0.0)
    doc.removeObject(fins.Name)
    doc.removeObject(part.Name)
    doc.recompute()


def turned_tube(doc):
    """A fin under the side of a tube moved by hand turns the tube about its
    axis; the fin stays under the lowest line, and the turn is undone again."""
    tube = Part.makeCylinder(TUBE_RADIUS, TUBE_HEIGHT).cut(Part.makeCylinder(TUBE_BORE, TUBE_HEIGHT))
    side = [i for i, f in enumerate(tube.Faces)
            if orient.is_round_side(f) and abs(f.Surface.Radius - TUBE_RADIUS) < d.TOLERANCE][0]
    plan = quick_stands.quick_plan(tube, [], [(tube.Faces[side], side)], FinParams(), d.TILT_ANGLE)
    part = doc.addObject("Part::Feature", "Tube")
    part.Shape = tube
    part.Placement = plan.change
    fins = feature.create(part, "Face%d" % (side + 1))
    doc.recompute()
    standing = App.Placement(part.Placement)
    fin_box = fins.Shape.BoundBox
    expect(fins.ResultFinCount == 1 and feature.on_round_side(fins), "a tube stood on its rim takes one fin")

    feature.set_round_shift(fins, TUBE_TURN)
    doc.recompute()
    turned = part.Placement.multiply(standing.inverse()).Rotation.Angle
    expect(abs(turned - TUBE_TURN / TUBE_RADIUS) < 1e-6 and feature.round_shift(fins) == TUBE_TURN,
           "moving the fin %.0f mm turns the tube by that much round its side" % TUBE_TURN)
    expect(fins.Shape.BoundBox.isInside(fin_box.Center) and abs(fins.Shape.BoundBox.XLength - fin_box.XLength)
           < d.TOLERANCE and abs(fins.Shape.BoundBox.YLength - fin_box.YLength) < d.TOLERANCE,
           "the fin stays under the lowest line")
    feature.set_round_shift(fins, 0.0)
    doc.recompute()
    expect(part.Placement.isSame(standing, d.TOLERANCE) and not feature.round_shift(fins),
           "moved back, the tube stands as before")
    # A turn finer than the shift is kept: the part turns by the kept shift,
    # so turned back it stands exactly where it stood.
    feature.set_round_shift(fins, FINE_TURN)
    feature.set_round_shift(fins, 0.0)
    # Measured on the outer rim, a tube radius from its axis in its own
    # coordinates, where the turn shows as a distance; an angle this small
    # rounds away in the rotation.
    probe = App.Vector(TUBE_RADIUS, 0, 0)
    drift = (part.Placement.multVec(probe) - standing.multVec(probe)).Length
    expect(drift < EXACT_DISTANCE,
           "turned finer than the shift is kept and back, the tube stands exactly as before: %r mm" % drift)
    # A change smaller than the tolerance is neither turned nor kept, so none
    # adds up unturned.
    feature.set_round_shift(fins, TUBE_TURN)
    turned = App.Placement(part.Placement)
    feature.set_round_shift(fins, TUBE_TURN + d.TOLERANCE / 2)
    expect(feature.round_shift(fins) == TUBE_TURN and part.Placement.isSame(turned, EXACT_DISTANCE),
           "a change below the tolerance neither turns the tube nor is kept")
    feature.set_round_shift(fins, 0.0)

    side_name = "Face%d" % (side + 1)
    try:
        feature.add_counter(fins, part, side_name)
    except face_frame.FinError as error:
        expect("counter fin goes under a flat face" in str(error) and not fins.CounterFace,
               "a counter fin chosen under the side of a tube is refused, nothing changed: %s" % error)
    else:
        raise AssertionError("a counter fin was added under the side of a tube")
    count = len(doc.Objects)
    try:
        feature.create(part, side_name, (part, side_name))
    except face_frame.FinError as error:
        expect("counter fin goes under a flat face" in str(error) and len(doc.Objects) == count,
               "fins made with a counter fin under the side of a tube are refused, nothing made: %s" % error)
    else:
        raise AssertionError("fins were made with a counter fin under the side of a tube")
    stood = part.Shape
    up = max((i for i, f in enumerate(stood.Faces) if f.findPlane() is not None),
             key=lambda i: stood.Faces[i].CenterOfMass.z)
    try:
        feature.create(part, side_name, (part, "Face%d" % (up + 1)))
    except face_frame.FinError as error:
        expect(len(doc.Objects) == count,
               "fins made with a counter face facing up are refused, nothing made: %s" % error)
    else:
        raise AssertionError("fins were made with a counter face facing up")
    # Set some other way, as an older file may have it: left out with a note,
    # the main fin still built.
    fins.CounterFace = (part, [side_name])
    doc.recompute()
    expect(fins.isValid() and fins.ResultFinCount == 1
           and any("counter fin goes under a flat face" in w for w in fins.Warnings),
           "a counter fin under the side of a tube is left out with a note, the main fin stays")
    fins.CounterFace = None
    doc.recompute()

    feature.set_round_shift(fins, TUBE_TURN)
    # A count of its own, which a build would not give: it has to stay as it is.
    made_for = getattr(fins, feature.PLANNED[feature.MAIN]) + 1
    feature.hidden_property(fins, feature.EDITED_OF[feature.MAIN], "App::PropertyInteger")
    setattr(fins, feature.EDITED_OF[feature.MAIN], made_for)
    feature.keep_laid_flat(fins, App.Placement())
    expect(not feature.round_shift(fins) and getattr(fins, feature.EDITED_OF[feature.MAIN]) == made_for,
           "laid flat, the fin keeps no turn of the tube, and the count its changes were made for")


def stood_again_after_laid_flat(doc):
    """Fins kept while their part is laid flat are moved with it; once the
    part stands again they are rebuilt where it stands, and a placement left
    on the fins, by the shape kept or set by hand, does not move them off."""
    part = doc.addObject("Part::Feature", "LaidFlatBox")
    part.Shape = Part.makeBox(*BOX)
    doc.recompute()
    shape = global_shape(part)
    edge = next(e for e in shape.Edges if e.BoundBox.ZMax < d.TOLERANCE and e.BoundBox.YMax < d.TOLERANCE)
    stand = orient.stand(shape, edge, d.TILT_ANGLE)

    def stand_up():
        orient.remember_flat(part)
        part.Placement = stand.multiply(part.Placement)
        doc.recompute()

    def at_the_part():
        """Whether the fins stand on the bed, their tines the clearance from the part."""
        p = feature.params_of(fins)
        apart = fins.Shape.distToShape(global_shape(part))[0]
        return (abs(apart - p.tine_clearance) < d.TOLERANCE
                and abs(fins.Shape.BoundBox.ZMin - global_shape(part).BoundBox.ZMin) < d.TOLERANCE)

    stand_up()
    fins = feature.create(part, "Face%d" % (quick_stands.best_face(global_shape(part), FinParams()) + 1))
    doc.recompute()
    expect(fins.isValid() and at_the_part(), "fins of a part stood on its edge stand at it, on the bed")
    feature.keep_laid_flat(fins, orient.back_to_flat(part))
    orient.lay_back(part)
    doc.recompute()
    expect(feature.is_laid_flat(fins) and not fins.Placement.isIdentity(),
           "laid flat with the fins kept, they are moved with the part")
    stand_up()
    expect(not feature.is_laid_flat(fins) and fins.isValid() and fins.Placement.isIdentity() and at_the_part(),
           "the part stood again, the fins are rebuilt at it, not turned by the shape they kept")
    fins.Placement = App.Placement(V(0, 0, BOX[2]), App.Rotation())
    fins.touch()
    doc.recompute()
    expect(fins.Placement.isIdentity() and at_the_part(),
           "a placement set on the fins by hand is dropped by the next build, they stay at the part")
    layer_height = fins.LayerHeight.Value
    fins.LayerHeight = 0.0
    doc.recompute()
    expect(not fins.isValid() and not fins.Warnings, "fins that fail to build keep no warning of an earlier build")
    fins.setExpression("Placement.Base.z", str(BOX[2]))
    doc.recompute()
    expect(not fins.isValid() and list(fins.Warnings) == [feature.NOTE_PLACEMENT_HELD],
           "fins that fail to build still say that an expression holds their placement")
    fins.LayerHeight = layer_height
    doc.recompute()
    raised = fins.Shape.BoundBox.ZMin - global_shape(part).BoundBox.ZMin
    expect(fins.isValid() and not feature.is_laid_flat(fins) and abs(fins.Placement.Base.z - BOX[2]) < d.TOLERANCE
           and abs(raised - BOX[2]) < d.TOLERANCE and feature.NOTE_PLACEMENT_HELD in fins.Warnings,
           "a placement held by an expression is left to it, the fins stand moved by it and say so: %s"
           % list(fins.Warnings))
    fins.setExpression("Placement.Base.z", None)
    fins.LayerHeight = 0.0
    doc.recompute()
    expect(not fins.isValid() and not fins.Warnings,
           "the expression removed and the build failing, the warning of the placement held does not stay")
    fins.LayerHeight = layer_height
    fins.touch()
    doc.recompute()
    expect(fins.Placement.isIdentity() and at_the_part() and feature.NOTE_PLACEMENT_HELD not in fins.Warnings,
           "the expression removed, the placement is dropped and the fins stand at the part again")


def checks_share_starts(doc):
    """The overhangs, the bridges and the islands of a part as it stands, asked
    one after the other as a build asks them, share what starts in it and the
    cuts of its layers: its faces are sampled once, it is meshed once, no
    height is cut twice, and no shape is kept. The bridges asked again, as for
    other fins, cut nothing anew; the cuts go once another part is checked."""
    length, depth, height = BOX
    pier = length / SHARED_PIERS
    slab = Part.makeBox(length, depth, height / SHARED_PIERS, V(0, 0, height))
    table = Part.makeBox(pier, depth, height).fuse(
        [Part.makeBox(pier, depth, height, V(length - pier, 0, 0)), slab]).removeSplitter()
    part = doc.addObject("Part::Feature", "SharedStarts")
    part.Shape = table
    other = doc.addObject("Part::Feature", "SharedStartsBeside")
    other.Shape = table.translated(V(0, 2 * depth, 0))
    doc.recompute()
    calls = {"_lowest_points": 0, "facing_down": 0, "_cut_out": 0}
    real = {name: getattr(overhang, name) for name in calls}

    def counted(name):
        def call(*args):
            calls[name] += 1
            return real[name](*args)
        return call

    for name in calls:
        setattr(overhang, name, counted(name))
    try:
        p = FinParams()
        shape = global_shape(part)
        rated = analysis.overhangs(part, shape, (), p)
        spans = analysis.bridges(part, shape, (), p)
        found = analysis.islands(part, p)
        once = dict(calls)
        kept = analysis._analysis(part, p)[analysis.STARTS]
        wider = dataclasses.replace(p, bead_width=p.bead_width + BEAD_STEP)
        again = analysis.bridges(part, shape, (), wider)
        after = dict(calls)
        held = len(kept._cuts)
        analysis.islands(other, p)
    finally:
        for name in calls:
            setattr(overhang, name, real[name])
    expect(len(spans) == 1 and rated == [] and found == [] and once["_lowest_points"] == once["facing_down"] == 1
           and once["_cut_out"] == 1 and kept._shape is None,
           "the overhangs, the bridges and the islands of a slab on piers, asked one after the other, sample "
           "its faces once, mesh it once and cut its layers in one cut, and the Starts kept hold no shape: %s"
           % once)
    expect(len(again) == 1 and after == once and held > 0 and kept._cuts == {},
           "its bridges asked again, for another bead, cut nothing anew; the cuts kept go once another part "
           "is checked: %d heights held, then %d" % (held, len(kept._cuts)))
    # Other layers are another entry with cuts of its own; a document closed drops what is kept.
    analysis.bridges(part, shape, (), dataclasses.replace(p, bead_width=p.bead_width + 2 * BEAD_STEP))
    back = len(kept._cuts)
    thicker = dataclasses.replace(p, layer_height=p.layer_height + BEAD_STEP)
    analysis.bridges(part, shape, (), thicker)
    layered = analysis._analysis(part, thicker)[analysis.STARTS]
    expect(back > 0 and layered is not kept and kept._cuts == {} and len(layered._cuts) > 0,
           "the part checked again has its cuts back; on other layers it is cut for those, in a stock of its "
           "own, and the cuts of the layers before are dropped")
    scratch = App.newDocument("ClosedBeside")
    App.closeDocument(scratch.Name)
    App.setActiveDocument(doc.Name)
    expect(layered._cuts == {} and analysis._stocked is None,
           "a document closed drops the cuts kept")


def kept_islands(doc):
    """Islands handed to the fins, as Quick fins does, are taken as they are
    while the part stands so; moved, it is cut for them anew. A part whose
    side a STEP file splits has the islands of its joined shape."""
    cube = doc.addObject("Part::Feature", "KeptCube")
    cube.Shape = tilted_cube()
    fins = feature.create(cube, face_name(cube.Shape, lower_left_face(cube.Shape)))
    real, calls = overhang.islands, []

    def counted(*args):
        calls.append(args)
        return real(*args)

    # Whatever else waits to be recomputed is first, so only these fins count.
    doc.recompute()
    cube.touch()
    marker = overhang.Island(V(1, 2, 3), None)
    overhang.islands = counted
    try:
        analysis._kept.clear()
        analysis.keep_islands(cube, feature.params_of(fins), [marker])
        doc.recompute()
        expect(not calls and list(fins.Islands) == [marker.point],
               "islands handed over for the part as it stands are taken, the part not cut again: %d, %s"
               % (len(calls), list(fins.Islands)))
        cube.Placement = App.Placement(V(1, 0, 0), App.Rotation()).multiply(cube.Placement)
        doc.recompute()
        expect(len(calls) == 1 and not fins.Islands, "moved, the part is cut for its islands anew: %d, %s"
               % (len(calls), list(fins.Islands)))
        # While a fin is dragged the islands are asked once: the part stays.
        asked = []
        real_of = feature.islands_of
        feature.islands_of = lambda *args: asked.append(args) or real_of(*args)
        try:
            fins.Proxy.reuse = {}
            try:
                for _ in range(DRAG_STEPS):
                    fins.touch()
                    doc.recompute()
            finally:
                # The drag over, also after a failed build, so no check after
                # it runs as if a fin were still dragged.
                fins.Proxy.reuse = None
            fins.touch()
            doc.recompute()
        finally:
            feature.islands_of = real_of
        expect(len(asked) == 2, "while a fin is dragged its islands are asked once, after it again: %d" % len(asked))
        # A hole moved leaves volume, area and every count as they were; its
        # corners tell the shapes apart.
        middle = tilted_cube().BoundBox.Center
        holed = [tilted_cube().cut(Part.makeCylinder(HOLE_RADIUS, HOLE_LENGTH,
                                                     V(middle.x + shift, -HOLE_LENGTH / 2, middle.z), V(0, 1, 0)))
                 for shift in (-HOLE_SHIFT, HOLE_SHIFT)]
        keys = []
        for shape in holed:
            cube.Shape = shape
            keys.append(analysis.stand_key(cube, feature.params_of(fins)))
        expect(abs(holed[0].Volume - holed[1].Volume) < d.TOLERANCE
               and abs(holed[0].Area - holed[1].Area) < d.TOLERANCE and keys[0] != keys[1],
               "a hole moved, the measures of the part the same, its islands are asked anew")
    finally:
        overhang.islands = real
        analysis._kept.clear()
    doc.removeObject(fins.Name)
    doc.removeObject(cube.Name)

    tube = doc.addObject("Part::Feature", "KeptTube")
    tube.Shape = split_cylinder(TUBE_RADIUS, TUBE_HEIGHT, TUBE_BORE)
    side = next(i for i, f in enumerate(tube.Shape.Faces, 1) if isinstance(f.Surface, Part.Cylinder)
                and abs(f.Surface.Radius - TUBE_RADIUS) < d.TOLERANCE)
    joined, (face,), _ = feature.whole_elements(tube, ["Face%d" % side])
    number = next(i for i, f in enumerate(joined.Faces) if f.isSame(face))
    p = FinParams()
    for plan in quick_stands.quick_plans(joined, [], [(face, number)], p, d.TILT_ANGLE):
        tube.Placement = plan.change
        on_joined = overhang.islands(moved(joined, plan.change), p.first_layer_height, p.layer_height)
        on_tube = overhang.islands(global_shape(tube), p.first_layer_height, p.layer_height)
        expect(sorted(tuple(i.point) for i in on_joined) == sorted(tuple(i.point) for i in on_tube),
               "a split tube has the same islands joined as it is: %d" % len(on_tube))
    doc.removeObject(tube.Name)


def stability_raised_and_counter(doc):
    """The tines that hold a part are measured from its bottom, wherever it
    stands; and a part that tips towards its counter fin is told so, not to
    add one."""
    slab = Part.makeBox(30, 20, 10)
    bottom = [e for e in slab.Edges if e.BoundBox.ZMax < d.TOLERANCE and e.BoundBox.YMax < d.TOLERANCE][0]
    turn = orient.tilt(slab, bottom, d.TILT_ANGLE)
    results = []
    for lift in (0.0, RAISED_BY):
        part = doc.addObject("Part::Feature", "Raised")
        part.Shape = slab
        part.Placement = App.Placement(V(0, 0, lift), App.Rotation()).multiply(turn)
        doc.recompute()
        leaning = min(part.Shape.Faces, key=lambda face: face.normalAt(*face.ParameterRange[::2]).z)
        fins = feature.create(part, face_name(part.Shape, leaning))
        doc.recompute()
        supports, _ = feature.supports_of(part, doc)
        results.append((part.Shape.BoundBox.ZMin, supports[0][1], feature.stability_of(part, feature.params_of(fins))))
        doc.removeObject(fins.Name)
        doc.removeObject(part.Name)
    (low, low_tine, low_found), (high, high_tine, high_found) = results
    expect(abs((high_tine - high) - (low_tine - low)) < d.TOLERANCE and high_found[:2] == low_found[:2],
           "a part standing higher is held by its fins from the same height over its bottom, the result the same")

    real_supports, real_check = feature.supports_of, stability.check
    main, counter = V(0, -1, 0), V(0, 1, 0)
    tipping = stability.Stability(True, 50, 10.0, V(), V(), -1.0, counter, [V()], TIPPED_ANGLE,
                                  [(10.0, -1.0, TIPPED_ANGLE)])
    # Alone it tips lower; held, at the layer whose direction is asked.
    stability.check = lambda part, supports, *rest: tipping if supports else tipping._replace(height=5.0)
    try:
        notes = []
        for sides in ([main], [main, counter]):
            feature.supports_of = lambda part_obj, document, sides=sides: ([(Part.makeBox(1, 1, 1), 0.0)], sides)
            box = doc.addObject("Part::Feature", "Fake")
            box.Shape = Part.makeBox(10, 10, 10)
            notes.append(feature.stability_of(box, FinParams())[1])
            doc.removeObject(box.Name)
    finally:
        feature.supports_of, stability.check = real_supports, real_check
    at = (tipping.layer + 1, tipping.height)
    expect(notes == [App.Qt.translate("FinSnap", analysis.NOTE_AWAY_FROM_FINS) % at,
                     App.Qt.translate("FinSnap", analysis.NOTE_TOWARDS_FINS) % at],
           "tipping away from its fins it is told to add a counter fin; towards its counter fin, not: %s" % notes)


def bridges_apart(doc):
    """A face a bridge lies under is no overhang: its risk is its span. The
    bridges are rated by the limits and kept in a check of the part."""
    width, depth, height, gap, slab = 5.0, 10.0, 10.0, 8.0, 2.0
    spanned = doc.addObject("Part::Feature", "Spanned")
    spanned.Shape = Part.makeBox(width, depth, height).fuse(
        [Part.makeBox(width, depth, height, V(width + gap, 0, 0)),
         Part.makeBox(2 * width + gap, depth, slab, V(0, 0, height))]).removeSplitter()
    doc.recompute()
    spans = feature.bridges_of(spanned, doc, FinParams())
    under = {"Face%d" % number for found in spans for number in found.faces}
    hanging = [name for name, _ in feature.overhangs_of(spanned, doc, FinParams())]
    expect(len(spans) == 1 and spans[0].level == limits.CRITICAL and under and not under & set(hanging),
           "the underside of a slab across a gap is a critical bridge, no overhang: %s, %s" % (under, hanging))
    notes = analysis.bridge_notes(spanned, spans)
    expect(len(notes) == 1 and notes[0][1] == sorted(under), "the bridge is said once, naming the face it lies under")
    checked = check.record(spanned, [], check.BRIDGES, analysis.CLOSE, notes[0][0], None, bridges=spans)
    expect(not checked.CriticalBridges.isNull() and checked.UnprintableBridges.isNull()
           and checked.Label.endswith(spanned.Label), "a bridge check keeps the critical bridge of the part")
    doc.removeObject(checked.Name)
    # The slab reaching past the piers at the back: the bridge spans the gap,
    # the rest of its underside overhangs, flat over the bed, too flat to print.
    reaching = doc.addObject("Part::Feature", "Reaching")
    reaching.Shape = Part.makeBox(width, depth, height).fuse(
        [Part.makeBox(width, depth, height, V(width + gap, 0, 0)),
         Part.makeBox(2 * width + gap, depth + depth, slab, V(0, 0, height))]).removeSplitter()
    doc.recompute()
    spans = feature.bridges_of(reaching, doc, FinParams())
    rated = feature.overhangs_of(reaching, doc, FinParams())
    under = {"Face%d" % number for found in spans for number in found.faces}
    expect(spans and under and all((name, limits.UNPRINTABLE) in rated for name in under),
           "an underside reaching past the bridge still overhangs, too flat to print: %s, %s" % (under, rated))
    covered = {"Face%d" % number for found in feature.bridges_of(spanned, doc, FinParams()) for number in found.covered}
    plain = {name for name, _ in feature.overhangs_of(spanned, doc, FinParams(), False)}
    expect(covered and covered <= plain, "without bridges looked for, a face a bridge covers is rated as an overhang")
    # The bridges kept for one part as it stands stay bounded, however many
    # beads are tried.
    for step in range(KEPT + BEADS_PAST_KEPT):
        feature.bridges_of(spanned, doc, FinParams(bead_width=FinParams().bead_width + step * BEAD_STEP))
    kept = analysis._analysis(spanned, FinParams())[analysis.BRIDGES]
    expect(len(kept) == KEPT, "at most %d bridges are kept for a part as it stands: %d"
           % (KEPT, len(kept)))
    doc.removeObject(reaching.Name)
    doc.removeObject(spanned.Name)


def stability_by_limits(doc):
    """A part standing far from tipping by the built-in tipping margin is at
    risk of tipping by a wider one set in the preferences."""
    box = doc.addObject("Part::Feature", "Margined")
    box.Shape = Part.makeBox(*BOX)
    doc.recompute()
    level, _, shown = feature.stability_of(box, FinParams())
    expect(level == analysis.STANDS, "a box lying on the bed stands, its tipping angle %.1f degrees" % shown.angle)
    limits.save(limits.Limits(tipping_angle=shown.angle + WIDER_ANGLE))
    try:
        level = feature.stability_of(box, FinParams())[0]
        expect(level == analysis.CLOSE, "with a larger tipping angle set, the same box is at risk of tipping")
    finally:
        limits.reset()
    # Its check, of a part without fins, which no rebuild of fins reaches,
    # goes out of date once the limits change.
    checked = check.record(box, [], check.STABILITY, level, "note", None)
    feature.follow_limits()
    expect(checked.OutOfDate and feature.TOUCHED not in checked.State,
           "new limits put the check of a part without fins out of date")
    doc.removeObject(checked.Name)
    doc.removeObject(box.Name)


def check_objects(doc):
    """A check in the tree goes out of date once fins of its part are built
    anew, also fins made after it, and once the body its part lies in moves;
    checking again fills the same object, up to date."""
    cube = doc.addObject("Part::Feature", "Checked")
    cube.Shape = tilted_cube()
    doc.recompute()
    found = check.record(cube, [], check.STABILITY, analysis.STANDS, "note", None)
    again = check.record(cube, [], check.STABILITY, analysis.STANDS, "note again", None)
    expect(found is again and not found.OutOfDate and found.Result == "note again"
           and feature.TOUCHED not in found.State,
           "checking a part again fills the same check, up to date and not touched")
    fins = feature.create(cube, face_name(cube.Shape, lower_left_face(cube.Shape)))
    doc.recompute()
    expect(found.OutOfDate, "fins made after a check put it out of date")
    doc.removeObject(fins.Name)
    doc.removeObject(found.Name)
    doc.removeObject(cube.Name)

    body = doc.addObject("PartDesign::Body", "CheckedBody")
    box = body.newObject("PartDesign::AdditiveBox", "CheckedBox")
    doc.recompute()
    inside = check.record(box, [], check.PART, analysis.STANDS, "note", None)
    expect(inside.Container is body and inside.Part is box, "a check of a part in a body links the body as well")
    body.Placement = App.Placement(V(5, 0, 0), App.Rotation())
    doc.recompute()
    expect(inside.OutOfDate, "moving the body of the part puts its check out of date")
    loose = doc.addObject("Part::Feature", "Loose")
    loose.Shape = tilted_cube()
    first = check.record(loose, [], check.STABILITY, analysis.STANDS, "note", None)
    holder = doc.addObject("App::Part", "Holder")
    holder.addObject(loose)
    doc.recompute()
    check.record(loose, [], check.STABILITY, analysis.STANDS, "note", None)
    linked = first.Container is holder
    holder.Placement = App.Placement(V(0, 5, 0), App.Rotation())
    doc.recompute()
    expect(linked and first.OutOfDate, "a part moved into a container after its first check links it once checked "
           "again, and moving the container puts the check out of date")
    doc.removeObject(first.Name)
    holder.removeObject(loose)

    # The levels of overhangs and the tipping margin a check rated by are
    # kept; a check saved before them gets them once filled again.
    flat, steep = Part.makeBox(1, 1, 1).Faces[:2]
    rated = check.record(loose, [], check.PART, analysis.STANDS, "note", None,
                         overhangs=[(flat, limits.UNPRINTABLE), (steep, limits.CRITICAL)])
    expect(len(rated.Overhangs.Faces) == 1 and len(rated.UnprintableOverhangs.Faces) == 1
           and rated.TippingAngle == limits.current().tipping_angle,
           "a check keeps its critical and its unprintable faces apart, and the tipping angle it rated by")
    for name in ("UnprintableOverhangs", "TippingAngle"):
        rated.removeProperty(name)
    check.record(loose, [], check.PART, analysis.STANDS, "note", None)
    expect("UnprintableOverhangs" in rated.PropertiesList and rated.UnprintableOverhangs.isNull(),
           "a check saved by an older version gets the properties added since")
    doc.removeObject(rated.Name)
    doc.removeObject(loose.Name)
    doc.removeObject(holder.Name)
    doc.removeObject(inside.Name)
    doc.removeObject(box.Name)
    doc.removeObject(body.Name)


def error_of_the_build_is_kept(doc):
    """A build that fails says why itself: neither a check of the part run
    after it nor anything tried before the parameters are validated replaces
    its error."""
    cube = doc.addObject("Part::Feature", "Failing")
    cube.Shape = tilted_cube()
    fins = feature.create(cube, face_name(cube.Shape, lower_left_face(cube.Shape)))
    doc.recompute()
    expect(fins.Shape.Solids and not fins.getStatusString().strip("Valid"), "the fins are built before they fail")

    def failing(*_):
        raise ZeroDivisionError("a check that fails")

    checks = ("overhangs_of", "bridges_of")
    kept = {name: getattr(feature, name) for name in checks}
    fins.LayerHeight = 0
    try:
        for name in checks:
            setattr(feature, name, failing)
        doc.recompute()
    finally:
        for name, check_of in kept.items():
            setattr(feature, name, check_of)
    expect("layer_height" in fins.getStatusString() and not fins.Overhangs,
           "parameters refused are named although the checks fail after them, no mark left: %s"
           % fins.getStatusString())
    fins.LayerHeight = d.LAYER_HEIGHT
    doc.recompute()
    expect(fins.Shape.Solids, "the fins are built again with the parameters set right")

    # A part that became an empty shape: the checks have nothing to measure.
    cube.Shape = Part.makeCompound([])
    doc.recompute()
    gone = App.Qt.translate("FinSnap", feature.NOTE_FACE_GONE) % cube.Label
    expect(gone in fins.getStatusString() and not fins.Overhangs,
           "on a part become empty the build says its face is gone, not what a check fails on: %s"
           % fins.getStatusString())
    doc.removeObject(fins.Name)
    doc.removeObject(cube.Name)


def fins_follow_into_a_container(doc):
    """Fins and a check follow their part into a container it is put into
    after they were made, and out of it again: moving the container rebuilds
    the fins where the part stands and marks the check out of date."""
    cube = doc.addObject("Part::Feature", "Grouped")
    cube.Shape = tilted_cube()
    fins = feature.create(cube, face_name(cube.Shape, lower_left_face(cube.Shape)))
    checked = check.record(cube, [fins], check.STABILITY, analysis.STANDS, "note", None)
    doc.recompute()
    checked.OutOfDate = False

    def at_the_part():
        return abs(fins.Shape.distToShape(global_shape(cube))[0] - fins.TineClearance.Value) < d.TOLERANCE

    aside = App.Placement(App.Vector(LINK_ASIDE, 0, 0), App.Rotation())
    inner = doc.addObject("App::Part", "Inner")
    inner.addObject(cube)
    expect(fins.Container is inner and checked.Container is inner,
           "fins and a check link the container their part is put into")
    doc.recompute()
    checked.OutOfDate = False
    inner.Placement = aside
    doc.recompute()
    expect(at_the_part() and checked.OutOfDate,
           "the container moved, the fins stand at the part again and its check is out of date")
    outer = doc.addObject("App::Part", "Outer")
    outer.addObject(inner)
    doc.recompute()
    outer.Placement = aside
    doc.recompute()
    expect(fins.Container is outer and checked.Container is outer and at_the_part(),
           "the container put into another, they link the outer one, and its move rebuilds the fins")
    # Fins whose part lies as before are not written to, so not built anew.
    other = doc.addObject("Part::Feature", "Ungrouped")
    outer.addObject(other)
    expect(feature.TOUCHED not in fins.State, "another object put into the container leaves the fins as built")
    # A container filled with objects no fins link looks at none of the fins
    # of the document, however many there are: what it costs does not grow
    # with them.
    asked = []
    follow_container = feature.follow_container

    def counted(obj):
        asked.append(obj.Name)
        follow_container(obj)

    feature.follow_container = counted
    try:
        filled = doc.addObject("App::Part", "Filled")
        loose = [doc.addObject("App::FeaturePython", "Loose") for _ in range(FILLED_WITH)]
        for one in loose:
            filled.addObject(one)
        filled.removeObject(loose[0])
    finally:
        feature.follow_container = follow_container
    expect(not asked and feature.TOUCHED not in fins.State,
           "a container filled with %d objects no fins link asks nothing of the fins there are: %s"
           % (FILLED_WITH, asked))
    for obj in loose + [filled]:
        doc.removeObject(obj.Name)
    inner.removeObject(cube)
    doc.recompute()
    expect(fins.Container is None and checked.Container is None and at_the_part(),
           "the part taken out of every container, they link none and the fins stand at it")
    # A file saved with the link of before the part was put into a container.
    inner.addObject(cube)
    doc.recompute()
    fins.Container = None
    doc.recompute()
    path = os.path.join(tempfile.mkdtemp(), "grouped.FCStd")
    doc.saveCopy(path)
    reread = App.openDocument(path)
    try:
        again = reread.getObject(fins.Name)
        expect(reread is not doc and again.Container is not None and again.Container.Name == outer.Name,
               "fins read from a file saved with an old link follow their part's container")
    finally:
        App.closeDocument(reread.Name)
        App.setActiveDocument(doc.Name)
    fins.Container = outer
    # The outer of the two deleted: what it held stays, and the fins follow
    # the inner one from then on.
    doc.removeObject(outer.Name)
    doc.recompute()
    linked = fins.Container is inner and checked.Container is inner
    inner.Placement = aside.multiply(inner.Placement)
    doc.recompute()
    expect(linked and at_the_part(),
           "the outer of two containers deleted, they link the inner one, and its move rebuilds the fins")
    for obj in (checked, fins, cube, other, inner):
        doc.removeObject(obj.Name)


def steps_on_the_undo_stack(doc):
    """feature.transaction(): a step of its own, which an error takes back."""
    undo_mode = doc.UndoMode
    doc.UndoMode = 1
    box = doc.addObject("Part::Feature", "Stepped")
    doc.recompute()
    doc.clearUndos()
    try:
        with feature.transaction(doc, "First"):
            box.Label = "first"
        expect(doc.UndoNames == ["First"] and not doc.HasPendingTransaction and box.Label == "first",
               "what is done in a transaction is one step on the undo stack: %s" % doc.UndoNames)
        try:
            with feature.transaction(doc, "Failing"):
                box.Label = "failing"
                raise ZeroDivisionError("a step that fails")
        except ZeroDivisionError:
            pass
        expect(doc.UndoNames == ["First"] and not doc.HasPendingTransaction and box.Label == "first",
               "an error in a transaction puts back what it changed and leaves no step open: %s" % doc.UndoNames)
        doc.openTransaction("Under way")
        box.Label = "under way"
        with feature.transaction(doc, "Second"):
            box.Label = "second"
        expect(doc.UndoNames == ["Second", "Under way", "First"] and not doc.HasPendingTransaction,
               "a step under way is ended as a transaction opens: %s" % doc.UndoNames)
    finally:
        doc.UndoMode = undo_mode
    doc.removeObject(box.Name)


def fins_on_a_link(doc):
    """A link to a part takes fins as the part itself does, where the link
    puts it: keeping the placement of the linked part or with one of its own,
    at the top of the document or in a container."""
    cube = doc.addObject("Part::Feature", "Linked")
    cube.Shape = tilted_cube()
    tilt = App.Placement(cube.Placement)
    name = face_name(cube.Shape, lower_left_face(cube.Shape))
    aside = App.Placement(App.Vector(LINK_ASIDE, 0, 0), App.Rotation())
    group = doc.addObject("App::Part", "LinkGroup")
    group.Placement = App.Placement(App.Vector(0, -LINK_ASIDE, 0), App.Rotation())
    made = []
    for what, placement, keeps, container in (("keeping the placement of its part", aside, True, None),
                                              ("with a placement of its own", aside.multiply(tilt), False, None),
                                              ("in a container", tilt, False, group)):
        link = doc.addObject("App::Link", "Link")
        link.LinkedObject = cube
        link.LinkTransform = keeps
        link.Placement = placement
        if container is not None:
            container.addObject(link)
        doc.recompute()
        fins = feature.create(link, name)
        doc.recompute()
        expect(fins.Shape.Solids and abs(fins.Shape.distToShape(global_shape(link))[0] - fins.TineClearance.Value)
               < d.TOLERANCE and fins.Shape.distToShape(global_shape(cube))[0] > LINK_ASIDE / 2,
               "a link %s takes fins where it stands, not where its part does" % what)
        owner = outermost(link)
        owner.Placement = aside.multiply(owner.Placement)
        doc.recompute()
        expect(fins.Shape.Solids and abs(fins.Shape.distToShape(global_shape(link))[0] - fins.TineClearance.Value)
               < d.TOLERANCE, "the fins follow a link %s moved afterwards" % what)
        made += [fins, link]
    # A link to nothing has no shape to ask: it lies where it is put itself.
    empty = doc.addObject("App::Link", "Link")
    empty.Placement = aside
    group.addObject(empty)
    doc.recompute()
    expect(global_placement(empty).isSame(group.Placement.multiply(aside), d.TOLERANCE),
           "a link without a shape lies where its own placement and its container put it")
    for obj in made + [empty, group, cube]:
        doc.removeObject(obj.Name)


def fins_follow_the_body(doc):
    """Fins under a face of a Pad stand under the face of its Body, and
    follow a chamfer or a fillet added after them: rebuilt on the new shape,
    the face found again by its plane; a pocket cutting the face away whole
    is said."""
    body = doc.addObject("PartDesign::Body", "Followed")
    sketch = body.newObject("Sketcher::SketchObject", "FollowedSketch")
    sketch.AttachmentSupport = [(body.Origin.OriginFeatures[XY_PLANE], "")]
    sketch.MapMode = "FlatFace"
    length, width, height = BOX
    corners = [V(0, 0, 0), V(length, 0, 0), V(length, width, 0), V(0, width, 0)]
    for i, corner in enumerate(corners):
        sketch.addGeometry(Part.LineSegment(corner, corners[(i + 1) % len(corners)]))
    pad = body.newObject("PartDesign::Pad", "FollowedPad")
    pad.Profile = sketch
    pad.Length = height
    doc.recompute()
    shape = global_shape(pad)
    edge = [i for i, e in enumerate(shape.Edges, 1) if e.BoundBox.ZMax < d.TOLERANCE and e.Length == length][0]
    body.Placement = orient.tilt(shape, shape.Edges[edge - 1], d.TILT_ANGLE).multiply(body.Placement)
    doc.recompute()
    tilted = global_shape(pad)
    leaning = [i for i, f in enumerate(tilted.Faces, 1) if f.normalAt(0, 0).z < -d.TOLERANCE
               and abs(f.normalAt(0, 0).y) > d.TOLERANCE]
    fins = feature.create(pad, "Face%d" % leaning[0])
    doc.recompute()
    expect(fins.Base[0] is body and fins.BasePlane, "fins under a face of a Pad stand under the face of its Body")
    # Saved by an older version, linking the Pad and keeping no plane: linked
    # to the Body once opened.
    fins.Base = (pad, ["Face%d" % leaning[0]])
    fins.removeProperty("BasePlane")
    fins.Proxy.onDocumentRestored(fins)
    expect(fins.Base[0] is body and fins.BasePlane, "fins saved linking the Pad link its Body once opened")
    # Linked to another face, as Quick fins, Cancel or a change by hand do:
    # the plane follows, so the fins stand under that face.
    first = fins.Base[1][0]
    other = next("Face%d" % i for i, f in enumerate(global_shape(body).Faces, 1)
                 if f.normalAt(0, 0).z < -d.TOLERANCE and "Face%d" % i != first)
    fins.Base = (body, [other])
    doc.recompute()
    expect(other in fins.CarriedFaces, "fins linked to another face stand under it: %s" % list(fins.CarriedFaces))
    fins.Base = (body, [first])
    doc.recompute()

    for kind, prop in (("PartDesign::Chamfer", "Size"), ("PartDesign::Fillet", "Radius")):
        changed = body.newObject(kind, kind.split(":")[-1])
        changed.Base = (pad, ["Edge%d" % edge])
        setattr(changed, prop, 2)
        doc.recompute()
        part = global_shape(body)
        expect(fins.Shape.Solids and abs(fins.Shape.BoundBox.ZMin - bounds(part).ZMin) < d.TOLERANCE
               and fins.Shape.common(part).Volume < d.TOLERANCE,
               "after a %s on the edge it stands on, the fins are rebuilt on the bottom of the part, clear of it: "
               "%.3f, %.3f" % (kind, fins.Shape.BoundBox.ZMin, bounds(part).ZMin))
        body.removeObject(changed)
        doc.removeObject(changed.Name)
        doc.recompute()

    # A face cut away whole: no face is left in its plane, here as a plane kept
    # beside the part.
    point, normal = fins.BasePlane
    fins.BasePlane = [point - normal * height, normal]
    doc.recompute()
    gone = App.Qt.translate("FinSnap", feature.NOTE_FACE_GONE) % body.Label
    expect(gone in fins.getStatusString(), "a face cut away whole is said: %s" % fins.getStatusString())
    doc.removeObject(fins.Name)


def main():
    doc = App.newDocument("FinSnapTest")
    cube = doc.addObject("Part::Feature", "Cube")
    cube.Shape = tilted_cube()
    name = face_name(cube.Shape, lower_left_face(cube.Shape))

    fins = feature.create(cube, name)
    doc.recompute()
    expect(fins.Shape.Solids, "the object has a shape after recompute")
    expect(fins.ResultFinCount == 1, "result shows one fin")
    expect(abs(fins.ResultHeight.Value - 11.2) < d.TOLERANCE, "result shows the fin height")

    # A file saved when fins could also be merged into the part: the property goes as it is read.
    fins.addProperty("App::PropertyEnumeration", feature.CONNECTION_OF_OLD)
    fins.Proxy.onDocumentRestored(fins)
    expect(feature.CONNECTION_OF_OLD not in fins.PropertiesList, "the connection of an old file is dropped")

    path = os.path.join(tempfile.mkdtemp(), "finsnap.3mf")
    export_3mf.write(path, [("cube", cube.Shape), ("cube_fins", fins.Shape)])
    with zipfile.ZipFile(path) as archive:
        model = archive.read("3D/3dmodel.model").decode()
    expect(model.count("<object ") == 2, "3MF holds two objects")
    expect('name="cube_fins"' in model, "objects keep their names")
    from freecad.finsnap.version import application, version
    expect(version() == PACKAGE_VERSION, "the workbench reads its version from package.xml")
    expect('<metadata name="Application">%s</metadata>' % application() in model,
           "the 3MF names FinSnap and its version")
    expect('<metadata name="CreationDate">' in model, "the 3MF carries its creation date")
    padded_box_in_body(doc)
    t_profile_in_part(doc)
    saved_standard(doc)
    lost_face(doc)
    marks_without_face(doc)
    edit_fins(doc)
    turned_tube(doc)
    three_fins_on_tube(doc)
    split_tube(doc)
    halves_kept_beside_fillet(doc)
    counter_under_disc(doc)
    counter_bridges_bore(doc)
    counter_beside_bore(doc)
    counter_on_thin_tube(doc)
    counter_under_slot_end(doc)
    tapered_pad(doc)
    warnings_and_old_files(doc)
    stood_again_after_laid_flat(doc)
    checks_share_starts(doc)
    kept_islands(doc)
    stability_raised_and_counter(doc)
    check_objects(doc)
    stability_by_limits(doc)
    bridges_apart(doc)
    fins_follow_the_body(doc)
    error_of_the_build_is_kept(doc)
    fins_on_a_link(doc)
    steps_on_the_undo_stack(doc)
    fins_follow_into_a_container(doc)
    step_with_offset_curves()
    step_without_import()
    print("all checks passed", file=sys.__stdout__)


run(main)
