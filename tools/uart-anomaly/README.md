# uart-anomaly (Rust)

Parses UART logs from many farm runs and flags: stage-duration outliers
(cross-run median/MAD), sensor freezes (same temp >= 5 consecutive
samples), and seq gaps/duplicates/disorder (truncated logs).

    cargo run -- samples/normal1.log samples/frozen.log samples/truncated.log

Exit 0 = clean, 1 = anomalies, 2 = usage/IO error. Std-only, one file
(`src/main.rs`), `cargo test` for the unit tests. It is an analysis
tool, not a test oracle: it never feeds the git-bisect verdict.
