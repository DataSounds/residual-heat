// play_controls.scd — reads output/sound_controls.csv (from: residual-heat sound)
// and plays it frame by frame, so the sound follows exactly the same days
// as the dome images. Evaluate block by block; record with s.record.
//
// Columns used: ice_n (0..1), anom_n (0..1), anom_trend_n (0..1)

(
s.waitForBoot {
    ~rows = CSVFileReader.read(thisProcess.nowExecutingPath.dirname +/+ "output" +/+ "sound_controls.csv", true);
    ~head = ~rows[0];
    ~col = { |name| ~head.indexOfEqual(name) };
    ~data = ~rows.drop(1).collect { |r|
        [r[~col.("ice_n")].asFloat, r[~col.("anom_n")].asFloat, r[~col.("anom_trend_n")].asFloat]
    };
    ~fps = 30;

    SynthDef(\antarctic, { |ice = 1, anom = 0, trend = 0, amp = 0.3, lag = 0.2|
        var i, a, t, drone, base, heat, hiss;
        i = ice.lag(lag); a = anom.lag(lag); t = trend.lag(lag * 4);
        // low drone: the ice "breath" (louder and brighter with more ice)
        drone = Mix([55, 82.5, 110].collect { |f, k|
            SinOsc.ar([f, f * 1.001], 0, [1, 0.5, 0.35][k])
        }) * (0.25 + (0.75 * i));
        drone = LPF.ar(drone, 200 + (1800 * i));
        // heat voice: pitch rises with the long-term anomaly, more beating voices
        base = 220 * (2 ** (t * 1.5));
        heat = Mix((0..4).collect { |k|
            var det = [0, 1, -1, 2, -2][k] * 0.004 * (0.3 + a);
            SinOsc.ar(base * (1 + det), 0, 0.18) * (t * 5 - k).clip(0, 1)
        });
        // hiss of warming water
        hiss = LPF.ar(PinkNoise.ar([1, 1]), 1200) * (0.02 + (0.5 * t.squared));
        Out.ar(0, Limiter.ar((drone + heat + hiss) * amp, 0.9));
    }).add;

    s.sync;
    ~x = Synth(\antarctic);
    ~player = Routine {
        ~data.do { |v|
            ~x.set(\ice, v[0], \anom, v[1], \trend, v[2]);
            (1 / ~fps).wait;
        };
        4.wait; ~x.free; "done".postln;
    }.play;
};
)

// While it plays, live-code over it, e.g.:
// ~x.set(\amp, 0.5);
// ~player.stop; ~x.free;
