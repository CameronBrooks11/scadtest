// Iterates 1e9 times without storing anything: long enough to hit a short deadline.
use <scadtest.scad>
st_case("slow") st_eq("count", len([for (i = [0:999], j = [0:999], k = [0:999]) if (false) 0]), 0);
