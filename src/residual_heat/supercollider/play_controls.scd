// play_controls.scd — reads output/sound_controls.csv (from: residual-heat sound)
// and plays it frame by frame, so the sound follows exactly the same days
// as the dome images. Evaluate block by block; record with s.record.
//
// Columns used: ice_n, anom_n, anom_trend_n, spread_n (all 0..1)
// and cyano_pos (position in the melting-ice cyanotype series), if present.
// spread_n = disagreement between model runs ("Futures"): 0 = one voice, 1 = eight voices out of tune.

(
s.waitForBoot {
    ~rows = CSVFileReader.read(thisProcess.nowExecutingPath.dirname +/+ "output" +/+ "sound_controls.csv", true);
    ~head = ~rows[0];
    ~col = { |name| ~head.indexOfEqual(name) };
    ~get = { |r, name| var c = ~col.(name); if(c.notNil) { r[c].asFloat } { 0 } };
    ~data = ~rows.drop(1).collect { |r|
        [~get.(r, "ice_n"), ~get.(r, "anom_n"), ~get.(r, "anom_trend_n"),
         ~get.(r, "spread_n"), ~get.(r, "cyano_pos")]
    };
    ~fps = 30;
    // send each frame to the image (Tolvera / Taichi), e.g. NetAddr("127.0.0.1", 7000); nil = off
    ~visual = nil;

    SynthDef(\antarctic, { |ice = 1, anom = 0, trend = 0, spread = 0, amp = 0.3, lag = 0.2|
        var i, a, t, sp, drone, base, heat, futures, hiss;
        i = ice.lag(lag); a = anom.lag(lag); t = trend.lag(lag * 4); sp = spread.lag(lag * 4);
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
        // Futures: one voice per possible future, an octave above;
        // when the model runs disagree, more voices enter and they drift out of tune
        futures = Mix((0..7).collect { |k|
            var det = (k - 3.5) * 0.01 * sp;
            Pan2.ar(SinOsc.ar(base * 2 * (1 + det), 0, 0.08) * (sp * 8 - k).clip(0, 1),
                (k / 3.5) - 1)
        });
        // hiss of warming water
        hiss = LPF.ar(PinkNoise.ar([1, 1]), 1200) * (0.02 + (0.5 * t.squared));
        Out.ar(0, Limiter.ar((drone + heat + futures + hiss) * amp, 0.9));
    }).add;

    s.sync;
    ~x = Synth(\antarctic);
    ~player = Routine {
        ~data.do { |v|
            ~x.set(\ice, v[0], \anom, v[1], \trend, v[2], \spread, v[3]);
            ~visual !? { |n| n.sendMsg("/rh/frame", *v) };
            (1 / ~fps).wait;
        };
        4.wait; ~x.free; "done".postln;
    }.play;
};
)

// While it plays, live-code over it, e.g.:
// ~x.set(\amp, 0.5);
// ~player.stop; ~x.free;
