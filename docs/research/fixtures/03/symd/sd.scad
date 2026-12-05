DIR=0;
if (DIR==0) difference() { include <model.scad>; import("ref_stable.bin.stl"); } else difference() { import("ref_stable.bin.stl"); include <model.scad>; }
