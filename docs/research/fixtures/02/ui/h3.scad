function emit(name, ok) = str("SCADTEST ", $scadtest_nonce, " ", ok ? "PASS" : "FAIL", " ", name);
nonce_plain_seen = function() 0;
function plain() = scadtest_nonce;
