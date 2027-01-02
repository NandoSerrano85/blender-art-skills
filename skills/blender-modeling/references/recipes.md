# Recipes

## Contents
Wood and furniture · Stone and terrain · Food · Foliage · Architecture · Fabric things · For games · For 3D printing

## Wood and furniture
Build from boards. Leave 1 to 3 mm between planks, shift each lengthwise so that no two show the same grain, and turn one or two by a fraction of a degree. Legs taper. Joints show as a gap, a peg or a change of grain, not as one fused mass.

## Stone and terrain
Primary: a leaning mass with one dominant direction. Secondary: four to seven large flat planes, one ridge, one recess. Tertiary: chips only along the ridges. The usual mistake is noise everywhere, which looks like a sponge. For a cliff, break it into columns that end at different heights. For ground, keep the useful area flat and let the large rises frame it.

## Food
Food is soft, moist and uneven: bulge the layers, let the cream overhang by two or three millimetres, sag the top. Crumb needs holes in three sizes. Piped cream is one tube wound upward with a shrinking radius. Put one berry on top and two beside the plate.

## Foliage
A crown is a heap of overlapping balls with light and dark sides, not a sphere with leaves glued on. For near plants, model one leaf with a fold and a droop, vary its size toward the tip of the stem, and turn alternate leaves by about 137 degrees, or left and right for paired ones. Leave gaps where the sky shows through.

## Architecture
Thickness everywhere: walls 0.2, window reveals 0.1, floors 0.25. Add skirting, a sill, a frame, a lintel: small ledges catch light and hide joints. Round a tower slightly inward as it rises. Rooms are easier to light with one wall missing behind the camera.

## Fabric things
A cushion is a box pushed out in the middle and pinched at the corners, with a seam. A tablecloth has folds that grow toward the hem and are deepest at the corners. For true drape run a cloth simulation on an evenly divided grid (more than a hundred divisions a side for a napkin), keep a frame you like, and apply it.

Wool and fur show at the outline, where a normal map does nothing: grow real tufts there (`tufts`: 9 quads each, 5 with `segments=1`; `pompom`: 5) and leave the flat front to the texture. What they return is the light mesh; bake it from a copy with round strands: `high = b.round_tufts(t)`, then `bake_hero_asset(parts, out, low={high: t})`. A `pompom` is cut yarn: 600 strands, 3,000 quads, all ending on one round outline, with gaps between them (`length=` 0.55 of the radius and `fill=.5` by default; 0.4 to 0.5 read as wool, more closes it into pebbles); 1,000 or more read as a dense ball. Its round copy may leave 2 pixels in 100 empty; a plain copy leaves none and looks square (`high = t.copy(); high.data = t.data.copy(); bpy.context.collection.objects.link(high)`). `trim=` cuts the strands of any `tufts` the same way. Tufts follow the faces they grow on, so remesh a thing made of rings and pass `stray=1`, which moves each root about on the faces round it, or they stand in rows (on thin tips take a smaller `stray`). Tufts that lean, differ much or stand in a hollow pass through each other: `clear=True` takes out one of each such pair and says how many. Thin and pointed (`segments=1, tip=.2`) in two lengths reads as fur, broad ones as scales or roof tiles; bake those from a plain copy. Strands need to be at least 3 times as long as they are wide at the root, or they read as scales. Short fine fuzz: let the light mesh carry short strands where the view sees its outline, and bake a plain copy of it joined with many finer ones (`stray=1`), so that every pixel finds something. Do the same with ribbing: two points for each rib keep its wavy edge.

## For games
Flat shaded, a few hundred triangles: `low-poly.md`. Set the budget first: a hand prop 500 to 3,000 triangles, a hero prop 10,000, a main character 30,000 to 80,000. Keep the outline round and spend nothing on flat areas. Model the detailed version, make the light one, then bake (see blender-textures). Origin at the base or the hand grip, -Y forward, transforms applied, one material where possible. Export glTF for the web and Godot, FBX for Unity and Unreal.

## For 3D printing
One closed skin: fuse parts with a union, since overlapping shells confuse slicers. Walls at least 1.2 mm, details at least 0.4 mm, overhangs under about 45 degrees or a flat base to split at. Work in millimetres and check the export scale. `mesh_check` must report no open edges.
