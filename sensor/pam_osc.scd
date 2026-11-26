// pam_osc.scd — receive the PAM sensor in SuperCollider
// Start the bridge first:  residual-heat sensor --port /dev/ttyACM0
// It sends to 127.0.0.1:57120 (SuperCollider's default port).

(
OSCdef(\pamFvfm, { |msg|
    ~fvfm = msg[1].clip(0, 1);
    ("Fv/Fm " ++ ~fvfm.round(0.001)).postln;
    // example: low Fv/Fm (iron hunger) -> more unstable "heat" voice in play_controls.scd
    ~x !? { ~x.set(\anom, 1 - ~fvfm) };
}, '/pam/fvfm');

OSCdef(\pamRaw, { |msg|
    // msg[1] = phase (dark / measure / flash / idle), msg[2] = full light, msg[3] = infrared
    ~pamPhase = msg[1]; ~pamFull = msg[2];
}, '/pam/raw');
)

// stop listening:
// OSCdef(\pamFvfm).free; OSCdef(\pamRaw).free;
