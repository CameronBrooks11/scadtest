// Used by set.scad: -D reaches these variables, but only shared is also assigned there.
libvar = 1;
function libvar() = libvar;
shared = 1;
function shared() = shared;
