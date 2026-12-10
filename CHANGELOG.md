<!--
SPDX-FileCopyrightText: 2026 Maik-0000FF
SPDX-License-Identifier: GPL-3.0-or-later
-->

# Changelog

All notable changes to FinSnap are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.19.2] - 2026-12-10

### Changed

- The README describes the installation from the Addon Manager, which now lists FinSnap

### Fixed

- The Addon Manager no longer reports on installation that FinSnap requires Import, which is not available (#290)
- A FreeCAD built without the Import module lacks only the STEP export, which says so, instead of every command of FinSnap (#290)

## [0.19.1] - 2026-11-26

### Added

- A security policy, SECURITY.md: a security problem is reported privately on GitHub, not as a public issue (#211)

### Changed

- The Addon Manager finds FinSnap by seven tags instead of two: 3d-printing, fdm, support, support-fins, slicer, 3mf and step (#211)

## [0.19.0] - 2026-11-26

### Changed

- The tines touch the part by default: the built-in gap is 0.25 mm and the tine clearance 0, so the slicer joins the tines to the face, which held better in test prints than a clearance. The ends of the tines of a side fin under a round side follow the side more closely and no longer reach into it

### Fixed

- The export asks before it replaces a file: the extension is added after the save dialog, so a file of that name was overwritten without a question. No opens the dialog again at that file (#205)
- Saving a profile or the check limits no longer loses what was saved when a value cannot be stored: a fraction or a switch in a field of whole numbers, text in a number field or a whole number past 32 bits is refused before anything is cleared (#204)
- OK in the panel and choosing a way to stand act on the document of the fins, not the active one: with another document in front, that one was recomputed and its view turned (#201)
- Quick fins on a side beside a chamfer stands the part on that side: the side was taken for a chamfer, and the fins went under the chamfer (#272)
- Transform and the colours per face from the context menu of the fins no longer open the panel of the fins (#200)

### Removed

- The merged connection: fins merged into the part were prone to faults, and tines touching the face are joined to the part by the slicer. The Connection property and its choice are gone; a file saved with one drops it as it is read (#275)

## [0.18.1] - 2026-11-15

### Fixed

- A fin is no longer built lower than its foot, which gave an invalid solid without any error: a fin height set below the foot is refused, and a fin that would end below it, with a single tine under the top of the foot or a height of its own, is as high as its foot (#192)
- A side fin under a round side that the part comes too close to just above its foot no longer stops the build with an internal error: with no tine left above the top of its foot, it is left out with a warning, as one with no tine left at all
- Fins that fail to build say why themselves: the overhangs and bridges of the part, looked for after the failure, no longer replace its message with an error of their own, as "Bnd_Box is void" on a part that became empty, and parameters out of range are named before anything is built (#195)
- A part that is a link (App::Link) takes fins: adding fins to a face of a link failed with an AttributeError. The fins stand where the link puts its part, with the placement of the linked part where the link keeps it, also in a container, and follow the link when it is moved (#194)
- The ends of the tines of a side fin under a round side no longer keep the contour of an earlier build, with another gap or another place of the fin; no part is known on which this changed the fins (#197)
- Cancel in a panel opened by a double click leaves no step on the undo stack: the values were put back after the step of the edit was ended, which left a step behind that Undo and Redo walked through (#199)
- Undo after the last fin was deleted in the 3D view stands the part again with its fins: the part laid back stood outside the step of the Delete, so Undo brought the fins back under a part lying flat (#199)
- A command that fails halfway leaves nothing behind: Quick fins that failed while the part was stood or the fins were made left the part stood and a step open on the undo stack. Quick fins now says why and puts the part back, and Stand on edge, Lay flat again and the fins deleted or cancelled in the panel take back what they did when they fail (#199)
- Check stability, Check bridges, Check part and a double click on a check are steps on the undo stack, which Undo takes back, as is Check stability in the panel of fins just made; during the edit after a double click on fins they are part of its step, kept by OK and dropped by Cancel (#199)
- Fins follow a part put into a container after they were made: moving the container rebuilds them where the part stands, where they stayed behind and showed as up to date. They link the outermost container their part lies in as it is put into one, taken out, its container put into another or a container round it deleted, a check of the part is marked out of date the same way, and fins of a file saved before are set right as it is read (#193)
- Stand on edge, Quick fins, Add fins and Add counter fin are inactive while a task panel is open: Add counter fin run beside the open panel of fins was put back by Cancel without a word, and the fields of the panel never showed it. Lay flat again stays active, as it closes the panel itself (#202)

## [0.18.0] - 2026-11-14

### Changed

- Bridges are found much faster: the lines across a free region are laid by arithmetic on its outline instead of a cut for every direction tried. Stairs of 40 steps under a slab take 0.8 s instead of 5.0 s, a round table in 500 flat sides, as a part from a mesh has them, 2.5 s instead of 10.4 s. A line touching the tip of a hole is no longer cut in two there, which gave too short a span. A span under a curved outline may differ by hundredths of a millimetre
- The layers of a part are cut several at a time for its islands and bridges, at most eight, fewer on a part of many faces. With the faces of the part read once, the bridges of stairs of 40 steps take 0.5 s instead of 1.0 s, those of a comb of 40 teeth 5.4 s instead of 11.5 s, its islands 3.8 s instead of 4.4 s
- The islands and the bridges of a part share the cuts of its layers, and the bridges worked out again, as when fins are changed, take them as they were cut: for stairs of 40 steps under a slab both checks take 0.8 s instead of 1.2 s and the bridges again 0.2 s instead of 0.5 s. The cuts are kept for the part as it stands that was checked last, up to 20000 edges, some forty to eighty megabytes, and dropped when a document is closed
- The first layers of the islands of a part, shown in the air, are cut out of it together, up to 256 in one cut, instead of in a cut of the whole part for each island: the islands of a comb of 200 teeth take 5.5 s instead of 18.7 s, those of one of 60 teeth 1.3 s instead of 2.3 s, a single island 0.02 s as before
- The lowest points of a part and the cuts of its layers are sorted by their boxes before the kernel is asked where an island starts, which tells most on round undersides, whose mesh has many lowest points: the islands of a comb of 200 round teeth take 3.7 s instead of 16.1 s, of 60 round teeth 0.9 s instead of 1.9 s, of 200 square teeth 4.5 s instead of 5.4 s
- The faces a bridge lies under are told by the box around its free region before the kernel measures how far their corners are from it, and the lines of a region under no face that counts are not laid: the bridges of 64 tables side by side take 4.1 s instead of 16.0 s, with every second top carried by fins 3.1 s instead of 10.1 s
- A free region of a layer is cut by the faces below near it alone, and its lines are checked against the supports near it alone, both picked by their boxes: the bridges of 64 tables side by side take 1.8 s instead of 4.3 s, of 196 tables 6.7 s instead of 36.6 s, stairs of 40 steps and a single table as before
- The check of the stability clips the triangles crossing a layer all at once instead of one at a time, which tells on round walls, whose triangles reach over their whole height: 36 tables on round legs take 0.33 s instead of 1.2 s, a part that tips over early 0.012 s instead of 0.030 s, a plain box 4.8 ms instead of 5.3 ms
- The contour a fin under a round side follows is worked out on arrays, all the pieces of a cut and all heights at once, instead of a piece and a height at a time: three fins on a stepped shaft with fillets are built in 12.4 s instead of 18.2 s, one fin there with every recess followed in 1.1 s instead of 2.3 s. What is built is the same
- The marks on a part, for its overhangs, its islands and its bridges, are drawn once a build, each kind as the property it hangs on is written, instead of all of them again for each of seven properties: on a part with a hole and fillets that is 0.06 s a build instead of 0.4 s
- A place where a fin would stand in what of the part stands out in front of the face is told from points of the fin, before the fin is built and its tines are measured against the part: Quick fins on the fillet of a round part, where two large faces take no fin at all, takes 18 s instead of 61 s (#243)
- How wide a planar face of straight edges is at a height, and where it lies under a fin, is worked out from its corners instead of cut by the kernel; a cut through a corner or along an edge, and every other face, is cut as before: Quick fins on the fillet of a round part takes 12 s instead of 20 s (#243)
- Whether a point of a fin lies in what of the part stands out in front of the face is told on a mesh of it, the points of a place at once, and asked of the kernel only where the mesh cannot tell, near its surface: Quick fins on the fillet of a round part takes 8.5 s instead of 10.7 s, and what it finds is the same (#243)
- What stands out in front of a face is meshed for that only once the kernel has taken as long for it as a mesh costs to make, and was slow at it: a dome, of which the kernel tells a point in no time, and a solid asked of a few points are no longer meshed for nothing. A fin under a face with a dome of 400 mm radius is built in 2.9 s instead of 3.3 s, with one of 2 m radius in 27 s instead of 29 s (#247)
- Whether a fin stands clear of the part is measured by its body and each of its tines, a tine against the faces of the part near it alone, instead of the fin whole, its many faces held against every face of the part: Quick fins on the fillet of a round part takes 7.8 s instead of 8.4 s (#243)
- The end of a tine is measured against the faces of the part near it alone instead of all the faces the fins carry, which on a round part are all it has: Quick fins on the fillet of a round part takes 6.7 s instead of 7.8 s (#243)
- The panel Quick fins opens shows the fins as the command built them instead of building them again: Quick fins on the fillet of a round part takes about 0.6 s less (#243)
- The fins built last are kept and handed out again where the same part, face, parameters and changes by hand are asked for, and what tells a part from another is worked out once while the same part is asked, so Quick fins no longer builds anew the fin its search built: on the fillet of a round part it takes about 0.5 s less, and what is built is the same (#243)

### Fixed

- FreeCAD no longer freezes while a fin is dragged: a build tried to see whether the fin can stand lets FreeCAD's progress fire the timers of the panel, and one of them started a second build inside the first, which never returned. The timers, and what the panel does once an arrow is let go, now wait while FinSnap builds fins or checks a part, whoever asked for it, and while FreeCAD shows the progress of any operation
- After an arrow is let go while its fins are still being built, the view turns with the middle mouse button right away again: FreeCAD drops the release of the mouse while it builds, so the navigation went on taking the left button as down until the next left click. The release is now sent to the view once the loss is noticed (#233)
- Fins kept while their part is laid flat again are rebuilt at the part once it stands again, instead of turned off it and reaching below the bed; a placement set on the fins by hand no longer moves them off the part either, and one held by an expression is named in a warning
- Islands and bridges are found when the underside lies right on the middle of a layer or within the tolerance of it, which they were not for every second tenth of a millimetre with 0.2 mm layers; just below a middle the check of the islands failed with "Null shape". Where something starts near the middle of a layer, what carries it is now cut a little under that middle
- No tine sits on a fillet at the upper end of a round side any more, nor on a chamfer or a cone there that leans over the bed still and is lower than 5 mm: it turns away from the fin and needs no hold, so the tines end below the edge of the side, as before 0.14.0. A part of its own above the side, a collar and a side going on in another face keep their tines. The tines of such a fin lie at other heights than before: a fin height set by hand on it is undone with a note when the fins are built next (#222)

## [0.17.0] - 2026-11-10

### Changed

- A fin left out, over a hole or by a boss, no longer counts as a neighbour: the fins planned after it may move into its place, and the feet of the fins beside it grow as wide as they hold clear of the part (#182)

### Fixed

- A boss or anything else of the part standing out of a planar face where a fin is planned no longer stops the build with "the fins overlap the part": the fin moves along the face to the nearest place clear of it, or is left out with a warning where there is none; a fin moved onto it by hand is refused (#182)
- A tine left out where the face narrows is named as "narrower there than the fin" only where the face under the fin is; where it is wider than the fin but too narrow for a fin and its end insets, the warning says so and names the width a fin needs (#183)

## [0.16.1] - 2026-11-09

### Fixed

- A fin that finds its own place, one holding more with the tine restart on, or one where a tine finds the face at all, now searches the whole face instead of only the stretch every tine of the face shares, such as the narrow web of a T it stands on (#168)
- The fin under a round side that starts above the bed follows a thinner part the side stands on again, its tines resting there, instead of going on in the line of the side past it, as since 0.15.0

## [0.16.0] - 2026-11-07

### Added

- Named profiles in the task panel: **Profile** keeps sets of all the values under names of their own, made, renamed, deleted and chosen there. Choosing one sets the fields, but for the placement and the number of fins, and is the start of new fins from then on, until Cancel; the standard saved so far is the standard profile, and **Save as standard** is now **Save to profile** (#77)

### Fixed

- FreeCAD could freeze when fins were rebuilt with their task panel open, as on switching the checks while editing: a timer of the panel started a build in the middle of the rebuild
- Quick fins takes the side of a regular prism, such as a hexagon shank, as the face for the fins instead of a chamfer: the part stands on its largest flat end with the fin under that side; laid on the side, as before, stays among the ways in the table
- With the tine restart on, a fin no longer stays on a short stretch of the face above a recess: it moves to the nearest place, within the stretch the fins are planned on, where its tines hold at least twice the height of the face. A fin moved by hand or placed on a corner stays (#109)
- With the tine restart on, fins on a face that starts above the bed and is narrow there, as the end of a disc, are no longer crowded together, fewer than planned, or refused as not fitting side by side (#109). Saved fins on such a face can shift along it when rebuilt, also those moved by hand, as the place a hand move counts from changes
- With the tine restart on, tines are spread only as high as the face reaches under the whole fin, so a face narrowing towards its ends no longer costs tines and leaves wider gaps; a notch in its side at mid height still can (#109)
- With the tine restart on, the warning about tines left out on a narrow face names only tines a fin lacks. Fins that moved by themselves keep their feet clear of each other, and a height set by hand no longer sends such a fin back (#109)

## [0.15.0] - 2026-11-05

### Added

- Two or three fins under the whole round side of a part standing on its rim (**Fins under a round side**, one by default): one parallel to the lowest line on each side, **Angle of the side fins** round from it (30 degrees, at most 45), with or without the one under that line, for a wider footprint against tipping sideways. The side fins need **Follow the contour**, their flanks follow the radius of the side so the gap stays the same across them, and their tines stay level but run straight at its axis, like rays, the shortest way across the gap, ending on the side; where a step, a cone or a fillet comes closer they stand further out or end lower. Where the part stands on a fillet or chamfer, fins go on in the line of the side down to their foot, with no tines there. A side fin stands upright on its foot, which is at most as wide as to the lowest line and starts further out where the part leaves no room, tines there left out with a note; one that finds no room is left out with a note. Each fin holds the part from its own lowest tine in **Check stability**. Feet that overlap are joined on export, so a STEP file split to objects does not print the overlap twice. The arc of the fin under the lowest line turns the part; the straight arrow of a side fin moves that fin, with Shift held while dragging both, up to 45 degrees round; with a side fin chosen, a field of its own turns the part (#43)

### Changed

- Fins are checked against the part one by one, each once for its shape: building many fins takes a fraction of the time, 100 straight fins some 9 s instead of minutes.

### Fixed

- A right click in the field at an arrow no longer closes the field or leaves the 3D view panning (Blender navigation) until the next right click.

## [0.14.0] - 2026-11-03

### Added

- The fin under the round side of a part standing on its rim follows the contour of the part up to its top, over steps, cones, fillets and curves (**Follow the contour**, on for new fins): its tines rest only where the part faces down, start anew at the bottom of each such stretch, and its inner edge runs inward no steeper than 45 degrees; recesses lower than **Bridge recesses up to** (3 mm) are spanned, and so is a pocket in one face that no tine rests in, and over faces looking up it keeps **Gap without tines** (1 mm) from the part
- In the table of ways of Quick fins, a cell with islands is shaded red, as an unprintable overhang is, its tooltip saying how many
- Removing the last main fins while a counter fin is left keeps the fins object: the counter fin becomes the main fin, with its changes by hand, and the part stays as it stands (#142)

### Changed

- The fin stays at the gap from the face, whatever the tine clearance: the tines are as much shorter, a clearance as large as the gap is refused, and the warning about short tines counts the clearance and names the gap that makes them long enough, or asks for a narrower bead where no gap up to 2 mm does. Fins saved with a tine clearance keep their values and stand as much closer to the part; fins saved with a clearance as large as the gap or larger no longer build until it is set smaller; fins saved before the tine clearance existed get the built-in 0.05 mm
- The gap is at most 2 mm, its field in the panel stops there and its tooltip names the range; longer tines do not print straight. Fins saved with a larger gap no longer build until it is set smaller, and their panel shows 2 mm, taken as such once it is applied
- Built-in gap 0.3 mm and tine clearance 0.05 mm, from a test print (were 0.25 mm and 0): tines 0.25 mm long, ending short of the part, so the slicer prints tine and part as separate beads
- A number typed into a field of the task panel, or stepped with the mouse wheel or the arrow keys, is taken on Enter or on leaving the field, not once typing pauses or at every step: clearing "20" to type "5" no longer rebuilds the fins on the way (#140)
- The field a double click on an arrow opens takes its value on a click elsewhere too, as the fields of the panel do; Escape alone drops it

### Fixed

- A task panel closed lets go of its 3D view, so a panel opened after its document was closed can no longer find that view, already deleted, in place of its own (#146)
- A cylinder with a fillet round its rim stands on that rim; Quick fins no longer falls back to a smaller rim on its axis
- Quick fins on the side of a part with rounded corners no longer stops with "undefined curve type"

## [0.13.0] - 2026-11-02

### Added

- A double click on an arrow in the 3D view lays a field over the view just past the tip of the half clicked (a click with the mouse shaking within the drag distance of Qt still counts, and an arrow is dragged only once the mouse leaves it, so a short drag no longer moves the fin and drops it back), with the value, unit and limits of its field in the task panel: Enter takes what is typed as that field does, Escape or a click elsewhere drops it; the field stays at the arrow while the view turns or zooms (#88)

### Fixed

- The arrows no longer flash an end the fin cannot go to before it is taken away: until where it can go is tried, an arrow shows the ends found before for the fin as it stands, else only those there is a step to, so the arrow up of a fin at its highest tine shows no end up from the start

### Removed

- The Mesh to solid command: it ran the three commands of the Part workbench that do the same, Shape From Mesh, Convert to Solid and Refine Shape, and stalled FreeCAD on a large STL; the README says how to turn an STL into a solid with them

## [0.12.0] - 2026-11-02

### Added

- `tools/time_checks.py` times each check, overhangs, islands, bridges and stability, on the test parts and on given documents, and lists the calls that cost most (#114)
- The table of ways Quick fins found shows again when its fins are opened later with a double click, folded away so the panel opens at once, worked out anew once unfolded from where the part stood before, the way it stands in marked, as long as it still stands one of them; Cancel after choosing another puts the part back as it stood when the ways were unfolded
- The end of every tine is measured on the face of the part itself, not on the plane it was planned on: a tine whose end misses the face, or reaches into the part, by more than 0.05 mm beyond the tine clearance is named in the warnings and marked, on a round side, a face a STEP file brings in halves and a solid converted from a mesh alike (#108)

### Changed

- The stability check works out the centres of mass of the part from one mesh of it instead of a cut for every millimetre of height, up to eight times faster on a large part (#114)
- The stability check sums the mesh of the part with numpy, which FreeCAD ships, about twice as fast again; numpy is named as a dependency in `package.xml` (#128)
- Islands and bridges cut each layer they look at with one thin boolean cut instead of a slice, up to twice as fast on a part of many faces, finding the same (#114)

### Fixed

- Quick fins on a flat face without a straight edge, such as the round end of a disc, leans it 45 degrees over the bed with the part resting on its lowest point, a fillet round the face included; it was refused, saying the part cannot stand so

## [0.11.0] - 2026-10-31

### Added

- Fins under part of a curved side, such as the half round end of a slot or a convex fillet, wherever its lowest line lies on it: one fin under that line, which stays there, its place along the face neither typed nor dragged; a counter fin goes under such a side too, or under a flat face when the main fin stands under one; a curved side that does not reach round to its lowest line, or curves inward, is refused, saying why
- In the 3D view, the left and right arrow keys move the fin with the arrows along the face, one step of its field, the way the face runs on the screen (to the right seen from outside the face where it runs into the screen), a key held in one move once its repeats pause, and as far as the fin can stand where it would go past it; Shift with the up or down arrow key steps its height to the next tine that finds the face (#79)
- Quick fins offers part of a curved side as well where the fins go under the largest leaning face, so a large half round end can come before a smaller flat face

### Changed

- The README notes that part and fins must reach the slicer as separate objects or parts, as Export 3MF and Export STEP write them: as one mesh, the slicer closes a tine clearance below about 0.1 mm across the layer

### Fixed

- A fin moved by hand towards the end of a face that narrows at its bottom or top, such as the end face of a slot, keeps its tines where the face is wide enough under it, only the narrow ones left out with a warning; it was refused as if a hole lay under every tine, once it left the stretch the narrowest tine of the face allows
- A fin moved by hand where the face is narrower than it at every tine is refused saying so, no longer naming a recess or hole under every tine

## [0.10.0] - 2026-10-30

### Added

- Check bridges, in the toolbar: faces spanning a gap between supports on the layer below, at two or more sides, measured as a slicer bridges them, across the gap in the direction where most lines rest on both ends; rated by the check limits, critical over 2 mm, not printable over 10 mm (Strict: 2 mm), kept as a bridge check in the tree and shown on the underside of the part; fins warn of them and Check part has a line for them (#102)
- The table of ways to stand a part in Quick fins shows the overhangs and the longest bridge of each way, shaded by level, and leaves out ways with a face or a bridge that does not print while one without is found (#111)
- Check limits, a FinSnap page in Edit > Preferences: a strictness, normal (built in, allows for what common printers manage and for the grip of the first layer) or strict (the geometry alone: what would need support is not printable, a tipping angle of 15 degrees), fills the overhang angles from the bed below which a face is critical or too flat to print, the least overhang area and the tipping angle, which can also be set by hand; saved, they rebuild the fins of every open document and mark every check out of date; also opened by Check limits... in the FinSnap menu (#101)

### Changed

- The badges of the icons are larger, so what is on them reads better; the picture on the export icons sits higher, clear of the name of the format
- Check stability rates by the tipping angle, how far the part would have to lean before it tips, atan(margin / height of its centre of mass), instead of a fixed margin in mm: 5 degrees by default, 15 when strict; the note says the angle, the margin and the acceleration from the side the part withstands, and the colours by height follow the angle (#104)
- Texts and tooltips name stability, overhangs and bridges by the terms of physics and slicers: stands, at risk of tipping, tips over, tipping margin, bridge span; fixed the Cura angle (90 degrees minus the value from the bed); Foot reach and Foot height in the panel; in German Raupe, Neigungswinkel and Abstand Zinke zum Teil (#103)
- A face a bridge covers whole is no longer reported as an overhang; one reaching past the bridge still is (#102)
- Islands while editing is Islands and bridges while editing: off, the bridges are left to Check part as well (#102); switched on, the fins of every open document are checked at once and an open table of Quick fins is rated in place (#113)
- Overhangs are rated in two levels: critical below 45 degrees from the bed, marked yellow, and too flat to print below 30 degrees, marked red; fins, Check part and its check in the tree say and show them apart (#101)

## [0.9.0] - 2026-10-29

### Added

- Check stability, in the toolbar and the task panel: whether a part, with or without fins, stays standing while it is printed, layer by layer as its centre of mass moves, first on its own, then held by its fins from their lowest tine up; it says at which layer it would tip and which way, recommends a counter fin where it tips away from the fins, and shows in the 3D view the part coloured by height from green over yellow to red where it tips, the critical layer cut out of it, and the plumb line over what it stands on (#80)
- Check part, in the toolbar: overhangs, islands and stability of a part at once, with a line for each
- Islands while editing, a switch in the toolbar: off, fins and Quick fins leave islands to Check part, which keeps a large part quick on a slow computer
- Brim width, in the Slicer section: the brim the slicer prints round the part and the fins, which Check stability counts as standing on the bed with them
- Checks are kept in the tree, one for each part and kind, saved with the document: the eye shows or hides what a check shows, deleting it removes it, and once the part, its place or its fins change it is marked out of date, to be checked again with a double click (#94)
- Clicking a note in the task panel selects the fins or faces it names and fits the view to them; tines left out and islands are marked in the selection colour (#78)

### Changed

- On a face that starts above the bed, as above a fillet the part rests on, the lowest tine goes on the first layer from the lower edge of the face up, where its end rests on the face, no longer half a millimetre higher

### Fixed

- Fins under a face of a Pad in a Body follow a chamfer, a fillet or any other feature added to the Body after them: they stand under the face of the Body, rebuilt once it changes, the face found again by its plane where its name changed (#96)
- Fins saved with their task panel open no longer stay see-through green: the file keeps the look they had before editing

## [0.8.0] - 2026-10-29

### Added

- After Quick fins, a table at the top of the task panel lists the other edges the part can stand on, or the other faces the fins can go under, with their length or area and their islands; a click on a row stands the part so, and fins changed by hand are dropped only once the user agrees (#75)
- Fins check the part for islands, where it would start printing in the air with no layer of it below, as a slicer finds them; fins carry no island. A warning names them, and the first layer that would print in the air is shown see-through red. Quick fins takes a way to stand the part without islands where there is one (#75)
- While an arrow on a fin is dragged, its value, the place on the face, the angle on a round side or the height, stands past its tip in the 3D view, as the task panel shows it (#76)

### Fixed

- An arrow, as the arc under the side of a cylinder or tube, that went on following the mouse after its button was let go, is let go with it, back in its colour at rest (#87)

## [0.7.0] - 2026-10-28

### Added

- Quick fins and Stand on edge take a side or rim of a cylinder or tube that a STEP file brings in two halves as one, so such a part stands on its rim with its fin under the side (#45)
- A tine option, Restart tines after a gap, on for new fins: the tines of each fin start at the lower edge of the face under it and above every gap it bridges, spread evenly up to the top of the face, so a short face or one above a bore still gets a fin with tines; fins saved before keep one grid from the bed. A fin height of its own, typed or set with the arrow, is undone with a note when the tines come to lie at other heights, by this option, the tine spacing or the first tine, so the fin ends at its highest tine again (#66)

### Fixed

- On a part whose side and rims a STEP file splits in halves, a flat face split the same way, such as its end face, is taken whole, so its fin stands in the middle of it, opposite the main fin, and not under one half (#65)
- A fin planned over a hole, a groove or the bore of a tube, so that none of its tines would rest on the face, moves along the face to the nearest place where they do, and a note says by how much, instead of being left out (#62)
- A flat face with round edges, such as the end face of a cylinder, is measured along its edges, not only at its corners, so a fin fits under it in any position, not only once the part is turned (#63)
- Add counter fin takes the largest face leaning the other way that a counter fin can be built under, and refuses a face chosen by hand that cannot take one, instead of failing to build the fins and losing the main fin with them (#59)
- A cylinder or tube turned in the task panel and turned back stands exactly where it stood, also after turns finer than the shift is kept (#53)

## [0.6.0] - 2026-10-28

### Added

- Quick fins and Stand on edge stand a cylinder or tube on its rim, with one fin under its side (#36)
- The fin under the side of a cylinder or tube is first put at 0 degrees of the side; the task panel shows and takes its angle round the side, and an arc round the axis turns the part
- The sections of fields in the task panel fold away and open again as they were left; a folded section with a changed value has its header marked

### Fixed

- The README names the Addon Manager menu as FreeCAD shows it and no longer implies that FreeCAD 26.3 is already released
- A fin dragged to a height where it cannot stand is previewed in its true shape instead of stretched, so it no longer looks tilted
- The place and height of a single fin in the task panel are taken once typing pauses, as the other fields are, and Enter takes them without closing the panel
- Add fins refuses a second face that cannot take a counter fin, as Add counter fin does, instead of failing to build the fins

## [0.5.2] - 2026-10-27

### Added

- A link to the FreeCAD forum thread for questions and test results, in the README and as the discussion URL in package.xml

## [0.5.1] - 2026-10-27

### Added

- The README shows a demo of FinSnap, rendered by `freecad/finsnap/tools/make_demo.sh` as described in CONTRIBUTING.md

### Changed

- The README shows how to install FinSnap through the Addon Manager as a custom repository, from a ZIP without git, and in which folder on Windows, macOS and Linux

## [0.5.0] - 2026-10-27

### Added

- The arrow up takes the height of a fin from tine to tine, so a tine always ends the fin on top, without a piece standing out above it: near a tine the fin goes there, between tines, also over a recess, it is built as high as the arrow and shown yellow, and goes to the nearest tine that finds the face when let go
- The arrows on a fin keep their size on the screen, also on small fins and when zoomed out
- A list of fins in the task panel, one below the other, the counter fins included: a fin picked there gets the arrows and is selected, also one behind the part

### Changed

- Shorter description in the Addon Manager, which also shows the README with its pictures now
- The translation files are named `FinSnap_<language>.ts`, with the template `FinSnap.ts` as the start of a new language
- Tests and tools lie in the package, `freecad/finsnap/tests/` and `freecad/finsnap/tools/`, and come with the addon; run them as described in CONTRIBUTING.md
- The arrows on a fin are double arrows standing just outside it, so the fin no longer covers the arrow up; an end is left out where the fin cannot go
- A fin let go where it cannot stand goes as far towards there as it can, to the corner of the face or next to its neighbour, instead of staying at its last place
- While a fin cannot stand where its arrow is, it alone turns red and the other fins stay green, so the red preview no longer mixes with green
- Dragging a fin is about three times as fast: each place is built once, and what the drag does not change, the other fins and the overhangs of the part, is built once per drag; the arrow ends are tried once per place of the fin

### Fixed

- Cancel after Quick fins leaves other fins of the part laid flat as they were, with their mark and shape, instead of rebuilding them
- Quick fins and Add fins without a 3D view, or with another task panel open, delete the new fins again, and Quick fins lays the part back, as there is no panel to cancel in
- Showing or hiding an object asks only the fins linked to it whether their marks follow, instead of every object of the document
- A fin dragged where it cannot stand is tried first and never built there, so the object stays valid and the report view gets no traceback at every step of the drag
- The report view shows the warnings of the fins when they change, instead of again at every rebuild, such as at each step of a drag
- Add counter fin no longer takes a face still selected from making the fins, such as the chamfer Quick fins stood the part on; a face chosen by hand that cannot take fins is refused with a note, and the counter fin stays as it was

## [0.4.1] - 2026-10-27

### Fixed

- Fins merged into the part ignore the tine clearance, so they no longer print loose; the field is greyed out then
- A change by hand that does not fit over a groove is refused, instead of building the fins under the selected face alone
- Cancel after Quick fins also stands the part back as it was
- Without a 3D view the task panel says so instead of failing
- A counter fin moved to another face starts without the changes by hand of the old one
- Lay flat again closes a task panel open on the fins before deleting or moving them
- Cancel after Quick fins is one step on the undo stack

## [0.4.0] - 2026-10-26

### Added

- Single fins can be removed: click one in the 3D view and press Delete, or Remove selected fin in the task panel; removing the last fins deletes the fins object, as deleting it in the tree does
- Single fins can be moved along the face and given a height of their own: while the task panel is open, two arrows in the 3D view sit on the upright outer edge of the first fin, or of a fin clicked, sized by its height and in the colours of the axes. The fin follows an arrow while it is dragged; where it cannot stand it stays at its last place and is shown red where the arrow is. Under Edit fins, Place on the face and Height show where the fin stands; after a drag the field takes the keyboard, and a value typed and Enter move the fin. The fins are see-through green while editing, red while they cannot be built, and tines that find no face are marked red
- Reset fins in the task panel undoes every change by hand: removed fins come back, moved fins and fin heights of their own are undone. With another number of fins the changes by hand are undone as well, and a note says so
- The task panel adds and removes the counter fin; its Edit fins buttons show icons
- A face split by a groove across it is supported together with the piece beyond the groove: the fin reaches over the gap, the tines over it are left out and named
- Quick fins: select an edge, and the part stands on it with one fin under its largest leaning face; or select a face, and the part is turned so that it leans 45 degrees over the bed with one fin under it. A face with one of its edges, or with a chamfer or fillet beside it, sets what the part stands on; a fillet alone or the two faces beside it carry it too. A counter fin, where wanted, is added in the task panel
- Stand on edge takes an edge between two flat faces at a right angle alone and stands the part on it at 45 degrees
- Export STEP: exact surfaces instead of a mesh, every body under its own name; split the object into objects in the slicer
- Tine clearance: the tines end short of the face, and the fin moves out by as much, so the tines keep their length
- Fin placement left corner and right corner: one fin on that end of the face
- Lay flat again asks whether to delete the fins; kept fins move along with the part and are rebuilt once it is moved again

### Changed

- After Stand on edge the view looks along the edge from the side, so the tilt angle shows; after Lay flat again it is isometric
- Automatic fins are 1 mm thick up to 100 mm of height and grow by 1 mm per 100 mm above, at least two beads (before: at least three beads, growing with 5 % of the height); the foot width ratio is 0.2 instead of 0.5. Saved files with automatic values get thinner fins and narrower feet when they are rebuilt
- An automatic fin ends at its highest tine that finds the face
- Warnings name the main or the counter fin
- Fins of a part laid flat are left out of an export, and a message names them
- The red overhang marks are hidden while the part they lie on is hidden, not only while the fins are
- The drawings in the task panel are larger and show the tine clearance

### Fixed

- Long tooltips in the task panel wrap instead of running off the screen
- The fields of the task panel step by sizes that suit them; heights on the layer grid step by the layer height entered
- Quick fins takes a chamfer selected alone, of any width or angle, as what the part rests on, not as the face for the fins
- Heights are measured on the surfaces: the bounding box of curved faces reached up to 1.7 mm past a fillet, so outer fillets were refused as resting faces, a part laid on one floated above the bed, and fins could reach below it
- The command icons in the README show on GitHub

## [0.3.0] - 2026-10-24

### Added

- Save as standard and Factory settings in the task panel: new fins start with the saved values
- Fields that differ from the standard are marked, with a button beside each that puts the standard back

### Changed

- Warnings and refusals in the task panel stand out in a framed box with a sign, apart from the result line
- With a fixed tine count, tines a narrowing face cannot take are left out and named in a warning instead of refusing the fin
- Tine spacing must now be at least the tine height plus one layer, as closer tines merged or lay on top of each other; files with a smaller spacing show a message with the least value instead of building the fins

### Fixed

- A tine over a recess or hole in the face stopped the whole fin; tines that do not lie wholly on the face are now left out with a warning, and a fin with no tine left is left out as well
- A first tine set by hand half a layer off the grid could round two tines so close that they touched; the upper one now moves up to keep a free layer
- Fins on a face the part had lost stopped all other fins of that part
- Exporting an object without a shape raised an error instead of a message
- Add counter fin accepted a face of another part

## [0.2.0] - 2026-10-24

### Added

- Stand on edge takes any edge together with the face that is to lie on the bed, or a chamfer or fillet alone, which then carries the part, or the two faces beside it
- Lay flat again command; deleting the last fins of a part lays it flat as well
- Corner placement: two fins on the face ends, each tine whole on the face and flush with its end, so the tine marks merge with the edges
- Overhang check: faces flatter than 45 degrees without fins are marked red, listed as a warning and selected after Stand on edge

### Changed

- The task panel shows every change right away instead of on Preview, and greys out fields that have no effect with the current choices
- Error messages and warnings follow the language of FreeCAD

### Fixed

- The task panel showed the last result instead of the reason when no fins could be built
- Stand on edge refused the straight side edges of lofts and tapered Pads as curved
- Tines were drawn into the part and cut back by it; beside a face sloping away a rest stuck out. Tines now end in the plane of the face and are all equally long
- Fins under a face that narrows, like the side of a frustum, failed because the lowest tines missed the face; such tines are now left out with a warning
- Cancel in the task panel kept the changes made to existing fins

## [0.1.0] - 2026-10-24

### Added

- Fins under a face that leans over the bed, with horizontal tines that touch the part
- Separate and merged connection modes
- Tine, fin, placement and foot parameters sized from the slicer settings, all with automatic values that can be overridden
- Counter fin on the opposite face, also added afterwards with its own command
- Stand on edge command, tilting a part about a bottom edge
- Mesh to solid command for STL files
- 3MF export with every body as its own object and adjustable mesh fineness
- English and German user interface
- Version read from package.xml, shown in the task panel and the workbench tooltip and written into exported 3MF files

[Unreleased]: https://github.com/Maik-0000FF/FinSnap/compare/v0.19.2...HEAD
[0.19.2]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.19.2
[0.19.1]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.19.1
[0.19.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.19.0
[0.18.1]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.18.1
[0.18.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.18.0
[0.17.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.17.0
[0.16.1]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.16.1
[0.16.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.16.0
[0.15.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.15.0
[0.14.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.14.0
[0.13.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.13.0
[0.12.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.12.0
[0.11.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.11.0
[0.10.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.10.0
[0.9.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.9.0
[0.8.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.8.0
[0.7.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.7.0
[0.6.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.6.0
[0.5.2]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.5.2
[0.5.1]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.5.1
[0.5.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.5.0
[0.4.1]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.4.1
[0.4.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.4.0
[0.3.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.3.0
[0.2.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.2.0
[0.1.0]: https://github.com/Maik-0000FF/FinSnap/releases/tag/v0.1.0
